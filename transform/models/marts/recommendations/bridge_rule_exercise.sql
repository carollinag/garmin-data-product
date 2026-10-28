{# Grão: regra × exercício sugerido para ela, em ordem de prioridade (seed `rule_exercises`). #}
select
    rule_code,
    exercise_id,
    priority
from {{ ref('rule_exercises') }}
