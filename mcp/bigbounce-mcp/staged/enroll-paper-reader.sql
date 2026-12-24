-- Isolated operator bootstrap only. Bind the four independently verified values
-- as parameters (subject UUID, session UUID, GitHub numeric ID text, paper slug).
-- No replacement or grant inheritance. A successful enrollment returns true.
with enrolled as (
  insert into paper_version_ops.review_bindings(subject,session_id,github_id,read_only_paper)
  select u.id,s.id,i.provider_id,$4::text
  from auth.users u
  join auth.sessions s on s.user_id=u.id and s.id=$2::uuid
  join auth.identities i on i.user_id=u.id and i.provider='github' and i.provider_id=$3::text
  where u.id=$1::uuid and u.deleted_at is null and u.is_anonymous is false
    and (u.banned_until is null or u.banned_until<=statement_timestamp())
    and (s.not_after is null or s.not_after>statement_timestamp())
    and (select count(*) from public.papers where slug=$4::text)=1
  on conflict do nothing
  returning subject
), granted as (
  insert into paper_version_ops.review_operators(subject,capability,generation)
  select subject,'read',null from enrolled
  returning subject
)
select count(*)=1 as enrolled from granted;
