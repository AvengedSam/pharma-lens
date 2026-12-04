-- Every RxNorm product (SCD, SBD, GPCK, BPCK) with each of its active ingredients (IN).
-- Path: branded drug -> clinical drug; pack -> the drugs it contains;
-- clinical drug -> components (SCDC) -> ingredients.

with concepts as (
    select rxcui, term_type from {{ ref('stg_rxnorm__concepts') }}
),

relationships as (
    select from_rxcui, relation, to_rxcui from {{ ref('stg_rxnorm__relationships') }}
),

branded_to_clinical as (
    -- "SBD tradename_of SCD"
    select r.from_rxcui as sbd_rxcui, r.to_rxcui as scd_rxcui
    from relationships r
    join concepts sbd on sbd.rxcui = r.from_rxcui and sbd.term_type = 'SBD'
    join concepts scd on scd.rxcui = r.to_rxcui and scd.term_type = 'SCD'
    where r.relation = 'tradename_of'
),

pack_contents as (
    -- "drug contained_in pack"
    select r.to_rxcui as pack_rxcui, r.from_rxcui as content_rxcui
    from relationships r
    join concepts pack on pack.rxcui = r.to_rxcui and pack.term_type in ('GPCK', 'BPCK')
    where r.relation = 'contained_in'
),

product_to_clinical as (
    select rxcui as product_rxcui, rxcui as scd_rxcui from concepts where term_type = 'SCD'
    union
    select sbd_rxcui, scd_rxcui from branded_to_clinical
    union
    -- pack items can be clinical or branded drugs
    select p.pack_rxcui, coalesce(b.scd_rxcui, p.content_rxcui)
    from pack_contents p
    left join branded_to_clinical b on b.sbd_rxcui = p.content_rxcui
),

clinical_to_ingredient as (
    -- "SCDC constitutes SCD", then "IN ingredient_of SCDC"
    select component.to_rxcui as scd_rxcui, ingredient.from_rxcui as ingredient_rxcui
    from relationships component
    join relationships ingredient
      on ingredient.to_rxcui = component.from_rxcui
     and ingredient.relation = 'ingredient_of'
    join concepts i on i.rxcui = ingredient.from_rxcui and i.term_type = 'IN'
    where component.relation = 'constitutes'
)

select distinct
    p.product_rxcui,
    c.ingredient_rxcui
from product_to_clinical p
join clinical_to_ingredient c on c.scd_rxcui = p.scd_rxcui
