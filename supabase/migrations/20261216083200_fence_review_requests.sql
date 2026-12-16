begin;
-- Install before activation. Keep existing function grants and fail closed on old workers.
do $gate$
begin
  perform 1 from public.review_write_authority where singleton and backend='convex' for update;
  if not found then raise exception 'Install review fencing while Convex owns writes'; end if;
end
$gate$;

create or replace function public.post_review_verdict(
  p_paper_slug text,
  p_reviewer_label text,
  p_received_at text,
  p_review_date date,
  p_recommendation text,
  p_major_count double precision,
  p_minor_count double precision,
  p_notes text,
  p_pdf_url text
) returns jsonb
language plpgsql
security invoker
set search_path = ''
as $verdict$
declare
  request_epoch text := nullif(current_setting('request.headers', true), '')::jsonb ->> 'x-review-generation';
  delayed boolean := right(request_epoch, 7) = ':queued';
  backend text;
  paper public.papers%rowtype;
  prior public.papers_external_reviews%rowtype;
  review_id bigint;
  clock_ms double precision;
  cap integer;
  family text;
  wave text;
  wave_changed boolean := false;
begin
  select authority.backend into backend
    from public.review_write_authority authority where authority.singleton for share;
  if not exists (
    select 1 from public.review_write_authority a
    where a.singleton and a.backend='supabase' and request_epoch in
      (a.generation::text, a.generation::text || ':queued')
  ) then
    raise exception 'Missing or stale review generation' using errcode='55000';
  end if;
  if backend is distinct from 'supabase' then
    raise exception 'Supabase does not own BigBounce verdict writes' using errcode = '55000';
  end if;

  if p_paper_slug is null or p_paper_slug !~ '^paper-[a-z0-9]+$'
      or nullif(btrim(p_reviewer_label), '') is null
      or nullif(btrim(p_received_at), '') is null or p_review_date is null
      or p_recommendation is null
      or p_recommendation not in ('accept','minor-revisions','major-revisions','reject','pending')
      or p_major_count is null or not (p_major_count >= 0 and p_major_count < 'Infinity'::double precision)
      or p_minor_count is null or not (p_minor_count >= 0 and p_minor_count < 'Infinity'::double precision) then
    raise exception 'Invalid review verdict fields' using errcode = '22023';
  end if;

  -- Take the paper lock before using the verdict order or changing its cap.
  select * into strict paper from public.papers where slug = p_paper_slug for update;

  if exists (select 1 from public.papers_external_reviews
      where paper_slug = p_paper_slug
      group by source_created_at_ms
      having source_created_at_ms is null or count(*) > 1) then
    raise exception 'Review ordering has missing or duplicate source times' using errcode = '55000';
  end if;

  select * into prior from public.papers_external_reviews
    where paper_slug = p_paper_slug and reviewer_label = p_reviewer_label and received_at = p_received_at
    for update;
  if found then
    if prior.source <> 'internal-stage3' or exists (
      select 1 from public.papers_external_reviews where paper_slug = p_paper_slug
        and reviewer_label = p_reviewer_label and received_at = p_received_at and id <> prior.id
    ) then
      raise exception 'Existing review identity is private or ambiguous' using errcode = '55000';
    end if;
    if delayed then
      if row(prior.recommendation, prior.blocker_count, prior.major_count, prior.minor_count,
             prior.notes, prior.pdf_url) is distinct from
         row(p_recommendation, 0::double precision, p_major_count, p_minor_count, p_notes, p_pdf_url) then
        raise exception 'Delayed verdict conflicts with existing decision' using errcode='55000';
      end if;
      return jsonb_build_object('review_id', prior.id, 'readiness_cap', paper.readiness_cap,
                                'wave_changed', false);
    end if;
    review_id := prior.id;
    update public.papers_external_reviews
      set recommendation = p_recommendation, blocker_count = 0, major_count = p_major_count,
          minor_count = p_minor_count, notes = p_notes, pdf_url = p_pdf_url
      where id = prior.id
        and row(recommendation, blocker_count, major_count, minor_count, notes, pdf_url)
            is distinct from row(p_recommendation, 0::double precision, p_major_count,
                                 p_minor_count, p_notes, p_pdf_url);
  else
    -- Shared order across papers, after all paper locks.
    perform pg_catalog.pg_advisory_xact_lock(16612, 1);
    select greatest(extract(epoch from clock_timestamp()) * 1000, max(source_created_at_ms) + 1)
      into clock_ms from public.papers_external_reviews;
    insert into public.papers_external_reviews (paper_slug, reviewer_label, received_at, source,
      recommendation, blocker_count, major_count, minor_count, notes, pdf_url, source_created_at_ms)
      values (p_paper_slug, p_reviewer_label, p_received_at, 'internal-stage3',
              p_recommendation, 0, p_major_count, p_minor_count, p_notes, p_pdf_url, clock_ms)
      returning id into review_id;
  end if;

  with ranked as (
    select case
      when lower(reviewer_label) like '%gpt%' then 'ChatGPT'
      when lower(reviewer_label) like '%grok%' then 'Grok'
      when lower(reviewer_label) like '%gemini%' then 'Gemini'
      end as reviewer_family, recommendation, source_created_at_ms
      from public.papers_external_reviews where paper_slug = p_paper_slug
  ), latest as (
    select distinct on (reviewer_family) recommendation from ranked
      where reviewer_family is not null
      order by reviewer_family, source_created_at_ms desc
  )
  select greatest(0, least(100, round(50 + coalesce(sum(case recommendation
    when 'accept' then 16.7 when 'minor-revisions' then 12 when 'major-revisions' then 6 else 0 end), 0))))::int
    into cap from latest;
  update public.papers set readiness_cap = cap where id = paper.id and readiness_cap is distinct from cap;

  -- The older shell skips a pending wave verdict and retains adjudications
  -- containing evidence. A single INSERT/UPDATE conflict check also covers races.
  if p_recommendation <> 'pending' then
    family := case
      when lower(p_reviewer_label) like '%gpt%' then 'ChatGPT'
      when lower(p_reviewer_label) like '%grok%' then 'Grok'
      when lower(p_reviewer_label) like '%gemini%' then 'Gemini'
      else 'Grok' end;
    wave := coalesce(nullif(regexp_replace(p_reviewer_label, '[-_]?(chatgpt|gpt|grok|gemini)$', '', 'i'), ''),
                     p_reviewer_label);
    insert into public.readiness_metrics as existing (paper_slug, paper_id, wave_label, date_iso,
      seq, genuinely_new_count, clean_wave_streak, open_compute_count, open_venue_count, verdicts, note, created_at)
      values (p_paper_slug, paper.number, wave, to_char(p_review_date, 'YYYY-MM-DD'),
        extract(epoch from (p_review_date::timestamp at time zone 'UTC')) * 1000, 0, 0, 0, 0,
        jsonb_build_array(jsonb_build_object('reviewer', family, 'channel', 'EXT', 'verdict', p_recommendation)),
        'auto from post_verdict.sh (' || p_reviewer_label || ')', extract(epoch from clock_timestamp()) * 1000)
      on conflict (paper_slug, wave_label) do update
        set verdicts = excluded.verdicts
        where not delayed and existing.verdicts = '[]'::jsonb;
    wave_changed := found;
  end if;

  return jsonb_build_object('review_id', review_id, 'readiness_cap', cap, 'wave_changed', wave_changed);
