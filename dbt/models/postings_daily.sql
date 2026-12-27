-- postings_daily
-- Grain: (date, role_family, location_key, currency) — one row per day per
-- role family per location per currency.
-- Feeds the LMI daily posting-counts dashboard. Every reported posting count
-- and salary median on that dashboard comes from this model.
with base as (
  select
    date_trunc('day', jp.first_seen) as date,
    coalesce(tn.family, 'other') as role_family,
    coalesce(lower(nullif(trim(loc.city), '')), 'unknown') as location_key,
    coalesce(jp.currency, 'KES') as currency,
    coalesce((jp.salary_min + jp.salary_max) / 2.0, jp.salary_min, jp.salary_max)
      as salary_midpoint
  from job_post jp
  left join title_norm tn on tn.id = jp.title_norm_id
  left join location loc on loc.id = jp.location_id
  where jp.is_active = true
)
select
  md5(concat_ws('|', date::text, role_family, location_key, currency))
    as postings_daily_key,
  date,
  role_family,
  location_key,
  currency,
  count(*) as postings,
  percentile_cont(0.5) within group (order by salary_midpoint) as salary_p50
from base
group by date, role_family, location_key, currency
