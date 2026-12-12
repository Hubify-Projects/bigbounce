-- Keep current reads, row policies and trusted writer privileges unchanged.
revoke insert, update, delete, truncate, references, trigger
  on table public.papers, public.readiness_metrics
  from public, anon, authenticated;

-- Fail closed if an inherited or column-level grant would still permit a write.
do $$
declare
  reader text;
  target regclass;
begin
  foreach reader in array array['anon', 'authenticated'] loop
    foreach target in array array['public.papers'::regclass, 'public.readiness_metrics'::regclass] loop
      if has_table_privilege(reader, target, 'DELETE, TRUNCATE, TRIGGER')
         or has_any_column_privilege(reader, target, 'INSERT, UPDATE, REFERENCES') then
        raise exception 'Unexpected residual grant for % on %', reader, target;
      end if;
    end loop;
  end loop;
end $$;
