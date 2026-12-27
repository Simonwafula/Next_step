-- weekly_metrics
-- Grain: (week, role_family) — one row per ISO week per role family.
-- Feeds the LMI weekly metrics dashboard. Every reported weekly posting count
-- and salary median on that dashboard comes from this model.
with base as (
  select
    date_trunc('week', jp.first_seen) as week,
    coalesce(tn.family, 'other') as role_family,
    case when coalesce(jp.currency, 'KES') = 'KES'
      then coalesce((jp.salary_min + jp.salary_max) / 2.0, jp.salary_min, jp.salary_max)
    end as salary_midpoint
  from job_post jp
  left join title_norm tn on tn.id = jp.title_norm_id
  where jp.is_active = true
)
select
  md5(concat_ws('|', week::text, role_family))
    as weekly_metrics_key,
  week,
  role_family,
  count(*) as postings,
  percentile_cont(0.5) within group (order by salary_midpoint) as salary_p50
from base
group by week, role_family
