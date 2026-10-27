{# Grão: uma linha por volta de cada atividade. #}
select
    laps.activity_id,
    laps.lap_index,
    laps.start_utc,
    {{ to_local('laps.start_utc', 'activities.utc_offset_s') }} as start_local,
    laps.intensity,
    laps.lap_trigger,
    round(laps.distance_m / 1000.0, 3) as distance_km,
    laps.moving_time_s,
    round({{ speed_to_pace_min_km('laps.avg_speed_ms') }}, 3) as avg_pace_min_km,
    {{ pace_label(speed_to_pace_min_km('laps.avg_speed_ms')) }} as avg_pace_label,
    laps.avg_hr,
    laps.max_hr,
    round(laps.avg_cadence_spm, 1) as avg_cadence_spm,
    laps.avg_power_w,
    round(laps.avg_step_length_m, 3) as avg_step_length_m,
    round(laps.avg_vertical_oscillation_cm, 1) as avg_vertical_oscillation_cm,
    laps.avg_stance_time_ms,
    laps.ascent_m
from {{ ref('stg_fit__laps') }} as laps
inner join {{ ref('stg_fit__activities') }} as activities using (activity_id)
