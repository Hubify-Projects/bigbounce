-- Run in one transaction after loading a temporary archive table. The table
-- contains the source timestamp and all mirrored fields for each legacy ID.
lock table public.papers_external_reviews in share row exclusive mode;

do $backfill$
begin
  if has_column_privilege('anon', 'public.papers_external_reviews', 'source_created_at_ms', 'SELECT, INSERT, UPDATE, REFERENCES')
      or has_column_privilege('authenticated', 'public.papers_external_reviews', 'source_created_at_ms', 'SELECT, INSERT, UPDATE, REFERENCES') then
    raise exception 'Public roles can access the review source timestamp';
  end if;

  if not exists (select 1 from review_archive) then
    raise exception 'The authenticated archive is empty';
  end if;

  if exists (
    select 1
    from review_archive as source
    full join (select * from public.papers_external_reviews where convex_id is not null) as target
      using (convex_id)
    where source.convex_id is null or target.convex_id is null
      or row(source.paper_slug, source.source, source.reviewer_label, source.received_at,
             source.blocker_count, source.major_count, source.minor_count, source.recommendation,
             source.r_round_id, source.pdf_url, source.notes, source.paper_version_reviewed)
        is distinct from
         row(target.paper_slug, target.source, target.reviewer_label, target.received_at,
             target.blocker_count, target.major_count, target.minor_count, target.recommendation,
             target.r_round_id, target.pdf_url, target.notes, target.paper_version_reviewed)
      or (target.source_created_at_ms is not null
          and target.source_created_at_ms is distinct from source.source_created_at_ms)
  ) then
    raise exception 'Review identities, stored content, or previously verified timestamps differ';
  end if;
end
$backfill$;

with updated as (
  update public.papers_external_reviews as target
  set source_created_at_ms = source.source_created_at_ms
  from review_archive as source
  where target.convex_id = source.convex_id
    and target.source_created_at_ms is null
  returning 1
)
select count(*) from updated;
