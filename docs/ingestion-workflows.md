# Ingestion and workflows

[Production timers](../deploy/systemd/) run the following jobs in UTC. The exact start can vary by the timer delay. Inspect the last result before retrying a job.

| Timer | Schedule | Work |
| --- | --- | --- |
| `nextstep-pipeline` | 00, 06, 12 and 18 | Scrape, extract job fields and flag duplicates |
| `nextstep-ingestion` | 01, 05, 09, 13, 17 and 21 | Ingest configured sources that are due |
| `nextstep-embeddings` | Twice hourly at 15 and 45 minutes past | Embed pending descriptions with the local semantic model |
| `nextstep-job-alerts` | Every 15 minutes after rollout | Match active job alerts and deliver in-app notifications and opted-in email |
| `nextstep-analytics` | Daily at 02:00 | Refresh analytics |
| `nextstep-ranking-train` | Monday at 03:00 | Evaluate a candidate ranker before promotion |
| `nextstep-drift` | Daily at 04:00 | Check drift |

The [pipeline](../backend/app/services/pipeline_service.py) records stage counts, durations and failures in the processing log. A partial source failure can leave results from healthy sources available. Check the audit and last successful run in `GET /api/admin/pipeline/status` with an administrator session. The older `GET /api/workflow/workflow-status` reads the same report.

The scheduled jobs use a shared write lock. A run marked `skipped_lock_held` did no work. Check the active job and the next timer before retrying. Ingestion also skips sources that ran within the configured interval. The [runbook](runbook.md) covers both cases and the manual CLI commands.

## Changing schedules

Edit the timer templates and follow the [deployment procedure](deployment.md) to reconcile approved changes. The retired `POST /api/workflow/schedule-workflow` returns HTTP 410 to administrators. It never scheduled jobs.

The [previous scraper and Celery notes](archive/ingestion-workflows.md) are retained for historical reference.
