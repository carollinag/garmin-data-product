{# Eventos de cronômetro: "start" inicia um trecho em movimento; "stop"/"stop_all" pausa. #}
select
    activities.activity_id,
    (e.payload ->> 'timestamp')::timestamptz as event_at_utc,
    e.payload ->> 'event_type' as event_type
from {{ source('bronze', 'fit_messages') }} as e
inner join {{ ref('stg_fit__activities') }} as activities using (file_sha256)
where e.message_type = 'event' and (e.payload ->> 'event') = 'timer'
