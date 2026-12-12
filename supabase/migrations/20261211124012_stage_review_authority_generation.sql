-- Existing writers keep their current authority. Future backend changes
-- consume a generation so a prepared activation cannot survive a rollback.
alter table public.review_write_authority
  add column generation bigint not null default 0 check (generation >= 0);

create function public.advance_review_authority_generation()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $generation$
begin
  new.generation := old.generation;
  if new.backend is distinct from old.backend then
    new.generation := old.generation + 1;
  end if;
  return new;
end
$generation$;

revoke all on function public.advance_review_authority_generation()
  from public, anon, authenticated, service_role;

create trigger advance_review_authority_generation
  before update on public.review_write_authority
  for each row execute function public.advance_review_authority_generation();
