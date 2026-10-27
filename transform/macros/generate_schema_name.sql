{# Usa o schema configurado (silver/gold) como nome final, sem o prefixo padrão "main_". #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name if custom_schema_name is not none else target.schema }}
{%- endmacro %}
