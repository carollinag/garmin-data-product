{# Pontos da atividade (em geral 1/s; na gravação inteligente, intervalos irregulares). #}
select
    activities.activity_id,
    (r.payload ->> 'timestamp')::timestamptz as recorded_at_utc,
    (r.payload ->> 'heart_rate')::int as hr,
    (r.payload ->> 'distance')::double as distance_m,
    (r.payload ->> 'enhanced_speed')::double as speed_ms,
    {{ cadence_to_spm("r.payload ->> 'cadence'", "r.payload ->> 'fractional_cadence'") }}
        as cadence_spm,
    (r.payload ->> 'power')::int as power_w,
    (r.payload ->> 'enhanced_altitude')::double as altitude_m,
    {{ semicircles_to_degrees("r.payload ->> 'position_lat'") }} as latitude,
    {{ semicircles_to_degrees("r.payload ->> 'position_long'") }} as longitude
from {{ source('bronze', 'fit_messages') }} as r
inner join {{ ref('stg_fit__activities') }} as activities using (file_sha256)
where r.message_type = 'record'
