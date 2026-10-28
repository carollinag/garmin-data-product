{#
    Grão: uma linha por semana (segunda a domingo, hora local), inclusive semanas sem
    atividade — elas importam para tendência e para detectar retomada após pausa.
    Também traz os insumos das regras de recomendação (fct_recommendation).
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
        sum(moving_time_s) / 60.0 as moving_time_min,
        sum(moving_time_s) filter (where sport = 'running') / 60.0 as run_moving_time_min
    from {{ ref('fct_activity') }}
    group by all
),

intensity as (
    select
        date_trunc('week', a.activity_date)::date as week_start,
        sum(z.seconds_calculated) / 60.0 as hr_time_min,
        sum(z.seconds_calculated) filter (where z.zone_number >= 4) / 60.0 as high_intensity_min
    from {{ ref('fct_activity_hr_zone') }} as z
    inner join {{ ref('fct_activity') }} as a using (activity_id)
    group by all
),

training_days as (
    select distinct activity_date
    from {{ ref('fct_activity') }}
),

-- Dias seguidos com treino (gaps and islands): data - posição é constante dentro da sequência.
streaks as (
    select
        max(activity_date) as streak_end,
        count(*) as streak_days
    from (
        select
            activity_date,
            activity_date - (row_number() over (order by activity_date))::integer as island
        from training_days
    )
    group by island
),

weekly_streak as (
    select
        date_trunc('week', streak_end)::date as week_start,
        max(streak_days) as longest_streak_days
    from streaks
    group by all
),

weekly as (
    select
        weeks.week_start,
        weeks.week_start + 7 <= current_date as is_complete_week,
        coalesce(activities.activities_count, 0) as activities_count,
        coalesce(activities.runs_count, 0) as runs_count,
        round(coalesce(activities.distance_km, 0), 2) as distance_km,
        round(coalesce(activities.run_distance_km, 0), 2) as run_distance_km,
        round(coalesce(activities.moving_time_min, 0), 1) as moving_time_min,
        coalesce(activities.run_moving_time_min, 0) as run_moving_time_min,
        round(coalesce(intensity.hr_time_min, 0), 1) as hr_time_min,
        round(coalesce(intensity.high_intensity_min, 0), 1) as high_intensity_min,
        coalesce(weekly_streak.longest_streak_days, 0) as longest_streak_days
    from weeks
    left join activities using (week_start)
    left join intensity using (week_start)
    left join weekly_streak using (week_start)
),

windowed as (
    select
        *,
        lag(run_distance_km) over w as previous_run_distance_km,
        -- Pace de referência: tempo / distância somados nas 4 semanas anteriores.
        sum(run_moving_time_min) over w4 / nullif(sum(run_distance_km) over w4, 0)
            as reference_run_pace_min_km,
        max(case when runs_count > 0 then week_start end) over (
            order by week_start rows between unbounded preceding and 1 preceding
        ) as last_week_with_runs
    from weekly
    window
        w as (order by week_start),
        w4 as (order by week_start rows between 4 preceding and 1 preceding)
)

select
    week_start,
    is_complete_week,
    activities_count,
    runs_count,
    distance_km,
    run_distance_km,
    moving_time_min,
    hr_time_min,
    high_intensity_min,
    round(100.0 * high_intensity_min / nullif(hr_time_min, 0), 1) as high_intensity_share_pct,
    longest_streak_days,
    round(run_moving_time_min / nullif(run_distance_km, 0), 3) as run_pace_min_km,
    round(reference_run_pace_min_km, 3) as reference_run_pace_min_km,
    previous_run_distance_km,
    round(
        100.0 * (run_distance_km - previous_run_distance_km) / nullif(previous_run_distance_km, 0),
        1
    ) as run_distance_change_pct,
    date_diff('week', last_week_with_runs, week_start) - 1 as weeks_without_runs_before
from windowed
