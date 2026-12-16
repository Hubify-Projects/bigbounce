-- Read-only version lineage. A matching label alone never proves PDF coverage.
with links as (
  select v.paper_slug, v.paper_version_reviewed review_version,
         r.paper_version_reviewed round_version,
         case
           when v.r_round_id is null then 'unlinked'
           when r.id is null then 'missing_round'
           when r.paper_slug is distinct from v.paper_slug then 'wrong_paper'
           when nullif(trim(v.paper_version_reviewed),'') is null then 'missing_version'
           when v.paper_version_reviewed is distinct from r.paper_version_reviewed then 'version_conflict'
           else 'matching_labels'
         end as lineage
  from public.papers_external_reviews v
  left join public.r_rounds r on r.convex_id = v.r_round_id
)
select lineage, count(*) as reviews, count(nullif(trim(review_version),'')) as versioned,
       case when lineage='version_conflict' then paper_slug end as paper,
       case when lineage='version_conflict' then review_version end as review_label,
       case when lineage='version_conflict' then round_version end as round_label
from links
group by 1,4,5,6 order by 1,4,5,6;
