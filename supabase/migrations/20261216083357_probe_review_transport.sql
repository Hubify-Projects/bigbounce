-- Diagnostic only. No access to review rows or authority state.
begin;
create function public.check_review_transport(expected text)
returns boolean language sql stable security invoker set search_path = ''
as $probe$
  select coalesce(expected ~ '^[1-9][0-9]{0,18}(:queued)?$'
    and expected = (nullif(current_setting('request.headers',true),'')::jsonb
                    ->> 'x-review-generation'), false)
$probe$;
revoke all on function public.check_review_transport(text) from public,anon,authenticated;
grant execute on function public.check_review_transport(text) to service_role;
commit;
