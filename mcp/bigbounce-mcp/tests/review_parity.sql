-- Read-only. Save the complete result array privately as sql.json.
with r as (select 'findings' as kind,convex_id, to_jsonb(a)-array['id','inserted_at','convex_id'] as body from public.findings a
 union all
 select 'r_rounds' as kind,convex_id, to_jsonb(a)-array['id','inserted_at','convex_id'] as body from public.r_rounds a
 union all
 select 'pathc_caveats' as kind,convex_id, to_jsonb(a)-array['id','inserted_at','convex_id'] as body from public.pathc_caveats a)
select kind,convex_id,encode(sha256(convert_to(body::text,'UTF8')),'hex') digest from r order by kind,convex_id;
