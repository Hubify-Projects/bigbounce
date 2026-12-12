-- Keep current reads, row policies and trusted writer privileges unchanged.
revoke insert, update, delete, truncate, references, trigger
  on table public.paper_versions, public.rigor_events
  from public, anon, authenticated;

-- Fail closed if an inherited or column-level grant would still permit a write.
do $$
declare
  reader text;
  target regclass;
begin
  -- PostgreSQL 17 added MAINTAIN. Older servers reject the privilege name.
  if current_setting('server_version_num')::integer >= 170000 then
    execute 'revoke maintain on table public.paper_versions, public.rigor_events from public, anon, authenticated';
  end if;
  foreach reader in array array['anon', 'authenticated'] loop
    foreach target in array array['public.paper_versions'::regclass, 'public.rigor_events'::regclass] loop
      if current_setting('server_version_num')::integer >= 170000 then
        if has_table_privilege(reader, target, 'MAINTAIN') then
          raise exception 'Unexpected residual grant for % on % (MAINTAIN)', reader, target;
        end if;
      end if;
      if has_table_privilege(reader, target, 'DELETE, TRUNCATE, TRIGGER')
         or has_any_column_privilege(reader, target, 'INSERT, UPDATE, REFERENCES') then
        raise exception 'Unexpected residual grant for % on %', reader, target;
      end if;
    end loop;
  end loop;
end $$;
