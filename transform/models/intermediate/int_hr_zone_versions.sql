{#
    SCD tipo 2 das zonas de FC, derivado dos próprios eventos: cada atividade traz a
    configuração vigente naquele dia, então o histórico sai dos dados com window functions
    (um `dbt snapshot` só registraria mudanças a partir de quando começasse a rodar).
    Uma versão nova nasce quando FC máxima, FC de repouso, método ou limites mudam.
#}
with configs as (
    select
        zones.max_hr,
        zones.resting_hr,
        zones.hr_calc_type,
        zones.hr_zone_high_boundaries,
        sessions.start_utc
    from {{ ref('stg_fit__session_hr_zones') }} as zones
    inner join {{ ref('stg_fit__sessions') }} as sessions using (activity_id)
),

changes as (
    select
        *,
        coalesce(
            (max_hr, resting_hr, hr_calc_type, hr_zone_high_boundaries)
            is distinct from
            lag((max_hr, resting_hr, hr_calc_type, hr_zone_high_boundaries))
                over (order by start_utc),
            true
        ) as is_new_version
    from configs
),

versions as (
    select *
    from changes
    where is_new_version
)

select
    md5(epoch(start_utc)::bigint::varchar) as hr_zone_version_id,
    max_hr,
    resting_hr,
    hr_calc_type,
    hr_zone_high_boundaries,
    start_utc as valid_from_utc,
    coalesce(lead(start_utc) over (order by start_utc), '9999-12-31'::timestamptz) as valid_to_utc,
    lead(start_utc) over (order by start_utc) is null as is_current
from versions
