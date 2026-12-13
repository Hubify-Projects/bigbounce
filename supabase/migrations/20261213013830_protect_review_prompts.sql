-- Existing table-wide SELECT overrides a column-only revoke.
revoke select on table public.r_rounds from public, anon, authenticated;
revoke select (prompt_text) on table public.r_rounds from public, anon, authenticated;
grant select (id, convex_id, inserted_at, paper_slug, paper_version_reviewed,
              round_label, source, vendors, dispatched_at, completed_at)
  on table public.r_rounds to anon, authenticated;

do $$
declare reader text;
begin
  foreach reader in array array['anon','authenticated'] loop
    if has_column_privilege(reader,'public.r_rounds','prompt_text','SELECT') then
      raise exception 'Unexpected prompt access for %', reader;
    end if;
  end loop;
  if not has_column_privilege('service_role','public.r_rounds','prompt_text','SELECT') then
    raise exception 'Private review reader lost prompt access';
  end if;
end $$;
