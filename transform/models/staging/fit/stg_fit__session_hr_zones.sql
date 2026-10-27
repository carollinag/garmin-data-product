{#
    Tempo em zona de FC calculado pelo relógio, por atividade, e a configuração de zonas
    vigente naquele dia. `hr_zone_high_boundaries` tem 6 limites; `device_seconds_in_zone`
    tem 7 posições (zona 0 = abaixo da Z1 ... zona 6 = acima da FC máxima).
#}
select
    activities.activity_id,
    (z.payload ->> 'timestamp')::timestamptz as recorded_at_utc,
    (z.payload ->> 'max_heart_rate')::int as max_hr,
    (z.payload ->> 'resting_heart_rate')::int as resting_hr,
    z.payload ->> 'hr_calc_type' as hr_calc_type,
    (z.payload -> 'hr_zone_high_boundary')::int[] as hr_zone_high_boundaries,
    (z.payload -> 'time_in_hr_zone')::double[] as device_seconds_in_zone
from {{ source('bronze', 'fit_messages') }} as z
inner join {{ ref('stg_fit__activities') }} as activities using (file_sha256)
where z.message_type = 'time_in_zone'
  and (z.payload ->> 'reference_mesg') = 'session'
  and (z.payload -> 'hr_zone_high_boundary') is not null
