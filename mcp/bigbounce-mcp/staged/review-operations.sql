-- Staged only. The operator list starts empty; no identity or JWT is issued.
begin;
-- A verified BigBounce Auth session must be enrolled separately from
-- capabilities. A Hubify cookie or a new login cannot carry old grants.
create table paper_version_ops.review_bindings (
  subject uuid primary key,
  github_id text unique not null check (github_id ~ '^[1-9][0-9]{0,19}$'),
  session_id uuid unique not null,
  -- Existing unrestricted operators retain their explicit capability checks.
  read_only_paper text check (read_only_paper = btrim(read_only_paper) and read_only_paper <> '')
);
revoke all on paper_version_ops.review_bindings from public, anon, authenticated, service_role;
-- Replacing a binding requires deleting it and explicitly granting again.
create function paper_version_ops.reject_review_rebinding() returns trigger
language plpgsql set search_path='' as $$
begin
  raise exception 'Revoke the previous operator session before enrollment';
end $$;
revoke all on function paper_version_ops.reject_review_rebinding() from public, anon, authenticated, service_role;
create trigger prevent_review_rebinding before update on paper_version_ops.review_bindings
  for each row execute function paper_version_ops.reject_review_rebinding();

create table paper_version_ops.review_operators (
  subject uuid not null references paper_version_ops.review_bindings(subject) on delete cascade,
  capability text not null check (capability in ('read','create_round','complete_round','create_finding','upsert_caveat','audit','close_finding','close_caveat')),
  generation bigint check (generation >= 0),
  check ((capability='read') = (generation is null)),
  primary key (subject,capability)
);
revoke all on paper_version_ops.review_operators from public, anon, authenticated, service_role;
-- A trusted archivist verifies the actual PDF against this exact version row.
-- A version label alone is never evidence of attachment identity.
create table paper_version_ops.review_artifacts (
  version_id bigint primary key references public.paper_versions(id),
  sha256 text not null check (sha256 ~ '^[0-9a-f]{64}$'),
  unique (version_id,sha256)
);
create table paper_version_ops.round_artifacts (
  round_id bigint primary key references public.r_rounds(id),
  version_id bigint not null,
  sha256 text not null,
  foreign key (version_id,sha256) references paper_version_ops.review_artifacts(version_id,sha256)
);
revoke all on paper_version_ops.review_artifacts,paper_version_ops.round_artifacts
  from public,anon,authenticated,service_role;
create function public.stage_review_operation(operation text, args jsonb)
returns jsonb language plpgsql security definer set search_path='' set timezone='UTC' as $$
<<stage_review_operation_scope>>
declare
  artifact_id bigint; batch_item jsonb; required_keys text[]; paper_id bigint; rr public.r_rounds%rowtype;
  operator_subject uuid; f public.findings%rowtype; c public.pathc_caveats%rowtype;
  target text:=args->>'findingId'; slug text:=args->>'paperSlug'; target_label text:=args->>'label';
  stamp text; expected text:=args->>'expectedRevision'; result jsonb; k text;
