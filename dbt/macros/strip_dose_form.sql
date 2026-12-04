{#
  Remove strengths and dose-form words from an already normalised name, so that
  "lipitor 20 mg tablets" can match "lipitor". Used only as a lower-confidence fallback.
#}
{% macro strip_dose_form(column) -%}
trim(regexp_replace(
    regexp_replace(
        {{ column }},
        '\b(\d+( \d+)?\s*(mg|mcg|ug|g|ml|l|iu|unit|units|meq|mmol)?|tablet|tablets|tab|tabs|capsule|capsules|cap|caps|injection|injectable|inj|oral|solution|suspension|film|coated|extended|delayed|release|er|xr|sr|cr|dr|xl|la|odt|chewable|cream|ointment|gel|patch|spray|inhaler|inhalation|syrup|drops|powder|for|nos|pen|prefilled|syringe|vial|kit|daily|unknown)\b',
        ' ', 'g'),
    '\s+', ' ', 'g'))
{%- endmacro %}
