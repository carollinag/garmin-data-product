{# Resumo de cada atividade calculado pelo próprio relógio (mensagem "session"). #}
select
    activities.activity_id,
    (s.payload ->> 'message_index')::int as session_index,
    s.payload ->> 'sport' as sport,
    s.payload ->> 'sub_sport' as sub_sport,
    s.payload ->> 'sport_profile_name' as sport_profile_name,
    (s.payload ->> 'start_time')::timestamptz as start_utc,
    (s.payload ->> 'total_distance')::double as distance_m,
    (s.payload ->> 'total_timer_time')::double as moving_time_s,
    (s.payload ->> 'total_elapsed_time')::double as elapsed_time_s,
    (s.payload ->> 'enhanced_avg_speed')::double as avg_speed_ms,
    (s.payload ->> 'enhanced_max_speed')::double as max_speed_ms,
    (s.payload ->> 'avg_heart_rate')::int as avg_hr,
    (s.payload ->> 'max_heart_rate')::int as max_hr,
    {{ cadence_to_spm("s.payload ->> 'avg_cadence'", "s.payload ->> 'avg_fractional_cadence'") }}
        as avg_cadence_spm,
    (s.payload ->> 'total_ascent')::int as ascent_m,
    (s.payload ->> 'total_descent')::int as descent_m,
    (s.payload ->> 'total_calories')::int as calories_kcal,
    (s.payload ->> 'avg_power')::int as avg_power_w,
    (s.payload ->> 'total_training_effect')::double as aerobic_training_effect,
    (s.payload ->> 'total_anaerobic_training_effect')::double as anaerobic_training_effect,
    (s.payload ->> 'num_laps')::int as num_laps
from {{ source('bronze', 'fit_messages') }} as s
inner join {{ ref('stg_fit__activities') }} as activities using (file_sha256)
where s.message_type = 'session'
