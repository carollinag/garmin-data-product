{#
    Cada ponto "vale" até o próximo ponto, limitado ao fim do trecho em movimento. Assim as
    médias ponderam pelo tempo (a gravação inteligente tem intervalos de 1 a 24 s) e as pausas
    não entram. Pontos fora de qualquer trecho (gravados durante a pausa) ficam com duração 0.
#}
with records as (
    select
        *,
        lead(recorded_at_utc) over (partition by activity_id order by recorded_at_utc)
            as next_recorded_at_utc
    from {{ ref('stg_fit__records') }}
)

select
    records.* exclude (next_recorded_at_utc),
    segments.segment_index,
    -- Sem trecho = gravado na pausa. Atenção: least(x, null) devolve x no DuckDB, não null.
    case
        when segments.segment_index is null then 0
        else coalesce(
            greatest(
                epoch(least(records.next_recorded_at_utc, segments.segment_end_utc))
                - epoch(records.recorded_at_utc),
                0
            ),
            0
        )
    end as duration_s
from records
left join {{ ref('int_timer_segments') }} as segments
    on records.activity_id = segments.activity_id
    and records.recorded_at_utc >= segments.segment_start_utc
    and records.recorded_at_utc < segments.segment_end_utc
