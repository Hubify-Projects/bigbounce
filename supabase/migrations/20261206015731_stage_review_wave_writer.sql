create function public.record_review_wave(p_wave jsonb, p_insert_only boolean default false)
returns jsonb
language plpgsql
security invoker
set search_path = ''
as $wave$
declare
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
    where not p_insert_only and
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

revoke execute on function public.record_review_wave(jsonb,boolean) from public,anon,authenticated;
grant execute on function public.record_review_wave(jsonb,boolean) to service_role;