begin
  operator_subject:=(nullif(current_setting('request.jwt.claims',true),'')::jsonb->>'sub')::uuid;
  perform 1 from paper_version_ops.review_bindings b
    join auth.users u on u.id=b.subject
    join auth.identities i on i.user_id=u.id and i.provider='github' and i.provider_id=b.github_id
    join auth.sessions s on s.user_id=u.id and s.id=b.session_id
    where b.subject=operator_subject
      and (b.read_only_paper is null or (
        operation in ('findings','caveats')
        and jsonb_typeof(args->'paperSlug')='string'
        and b.read_only_paper=slug
      ))
      and b.session_id=(nullif(current_setting('request.jwt.claims',true),'')::jsonb->>'session_id')::uuid
      and u.deleted_at is null and u.is_anonymous is false
      and (u.banned_until is null or u.banned_until<=statement_timestamp())
      and (s.not_after is null or s.not_after>statement_timestamp())
    for share of b;
  if not found then
    raise exception 'Verified operator session required' using errcode='42501';
  end if;
  -- Hold the authority and capability rows through commit. A rollback waits
  -- for in-flight decisions and cannot re-enable an earlier write grant.
  if operation in ('findings','caveats') then
    perform 1 from paper_version_ops.review_operators o
      where o.subject=operator_subject and o.capability='read' for share;
  else
    perform 1 from public.review_write_authority a
      join paper_version_ops.review_operators o on o.generation=a.generation
      where a.singleton and a.backend='supabase' and o.subject=operator_subject
        and o.capability=case when operation='import_round' then 'create_round' else operation end for share of a,o;
  end if;
  if not found then
    raise exception 'Current review operator grant required' using errcode='42501';
  end if;
  if jsonb_typeof(args) is distinct from 'object' then raise exception 'Expected review arguments'; end if;
  if operation in ('findings','caveats') then
    if operation='findings' then
      select coalesce(jsonb_agg(jsonb_strip_nulls(jsonb_build_object(
        '_id',coalesce(t.convex_id,'sql-finding:'||t.id),'revision',md5(to_jsonb(t)::text),
        'paperSlug',t.paper_slug,'roundId',t.round_id,'findingId',t.finding_id,'reviewerName',t.reviewer_name,
        'classification',t.classification,'closureStatus',t.closure_status,'location',t.location,
        'claim',t.claim,'proposedFix',t.proposed_fix,'truthAuditVerdict',t.truth_audit_verdict,
        'truthAuditEvidence',t.truth_audit_evidence,'closureCommit',t.closure_commit,'closureArtifact',t.closure_artifact,
        'closureNote',t.closure_note,'closedAt',t.closed_at)) order by (t.closure_status='in-progress'),t.id),'[]')
        into result from public.findings t where (slug is null or t.paper_slug=slug) and
        case when target is not null then coalesce(t.convex_id,'sql-finding:'||t.id)=target
             when slug is not null then t.closure_status='open' else t.closure_status in ('open','in-progress') end;
    else
      select coalesce(jsonb_agg(item||jsonb_build_object('revision',md5(to_jsonb(t)::text)) order by t.id),'[]') into result
      from jsonb_array_elements(public.staged_mcp_paper_caveats(slug)) item join public.pathc_caveats t
      on t.paper_slug=slug and coalesce(t.convex_id,'sql-paper-caveat:'||t.id)=item->>'_id';
    end if;
    return result;
  end if;
  if operation='import_round' then
    -- Keep all inserts in one transaction. Each nested call also checks
    -- its own grant. Completion remains a separate verification step.
    if jsonb_typeof(args->'findings') is distinct from 'array' or jsonb_array_length(args->'findings')=0
      or exists(select from jsonb_array_elements(args->'findings') item
                where jsonb_typeof(item)<>'object' or item ?| array['paperSlug','roundId']
                   or not ((args->'vendors') ? (item->>'reviewerName')))
      or exists(select from jsonb_array_elements(args->'findings') item
                group by item->>'reviewerName',item->>'findingId' having count(*)>1)
      then raise exception 'Invalid or ambiguous findings batch'; end if;
    result:=public.stage_review_operation('create_round',args-'findings');
    for batch_item in select value from jsonb_array_elements(args->'findings') loop
      perform public.stage_review_operation('create_finding',batch_item ||
        jsonb_build_object('paperSlug',slug,'roundId',result));
    end loop;
    return jsonb_build_object('roundId',result,'count',jsonb_array_length(args->'findings'));
  end if;
  if operation in ('create_round','complete_round','create_finding','upsert_caveat') then
    -- Serialize intake for one paper, including first inserts where no
    -- round or caveat row exists yet. Ambiguous historical keys fail closed.
    required_keys:=array['paperSlug'] || case operation
      when 'create_round' then array['paperVersionReviewed','roundLabel','source','pdfSha256']
      when 'complete_round' then array['roundId']
      when 'create_finding' then array['roundId','reviewerName','findingId','classification','location','claim','proposedFix']
      else array['label','description','status'] end;
    foreach k in array required_keys loop
      if jsonb_typeof(args->k) is distinct from 'string' or args->>k !~ '[^[:space:]]'
        then raise exception 'Missing or invalid field %', k; end if;
    end loop;
    if args - required_keys - (case operation when 'create_round' then array['vendors','paperVersionId']
        when 'upsert_caveat' then array['expectedRevision'] else array[]::text[] end) <> '{}'::jsonb
      then raise exception 'Unexpected intake fields'; end if;
    select id into strict paper_id from public.papers where papers.slug=stage_review_operation_scope.slug for update;
    if operation='create_round' then
      if jsonb_typeof(args->'vendors') is distinct from 'array' or args->'vendors'='[]'::jsonb
        or exists(select from jsonb_array_elements(args->'vendors') v
                  where jsonb_typeof(v)<>'string' or v#>>'{}' !~ '[^[:space:]]')
        then raise exception 'Expected reviewer names'; end if;
      if args ? 'paperVersionId' and (jsonb_typeof(args->'paperVersionId') is distinct from 'string'
          or args->>'paperVersionId' !~ '^[1-9][0-9]{0,18}$')
        then raise exception 'Expected canonical paper version ID'; end if;
      select v.id into strict artifact_id
        from public.paper_versions v join paper_version_ops.review_artifacts a on a.version_id=v.id
        where v.paper_slug=slug and v.version=args->>'paperVersionReviewed'
          and (not (args ? 'paperVersionId') or v.id::text=args->>'paperVersionId')
          and a.sha256=args->>'pdfSha256' for share of v,a;
      begin
        select * into strict rr from public.r_rounds t where t.paper_slug=slug and t.round_label=args->>'roundLabel' for update;
        if row(rr.paper_version_reviewed,rr.source,rr.vendors) is distinct from
           row(args->>'paperVersionReviewed',args->>'source',args->'vendors')
          then raise exception 'Conflicting round'; end if;
        if not exists(select from paper_version_ops.round_artifacts a where a.round_id=rr.id
                      and a.version_id=artifact_id and a.sha256=args->>'pdfSha256')
          then raise exception 'Unbound or different review artifact'; end if;
      exception when no_data_found then
        insert into public.r_rounds(paper_slug,paper_version_reviewed,round_label,source,vendors,dispatched_at)
          values(slug,args->>'paperVersionReviewed',args->>'roundLabel',args->>'source',args->'vendors',
                 floor(extract(epoch from clock_timestamp())*1000)) returning * into rr;
        insert into paper_version_ops.round_artifacts(round_id,version_id,sha256)
          values(rr.id,artifact_id,args->>'pdfSha256');
      end;
      return to_jsonb(coalesce(rr.convex_id,'sql-r-round:'||rr.id));
    elsif operation='upsert_caveat' then
      if args->>'status' not in ('open','deferred') then raise exception 'Use close_caveat for closure'; end if;
      begin
        select * into strict c from public.pathc_caveats t where t.paper_slug=slug and t.label=target_label for update;
        if c.status='closed' then raise exception 'Closed caveat'; end if;
        if row(c.description,c.status) is distinct from row(args->>'description',args->>'status') then
          if jsonb_typeof(args->'expectedRevision') is distinct from 'string' or expected<>md5(to_jsonb(c)::text)
            then raise exception 'Stale caveat'; end if;
          update public.pathc_caveats set description=args->>'description',status=args->>'status' where id=c.id;
        end if;
      exception when no_data_found then
        if args ? 'expectedRevision' then raise exception 'Missing caveat'; end if;
        insert into public.pathc_caveats(paper_slug,label,description,status)
          values(slug,target_label,args->>'description',args->>'status') returning * into c;
      end;
      return to_jsonb(coalesce(c.convex_id,'sql-paper-caveat:'||c.id));
    end if;
    select * into strict rr from public.r_rounds t where t.paper_slug=slug
      and coalesce(t.convex_id,'sql-r-round:'||t.id)=args->>'roundId' for update;
    perform 1 from paper_version_ops.round_artifacts a join public.paper_versions v on v.id=a.version_id
      where a.round_id=rr.id and v.paper_slug=rr.paper_slug and v.version=rr.paper_version_reviewed
      for share of a,v;
    if not found then raise exception 'Missing review artifact binding'; end if;
    if operation='complete_round' then
      update public.r_rounds set completed_at=floor(extract(epoch from clock_timestamp())*1000)
        where id=rr.id and completed_at is null;
      return 'null';
    end if;
    begin
      select * into strict f from public.findings t where t.round_id=args->>'roundId'
        and t.reviewer_name=args->>'reviewerName' and t.finding_id=target for update;
      if row(f.paper_slug,f.classification,f.location,f.claim,f.proposed_fix) is distinct from
         row(slug,args->>'classification',args->>'location',args->>'claim',args->>'proposedFix')
        then raise exception 'Conflicting finding'; end if;
    exception when no_data_found then
      if rr.completed_at is not null then raise exception 'Completed round'; end if;
      insert into public.findings(round_id,paper_slug,reviewer_name,finding_id,classification,location,claim,proposed_fix,closure_status)
        values(args->>'roundId',slug,args->>'reviewerName',target,args->>'classification',args->>'location',
               args->>'claim',args->>'proposedFix','open') returning * into f;
    end;
    return to_jsonb(coalesce(f.convex_id,'sql-finding:'||f.id));
  end if;
  if jsonb_typeof(args->'expectedRevision') is distinct from 'string' or expected !~ '^[0-9a-f]{32}$' then raise exception 'Expected current revision'; end if;
  if operation='audit' or operation='close_finding' then
    select * into strict f from public.findings t where coalesce(t.convex_id,'sql-finding:'||t.id)=target for update;
    stamp:=md5(to_jsonb(f)::text);
    if operation='audit' then
      if args->>'verdict' is null or args->>'verdict' not in ('VERIFIED','FALSIFIED','STALE','OUT-OF-SCOPE','OPINION')
          or jsonb_typeof(args->'evidence') is distinct from 'string'
          or args->>'evidence' !~ '[^[:space:]]' then raise exception 'Missing audit verdict/evidence'; end if;
      if f.closure_status='in-progress' and f.truth_audit_verdict=args->>'verdict' and f.truth_audit_evidence=args->>'evidence' then return 'null'; end if;
      if stamp<>expected or f.closure_status not in ('open','in-progress') then raise exception 'Stale or closed finding'; end if;
      update public.findings set truth_audit_verdict=args->>'verdict',truth_audit_evidence=args->>'evidence',closure_status='in-progress' where id=f.id;
      return 'null';
    end if;
    if args->>'closureStatus' is null or args->>'closureStatus' not in ('closed-by-real-action','closed-by-truth-audit-falsification','closed-by-artifact-verification','deferred-genuine') then raise exception 'Invalid closure status'; end if;
  elsif operation='close_caveat' then
    select * into strict c from public.pathc_caveats t where t.paper_slug=slug and t.label=target_label for update;
    stamp:=md5(to_jsonb(c)::text);
    if args->>'closureMethod' is null or args->>'closureMethod' not in ('real-computation','artifact-verification','truth-audit-falsification','text-only-no-real-action') then raise exception 'Invalid closure method'; end if;
  else raise exception 'Unknown review operation'; end if;
  foreach k in array array['closureCommit','closureArtifact','closureNote'] loop
    if args ? k and (jsonb_typeof(args->k)<>'string' or args->>k !~ '[^[:space:]]') then
      raise exception 'Invalid closure field';
    end if;
  end loop;
  if (operation='close_finding' and args->>'closureStatus'='closed-by-real-action'
      or operation='close_caveat' and args->>'closureMethod'='real-computation')
      and not (args ?| array['closureCommit','closureArtifact','closureNote']) then
    raise exception 'Describe or reference the completed work';
  end if;
  if (operation='close_finding' and args->>'closureStatus'='closed-by-artifact-verification'
      or operation='close_caveat' and args->>'closureMethod'='artifact-verification')
      and not (args ? 'closureArtifact') then
    raise exception 'Artifact verification requires an artifact reference';
  end if;
  if operation='close_finding' then
    if coalesce(f.truth_audit_evidence,'') !~ '[^[:space:]]' then
      raise exception 'Finding closure requires audit evidence';
    end if;
    if args->>'closureStatus'='closed-by-truth-audit-falsification'
        and coalesce(f.truth_audit_verdict,'') not in ('FALSIFIED','STALE','OPINION','OUT-OF-SCOPE') then
      raise exception 'Audit-only closure requires a non-VERIFIED verdict';
    end if;
    if f.closure_status=args->>'closureStatus' and row(f.closure_commit,f.closure_artifact,f.closure_note) is not distinct from row(args->>'closureCommit',args->>'closureArtifact',args->>'closureNote') then return 'null'; end if;
    if stamp<>expected or f.truth_audit_verdict is null or f.closure_status<>'in-progress' then raise exception 'Stale or unaudited finding'; end if;
    update public.findings set closure_status=args->>'closureStatus',closure_commit=args->>'closureCommit',closure_artifact=args->>'closureArtifact',closure_note=args->>'closureNote',closed_at=floor(extract(epoch from clock_timestamp())*1000) where id=f.id;
  else
    if c.status='closed' and c.closure_method=args->>'closureMethod' and row(c.closure_commit,c.closure_artifact,c.closure_note) is not distinct from row(args->>'closureCommit',args->>'closureArtifact',args->>'closureNote') then return 'null'; end if;
    if stamp<>expected or c.status='closed' then raise exception 'Stale or closed caveat'; end if;
    update public.pathc_caveats set status='closed',closure_method=args->>'closureMethod',closure_commit=args->>'closureCommit',closure_artifact=args->>'closureArtifact',closure_note=args->>'closureNote',closed_at=floor(extract(epoch from clock_timestamp())*1000) where id=c.id;
  end if;
  return 'null';
end $$;
revoke all on function public.stage_review_operation(text,jsonb) from public,anon,authenticated,service_role;
grant execute on function public.stage_review_operation(text,jsonb) to authenticated;
commit;
