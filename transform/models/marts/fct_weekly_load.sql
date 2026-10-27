{#
    Grão: uma linha por semana (segunda a domingo, hora local), inclusive semanas sem
    atividade — elas importam para tendência e para detectar retomada após pausa.
#}
with weeks as (
    select distinct week_start
    from {{ ref('dim_date') }}
),

activities as (
    select
        date_trunc('week', activity_date)::date as week_start,
        count(*) as activities_count,
        count(*) filter (where sport = 'running') as runs_count,
        sum(distance_km) as distance_km,
        sum(distance_km) filter (where sport = 'running') as run_distance_km,
        sum(moving_time_s) / 60.0 as moving_time_min
    from {{ ref('fct_activity') }}
    group by all
),

intensity as (
    select
        date_trunc('week', a.activity_date)::date as week_start,
        sum(z.seconds_calculated) filter (where z.zone_number >= 4) / 60.0 as high_intensity_min
    from {{ ref('fct_activity_hr_zone') }} as z
    inner join {{ ref('fct_activity') }} as a using (activity_id)
    group by all
),

weekly as (
    select
        weeks.week_start,
        coalesce(activities.activities_count, 0) as activities_count,
        coalesce(activities.runs_count, 0) as runs_count,
        round(coalesce(activities.distance_km, 0), 2) as distance_km,
        round(coalesce(activities.run_distance_km, 0), 2) as run_distance_km,
        round(coalesce(activities.moving_time_min, 0), 1) as moving_time_min,
        round(coalesce(intensity.high_intensity_min, 0), 1) as high_intensity_min
    from weeks
    left join activities using (week_start)
    left join intensity using (week_start)
)

select
    *,
    lag(run_distance_km) over (order by week_start) as previous_run_distance_km,
    round(
        100.0 * (run_distance_km - lag(run_distance_km) over (order by week_start))
        / nullif(lag(run_distance_km) over (order by week_start), 0),
        1
    ) as run_distance_change_pct
from weekly
