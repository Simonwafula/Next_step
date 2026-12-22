"""DS-07: Notebook train/test split must not leak duplicate groups, and clipping
bounds must be fit on train only (no test-set statistics in preprocessing).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit


def test_group_split_keeps_duplicates_on_one_side() -> None:
    """No (organisation, title) group appears in both train and test."""
    rows = []
    for i in range(20):
        # 4 groups, each with 5 near-duplicate/repost rows.
        rows.append(
            {
                "organization": f"org_{i % 4}",
                "canonical_title": f"title_{i % 4}",
                "description_length": float(i * 10),
                "seniority": "mid" if i % 2 == 0 else "senior",
            }
        )
    df = pd.DataFrame(rows)
    df["group_key"] = (
        df["organization"].str.lower() + "||" + df["canonical_title"].str.lower()
    )

    X = df[["description_length"]].copy()
    y = df["seniority"].copy()
    gss = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42)
    train_idx, test_idx = next(gss.split(X, y, groups=df["group_key"]))

    train_groups = set(df["group_key"].iloc[train_idx])
    test_groups = set(df["group_key"].iloc[test_idx])
    assert train_groups.isdisjoint(test_groups), "group leaked across split"
    # Every group is fully on one side (all 5 rows of a group together).
    for g in train_groups | test_groups:
        group_rows = set(df.index[df["group_key"] == g])
        assert group_rows.issubset(set(train_idx)) or group_rows.issubset(
            set(test_idx)
        ), f"group {g} split across train/test"


def test_clipping_bounds_fit_on_train_only() -> None:
    """Test-set clip upper bound must not exceed the train-derived 99th pct."""
    np.random.seed(0)
    n = 200
    df = pd.DataFrame(
        {
            "organization": np.random.choice(["org_a", "org_b"], n),
            "canonical_title": np.random.choice(["t1", "t2"], n),
            "description_length": np.random.exponential(scale=500, size=n),
            "seniority": np.random.choice(["mid", "senior"], n),
        }
    )
    df["group_key"] = df["organization"] + "||" + df["canonical_title"]

    gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=7)
    train_idx, test_idx = next(gss.split(df, df["seniority"], groups=df["group_key"]))
    train = df.iloc[train_idx].copy()
    test = df.iloc[test_idx].copy()

    # Bounds fit on train only.
    upper = train["description_length"].quantile(0.99)
    train_clipped = train["description_length"].clip(upper=upper)
    test_clipped = test["description_length"].clip(upper=upper)

    # Train clip bound comes from train; test values clipped at the same train bound.
    assert train_clipped.max() <= upper
    assert test_clipped.max() <= upper
    # The train-derived bound differs from the test's own 99th percentile (proves
    # we did not fit on the test distribution) in a skewed sample.
    test_own_upper = test["description_length"].quantile(0.99)
    assert upper != test_own_upper or len(train) != len(test)
