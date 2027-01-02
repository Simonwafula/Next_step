import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

import typer

# Add backend to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.core.locks import job_locks  # noqa: E402
from app.db.database import SessionLocal  # noqa: E402
from app.db.models import Organization  # noqa: E402
from app.evaluation.entity_annotation import (  # noqa: E402
    latest_labels,
    run_annotation_session,
)
from app.evaluation.entity_benchmark import (  # noqa: E402
    DEFAULT_SEED,
    DEFAULT_SIZE,
    BenchmarkDriftError,
    load_documents,
    read_jsonl,
    sample_benchmark,
    write_jsonl,
)
from app.normalization.entities import extract_job_entities  # noqa: E402
from app.evaluation.entity_metrics import evaluate, format_report  # noqa: E402
from app.evaluation.entity_predictions import predict_benchmark  # noqa: E402
from app.evaluation.extraction_regression import (  # noqa: E402
    DEFAULT_TOLERANCE,
    build_label_documents,
    compare_to_baseline,
    validate_baseline,
    evaluate_fixtures,
)
from app.evaluation.review_queue import (  # noqa: E402
    accept_queue_agreements,
    build_review_queue,
    queue_prediction_map,
)
from app.ingestion.runner import (  # noqa: E402
    run_all_sources,
    run_incremental_sources,
)
from app.ml.embeddings import (  # noqa: E402
    backfill_canonical_embeddings,
    run_incremental_embeddings,
)
from app.normalization.dedupe import run_incremental_dedup  # noqa: E402
from app.scrapers.main import scrape_all_sites  # noqa: E402
from scripts.backfill_normalized_entities import (  # noqa: E402
    backfill_normalized_entities,
)
from scripts.create_job_post_analysis_view import (  # noqa: E402
    create_job_post_analysis_view,
)
from scripts.refresh_job_post_analysis_view import (  # noqa: E402
    refresh_job_post_analysis_view,
)
from app.services.analytics import (  # noqa: E402
    refresh_analytics_baseline,
    run_drift_checks,
)
from app.services.extraction_quality import audit_database  # noqa: E402
from app.services.quality_drift import compare_reports  # noqa: E402
from app.services.job_alert_service import process_job_alerts  # noqa: E402
from app.services.pipeline_service import (  # noqa: E402
    PipelineOptions,
    run_incremental_pipeline,
)
from app.services.post_ingestion_processing_service import (  # noqa: E402
    backfill_org_location,
    process_job_posts,
)
from app.services.processing_log_service import (  # noqa: E402
    log_processing_event,
)
from app.services.ranking_trainer import (  # noqa: E402
    format_retrain_report,
    get_model_info,
    retrain_ranking_model,
    rollback_ranking_model,
)

app = typer.Typer(help="Next Step Production Pipeline Orchestrator")


@app.command()
def ingest():
    """Run all active job scrapers."""
    with job_locks("ingestion") as acquired:
        if not acquired:
            typer.echo("Ingestion skipped: skipped_lock_held")
            return
        typer.echo("Starting ingestion...")
        db = SessionLocal()
        try:
            report = run_all_sources(db, detailed=True)
            log_processing_event(
                db,
                process_type="ingest_all",
                status=report["status"],
                message=f"Ingestion completed with status={report['status']}",
                details=report,
            )
            typer.echo(
                f"Ingestion complete (status={report['status']}). "
                f"Added {report['ingested']} records."
            )
        finally:
            db.close()


@app.command()
def ingest_incremental(
    min_interval_seconds: int = typer.Option(
        None,
        "--min-interval-seconds",
        help=(
            "Skip sources whose IngestionState.last_run_at is newer than this "
            "interval in seconds (defaults to NEXTSTEP_INGESTION_INTERVAL_SECONDS or 0)."
        ),
    ),
):
    """Run incremental job ingestion with state tracking."""
    with job_locks("ingestion") as acquired:
        if not acquired:
            typer.echo("Ingest-incremental skipped: skipped_lock_held")
            return
        typer.echo("Starting incremental ingestion...")
        db = SessionLocal()
        try:
            report = run_incremental_sources(
                db, min_interval_seconds=min_interval_seconds
            )
            log_processing_event(
                db,
                process_type="ingest_incremental",
                status=report["status"],
                message=(
                    f"Incremental ingestion completed with status={report['status']}"
                ),
                details=report,
            )
            typer.echo(
                f"Incremental ingestion complete (status={report['status']}). "
                f"Added {report['ingested']} records."
            )
        finally:
            db.close()


