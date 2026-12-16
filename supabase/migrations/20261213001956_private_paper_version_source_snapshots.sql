-- Operator-only recovery copies. No join to the public publication catalogue.
create table paper_version_ops.source_snapshots (
  sha256 text primary key,
  source_deployment text not null check (source_deployment = 'brilliant-panther-471'),
  archived_at timestamptz not null default clock_timestamp(),
  row_count integer not null check (row_count > 0),
  payload text not null,
  constraint source_bytes_check check (
    sha256 = encode(pg_catalog.sha256(convert_to(payload, 'UTF8')), 'hex')
  ),
  constraint source_count_check check (
    jsonb_typeof(payload::jsonb) = 'array'
    and jsonb_array_length(payload::jsonb) = row_count
  )
);
alter table paper_version_ops.source_snapshots enable row level security;
revoke all on paper_version_ops.source_snapshots from public, anon, authenticated, service_role;
do $$
declare
  actor text;
begin
  foreach actor in array array['anon', 'authenticated', 'service_role'] loop
    if has_table_privilege(actor, 'paper_version_ops.source_snapshots',
        'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
      or has_any_column_privilege(actor, 'paper_version_ops.source_snapshots',
        'SELECT,INSERT,UPDATE,REFERENCES') then
      raise exception 'Unexpected source snapshot privileges for %', actor;
    end if;
  end loop;
end $$;
