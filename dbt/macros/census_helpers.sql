{# ABS / Homes Victoria LGA names -> the rent data's names (stg_rent.lga, dim_lga.lga).
   Codes, not names, are the join key in marts (via dim_lga, D7); this keeps staging readable. #}
{% macro harmonise_lga_name(col) -%}
    case regexp_replace({{ col }}, ' \(Vic\.?\)$', '')
        when 'Moreland' then 'Merri-bek'          -- renamed 26 Sep 2022
        when 'Colac Otway' then 'Colac-Otway'
        when 'Mornington Penin''a' then 'Mornington Peninsula'   -- Homes Victoria abbreviation
        else regexp_replace({{ col }}, ' \(Vic\.?\)$', '')
    end
{%- endmacro %}

{# '$1,000-$1,249' -> 1000 / 1249; '$4,000 or more' -> 4000 / NULL; non-bands -> NULL #}
{% macro band_min(label) -%}
    try_cast(regexp_extract(replace({{ label }}, ',', ''), '^\$(\d+)', 1) as integer)
{%- endmacro %}
{% macro band_max(label) -%}
    try_cast(regexp_extract(replace({{ label }}, ',', ''), '-\$(\d+)$', 1) as integer)
{%- endmacro %}
