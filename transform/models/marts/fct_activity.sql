{#
    Grão: uma linha por atividade. Totais oficiais vêm do relógio (session); as colunas
    `records_*` são recalculadas a partir dos pontos e servem para conciliação.
#}
with sessions as (
    select *
    from {{ ref('stg_fit__sessions') }}
    qualify row_number() over (partition by activity_id order by session_index) = 1
),

records as (
    select
        activity_id,
        max(distance_m) as records_distance_m,
        sum(duration_s) as records_moving_time_s,
        sum(hr * duration_s) filter (where hr is not null)
            / nullif(sum(duration_s) filter (where hr is not null), 0) as records_avg_hr,
        count(hr) > 0 as has_heart_rate
    from {{ ref('int_records_timed') }}
    group by activity_id
)

select
    sessions.activity_id,
    activities.garmin_activity_id,
    sessions.sport,
    sessions.sub_sport,
    sessions.sport_profile_name,
    sessions.start_utc,
    {{ to_local('sessions.start_utc', 'activities.utc_offset_s') }} as start_local,
    {{ to_local('sessions.start_utc', 'activities.utc_offset_s') }}::date as activity_date,
    activities.utc_offset_s / 3600.0 as utc_offset_hours,
    round(sessions.distance_m / 1000.0, 3) as distance_km,
    sessions.moving_time_s,
    sessions.elapsed_time_s,
    sessions.elapsed_time_s - sessions.moving_time_s as paused_time_s,
    round(sessions.avg_speed_ms * 3.6, 2) as avg_speed_kmh,
    round({{ speed_to_pace_min_km('sessions.avg_speed_ms') }}, 3) as avg_pace_min_km,
    {{ pace_label(speed_to_pace_min_km('sessions.avg_speed_ms')) }} as avg_pace_label,
    sessions.avg_hr,
    sessions.max_hr,
    round(sessions.avg_cadence_spm, 1) as avg_cadence_spm,
    sessions.ascent_m,
    sessions.descent_m,
    sessions.calories_kcal,
    sessions.avg_power_w,
    sessions.aerobic_training_effect,
    sessions.anaerobic_training_effect,
    sessions.num_laps,
    coalesce(records.has_heart_rate, false) as has_heart_rate,
    round(records.records_distance_m / 1000.0, 3) as records_distance_km,
    records.records_moving_time_s,
    round(records.records_avg_hr, 1) as records_avg_hr,
    zones.hr_zone_version_id,
    activities.device_product
from sessions
inner join {{ ref('stg_fit__activities') }} as activities using (activity_id)
left join records using (activity_id)
left join {{ ref('int_hr_zone_versions') }} as zones
    on sessions.start_utc >= zones.valid_from_utc
    and sessions.start_utc < zones.valid_to_utc
