-- Require the earlier column-privilege migration before adding a private column.
do $review_source_time_acl$
begin
  if has_table_privilege('anon', 'public.papers_external_reviews', 'SELECT, INSERT, UPDATE, REFERENCES')
      or has_table_privilege('authenticated', 'public.papers_external_reviews', 'SELECT, INSERT, UPDATE, REFERENCES') then
    raise exception 'Install the private review column grants before enabling source ordering';
  end if;
end
$review_source_time_acl$;

-- The import time can be identical for hundreds of rows. Preserve the legacy
-- source clock separately and leave existing rows null until identity backfill.
alter table public.papers_external_reviews
  add column source_created_at_ms double precision
  constraint papers_external_reviews_source_created_at_ms_check
  check (source_created_at_ms >= 0 and source_created_at_ms < 'Infinity'::double precision);

comment on column public.papers_external_reviews.source_created_at_ms is
  'Original source creation time as epoch milliseconds, including fractional milliseconds. Null when the source did not provide verified ordering.';
