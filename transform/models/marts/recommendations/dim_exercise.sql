{#
    Catálogo de exercícios (seed `exercises`), curado por profissional. Só exercícios com
    `review_status = 'aprovado'` chegam à Nexa; os de exemplo nascem como 'revisar'.
#}
select
    exercise_id,
    name,
    category,
    target,
    prescription,
    how_to,
    review_status,
    review_status = 'aprovado' as is_approved
from {{ ref('exercises') }}
