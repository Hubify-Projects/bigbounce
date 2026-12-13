select exists (
 select 1 from paper_version_ops.review_bindings b
 join auth.users u on u.id=b.subject
 join auth.sessions s on s.user_id=u.id and s.id=b.session_id
 join auth.identities i on i.user_id=u.id and i.provider='github' and i.provider_id=b.github_id
 join paper_version_ops.review_operators o on o.subject=b.subject and o.capability='read'
 where b.subject=$1::uuid and b.session_id=$2::uuid and b.github_id=$3::text
 and b.read_only_paper=$4::text
 and (select count(*) from public.papers where slug=b.read_only_paper)=1
 and u.deleted_at is null and u.is_anonymous is false
 and (u.banned_until is null or u.banned_until<=statement_timestamp())
 and (s.not_after is null or s.not_after>statement_timestamp())
 and not exists (select 1 from paper_version_ops.review_operators extra
                 where extra.subject=b.subject and extra.capability<>'read')
) as ready;