@app.command()
def scrape_sites(
    max_pages: int = typer.Option(5, help="Scrape only the first N pages per site"),
    use_postgres: bool = typer.Option(
        True, help="Write scraped jobs directly into the app DB (recommended)"
    ),
):
    """Scrape configured HTML job boards and store results."""
    with job_locks("scrape") as acquired:
        if not acquired:
            typer.echo("Scrape-sites skipped: skipped_lock_held")
            return
        typer.echo("Starting site scraping...")
        result = scrape_all_sites(use_postgres=use_postgres, max_pages=max_pages)
        typer.echo(
            f"Scraping complete. Inserted {result.get('inserted_total', 0)} new jobs."
        )


@app.command()
def post_process(
    source: str = typer.Option(
        None, help="Limit post-processing to a single job_post.source"
    ),
    limit: int = typer.Option(2000, help="Max jobs to process per run"),
):
    """Run deterministic post-ingestion processing (entities, skills, quality score)."""
    with job_locks("post_process") as acquired:
        if not acquired:
            typer.echo("Post-process skipped: skipped_lock_held")
            return
        typer.echo("Starting post-ingestion processing...")
        db = SessionLocal()
        try:
            result = process_job_posts(
                db,
                source=source,
                limit=limit,
                only_unprocessed=True,
                dry_run=False,
            )
            log_processing_event(
                db,
                process_type="post_process",
                status=result["status"],
                message=f"Processed {result.get('processed', 0)} jobs",
                details=result,
            )
            typer.echo(
                "Post-process complete: "
                f"{result.get('processed', 0)} processed (source={source or 'all'})."
            )
        finally:
            db.close()


@app.command("review-deletion")
def review_deletion(
    user_id: int = typer.Argument(..., min=1),
    approve: Optional[str] = typer.Option(
        None,
        "--approve-request",
        help="Exact UTC timestamp from the reviewed request. Permanently erases seeker data.",
    ),
):
    """Preview one verified request. Only approve after manual review."""
    from app.services.account_erasure import ReviewRequired, review_erasure

    try:
        with SessionLocal() as db:
            result = review_erasure(db, user_id, approve=approve)
            if approve is not None:
                db.commit()
    except ReviewRequired as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(json.dumps(result, sort_keys=True))


@app.command("verify-admin")
def verify_admin_cmd(email: str = typer.Argument(..., help="Registered admin email")):
    """Mark a registered account verified if its email is in ADMIN_EMAILS."""
    from app.services.auth_service import verify_provisioned_admin

    db = SessionLocal()
    try:
        result = verify_provisioned_admin(db, email)
        typer.echo(result)
        if result["status"] != "ok":
            raise typer.Exit(code=1)
    finally:
        db.close()


@app.command("recheck-expiry")
def recheck_expiry_cmd(
    job_ids: list[int] = typer.Argument(
        ..., help="1 to 60 MyJobMag or BrighterMonday job IDs"
    ),
    apply: bool = typer.Option(
        False, "--apply", help="Store confirmed closures and directory redirects"
    ),
):
    """Recheck selected listings for expiry notices and directory redirects. Defaults to dry run."""
    from app.scrapers.expiry import recheck_expiry

    try:
        report = recheck_expiry(SessionLocal, job_ids, apply=apply)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    typer.echo(json.dumps(report, sort_keys=True))


@app.command("backfill-org-location")
def backfill_org_location_cmd(
    limit: int = typer.Option(5000, help="Max job posts to scan"),
    apply: bool = typer.Option(
        False, "--apply", help="Write changes (default is a dry run)"
    ),
):
    """Link job posts missing an organization/location using their own text."""
    db = SessionLocal()
    try:
        result = backfill_org_location(db, limit=limit, dry_run=not apply)
        typer.echo(result)
    finally:
        db.close()


@app.command("quality-audit")
def quality_audit_cmd(
    source: Optional[str] = typer.Option(
        None, help="Limit the audit to one job_post.source"
    ),
    limit: int = typer.Option(500, help="Max active processed posts to audit"),
    details: bool = typer.Option(False, "--details", help="Include per-job findings"),
    out: Optional[Path] = typer.Option(None, help="Write JSON to this file"),
):
    """Read-only extraction quality audit. Prints JSON; never writes to the database."""
    db = SessionLocal()
    try:
        report = audit_database(db, source=source, limit=limit, include_jobs=details)
    finally:
        db.rollback()
        db.close()
    payload = json.dumps(report, indent=2, sort_keys=True, default=str)
    if out:
        out.write_text(payload + "\n", encoding="utf-8")
        typer.echo(f"Wrote {out}")
    else:
        typer.echo(payload)


