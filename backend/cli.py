import json
import subprocess
import sys
from pathlib import Path
from typing import Optional

import typer

# Add backend to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.db.database import SessionLocal  # noqa: E402
from app.db.models import Organization  # noqa: E402
from app.evaluation.entity_annotation import (  # noqa: E402
    latest_labels,
    run_annotation_session,
)
from app.evaluation.entity_benchmark import (  # noqa: E402
    DEFAULT_SEED,
    DEFAULT_SIZE,
    load_documents,
    read_jsonl,
    sample_benchmark,
    write_jsonl,
)
from app.evaluation.entity_metrics import evaluate, format_report  # noqa: E402
from app.evaluation.entity_predictions import predict_benchmark  # noqa: E402
from app.ingestion.runner import (  # noqa: E402
    run_all_sources,
    run_incremental_sources,
)
from app.ml.embeddings import run_incremental_embeddings  # noqa: E402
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
    train_ranking_model,
    get_model_info,
)

app = typer.Typer(help="Next Step Production Pipeline Orchestrator")


@app.command()
def ingest():
    """Run all active job scrapers."""
    typer.echo("Starting ingestion...")
    db = SessionLocal()
    try:
        count = run_all_sources(db)
        typer.echo(f"Ingestion complete. Added {count} records.")
    finally:
        db.close()


@app.command()
def ingest_incremental():
    """Run incremental job ingestion with state tracking."""
    typer.echo("Starting incremental ingestion...")
    db = SessionLocal()
    try:
        count = run_incremental_sources(db)
        typer.echo(f"Incremental ingestion complete. Added {count} records.")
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


BENCHMARK_DIR = Path(__file__).resolve().parent / "var" / "ner" / "ner-benchmark-v1"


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
):
    """Review the benchmark: accept, edit, or mark posts with no entity."""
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
        run_annotation_session(
            documents,
            existing,
            predictions,
            label_path,
            annotator=annotator,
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
            dedupe=dedupe,
            embed=embed,
            analytics=analytics,
            scraper_max_pages=scraper_max_pages,
            scraper_use_postgres=True,
            strict=strict,
        )
        result = run_incremental_pipeline(db, opts=opts)
        typer.echo(
            f"Pipeline complete (status={result.get('status')}, "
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
def embed(batch_size: int = 100):
    """Generate vector embeddings for unembedded jobs."""
    typer.echo("Running incremental embedding generation...")
    db = SessionLocal()
    try:
        result = run_incremental_embeddings(db, batch_size=batch_size)
        log_processing_event(
            db,
            process_type="embedding",
            status=result["status"],
            message=(f"Embedded {result['processed']} jobs with {result['model']}"),
            details=result,
        )
        typer.echo(
            f"Embedding complete: {result['processed']} jobs embedded "
            f"(model: {result['model']})."
        )
    finally:
        db.close()


@app.command()
def analytics():
    """Refresh intelligence analytics tables."""
    typer.echo("Refreshing analytics...")
    db = SessionLocal()
    try:
        results = refresh_analytics_baseline(db)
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
    typer.echo("Running drift checks...")
    db = SessionLocal()
    try:
        results = run_drift_checks(db)
        typer.echo(f"Skills drift score: {results['skills']['drift_score']}")
        typer.echo(f"Titles drift score: {results['titles']['drift_score']}")
    finally:
        db.close()


@app.command()
def train_ranking(days_back: int = 30):
    """Train the learned ranking model on user interaction data."""
    typer.echo(f"Training ranking model on {days_back} days of data...")
    db = SessionLocal()
    try:
        result = train_ranking_model(db, days_back=days_back)
        if result["success"]:
            typer.echo(
                f"✓ Training successful: {result['examples_total']} "
                f"examples ({result['examples_positive']} positive)"
            )
            typer.echo(f"Model saved to: {result['model_path']}")
        else:
            typer.echo(f"✗ Training failed: {result['error']}", err=True)
            raise typer.Exit(code=1)
    finally:
        db.close()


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
