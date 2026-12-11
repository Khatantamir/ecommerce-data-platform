{# Use the custom schema name as-is (core, staging, ...) instead of dbt's
   default "<target>_<custom>" prefixing, so the warehouse layout is readable. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name if custom_schema_name else target.schema }}
{%- endmacro %}
