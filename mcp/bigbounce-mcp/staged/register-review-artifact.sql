-- Archivist only. Bind row ID, slug, version, PDF bytes, independent archive SHA-256.
-- Require exactly one returned row before committing. Conflicts abort.
insert into paper_version_ops.review_artifacts(version_id,sha256)
select v.id, encode(pg_catalog.sha256($4::bytea),'hex')
from public.paper_versions as v
where v.id=$1 and v.paper_slug=$2 and v.version=$3
  and substr($4::bytea,1,5)=decode('255044462d','hex')
  and v.pdf_size_bytes=octet_length($4::bytea)
  and v.pdf_md5=pg_catalog.md5($4::bytea)
  and encode(pg_catalog.sha256($4::bytea),'hex')=$5
for update of v
returning version_id,sha256;
