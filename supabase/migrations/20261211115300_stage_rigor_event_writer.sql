-- Rigor events share the review writer fence and keep their legacy date/label identity.
create unique index rigor_events_date_label_key on public.rigor_events (date_iso, label);

revoke insert, update, delete, truncate on public.rigor_events from public, anon, authenticated, service_role;

create function public.record_rigor_event(
  p_event jsonb, p_insert_only boolean default false, p_expected_clock double precision default null
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $event$
declare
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

revoke execute on function public.record_rigor_event(jsonb,boolean,double precision) from public,anon,authenticated;
grant execute on function public.record_rigor_event(jsonb,boolean,double precision) to service_role;
