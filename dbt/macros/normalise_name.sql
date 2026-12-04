{#
  Normalise a drug name for matching: lower case, common abbreviations spelled out,
  punctuation to spaces, spaces collapsed. Applied the same way to every source.
#}
{% macro normalise_name(column) -%}
trim(regexp_replace(
    regexp_replace(
        regexp_replace(lower({{ column }}), '\bhcl\b', 'hydrochloride', 'g'),
        '[^a-z0-9]+', ' ', 'g'),
    '\s+', ' ', 'g'))
{%- endmacro %}
