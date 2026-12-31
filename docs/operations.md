# Operations

Start with the [deployment guide](deployment.md) for the live layout, service account, runtime and release checks. Use the [runbook](runbook.md) for job failures, locks and recovery.

## Service checks

- Check public availability with `curl -fsS https://nextstep.co.ke/api/health`. Both status and database should be `ok`.
- Check the API process with `systemctl status nextstep-backend.service`.
- Check the six schedules (seven after alert rollout) with `systemctl list-timers --all 'nextstep-*'`.
- Inspect the last pipeline run with `journalctl -u nextstep-pipeline.service -n 100 --no-pager`. Compare the most recent success with the expected schedule in [ingestion workflows](ingestion-workflows.md).
- Use an administrator session for `GET /api/admin/pipeline/status` and `GET /api/ingestion/status`. The first reports stage results, model versions and coverage. The second reports catalogue totals and recent additions.

## dbt reporting

Use a separate development environment with dbt for PostgreSQL. From `dbt/`, configure a private profile using `profiles.example.yml` and an isolated target schema. Run `dbt debug`, `dbt run` and `dbt test` in that order.

- [Daily postings](../dbt/models/postings_daily.sql) counts active postings by day, role family, normalized city and currency. The median uses the salary midpoint or the available bound.
- [Weekly metrics](../dbt/models/weekly_metrics.sql) counts active postings by week and role family. Only KES amounts contribute to the salary median. Both models treat a missing currency as KES.

The [historical CyberPanel notes](archive/operations.md) describe the previous server and deployment process.
