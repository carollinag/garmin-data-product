{#
    Distância e tempo em movimento recalculados a partir dos pontos devem bater com os
    totais do relógio: até 1% de diferença, ou 5 s no tempo. Falha = erro na silver
    (pausa contada, ponto duplicado, unidade errada) ou arquivo com pontos faltando.
#}
select
    activity_id,
    distance_km,
    records_distance_km,
    moving_time_s,
    records_moving_time_s
from {{ ref('fct_activity') }}
where abs(records_distance_km - distance_km) > 0.01 * distance_km
   or abs(records_moving_time_s - moving_time_s) > greatest(5, 0.01 * moving_time_s)