@app.command("quality-drift")
def quality_drift_cmd(
    reference: Path = typer.Option(..., help="Reference quality-audit JSON"),
    current: Path = typer.Option(..., help="Current quality-audit JSON"),
    max_rise: float = typer.Option(0.10, help="Max absolute rise in a finding rate"),
    min_total: int = typer.Option(20, help="Min jobs per source in each report"),
):
    """Compare two saved quality audits. Read-only; exits 1 when an alert fires."""
    ref_report = json.loads(reference.read_text(encoding="utf-8"))
    cur_report = json.loads(current.read_text(encoding="utf-8"))
    result = compare_reports(
        ref_report, cur_report, max_rise=max_rise, min_total=min_total
    )
    typer.echo(json.dumps(result, indent=2, sort_keys=True))
    if result["status"] == "alert":
        raise typer.Exit(code=1)


DEFAULT_EXTRACTION_FIXTURES = (
    Path(__file__).resolve().parent
    / "tests"
    / "fixtures"
    / "extraction_regression"
    / "fixtures.jsonl"
)


def _extraction_gate(path: Path, report: dict, tolerance: float) -> dict:
    try:
        saved = validate_baseline(json.loads(path.read_text(encoding="utf-8")))
        return compare_to_baseline(saved, report, tolerance=tolerance)
    except (OSError, ValueError) as exc:
        raise typer.BadParameter(
            str(exc), param_hint="--baseline / --tolerance"
        ) from exc


@app.command("extraction-regression")
def extraction_regression_cmd(
    fixtures: Path = typer.Option(
        DEFAULT_EXTRACTION_FIXTURES, help="Frozen labelled fixture JSONL"
    ),
    baseline: Optional[Path] = typer.Option(
        None, help="Baseline report JSON; gate fails on a field regression"
    ),
    tolerance: float = typer.Option(
        DEFAULT_TOLERANCE, help="Allowed drop in a field metric"
    ),
    out: Optional[Path] = typer.Option(None, help="Write JSON to this file"),
):
    """Evaluate extractors on frozen fixtures and optionally gate on a baseline."""
    documents = [
        json.loads(line)
        for line in fixtures.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    report = evaluate_fixtures(documents)
    payload: dict = {"report": report}
    gate = None
    if baseline is not None:
        gate = _extraction_gate(baseline, report, tolerance)
        payload["gate"] = gate
    encoded = json.dumps(payload, indent=2, sort_keys=True)
    if out:
        out.write_text(encoded + "\n", encoding="utf-8")
        typer.echo(f"Wrote {out}")
    else:
        typer.echo(encoded)
    if gate is not None and gate["status"] == "fail":
        raise typer.Exit(code=1)


BENCHMARK_DIR = Path(__file__).resolve().parent / "var" / "ner" / "ner-benchmark-v1"


@app.command("extraction-regression-benchmark")
def extraction_regression_benchmark_cmd(
    benchmark: Path = typer.Option(
        BENCHMARK_DIR, help="ML-EVAL-01 benchmark directory"
    ),
    labels: Optional[Path] = typer.Option(
        None, help="Reviewed labels JSONL; defaults to labels.jsonl"
    ),
    baseline: Optional[Path] = typer.Option(
        None, help="Baseline report JSON; gate fails on a field regression"
    ),
    tolerance: float = typer.Option(
        DEFAULT_TOLERANCE, help="Allowed drop in a field metric"
    ),
    allow_prelabels: bool = typer.Option(
        False,
        "--allow-prelabels",
        help="Score predictions.jsonl pre-labels (self-consistency only)",
    ),
    out: Optional[Path] = typer.Option(None, help="Write JSON to this file"),
):
    """Evaluate extractors against ML-EVAL-01 benchmark labels by source."""
    manifest = read_jsonl(benchmark / "manifest.jsonl")
    if not manifest:
        typer.echo(f"No benchmark manifest at {benchmark}")
        raise typer.Exit(code=1)
    label_path = labels
    if label_path is None:
        reviewed = benchmark / "labels.jsonl"
        if reviewed.exists():
            label_path = reviewed
        elif allow_prelabels and (benchmark / "predictions.jsonl").exists():
            label_path = benchmark / "predictions.jsonl"
        else:
            typer.echo(
                f"No reviewed labels at {reviewed}. Run ner-annotate first, "
                "or pass --labels or --allow-prelabels for self-consistency."
            )
            raise typer.Exit(code=1)
    if not label_path.exists():
        typer.echo(f"Labels file not found: {label_path}")
        raise typer.Exit(code=1)
    db = SessionLocal()
    try:
        documents = load_documents(db, manifest)
    except BenchmarkDriftError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=1)
    finally:
        db.close()
    try:
        fixtures, label_metadata = build_label_documents(
            documents,
            read_jsonl(label_path),
            allow_prelabels=allow_prelabels,
        )
    except ValueError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=1)
    report = evaluate_fixtures(fixtures)
    payload: dict = {
        "report": report,
        "labels": {**label_metadata, "path": str(label_path)},
    }
    gate = None
    if baseline is not None:
        gate = _extraction_gate(baseline, report, tolerance)
        payload["gate"] = gate
    encoded = json.dumps(payload, indent=2, sort_keys=True)
    if out:
        out.write_text(encoded + "\n", encoding="utf-8")
        typer.echo(f"Wrote {out}")
    else:
        typer.echo(encoded)
    if gate is not None and gate["status"] == "fail":
        raise typer.Exit(code=1)


