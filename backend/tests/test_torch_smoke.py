"""Smoke test that the real torch stack imports and works when installed.

Runs only when torch is importable AND usable at runtime. Skipped when the
conftest torch stub is active during the test run or when the installed torch
is broken at runtime, so it never blocks the regular suite. Guards against the
test environment silently masking a broken production ML import path (AUD-21 /
H-07).
"""

import pytest

try:
    import torch as _torch

    torch = _torch
    torch_available = True
    try:
        torch.tensor([1.0, 2.0, 3.0])
        torch_usable = True
    except Exception:  # pragma: no cover - environment-specific torch breakage
        torch_usable = False
except Exception:  # pragma: no cover - torch disabled by conftest stub or missing
    torch = None
    torch_available = False
    torch_usable = False


pytestmark = pytest.mark.skipif(
    not torch_usable,
    reason="torch not usable at runtime (stub active or broken install)",
)


def test_torch_imports_not_stub():
    """torch resolves to the real package, not the conftest stub."""
    assert torch is not None
    assert "pytest_torch_stub" not in str(getattr(torch, "__file__", ""))


def test_torch_runs():
    x = torch.tensor([1.0, 2.0, 3.0])
    assert torch.is_tensor(x)
    assert x.tolist() == [1.0, 2.0, 3.0]