end
$verdict$;

create or replace function public.record_review_wave(p_wave jsonb, p_insert_only boolean default false)
returns jsonb
language plpgsql
security invoker
set search_path = ''
as $wave$
declare
  request_epoch text := nullif(current_setting('request.headers', true), '')::jsonb ->> 'x-review-generation';
  delayed boolean := right(request_epoch, 7) = ':queued';
  owner_backend text;
  paper public.papers%rowtype;
  wave record;
  wave_id bigint;
  ordering double precision;
  review_date date;
  changed boolean;
begin
  select authority.backend into owner_backend
    from public.review_write_authority authority where authority.singleton for share;
  if not exists (
    select 1 from public.review_write_authority a
    where a.singleton and a.backend='supabase' and request_epoch in
      (a.generation::text, a.generation::text || ':queued')
  ) then
    raise exception 'Missing or stale review generation' using errcode='55000';
  end if;
  if owner_backend is distinct from 'supabase' then
    raise exception 'Supabase does not own BigBounce review wave writes' using errcode = '55000';
  end if;

  select * into wave from jsonb_to_record(p_wave) as payload(
    "paperSlug" text, "paperId" text, "waveLabel" text, "dateISO" text, seq double precision,
    "genuinelyNewCount" double precision, "cleanWaveStreak" double precision,
    "openComputeCount" double precision, "openVenueCount" double precision, verdicts jsonb, note text
  );
  if wave."paperSlug" is null or wave."paperSlug" !~ '^paper-[a-z0-9]+$'
      or nullif(btrim(wave."waveLabel"), '') is null
      or wave."dateISO" is null or wave."dateISO" !~ '^\d{4}-\d{2}-\d{2}$'
      or not coalesce(wave."genuinelyNewCount" >= -1 and wave."genuinelyNewCount" < 'Infinity'::double precision, false)
      or not coalesce(wave."cleanWaveStreak" >= 0 and wave."cleanWaveStreak" < 'Infinity'::double precision, false)
      or not coalesce(wave."openComputeCount" >= 0 and wave."openComputeCount" < 'Infinity'::double precision, false)
      or not coalesce(wave."openVenueCount" >= 0 and wave."openVenueCount" < 'Infinity'::double precision, false)
      or jsonb_typeof(wave.verdicts) is distinct from 'array' or p_insert_only is null then
    raise exception 'Invalid review wave fields' using errcode = '22023';
  end if;
  if jsonb_array_length(wave.verdicts) = 0 or exists (
    select 1 from jsonb_array_elements(wave.verdicts) as entries(leg)
    where jsonb_typeof(leg) is distinct from 'object'
      or jsonb_typeof(leg->'reviewer') is distinct from 'string'
      or nullif(btrim(leg->>'reviewer'), '') is null
      or not coalesce(leg->>'channel' in ('INT','EXT'), false)
      or not coalesce(leg->>'verdict' in ('reject','major-revisions','minor-revisions','accept','failed'), false)
  ) then
    raise exception 'Invalid review wave verdicts' using errcode = '22023';
  end if;
  review_date := wave."dateISO"::date;
  ordering := coalesce(wave.seq, extract(epoch from (review_date::timestamp at time zone 'UTC')) * 1000);
  if not (ordering > '-Infinity'::double precision and ordering < 'Infinity'::double precision) then
    raise exception 'Invalid review wave ordering' using errcode = '22023';
  end if;

  -- Use the same lock order as the verdict writer.
  select * into strict paper from public.papers where slug = wave."paperSlug" for update;
  insert into public.readiness_metrics as existing
    (paper_slug,paper_id,wave_label,date_iso,seq,genuinely_new_count,clean_wave_streak,
     open_compute_count,open_venue_count,verdicts,note,created_at)
    values (paper.slug,coalesce(nullif(wave."paperId",''),paper.number),wave."waveLabel",wave."dateISO",
      ordering,wave."genuinelyNewCount",wave."cleanWaveStreak",wave."openComputeCount",
      wave."openVenueCount",wave.verdicts,wave.note,extract(epoch from clock_timestamp()) * 1000)
    on conflict (paper_slug,wave_label) do update set
      paper_id=excluded.paper_id,date_iso=excluded.date_iso,seq=excluded.seq,
      genuinely_new_count=excluded.genuinely_new_count,clean_wave_streak=excluded.clean_wave_streak,
      open_compute_count=excluded.open_compute_count,open_venue_count=excluded.open_venue_count,
      verdicts=excluded.verdicts,note=excluded.note
    where not delayed and not p_insert_only and
      row(existing.paper_id,existing.date_iso,existing.seq,existing.genuinely_new_count,
          existing.clean_wave_streak,existing.open_compute_count,existing.open_venue_count,existing.verdicts,existing.note)
      is distinct from
      row(excluded.paper_id,excluded.date_iso,excluded.seq,excluded.genuinely_new_count,
          excluded.clean_wave_streak,excluded.open_compute_count,excluded.open_venue_count,excluded.verdicts,excluded.note)
    returning id into wave_id;
  changed := found;
  if not changed then
    select id into strict wave_id from public.readiness_metrics
      where paper_slug=paper.slug and wave_label=wave."waveLabel";
  end if;
  return jsonb_build_object('wave_id',wave_id,'changed',changed);
