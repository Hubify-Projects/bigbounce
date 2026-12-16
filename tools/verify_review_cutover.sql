-- One consistent Supabase read of the review writer's complete scope.
-- Float values use wire bytes because the management API can round JSON numbers.
with projection as (
select
  (select coalesce(jsonb_agg(
    (to_jsonb(r) - array['id', 'inserted_at']) || jsonb_build_object(
      'source_created_at_ms', encode(float8send(r.source_created_at_ms), 'hex'),
      'blocker_count', encode(float8send(r.blocker_count), 'hex'),
      'major_count', encode(float8send(r.major_count), 'hex'),
      'minor_count', encode(float8send(r.minor_count), 'hex')
    ) order by r.convex_id collate "C", r.id), '[]') from public.papers_external_reviews r) as reviews,
  (select coalesce(jsonb_agg(
    (to_jsonb(w) - array['id', 'inserted_at']) || jsonb_build_object(
      'seq', encode(float8send(w.seq), 'hex'),
      'genuinely_new_count', encode(float8send(w.genuinely_new_count), 'hex'),
      'clean_wave_streak', encode(float8send(w.clean_wave_streak), 'hex'),
      'open_compute_count', encode(float8send(w.open_compute_count), 'hex'),
      'open_venue_count', encode(float8send(w.open_venue_count), 'hex'),
      'created_at', encode(float8send(w.created_at), 'hex')
    ) order by w.convex_id collate "C", w.id), '[]') from public.readiness_metrics w) as waves,
  (select coalesce(jsonb_agg(
    (to_jsonb(e) - array['id', 'inserted_at']) ||
      jsonb_build_object('created_at', encode(float8send(e.created_at), 'hex'))
      order by e.convex_id collate "C", e.id
    ), '[]') from public.rigor_events e) as events,
  (select coalesce(jsonb_agg(jsonb_build_object(
    'convex_id', convex_id, 'slug', slug, 'readiness_cap', encode(float8send(readiness_cap), 'hex')
  ) order by convex_id collate "C", id), '[]') from public.papers) as caps
)
select
  'bigbounce/review-cutover-target/v3' as schema,
  statement_timestamp() as observed_at,
  jsonb_build_array(
    (select coalesce(jsonb_agg(jsonb_build_array(id::text, convex_id)
      order by convex_id collate "C", id), '[]') from public.papers_external_reviews),
    (select coalesce(jsonb_agg(jsonb_build_array(id::text, convex_id)
      order by convex_id collate "C", id), '[]') from public.readiness_metrics),
    (select coalesce(jsonb_agg(jsonb_build_array(id::text, convex_id)
      order by convex_id collate "C", id), '[]') from public.rigor_events),
    (select coalesce(jsonb_agg(jsonb_build_array(id::text, convex_id)
      order by convex_id collate "C", id), '[]') from public.papers)
  )::text as rollback_ids,
  (select json_build_object('sha256', s.sha256, 'payload', s.payload)
     from paper_version_ops.source_snapshots s
     order by s.archived_at desc, s.sha256 limit 1) as version_archive,
  (select backend from public.review_write_authority where singleton) as authority,
  (select to_jsonb(a)->>'generation' from public.review_write_authority a where singleton) as generation,
  -- Same-target drift only. Hash each complete binary row in stable key order.
  encode(sha256(convert_to(jsonb_build_array(
    (select jsonb_agg(encode(sha256(record_send(p)), 'hex') order by p.id) from public.papers p),
    (select jsonb_agg(encode(sha256(record_send(v)), 'hex') order by v.id) from public.paper_versions v),
    (select jsonb_agg(encode(sha256(record_send(b)), 'hex') order by b.version_id)
       from paper_version_ops.bump_receipts b)
  )::text, 'UTF8')), 'hex') as publication_sha256,
  jsonb_build_array(reviews, waves, events, caps)::text as scope
from projection;
