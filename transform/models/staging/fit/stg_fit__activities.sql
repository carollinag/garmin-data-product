{#
    Uma linha por atividade. A chave natural vem do próprio arquivo (número de série do
    relógio + momento de criação), não do nome do arquivo nem do sha256: a mesma atividade
    pode chegar em dois exports com bytes diferentes.
#}
with file_id as (
    select
        file_sha256,
        payload ->> 'serial_number' as device_serial,
        (payload ->> 'time_created')::timestamptz as time_created_utc,
        payload ->> 'garmin_product' as device_product
    from {{ source('bronze', 'fit_messages') }}
    where message_type = 'file_id' and (payload ->> 'type') = 'activity'
),

activity as (
    -- local_timestamp vem cru do SDK: segundos desde a época FIT (1989-12-31) em hora local.
    select
        file_sha256,
        (payload ->> 'local_timestamp')::bigint + 631065600
            - epoch((payload ->> 'timestamp')::timestamptz) as utc_offset_s
    from {{ source('bronze', 'fit_messages') }}
    where message_type = 'activity'
),

manifest as (
    select
        file_sha256,
        source_path,
        processed_at,
        regexp_extract(source_path, '(\d+)_ACTIVITY\.fit$', 1) as garmin_activity_id
    from {{ source('bronze', 'ingestion_manifest') }}
    where status = 'loaded'
)

select
    md5(file_id.device_serial || '|' || epoch(file_id.time_created_utc)::bigint) as activity_id,
    file_id.file_sha256,
    nullif(manifest.garmin_activity_id, '') as garmin_activity_id,
    file_id.device_product,
    file_id.time_created_utc,
    coalesce(activity.utc_offset_s, 0)::int as utc_offset_s,
    manifest.source_path
from file_id
inner join manifest using (file_sha256)
left join activity using (file_sha256)
qualify row_number() over (
    partition by file_id.device_serial, file_id.time_created_utc
    order by manifest.processed_at desc
) = 1