end
$wave$;

create or replace function public.seed_external_reviews(p_reviews jsonb, p_replace_existing boolean default false)
returns jsonb
language plpgsql
security invoker
set search_path = ''
as $bulk$
declare
  request_epoch text := nullif(current_setting('request.headers', true), '')::jsonb ->> 'x-review-generation';
  delayed boolean := right(request_epoch, 7) = ':queued';
  owner_backend text;
  target_slug text;
  prior public.papers_external_reviews%rowtype;
  item record;
  created double precision;
  inserted integer := 0;
  updated integer := 0;
  preserved integer := 0;
  row_changed boolean;
begin
  select authority.backend into owner_backend
    from public.review_write_authority authority where authority.singleton for share;
  if not exists (
    select 1 from public.review_write_authority a
    where a.singleton and a.backend='supabase' and request_epoch in
      (a.generation::text, a.generation::text || ':queued')
  ) then
    raise exception 'Missing or stale review generation' using errcode='55000';
  end if;
  if owner_backend is distinct from 'supabase' then
    raise exception 'Supabase does not own BigBounce review imports' using errcode='55000';
  end if;
  if (delayed and p_replace_existing) or jsonb_typeof(p_reviews) is distinct from 'array' or p_replace_existing is null then
    raise exception 'Invalid bulk review input' using errcode='22023';
  end if;
  if jsonb_array_length(p_reviews) > 1000 then
    raise exception 'Review import has more than 1000 rows' using errcode='22023';
  end if;
  if exists (
    select 1 from jsonb_array_elements(p_reviews) as input(review)
    group by review->>'paperSlug',review->>'reviewerLabel',review->>'receivedAt'
    having count(*) > 1
  ) then
    raise exception 'Bulk review identities must be unique' using errcode='22023';
  end if;

  -- Match the verdict writer's lock order to serialize overlapping review operations.
  for target_slug in select distinct review->>'paperSlug' from jsonb_array_elements(p_reviews) as input(review) order by 1
  loop
    perform id from public.papers where papers.slug = target_slug for update;
    if not found or (select count(*) from public.papers where papers.slug = target_slug) <> 1 then
      raise exception 'Unknown or ambiguous review target paper' using errcode='22023';
    end if;
  end loop;

  for item in select * from jsonb_to_recordset(p_reviews) as input(
    "paperSlug" text, "reviewerLabel" text, "receivedAt" text, source text, recommendation text,
    "blockerCount" double precision, "majorCount" double precision, "minorCount" double precision,
    "pdfUrl" text, notes text
  ) loop
    if nullif(btrim(item."reviewerLabel"),'') is null or nullif(btrim(item."receivedAt"),'') is null
        or not coalesce(item.source in ('internal-stage3','houston-paste'), false)
        or not coalesce(item.recommendation in ('accept','minor-revisions','major-revisions','reject','pending'), false)
        or not coalesce(item."blockerCount" >= 0 and item."blockerCount" < 'Infinity'::double precision, false)
        or not coalesce(item."majorCount" >= 0 and item."majorCount" < 'Infinity'::double precision, false)
        or not coalesce(item."minorCount" >= 0 and item."minorCount" < 'Infinity'::double precision, false) then
      raise exception 'Invalid bulk external-review row' using errcode='22023';
    end if;

    select * into prior from public.papers_external_reviews
      where paper_slug=item."paperSlug" and reviewer_label=item."reviewerLabel" and received_at=item."receivedAt" for update;
    if found then
      if prior.source <> item.source or exists (
        select 1 from public.papers_external_reviews where paper_slug=item."paperSlug"
          and reviewer_label=item."reviewerLabel" and received_at=item."receivedAt" and id <> prior.id
      ) then
        raise exception 'Existing bulk review identity has conflicting source or duplicates' using errcode='55000';
      end if;
      update public.papers_external_reviews set
        recommendation=item.recommendation,blocker_count=item."blockerCount",major_count=item."majorCount",
        minor_count=item."minorCount",pdf_url=item."pdfUrl",notes=item.notes
        where id=prior.id and p_replace_existing and
          row(recommendation,blocker_count,major_count,minor_count,pdf_url,notes)
          is distinct from row(item.recommendation,item."blockerCount",item."majorCount",item."minorCount",item."pdfUrl",item.notes);
      row_changed := found;
      updated := updated + row_changed::integer;
      preserved := preserved + (not row_changed)::integer;
    else
      -- Shared order across papers, after all paper locks.
      perform pg_catalog.pg_advisory_xact_lock(16612, 1);
      select greatest(extract(epoch from clock_timestamp()) * 1000,max(source_created_at_ms)+1)
        into created from public.papers_external_reviews;
      insert into public.papers_external_reviews(paper_slug,reviewer_label,received_at,source,
        recommendation,blocker_count,major_count,minor_count,pdf_url,notes,source_created_at_ms)
      values(item."paperSlug",item."reviewerLabel",item."receivedAt",item.source,item.recommendation,
        item."blockerCount",item."majorCount",item."minorCount",item."pdfUrl",item.notes,created);
      inserted := inserted + 1;
    end if;
  end loop;
  return jsonb_build_object('inserted',inserted,'updated',updated,'preserved',preserved);
