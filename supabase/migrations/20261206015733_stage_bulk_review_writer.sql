create function public.seed_external_reviews(p_reviews jsonb, p_replace_existing boolean default false)
returns jsonb
language plpgsql
security invoker
set search_path = ''
as $bulk$
declare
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
  if owner_backend is distinct from 'supabase' then
    raise exception 'Supabase does not own BigBounce review imports' using errcode='55000';
  end if;
  if jsonb_typeof(p_reviews) is distinct from 'array' or p_replace_existing is null then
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
      select greatest(extract(epoch from clock_timestamp()) * 1000,max(source_created_at_ms)+1)
        into created from public.papers_external_reviews where paper_slug=item."paperSlug";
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

revoke execute on function public.seed_external_reviews(jsonb,boolean) from public,anon,authenticated;
grant execute on function public.seed_external_reviews(jsonb,boolean) to service_role;
