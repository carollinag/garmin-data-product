{# Conversões de unidade do formato FIT. A bronze guarda os valores crus; a silver converte. #}

{% macro semicircles_to_degrees(column) -%}
    ({{ column }})::double * 180.0 / 2147483648.0
{%- endmacro %}

{# O FIT grava cadência de corrida/caminhada em passadas (um pé) por minuto; passos = 2x. #}
{% macro cadence_to_spm(cadence, fractional) -%}
    2 * (({{ cadence }})::double + coalesce(({{ fractional }})::double, 0))
{%- endmacro %}

{# Pace em min/km (decimal) a partir de m/s; nulo para velocidade zero. #}
{% macro speed_to_pace_min_km(speed_ms) -%}
    case when ({{ speed_ms }}) > 0 then 1000.0 / ({{ speed_ms }}) / 60.0 end
{%- endmacro %}

{# Arredonda os segundos antes de formatar, para nunca gerar "5:60". #}
{% macro pace_label(pace_min_km) -%}
    case when ({{ pace_min_km }}) is not null then
        (round(({{ pace_min_km }}) * 60)::int // 60)::varchar || ':'
        || lpad((round(({{ pace_min_km }}) * 60)::int % 60)::varchar, 2, '0')
    end
{%- endmacro %}

{#
    Hora local da atividade, independente do fuso do computador que roda o dbt.
    `timestamptz::timestamp` converteria para o fuso da sessão; timezone('UTC', ...) não.
#}
{% macro to_local(ts_utc, utc_offset_s) -%}
    (timezone('UTC', {{ ts_utc }}) + to_seconds({{ utc_offset_s }}))
{%- endmacro %}