@app.command("ner-review-queue")
def ner_review_queue_cmd(
    benchmark: Path = typer.Option(
        BENCHMARK_DIR, help="ML-EVAL-01 benchmark directory"
    ),
    predictions: Optional[Path] = typer.Option(
        None,
        help="Current predictions JSONL; default runs the extractor fresh",
    ),
    reference: Optional[Path] = typer.Option(
        None,
        help="Reference predictions JSONL; default benchmark/predictions.jsonl",
    ),
    labels: Optional[Path] = typer.Option(
        None, help="Existing review labels JSONL; default benchmark/labels.jsonl"
    ),
    out: Optional[Path] = typer.Option(
        None, help="Write the prioritized queue as JSONL to this file"
    ),
):
    """Build a prioritized review queue from current and reference predictions."""
    manifest = read_jsonl(benchmark / "manifest.jsonl")
    if not manifest:
        typer.echo(f"No benchmark manifest at {benchmark}")
        raise typer.Exit(code=1)
    reference_path = reference or (benchmark / "predictions.jsonl")
    if not reference_path.exists():
        typer.echo(f"Reference predictions not found: {reference_path}")
        raise typer.Exit(code=1)
    if predictions is not None and not predictions.exists():
        typer.echo(f"Current predictions not found: {predictions}")
        raise typer.Exit(code=1)
    db = SessionLocal()
    try:
        try:
            documents = load_documents(db, manifest)
        except BenchmarkDriftError as exc:
            typer.echo(str(exc))
            raise typer.Exit(code=1)
    finally:
        db.close()
    if predictions is not None:
        current_records = read_jsonl(predictions)
    else:
        current_records = []
        for document in documents:
            organization, location = extract_job_entities(
                document.get("title") or "", document.get("description") or ""
            )
            current_records.append(
                {
                    "job_id": int(document["job_id"]),
                    "organization": organization,
                    "location": location,
                }
            )
    label_path = labels or (benchmark / "labels.jsonl")
    existing = latest_labels(read_jsonl(label_path)) if label_path.exists() else {}
    try:
        payload = build_review_queue(
            documents,
            current_records,
            read_jsonl(reference_path),
            existing_labels=existing,
        )
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    summary = payload["summary"]
    summary["current"] = str(predictions) if predictions is not None else "fresh"
    summary["reference"] = str(reference_path)
    if out:
        write_jsonl(out, payload["rows"])
        typer.echo(json.dumps(summary, indent=2, sort_keys=True))
        typer.echo(f"Wrote {out}")
    else:
        typer.echo(
            json.dumps(
                {"summary": summary, "rows": payload["rows"]},
                indent=2,
                sort_keys=True,
            )
        )


