{# Trechos com o cronômetro correndo: de cada "start" até a pausa seguinte (ou o fim da sessão). #}
with ordered as (
    select
        activity_id,
        event_at_utc,
        event_type,
        lead(event_at_utc) over (partition by activity_id order by event_at_utc) as next_event_at_utc
    from {{ ref('stg_fit__timer_events') }}
),

session_end as (
    select activity_id, max(start_utc + to_microseconds((elapsed_time_s * 1e6)::bigint)) as ended_at_utc
    from {{ ref('stg_fit__sessions') }}
    group by activity_id
)

select
    ordered.activity_id,
    row_number() over (partition by ordered.activity_id order by ordered.event_at_utc) as segment_index,
    ordered.event_at_utc as segment_start_utc,
    coalesce(ordered.next_event_at_utc, session_end.ended_at_utc) as segment_end_utc
from ordered
left join session_end using (activity_id)
where ordered.event_type = 'start'
