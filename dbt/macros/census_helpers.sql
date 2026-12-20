{# ABS 2021 LGA names -> names used in the rent data (S01 / stg_rent). The full 2021 <-> 2026
   crosswalk belongs in dim_lga (D7); this only covers renames and spelling. #}
{% macro harmonise_lga_name(col) -%}
    case regexp_replace({{ col }}, ' \((Vic\.)\)$', '')
        when 'Moreland' then 'Merri-bek'          -- renamed 26 Sep 2022
        when 'Colac Otway' then 'Colac-Otway'
        else regexp_replace({{ col }}, ' \((Vic\.)\)$', '')
    end
{%- endmacro %}

{# '$1,000-$1,249' -> 1000 / 1249; '$4,000 or more' -> 4000 / NULL; non-bands -> NULL #}
{% macro band_min(label) -%}
    try_cast(regexp_extract(replace({{ label }}, ',', ''), '^\$(\d+)', 1) as integer)
{%- endmacro %}
{% macro band_max(label) -%}
    try_cast(regexp_extract(replace({{ label }}, ',', ''), '-\$(\d+)$', 1) as integer)
{%- endmacro %}