@app.command("ner-benchmark")
def ner_benchmark_cmd(
    out: Path = typer.Option(BENCHMARK_DIR, help="Benchmark output directory"),
    size: int = typer.Option(DEFAULT_SIZE, help="Number of posts to sample"),
    seed: int = typer.Option(DEFAULT_SEED, help="Sampling seed"),
    force: bool = typer.Option(False, help="Overwrite an existing benchmark"),
    refresh: bool = typer.Option(
        False, help="Keep the manifest and re-run the extractor"
    ),
):
    """Freeze a stratified benchmark and pre-label it with the pipeline."""
    manifest_path = out / "manifest.jsonl"
    if manifest_path.exists() and not force and not refresh:
        typer.echo(
            f"Benchmark already exists at {out}; pass --force to replace "
            "or --refresh to re-label."
        )
        raise typer.Exit(code=1)
    db = SessionLocal()
    try:
        manifest = (
            read_jsonl(manifest_path)
            if refresh
            else sample_benchmark(db, size=size, seed=seed)
        )
        documents = load_documents(db, manifest)
        known_orgs = [name for (name,) in db.query(Organization.name).all() if name]
        predictions = predict_benchmark(documents, known_orgs=known_orgs)
        write_jsonl(manifest_path, manifest)
        write_jsonl(out / "predictions.jsonl", predictions)
        counts = {
            "by_source": {},
            "by_shape": {},
            "with_employer": sum(1 for p in predictions if p["organization"]),
            "with_location": sum(1 for p in predictions if p["location"]),
        }
        for item in manifest:
            counts["by_source"][item["source"]] = (
                counts["by_source"].get(item["source"], 0) + 1
            )
            counts["by_shape"][item["title_shape"]] = (
                counts["by_shape"].get(item["title_shape"], 0) + 1
            )
        summary = {
            "benchmark_version": manifest[0]["benchmark_version"] if manifest else None,
            "seed": manifest[0].get("seed", seed) if manifest else seed,
            "requested": size,
            "sampled": len(manifest),
            **counts,
        }
        (out / "summary.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
        typer.echo(json.dumps(summary, indent=2))
        typer.echo(f"Wrote benchmark to {out}")
    finally:
        db.close()


@app.command("ner-eval")
def ner_eval_cmd(
    benchmark: Path = typer.Option(BENCHMARK_DIR, help="Benchmark directory"),
    labels: Optional[Path] = typer.Option(
        None, help="Review JSONL (default: labels.jsonl, else predictions)"
    ),
    fresh: bool = typer.Option(
        False, help="Re-run the extractor instead of using saved predictions"
    ),
    as_json: bool = typer.Option(False, "--json", help="Print raw JSON"),
):
    """Score entity predictions against reviewed labels or saved predictions."""
    db = SessionLocal()
    try:
        manifest = read_jsonl(benchmark / "manifest.jsonl")
        if not manifest:
            typer.echo(f"No benchmark manifest at {benchmark}")
            raise typer.Exit(code=1)
        documents = load_documents(db, manifest)
        label_path = labels
        if label_path is None:
            reviewed = benchmark / "labels.jsonl"
            label_path = (
                reviewed if reviewed.exists() else benchmark / "predictions.jsonl"
            )
        label_records = read_jsonl(label_path)
        by_job = latest_labels(
            item for item in label_records if item.get("status") != "skipped"
        )
        docs_by_id = {int(item["job_id"]): item for item in documents}
        stale = [
            job_id
            for job_id, item in by_job.items()
            if job_id in docs_by_id
            and item.get("text_sha256")
            and item["text_sha256"] != docs_by_id[job_id]["text_sha256"]
        ]
        stale_ids = set(stale)
        reviewed_labels = [
            item
            for job_id, item in by_job.items()
            if job_id in docs_by_id and job_id not in stale_ids
        ]
        if fresh:
            known_orgs = [name for (name,) in db.query(Organization.name).all() if name]
            predictions = predict_benchmark(documents, known_orgs=known_orgs)
        else:
            predictions = read_jsonl(benchmark / "predictions.jsonl")
        prediction_by_id = {
            int(item["job_id"]): item for item in predictions if item.get("job_id")
        }
        report = evaluate(reviewed_labels, prediction_by_id)
        report["labels_file"] = str(label_path)
        report["stale_labels_skipped"] = len(stale)
        report["label_status"] = sorted(
            {item.get("status") for item in reviewed_labels}
        )
        if as_json:
            typer.echo(json.dumps(report, indent=2))
        else:
            typer.echo(
                format_report(
                    report,
                    source=f"labels: {label_path} ({len(reviewed_labels)} docs)",
                )
            )
            if stale:
                typer.echo(f"Skipped {len(stale)} stale label(s) for changed text.")
            if reviewed_labels and all(
                item.get("status") == "predicted" for item in reviewed_labels
            ):
                typer.echo(
                    "NOTE: these are pipeline pre-labels, not human-reviewed gold; "
                    "agreement is self-consistency only."
                )
    finally:
        db.close()


@app.command("ner-annotate")
def ner_annotate_cmd(
    benchmark: Path = typer.Option(BENCHMARK_DIR, help="Benchmark directory"),
    labels: Optional[Path] = typer.Option(None, help="Review JSONL output"),
    annotator: str = typer.Option("operator", help="Reviewer name"),
    queue: Optional[Path] = typer.Option(
        None, "--queue", help="Review queue JSONL from ner-review-queue"
    ),
    include_agreements: bool = typer.Option(
        False,
        "--include-agreements",
        help="Include agreement rows in the interactive review session",
    ),
    accept_agreements: bool = typer.Option(
        False,
        "--accept-agreements",
        help="Record queue agreement rows as reviewed before interactive review",
    ),
):
    """Review the benchmark: accept, edit, or mark posts with no entity."""
    if accept_agreements and queue is None:
        typer.echo("--accept-agreements requires --queue")
        raise typer.Exit(code=1)
    label_path = labels or (benchmark / "labels.jsonl")
    db = SessionLocal()
    try:
        manifest = read_jsonl(benchmark / "manifest.jsonl")
        if not manifest:
            typer.echo(f"No benchmark manifest at {benchmark}")
            raise typer.Exit(code=1)
        documents = load_documents(db, manifest)
        existing = latest_labels(read_jsonl(label_path))
        predictions = {
            int(item["job_id"]): item
            for item in read_jsonl(benchmark / "predictions.jsonl")
            if item.get("job_id")
        }
        queue_by_job: dict[int, dict] = {}
        if queue is not None:
            queue_rows = read_jsonl(queue)
            if not queue_rows:
                typer.echo(f"No review queue rows at {queue}")
                raise typer.Exit(code=1)
            queue_by_job = {
                int(row["job_id"]): row
                for row in queue_rows
                if row.get("job_id") is not None
            }
            hashes = {int(doc["job_id"]): doc.get("text_sha256") for doc in documents}
            if len(queue_by_job) != len(queue_rows) or any(
                not row.get("text_sha256") or row["text_sha256"] != hashes.get(job_id)
                for job_id, row in queue_by_job.items()
            ):
                raise typer.BadParameter(
                    "Stale, unknown or duplicate queue rows. Rebuild the queue."
                )
            if accept_agreements:
                accept_queue_agreements(
                    documents,
                    queue_rows,
                    label_path,
                    existing,
                    annotator=annotator,
                    echo=typer.echo,
                )
            predictions.update(queue_prediction_map(queue_rows))
            docs_by_id = {int(doc["job_id"]): doc for doc in documents}
            selected_docs = []
            seen: set[int] = set()
            for row in queue_rows:
                if row.get("job_id") is None:
                    continue
                job_id = int(row["job_id"])
                if job_id in seen:
                    continue
                seen.add(job_id)
                if not include_agreements and row.get("status") != "needs_review":
                    continue
                document = docs_by_id.get(job_id)
                if document is not None:
                    selected_docs.append(document)
            if not selected_docs:
                typer.echo("Nothing left to review in this queue.")
                return
            documents = selected_docs
        run_annotation_session(
            documents,
            existing,
            predictions,
            label_path,
            annotator=annotator,
            queue=queue_by_job or None,
        )
    finally:
        db.close()


@app.command()
def pipeline(
    strict: bool = typer.Option(
        True,
        help="Exit non-zero if any pipeline step errors",
    ),
    scrape: bool = typer.Option(True, help="Run HTML site scraping step"),
    ingest: bool = typer.Option(True, help="Run incremental ingestion connectors step"),
    process: bool = typer.Option(True, help="Run deterministic post-processing step"),
    dedupe: bool = typer.Option(True, help="Run incremental dedupe step"),
    embed: bool = typer.Option(True, help="Run incremental embeddings step"),
    analytics: bool = typer.Option(True, help="Refresh analytics baselines"),
    process_limit: int = typer.Option(2000, help="Max jobs to post-process"),
    scraper_max_pages: int = typer.Option(5, help="Max pages to scrape per site"),
    ingestion_interval_seconds: int = typer.Option(
        None,
        "--ingestion-interval-seconds",
        help=(
            "Skip ingestion sources newer than this many seconds (defaults to "
            "NEXTSTEP_INGESTION_INTERVAL_SECONDS or 0)."
        ),
    ),
):
    """Run the full incremental production pipeline in one command."""
    typer.echo("Starting incremental pipeline...")
    db = SessionLocal()
    try:
        opts = PipelineOptions(
            ingest_incremental=ingest,
            scrape_sites=scrape,
            post_process=process,
            post_process_limit=process_limit,
            ingestion_interval_seconds=ingestion_interval_seconds,
            dedupe=dedupe,
            embed=embed,
            analytics=analytics,
            scraper_max_pages=scraper_max_pages,
            scraper_use_postgres=True,
            strict=strict,
        )
        result = run_incremental_pipeline(db, opts=opts)
        if (
            result.get("status") == "skipped"
            and result.get("reason") == "skipped_lock_held"
        ):
            typer.echo("Pipeline skipped: skipped_lock_held")
            return
        typer.echo(
            f"Pipeline complete (status={result.get('status')}, "
            f"run_id={result.get('run_id')}, "
            f"duration={result.get('duration_seconds')}s)."
        )
    except Exception as exc:
        typer.echo(f"Pipeline failed: {exc}", err=True)
        raise typer.Exit(code=1)
    finally:
        db.close()


@app.command()
def process(limit: int = 100):
    """Run normalization and extraction pipeline."""
    typer.echo(f"Processing top {limit} jobs...")
    subprocess.run(["python3", "../scripts/run_pipeline_v1.py", "--limit", str(limit)])


@app.command()
def dedupe(batch_size: int = 500):
    """Run incremental deduplication on new jobs."""
    with job_locks("dedupe") as acquired:
        if not acquired:
            typer.echo("Dedupe skipped: skipped_lock_held")
            return
        typer.echo("Running incremental deduplication...")
        db = SessionLocal()
        try:
            result = run_incremental_dedup(db, batch_size=batch_size)
            log_processing_event(
                db,
                process_type="dedup",
                status=result["status"],
                message=(
                    f"Processed {result['processed']} jobs, found "
                    f"{result['duplicates_found']} duplicates"
                ),
                details=result,
            )
            typer.echo(
                f"Dedup complete: {result['processed']} processed, "
                f"{result['duplicates_found']} duplicates found."
            )
        finally:
            db.close()


@app.command()
def embed(
    batch_size: int = 100,
    require_semantic: bool = typer.Option(
        False,
        "--require-semantic",
        help="Stop before persisting fallback or invalid vectors.",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        help="Rebuild vectors for active jobs with usable descriptions.",
    ),
):
    """Generate vector embeddings for unembedded jobs.

    Use --force once after an embedding-text change (for example the DS-01 e5
    passage prefix), because old vectors do not match new query vectors.
    """
    with job_locks("embeddings") as acquired:
        if not acquired:
            typer.echo("Embedding skipped: skipped_lock_held")
            return
        typer.echo("Running incremental embedding generation...")
        db = SessionLocal()
        try:
            result = run_incremental_embeddings(
                db,
                batch_size=batch_size,
                force=force,
                require_semantic=require_semantic,
            )
            log_processing_event(
                db,
                process_type="embedding",
                status=result["status"],
                message=(f"Embedded {result['processed']} jobs with {result['model']}"),
                details=result,
            )
            coverage = result.get("coverage") or {}
            typer.echo(
                f"Embedding complete: {result['processed']} jobs embedded "
                f"(model: {result['model']}). Coverage: "
                f"{coverage.get('coverage_pct', result.get('coverage_pct', 0))}% "
                f"({coverage.get('embedded_jobs', result.get('embedded_jobs', 0))}/"
                f"{coverage.get('total_jobs', result.get('total_jobs', 0))} jobs)."
            )
        finally:
            db.close()


@app.command("backfill-embeddings")
def backfill_embeddings_cmd(
    apply: bool = typer.Option(
        False,
        "--apply",
        help="Persist changes (default is a read-only dry run).",
    ),
    batch_size: int = typer.Option(100, min=1, help="Embeddings per batch."),
    limit: int = typer.Option(
        0,
        min=0,
        help="Maximum pending jobs to embed in this run (0 means no limit).",
    ),
):
    """Reconcile canonical embedding identity and backfill active jobs."""
    with job_locks("embeddings") as acquired:
        if not acquired:
            typer.echo("embeddings skipped: skipped_lock_held")
            return
        typer.echo("Running canonical embedding backfill...")
        db = SessionLocal()
        try:
            result = backfill_canonical_embeddings(
                db,
                apply=apply,
                batch_size=batch_size,
                limit=limit if limit > 0 else None,
            )
            if apply:
                log_processing_event(
                    db,
                    process_type="embedding_backfill",
                    status=result["status"],
                    message=(
                        f"Canonical embedding backfill processed {result['processed']} "
                        f"jobs with {result['model']} ({result['coverage_pct']}% coverage)"
                    ),
                    details=result,
                )
            typer.echo(result)
        finally:
            db.close()


@app.command()
def analytics():
    """Refresh intelligence analytics tables."""
    with job_locks("analytics") as acquired:
        if not acquired:
            typer.echo("Analytics skipped: skipped_lock_held")
            return
        typer.echo("Refreshing analytics...")
        db = SessionLocal()
        try:
            results = refresh_analytics_baseline(db)
            log_processing_event(
                db,
                process_type="analytics",
                status=results.get("status", "success"),
                message=results.get("message", "Analytics baseline refreshed"),
                details=results,
            )
            typer.echo(results["message"])
        finally:
            db.close()


@app.command()
def data_quality_cycle(
    dry_run: bool = typer.Option(
        False,
        help="Run the normalized-entity backfill in dry-run mode before view work.",
    ),
    limit: int = typer.Option(
        None,
        help="Optional limit for the normalized-entity backfill scan.",
    ),
    orgs_only: bool = typer.Option(False, help="Backfill organizations only."),
    locations_only: bool = typer.Option(False, help="Backfill locations only."),
    create_view: bool = typer.Option(
        True,
        help="Create or recreate analysis.job_post_cleaned_mv before refresh.",
    ),
    refresh_view: bool = typer.Option(
        True,
        help="Refresh analysis.job_post_cleaned_mv after the backfill step.",
    ),
):
    """Run the assignment-driven cleanup cycle in one command."""
    with job_locks("data_quality") as acquired:
        if not acquired:
            typer.echo("Data-quality cycle skipped: skipped_lock_held")
            return
        typer.echo("Starting data-quality cleanup cycle...")
        db = SessionLocal()
        try:
            backfill_result = backfill_normalized_entities(
                db,
                dry_run=dry_run,
                limit=limit,
                orgs_only=orgs_only,
                locations_only=locations_only,
            )
            typer.echo(f"Backfill result: {backfill_result}")

            if create_view:
                create_job_post_analysis_view()
                typer.echo("Created analysis.job_post_cleaned_mv")

            if refresh_view:
                refresh_job_post_analysis_view()
                typer.echo("Refreshed analysis.job_post_cleaned_mv")
        finally:
            db.close()


@app.command()
def drift():
    """Run drift checks for skills, titles, and salary distributions."""
    with job_locks("drift") as acquired:
        if not acquired:
            typer.echo("Drift skipped: skipped_lock_held")
            return
        typer.echo("Running drift checks...")
        db = SessionLocal()
        try:
            results = run_drift_checks(db)
            log_processing_event(
                db,
                process_type="drift",
                status=results.get("status", "success"),
                message="Drift checks completed",
                details=results,
            )
            typer.echo(f"Skills drift score: {results['skills']['drift_score']}")
            typer.echo(f"Titles drift score: {results['titles']['drift_score']}")
        finally:
            db.close()


@app.command()
def job_alerts(
    frequency: Optional[str] = typer.Option(
        None,
        "--frequency",
        help="Limit to one alert frequency: immediate, daily, or weekly.",
    ),
):
    """Match active job alerts and deliver in-app and email notifications."""
    with job_locks("job_alerts") as acquired:
        if not acquired:
            typer.echo("job_alerts skipped: skipped_lock_held")
            return
        db = SessionLocal()
        started = time.monotonic()
        try:
            try:
                result = process_job_alerts(frequency=frequency, db=db)
            except ValueError as exc:
                typer.echo(f"Invalid frequency: {exc}", err=True)
                raise typer.Exit(code=1)
            result["duration_seconds"] = round(time.monotonic() - started, 3)
            log_processing_event(
                db,
                process_type="job_alerts",
                status=result.get("status", "success"),
                message=(
                    f"Job alerts completed: {result.get('notifications_created', 0)} "
                    f"notifications, {result.get('jobs_alerted', 0)} jobs"
                ),
                details=result,
            )
            typer.echo(
                f"Job alerts: {result.get('notifications_created', 0)} notifications, "
                f"{result.get('jobs_alerted', 0)} jobs, "
                f"{result.get('emails_sent', 0)} emails sent, "
                f"{result.get('emails_skipped_not_configured', 0)} emails skipped "
                "(SMTP not configured)"
            )
            typer.echo(json.dumps(result, sort_keys=True, default=str))
        finally:
            db.close()


@app.command()
def train_ranking(
    days_back: int = 30,
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Evaluate and print the report without changing the model or registry.",
    ),
):
    """Retrain the ranking model on data after the last training date."""
    with job_locks("ranking_train") as acquired:
        if not acquired:
            typer.echo("ranking_train skipped: skipped_lock_held")
            return
        typer.echo(
            f"Retraining ranking model (days_back={days_back}, dry_run={dry_run})..."
        )
        db = SessionLocal()
        try:
            result = retrain_ranking_model(db, days_back=days_back, dry_run=dry_run)
            for line in format_retrain_report(result):
                typer.echo(line)
            if dry_run:
                return
            if result.get("promoted"):
                typer.echo(f"Model saved to: {result['model_path']}")
                return
            if result.get("success"):
                typer.echo(f"Model not promoted: {result.get('status')}", err=True)
            else:
                typer.echo(f"Training failed: {result.get('error')}", err=True)
            raise typer.Exit(code=1)
        finally:
            db.close()


@app.command()
def ranking_rollback():
    """Restore the last good ranking model and its registry entry."""
    with job_locks("ranking_train") as acquired:
        if not acquired:
            typer.echo("ranking_train skipped: skipped_lock_held")
            return
        result = rollback_ranking_model()
        if result.get("success"):
            typer.echo(f"Restored ranking model: {result['model_path']}")
            if result.get("registry_restored"):
                typer.echo("Restored algorithm registry entry.")
        else:
            typer.echo(f"Rollback failed: {result.get('error')}", err=True)
            raise typer.Exit(code=1)


@app.command()
def ranking_info():
    """Show information about the current ranking model."""
    info = get_model_info()
    if info["exists"]:
        typer.echo(f"Model: {info['path']}")
        typer.echo(f"Size: {info['size_bytes']} bytes")
        typer.echo(f"Last trained: {info['modified_at']}")
    else:
        typer.echo("No trained model found.")
        typer.echo(f"Expected path: {info['path']}")


if __name__ == "__main__":
    app()
