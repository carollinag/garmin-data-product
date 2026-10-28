{#
    Grão: semana × regra disparada. As regras são de negócio e ficam aqui, determinísticas e
    testadas; os limites, rótulos e severidades vêm do seed `recommendation_rules`. A Nexa (LLM)
    só coloca em palavras o que estiver nesta tabela.

    `observed_value` é o número que disparou a regra, `reference_value` aquele com que foi
    comparado (quando há). Regras de volume baixo só valem para semanas encerradas.
#}
with weeks as (
    select * from {{ ref('fct_weekly_load') }}
),

rules as (
    select * from {{ ref('recommendation_rules') }}
),

fired as (
    select weeks.week_start, rules.rule_code,
        weeks.run_distance_change_pct as observed_value,
        weeks.previous_run_distance_km as reference_value
    from weeks inner join rules on rules.rule_code = 'VOLUME_SPIKE'
    where weeks.previous_run_distance_km > 0
        and weeks.run_distance_change_pct > rules.threshold_value

    union all

    select weeks.week_start, rules.rule_code,
        weeks.longest_streak_days, null
    from weeks inner join rules on rules.rule_code = 'CONSECUTIVE_TRAINING_DAYS'
    where weeks.longest_streak_days >= rules.threshold_value

    union all

    select weeks.week_start, rules.rule_code,
        -- melhora em % (positivo = mais rápido), comparável ao limite do seed
        round(100.0 * (weeks.reference_run_pace_min_km - weeks.run_pace_min_km)
            / weeks.reference_run_pace_min_km, 1),
        weeks.reference_run_pace_min_km
    from weeks inner join rules on rules.rule_code = 'PACE_IMPROVING'
    where weeks.run_pace_min_km is not null
        and weeks.reference_run_pace_min_km is not null
        and weeks.run_pace_min_km
            <= weeks.reference_run_pace_min_km * (1 - rules.threshold_value / 100)

    union all

    select weeks.week_start, rules.rule_code,
        weeks.run_distance_km, null
    from weeks inner join rules on rules.rule_code = 'LOW_VOLUME'
    where weeks.is_complete_week
        and weeks.run_distance_km < rules.threshold_value

    union all

    select weeks.week_start, rules.rule_code,
        weeks.high_intensity_share_pct, weeks.hr_time_min
    from weeks inner join rules on rules.rule_code = 'HIGH_INTENSITY_SHARE'
    where weeks.high_intensity_share_pct > rules.threshold_value

    union all

    select weeks.week_start, rules.rule_code,
        weeks.weeks_without_runs_before, null
    from weeks inner join rules on rules.rule_code = 'RETURN_AFTER_BREAK'
    where weeks.runs_count > 0
        and weeks.weeks_without_runs_before >= rules.threshold_value
)

select
    fired.week_start,
    weeks.is_complete_week,
    fired.rule_code,
    rules.label,
    rules.severity,
    fired.observed_value,
    rules.threshold_value,
    fired.reference_value,
    rules.unit
from fired
inner join rules using (rule_code)
inner join weeks using (week_start)
