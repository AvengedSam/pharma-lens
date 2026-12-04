-- Every '/'-separated part of every Part D generic name, and the RxNorm ingredients it stands for.
-- CMS cuts generic names to 30 characters and abbreviates freely ("Sod Phenylbutyrat/Taurursodiol",
-- "Olmesartan/Amlodipin/HCThiazid"). Each part is resolved by the first of these that works:
--   local      the part is an RxNorm ingredient or salt name in the local file, as written
--   rxnav      RxNav's name search finds it (see int_rxnav__name_answers), unless the seed
--              below spells out one of its words: RxNav reads "Chlor" as chlorine, but in
--              "Sodium/Pot/Mag/Calc/Chlor/Acet" it means chloride
--   completed  after spelling out CMS abbreviations (seed partd_name_fixes), the part is an
--              ingredient or salt name, or each of its words starts the matching word of
--              exactly one ingredient or salt ("Spironolact" -> spironolactone). On the RxNorm
--              side the qualifier words human, usp and resin are optional, so "Insulin Aspart"
--              finds "insulin aspart human". Completing a cut-off word needs at least 6 letters
--              and a single possible ingredient; two or more possible answers stay unresolved.
--   dropped    the seed marks the part as not an active ingredient (glycine in immune globulin)
-- A part none of these resolve has resolved_by null.

with generic_names as (
    select generic_name from {{ ref('stg_partd__spending_by_drug') }}
    union
    select generic_name from {{ ref('stg_partd__spending_quarterly') }}
    union
    select generic_name from {{ ref('stg_partd__geography_by_drug') }}
),

parts as (
    -- a trailing "/PF" means preservative free, not a second ingredient
    select distinct generic_name, {{ normalise_name('part') }} as part_name
    from (
        select generic_name,
               unnest(string_split(regexp_replace(generic_name, '/PF$', '', 'i'), '/')) as part
        from generic_names
        where generic_name is not null
    )
    where trim(part) <> ''
),

fixes as (
    select lower(cms_text) as cms_text, lower(coalesce(spelled_out, '')) as spelled_out, applies_to
    from {{ ref('partd_name_fixes') }}
),

word_fixes as (
    select w.part_name, string_agg(coalesce(f.spelled_out, w.word), ' ' order by w.word_no) as spelled_out
    from (
        select part_name,
               unnest(string_split(part_name, ' '))                         as word,
               unnest(range(1, len(string_split(part_name, ' ')) + 1))     as word_no
        from (select distinct part_name from parts)
    ) w
    left join fixes f on f.applies_to = 'word' and f.cms_text = w.word
    group by 1
),

spelled as (
    -- a whole-part fix wins over word fixes
    select
        p.generic_name,
        p.part_name,
        coalesce(pf.spelled_out = '', false)               as is_dropped,
        coalesce(nullif(pf.spelled_out, ''), wf.spelled_out) as part_spelled_out
    from parts p
    left join fixes pf on pf.applies_to = 'part' and pf.cms_text = p.part_name
    left join word_fixes wf on wf.part_name = p.part_name
),

rxnorm_names as (
    select match_name, try_cast(ingredient_rxcui as integer) as ingredient_rxcui
    from {{ ref('int_rxnorm__name_lookup') }}
    where name_type in ('IN', 'PIN')
),

completion_names as (
    select match_name as name, ingredient_rxcui from rxnorm_names
    union
    select trim(regexp_replace(regexp_replace(match_name, '\b(human|usp|resin)\b', ' ', 'g'), '\s+', ' ', 'g')),
           ingredient_rxcui
    from rxnorm_names
    where regexp_matches(match_name, '\b(human|usp|resin)\b')
),

local_answers as (
    select p.part_name, list_sort(list_distinct(list(r.ingredient_rxcui))) as ingredients
    from (select distinct part_name from parts) p
    join rxnorm_names r on r.match_name = p.part_name
    group by 1
),

spelled_parts as (
    select distinct part_spelled_out, string_split(part_spelled_out, ' ') as words
    from spelled
    where not is_dropped
),

spelled_exact as (
    select s.part_spelled_out, list_sort(list_distinct(list(n.ingredient_rxcui))) as ingredients
    from spelled_parts s
    join completion_names n on n.name = s.part_spelled_out
    group by 1
    having count(distinct n.ingredient_rxcui) = 1
),

prefix_completed as (
    select s.part_spelled_out, list_sort(list_distinct(list(n.ingredient_rxcui))) as ingredients
    from spelled_parts s
    join (select name, ingredient_rxcui, string_split(name, ' ') as words from completion_names) n
      on starts_with(n.name, s.words[1])
     and len(n.words) = len(s.words)
    where length(regexp_replace(s.part_spelled_out, '[^a-z]', '', 'g')) >= 6
      and list_bool_and(list_transform(list_zip(s.words, n.words), lambda w: starts_with(w[2], w[1])))
    group by 1
    having count(distinct n.ingredient_rxcui) = 1
)

select
    s.generic_name,
    s.part_name,
    s.part_spelled_out,
    case
        when s.is_dropped                   then 'dropped'
        when la.ingredients is not null     then 'local'
        when ra.ingredients is not null
         and s.part_spelled_out = s.part_name then 'rxnav'
        when se.ingredients is not null
          or pc.ingredients is not null     then 'completed'
    end                                                          as resolved_by,
    case
        when s.is_dropped then []::integer[]
        when la.ingredients is not null then la.ingredients
        when ra.ingredients is not null and s.part_spelled_out = s.part_name then ra.ingredients
        else coalesce(se.ingredients, pc.ingredients)
    end                                                          as ingredients
from spelled s
left join local_answers la on la.part_name = s.part_name
left join {{ ref('int_rxnav__name_answers') }} ra on ra.match_name = s.part_name
left join spelled_exact se on se.part_spelled_out = s.part_spelled_out
left join prefix_completed pc on pc.part_spelled_out = s.part_spelled_out
