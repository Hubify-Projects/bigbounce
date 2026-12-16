-- Refuse a stale release without changing the current report.
do $guard$
begin
  if not exists (
    select 1 from pg_proc where oid='public.public_publication_review_evidence(jsonb)'::regprocedure
      and not prosecdef and md5(prosrc)='ad11e1a2eee79e4a1c8d9ba67a0c1acd'
      and has_function_privilege('anon', oid, 'execute')
      and not has_function_privilege('authenticated', oid, 'execute')
      and not has_function_privilege('service_role', oid, 'execute')
  ) then raise exception 'Review reporting baseline changed'; end if;
end
$guard$;
-- Preserve the public invoker RPC without opening round IDs, prompts or private reviews.
create schema review_evidence;
revoke all on schema review_evidence from public, anon, authenticated, service_role;
grant usage on schema review_evidence to anon;

create view review_evidence.consistent_review_ids with (security_barrier=true) as
select v.id
from public.papers_external_reviews v
where v.source = 'internal-stage3' and (
  v.r_round_id is null or exists (
    select 1 from public.r_rounds r
    where r.convex_id = v.r_round_id and r.paper_slug = v.paper_slug
      and r.paper_version_reviewed = v.paper_version_reviewed
  )
);
revoke all on review_evidence.consistent_review_ids from public, anon, authenticated, service_role;
grant select on review_evidence.consistent_review_ids to anon;

-- A compact anonymous projection of imported review-version metadata.
create or replace function public.public_publication_review_evidence(p_versions jsonb)
returns jsonb language sql stable security invoker set search_path = '' as $$
  with requested as (
    select entries.key as slug, entries.value as version
    from jsonb_each_text(
      case when jsonb_typeof(p_versions) = 'object' then p_versions else '{}'::jsonb end
    ) entries
  ), eligible as (
    select requested.slug, requested.version
    from requested
    join public.papers on papers.slug = requested.slug
    where requested.slug ~ '^paper-[a-z0-9]+$'
      and (select count(*) from requested) between 1 and 40
      and (
        requested.version is null or
        (length(requested.version) <= 80 and exists (
          select 1 from public.paper_versions v
          where v.paper_slug = requested.slug and v.version = requested.version
        ))
      )
  ), counts as (
    select e.slug, e.version,
      count(r.id) as "reviewRecords",
      count(r.id) filter (where nullif(btrim(r.paper_version_reviewed), '') is not null) as "versionedRecords",
      count(r.id) filter (where r.paper_version_reviewed = e.version
        and nullif(btrim(e.version), '') is not null and consistent.id is not null) as "versionMatches"
    from eligible e
    left join public.papers_external_reviews r on r.paper_slug = e.slug and r.source = 'internal-stage3'
    left join review_evidence.consistent_review_ids consistent on consistent.id = r.id
    group by e.slug, e.version
  )
  select coalesce(jsonb_agg(to_jsonb(c) order by c.slug), '[]'::jsonb) from counts c;
$$;
revoke all on function public.public_publication_review_evidence(jsonb) from public, anon, authenticated, service_role;
grant execute on function public.public_publication_review_evidence(jsonb) to anon;

do $check$
begin
  if exists (
    select 1 from pg_proc where oid='public.public_publication_review_evidence(jsonb)'::regprocedure
      and (prosecdef or md5(prosrc)<>'7f01dc89316346e87abcb53228d8b214')
  ) or has_column_privilege('anon','public.papers_external_reviews','r_round_id','select')
    or has_column_privilege('anon','public.papers_external_reviews','notes','select')
    or has_table_privilege('anon','review_evidence.consistent_review_ids','insert,update,delete')
  then raise exception 'Review report privilege or body mismatch'; end if;
end
$check$;