end
$bulk$;

create or replace function public.record_rigor_event(
  p_event jsonb, p_insert_only boolean default false, p_expected_clock double precision default null
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $event$
declare
  request_epoch text := nullif(current_setting('request.headers', true), '')::jsonb ->> 'x-review-generation';
  delayed boolean := right(request_epoch, 7) = ':queued';
  owner_backend text;
  event_id bigint;
  changed boolean;
  clock_ms double precision;
  same_content boolean;
  event_date text;
  event_label text;
  event_description text;
  event_source text;
begin
  select authority.backend into owner_backend
    from public.review_write_authority authority where authority.singleton for share;
  if not exists (
    select 1 from public.review_write_authority a
    where a.singleton and a.backend='supabase' and request_epoch in
      (a.generation::text, a.generation::text || ':queued')
  ) then
    raise exception 'Missing or stale review generation' using errcode='55000';
  end if;
  if owner_backend is distinct from 'supabase' then
    raise exception 'Supabase does not own BigBounce rigor event writes' using errcode = '55000';
  end if;

  if jsonb_typeof(p_event) is distinct from 'object' or p_insert_only is null
    or (p_insert_only and p_expected_clock is not null) or exists (
    select 1 from unnest(array['dateISO','label','description','source']) as keys(field)
    where jsonb_typeof(p_event->field) is distinct from 'string'
      or nullif(btrim(p_event->>field), '') is null
  ) then
    raise exception 'Invalid rigor event fields' using errcode = '22023';
  end if;

  event_date := p_event->>'dateISO';
  event_label := p_event->>'label';
  event_description := p_event->>'description';
  event_source := p_event->>'source';
  if event_date !~ '^\d{4}-\d{2}-\d{2}$' then
    raise exception 'Invalid rigor event date' using errcode = '22023';
  end if;

  perform event_date::date;

  if p_expected_clock is null then
    insert into public.rigor_events
      (date_iso, label, description, source, created_at)
      values (event_date, event_label, event_description, event_source,
              extract(epoch from clock_timestamp()) * 1000)
      on conflict (date_iso, label) do nothing
      returning id, created_at into event_id, clock_ms;
  else
    update public.rigor_events as current set
      description = event_description, source = event_source,
      created_at = greatest(extract(epoch from clock_timestamp()) * 1000, current.created_at + 1)
    where date_iso = event_date and label = event_label and created_at = p_expected_clock
      and row(current.description, current.source) is distinct from row(event_description, event_source)
    returning id, created_at into event_id, clock_ms;
  end if;
  changed := found;
  if not changed then
    select id, created_at, row(description, source) is not distinct from row(event_description, event_source)
      into event_id, clock_ms, same_content from public.rigor_events
      where date_iso = event_date and label = event_label;
    if event_id is null or (not p_insert_only and not same_content) then
      raise exception 'Rigor event changed or is missing; reload before correcting' using errcode = '40001';
    end if;
  end if;
  return jsonb_build_object('event_id', event_id, 'changed', changed, 'clock_ms', clock_ms);
end
$event$;
commit;
