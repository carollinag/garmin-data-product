{#
    Grão: atividade × zona de FC (0 a 6), só para atividades com FC.
    `seconds_calculated` vem dos pontos + zonas vigentes (SCD2); `seconds_device` é o que o
    relógio calculou. A diferença é conciliada em tests/reconciliation/.
#}
with activities as (
    select activity_id, hr_zone_version_id
    from {{ ref('fct_activity') }}
    where has_heart_rate and hr_zone_version_id is not null
),

records_zoned as (
    select
        records.activity_id,
        -- No Garmin o limite pertence à zona de cima (179 bpm com limite 179 já é Z5):
        -- convenção descoberta conciliando com o tempo em zona do próprio relógio.
        len(list_filter(versions.hr_zone_high_boundaries, lambda b: b <= records.hr)) as zone_number,
        records.duration_s
    from {{ ref('int_records_timed') }} as records
    inner join activities using (activity_id)
    inner join {{ ref('int_hr_zone_versions') }} as versions using (hr_zone_version_id)
    where records.hr is not null
),

calculated as (
    select activity_id, zone_number, sum(duration_s) as seconds_calculated
    from records_zoned
    group by all
),

device as (
    select activity_id, unnest(range(0, 7)) as zone_number, device_seconds_in_zone
    from {{ ref('stg_fit__session_hr_zones') }}
)

select
    activities.activity_id,
    dim.zone_number,
    dim.zone_label,
    activities.hr_zone_version_id,
    round(coalesce(calculated.seconds_calculated, 0), 1) as seconds_calculated,
    round(device.device_seconds_in_zone[dim.zone_number + 1], 1) as seconds_device,
    round(
        coalesce(calculated.seconds_calculated, 0)
        - device.device_seconds_in_zone[dim.zone_number + 1],
        1
    ) as seconds_diff
from activities
inner join {{ ref('dim_hr_zones') }} as dim using (hr_zone_version_id)
left join calculated
    on activities.activity_id = calculated.activity_id
    and dim.zone_number = calculated.zone_number
left join device
    on activities.activity_id = device.activity_id
    and dim.zone_number = device.zone_number
