with labels as (select distinct paper_slug,version from public.paper_versions where paper_slug ~ '^paper-[a-z0-9]+$'), stats as (
select l.paper_slug,l.version, (public.public_publication_review_evidence(jsonb_build_object(l.paper_slug,l.version))->0->>'versionMatches')::int as reported,
 count(v.id) filter (where v.paper_version_reviewed=l.version and (v.r_round_id is null or (r.paper_slug=l.paper_slug and r.paper_version_reviewed=l.version))) as consistent
 from labels l left join public.papers_external_reviews v on v.paper_slug=l.paper_slug and v.source='internal-stage3' left join public.r_rounds r on r.convex_id=v.r_round_id group by 1,2)
select count(*) versions, count(*) filter(where reported is distinct from consistent) mismatches, sum(reported) reported, sum(consistent) expected, max(reported) filter(where paper_slug='paper-af' and version='vAF.0.4') af4, max(reported) filter(where paper_slug='paper-af' and version='vAF.0.8') af8 from stats;
