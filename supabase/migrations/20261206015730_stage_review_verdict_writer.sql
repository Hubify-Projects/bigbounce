-- Stage the Supabase writer with its authority disabled. Review operators can
-- read the authority and hold a row lock, but only the owner can change it.
create table public.review_write_authority (
  singleton boolean primary key default true check (singleton),
  backend text not null check (backend in ('convex', 'supabase'))
);
insert into public.review_write_authority (backend) values ('convex');
alter table public.review_write_authority enable row level security;
revoke all privileges on table public.review_write_authority from public, anon, authenticated, service_role;
grant select, update (singleton) on public.review_write_authority to service_role;

-- A readiness wave has one owning adjudication row. Keep the automatic
-- bootstrap conflict-safe without replacing a newer adjudication.
create unique index readiness_metrics_paper_wave_key
  on public.readiness_metrics (paper_slug, wave_label);

create function public.post_review_verdict(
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
    review_id := prior.id;
    update public.papers_external_reviews
      set recommendation = p_recommendation, blocker_count = 0, major_count = p_major_count,
          minor_count = p_minor_count, notes = p_notes, pdf_url = p_pdf_url
      where id = prior.id
        and row(recommendation, blocker_count, major_count, minor_count, notes, pdf_url)
            is distinct from row(p_recommendation, 0::double precision, p_major_count,
                                 p_minor_count, p_notes, p_pdf_url);
  else
    select greatest(extract(epoch from clock_timestamp()) * 1000, max(source_created_at_ms) + 1)
      into clock_ms from public.papers_external_reviews where paper_slug = p_paper_slug;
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
        where existing.verdicts = '[]'::jsonb;
    wave_changed := found;
  end if;

  return jsonb_build_object('review_id', review_id, 'readiness_cap', cap, 'wave_changed', wave_changed);
end
$verdict$;

revoke execute on function public.post_review_verdict(text,text,text,date,text,double precision,double precision,text,text)
  from public, anon, authenticated;
grant execute on function public.post_review_verdict(text,text,text,date,text,double precision,double precision,text,text)
  to service_role;
