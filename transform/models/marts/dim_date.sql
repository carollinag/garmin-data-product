{# Calendário do primeiro dia com atividade até hoje: semanas sem treino também existem. #}
with bounds as (
    select min(activity_date) as first_day
    from {{ ref('fct_activity') }}
),

days as (
    select unnest(range(first_day, current_date + 1, interval 1 day))::date as date_day
    from bounds
)

select
    date_day,
    date_trunc('week', date_day)::date as week_start,
    date_trunc('month', date_day)::date as month_start,
    year(date_day) as year,
    weekofyear(date_day) as iso_week,
    isodow(date_day) as iso_day_of_week,
    case isodow(date_day)
        when 1 then 'segunda' when 2 then 'terça' when 3 then 'quarta' when 4 then 'quinta'
        when 5 then 'sexta' when 6 then 'sábado' else 'domingo'
    end as day_name,
    isodow(date_day) in (6, 7) as is_weekend
from days
