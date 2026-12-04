{#
  Remove inhaler and injector device names from an already normalised brand name, so that
  Part D's "trelegy ellipta" or "basaglar kwikpen u 100" can match RxNorm's brand "trelegy"
  or "basaglar". Device names only: never dose forms or strengths (see strip_dose_form).
#}
{% macro strip_device_words(column) -%}
trim(regexp_replace(
    regexp_replace(
        {{ column }},
        '\b(ellipta|respimat|handihaler|aerosphere|max solostar|solostar|kwikpen|flexpen|flextouch|inhub|diskus|hfa|redihaler|digihaler|pressair|neohaler|twisthaler|respiclick|autoinjector|auto injector|sureclick|sensoready|tempo pen|junior|pen|u \d+)\b',
        ' ', 'g'),
    '\s+', ' ', 'g'))
{%- endmacro %}
