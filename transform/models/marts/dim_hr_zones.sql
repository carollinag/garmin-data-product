{#
    Grão: uma linha por zona (0 a 6) de cada versão da configuração de zonas (SCD2).
    Os "high boundaries" do FIT são exclusivos: a zona N vai de limite[N] a limite[N+1] - 1.
#}
with zones as (
    select unnest(range(0, 7)) as zone_number
)

select
    versions.hr_zone_version_id,
    zones.zone_number,
    case zones.zone_number
        when 0 then 'Abaixo da Z1'
        when 1 then 'Z1 Aquecimento'
        when 2 then 'Z2 Leve'
        when 3 then 'Z3 Aeróbico'
        when 4 then 'Z4 Limiar'
        when 5 then 'Z5 Máximo'
        else 'Acima da FC máxima'
    end as zone_label,
    case when zones.zone_number = 0 then 0
        else versions.hr_zone_high_boundaries[zones.zone_number] end as lower_bpm,
    case when zones.zone_number = 6 then null
        else versions.hr_zone_high_boundaries[zones.zone_number + 1] - 1 end as upper_bpm,
    versions.max_hr,
    versions.resting_hr,
    versions.hr_calc_type,
    versions.valid_from_utc,
    versions.valid_to_utc,
    versions.is_current
from {{ ref('int_hr_zone_versions') }} as versions
cross join zones
