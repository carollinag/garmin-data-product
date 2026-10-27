{#
    Tempo em cada zona calculado pelos pontos deve bater com o do relógio: até 5 s ou 2%.
    Foi este teste que revelou a convenção de limite das zonas do Garmin (limite = zona de cima).
#}
select *
from {{ ref('fct_activity_hr_zone') }}
where abs(seconds_diff) > greatest(5, 0.02 * seconds_device)
