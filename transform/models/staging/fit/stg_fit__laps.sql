{# Uma linha por volta, com as médias calculadas pelo relógio. #}
select
    activities.activity_id,
    (l.payload ->> 'message_index')::int as lap_index,
    (l.payload ->> 'start_time')::timestamptz as start_utc,
    l.payload ->> 'intensity' as intensity,
    l.payload ->> 'lap_trigger' as lap_trigger,
    (l.payload ->> 'total_distance')::double as distance_m,
    (l.payload ->> 'total_timer_time')::double as moving_time_s,
    (l.payload ->> 'enhanced_avg_speed')::double as avg_speed_ms,
    (l.payload ->> 'avg_heart_rate')::int as avg_hr,
    (l.payload ->> 'max_heart_rate')::int as max_hr,
    {{ cadence_to_spm("l.payload ->> 'avg_cadence'", "l.payload ->> 'avg_fractional_cadence'") }}
        as avg_cadence_spm,
    (l.payload ->> 'avg_power')::int as avg_power_w,
    (l.payload ->> 'avg_step_length')::double / 1000.0 as avg_step_length_m,
    (l.payload ->> 'avg_vertical_oscillation')::double / 10.0 as avg_vertical_oscillation_cm,
    (l.payload ->> 'avg_stance_time')::double as avg_stance_time_ms,
    (l.payload ->> 'total_ascent')::int as ascent_m
from {{ source('bronze', 'fit_messages') }} as l
inner join {{ ref('stg_fit__activities') }} as activities using (file_sha256)
where l.message_type = 'lap'
