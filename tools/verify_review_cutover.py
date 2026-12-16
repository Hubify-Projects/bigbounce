#!/usr/bin/env python3
"""Compare private BigBounce snapshots and emit a redacted, read-only receipt."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import struct

from backfill_review_source_time import COLUMNS as REVIEW_COLUMNS, DEPLOYMENT
import convex_review_reader as reader

WAVE_FIELDS = (
    ("paper_slug", "paperSlug", None),
    ("paper_id", "paperId", None),
    ("wave_label", "waveLabel", None),
    ("date_iso", "dateISO", None),
    ("seq", "seq", "double precision"),
    ("genuinely_new_count", "genuinelyNewCount", "double precision"),
    ("clean_wave_streak", "cleanWaveStreak", "double precision"),
    ("open_compute_count", "openComputeCount", "double precision"),
    ("open_venue_count", "openVenueCount", "double precision"),
    ("verdicts", "verdicts", None),
    ("note", "note", None),
    ("created_at", "createdAt", "double precision"),
)
EVENT_FIELDS = (
    ("label", "label", None),
    ("date_iso", "dateISO", None),
    ("description", "description", None),
    ("source", "source", None),
    ("created_at", "createdAt", "double precision"),
)
ID = (("convex_id", "_id", None),)
FIELDS = {
    "reviews": REVIEW_COLUMNS,
    "waves": ID + WAVE_FIELDS,
    "events": ID + EVENT_FIELDS,
    "caps": ID + (("slug", "slug", None), ("readiness_cap", "readinessCap", "double precision")),
}
UNIQUE_KEYS = {
    "reviews": ("source_created_at_ms",),
    "waves": ("paper_slug", "wave_label"),
    "events": ("date_iso", "label"),
    "caps": ("slug",),
}


def float_bytes(value):
    if value is None:
        return None
    if type(value) not in (float, int) or not math.isfinite(value):
        raise ValueError("Invalid source number in the mirrored scope.")
    return struct.pack(">d", value).hex()


def index_rows(rows, columns, unique_key, *, source):
    if not isinstance(rows, list):
        raise ValueError("A snapshot table is missing or malformed.")
    indexed = {}
    seen_keys = set()
    expected = {column for column, _, _ in columns}
    for row in rows:
        if not isinstance(row, dict) or (not source and set(row) != expected):
            raise ValueError("A snapshot row has an unexpected projection.")
        if source:
            row = {column: float_bytes(row.get(field)) if kind else row.get(field)
                   for column, field, kind in columns}
        else:
            for column, _, kind in columns:
                value = row[column]
                if kind and value is not None and (
                    not isinstance(value, str) or not re.fullmatch("[0-9a-f]{16}", value)
                ):
                    raise ValueError("Target numeric values must use the exact-byte SQL projection.")
        identity = row.get("convex_id")
        if not isinstance(identity, str) or not identity or identity in indexed:
            raise ValueError("A snapshot has missing or duplicate Convex identities.")
        logical_key = tuple(row[field] for field in unique_key)
        if any(not isinstance(value, str) or not value for value in logical_key) or logical_key in seen_keys:
            raise ValueError("A snapshot has a missing or duplicate review clock or entity key.")
        seen_keys.add(logical_key)
        indexed[identity] = row
    return indexed


def publication_digest(value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("Missing or invalid Supabase publication digest.")
    return value


def verified_archive(versions, archive):
    if not isinstance(archive, dict) or not isinstance(archive.get("payload"), str):
        raise ValueError("Missing private version archive.")
    payload = archive["payload"]
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    if digest != archive.get("sha256"):
        raise ValueError("Version archive digest mismatch.")

    def by_id(rows):
        if not isinstance(rows, list) or not rows:
            raise ValueError("Empty version history.")
        result = {}
        for row in rows:
            key = row.get("_id") if isinstance(row, dict) else None
            if not isinstance(key, str) or not key or key in result:
                raise ValueError("Missing or duplicate version identity.")
            # The CLI uses integers for whole JS numbers. The HTTP reader
            # uses doubles. Normalize only exact, safe integer values.
            record = {}
            for field, value in row.items():
                if type(value) is float and value.is_integer() and abs(value) < 2**53:
                    value = int(value)
                record[field] = value
            result[key] = json.dumps(record, sort_keys=True, allow_nan=False)
        return result

    if by_id(versions) != by_id(json.loads(payload)):
        raise ValueError("Closed version history differs from private archive.")
    return digest


def compare(source, target, expected_epoch):
    expected_source_schema = "bigbounce/review-cutover/v1" if expected_epoch is not None else "bigbounce/review-cutover-preflight/v1"
    if not isinstance(source, dict) or source.get("schema") != expected_source_schema:
        raise ValueError("The source snapshot has the wrong mode or schema.")
    if expected_epoch is not None:
        fence = source.get("fence")
        # Convex serializes its JS numbers as doubles, including epochs.
        # Compare without rounding. Only the validated integer enters the receipt.
        if (type(expected_epoch) is not int or not 1 <= expected_epoch <= 2**53 - 1
                or not isinstance(fence, dict) or type(fence.get("epoch")) not in (int, float)
                or fence != {"state": "fenced", "epoch": expected_epoch}):
            raise ValueError("The source snapshot does not match the expected closed epoch.")
    if not isinstance(target, dict) or target.get("schema") != "bigbounce/review-cutover-target/v3":
        raise ValueError("Use the exact-byte Supabase snapshot query.")
    if target.get("authority") != "convex":
        raise ValueError("The Supabase writer must be closed during reconciliation.")
    generation = target.get("generation")
    if generation is not None:
        if not isinstance(generation, str) or not re.fullmatch("[0-9]{1,19}", generation):
            raise ValueError("The Supabase authority generation is invalid.")
        generation = int(generation)
        if generation >= (1 << 63)-1:
            raise ValueError("The Supabase authority generation cannot advance.")
    observed = target.get("observed_at")
    if not isinstance(observed, str) or len(observed) > 40:
        raise ValueError("Supabase snapshot time is missing or invalid.")
    observed = datetime.fromisoformat(observed)
    if observed.tzinfo is None:
        raise ValueError("The Supabase snapshot time must include its time zone.")

    scope = target.get("scope")
    if not isinstance(scope, str):
        raise ValueError("The Supabase snapshot must contain its exact scope text.")
    tables = json.loads(scope)
    if not isinstance(tables, list) or len(tables) != len(FIELDS):
        raise ValueError("The Supabase scope has an unexpected projection.")

    summary = {}
    for (table, columns), target_rows in zip(FIELDS.items(), tables, strict=True):
        before = index_rows(source.get(table), columns, UNIQUE_KEYS[table], source=True)
        after = index_rows(target_rows, columns, UNIQUE_KEYS[table], source=False)
        missing, extra = before.keys() - after.keys(), after.keys() - before.keys()
        mismatched = Counter()
        for identity in before.keys() & after.keys():
            mismatched.update(key for key in before[identity] if before[identity][key] != after[identity][key])
        summary[table] = {
            "convex_rows": len(before),
            "supabase_rows": len(after),
            "missing": len(missing),
            "extra": len(extra),
            "mismatched_fields": dict(sorted(mismatched.items())),
        }
    if not summary["caps"]["convex_rows"] or not summary["reviews"]["convex_rows"]:
        raise ValueError("The site-serving review and paper snapshots must be populated.")
    equal = all(not (r["missing"] or r["extra"] or r["mismatched_fields"]) for r in summary.values())
    return {
        "mode": "fenced" if expected_epoch is not None else "preflight",
        "convex_epoch": expected_epoch,
        "version_archive_sha256": (verified_archive(source.get("versions"), target.get("version_archive"))
                                   if expected_epoch is not None else None),
        "supabase_authority": target["authority"],
        "supabase_generation": generation,
        "supabase_observed_at": observed.astimezone(timezone.utc).isoformat(),
        "supabase_scope_sha256": hashlib.sha256(scope.encode("utf-8")).hexdigest(),
        "supabase_publication_sha256": publication_digest(target.get("publication_sha256")),
        "equal": equal,
        "tables": summary,
    }


def activation_sql(receipt):
    publication = publication_digest(receipt.get("supabase_publication_sha256"))
    archive = receipt.get("version_archive_sha256")
    if not isinstance(archive, str) or not re.fullmatch("[0-9a-f]{64}", archive):
        raise ValueError("A verified version archive is required.")
    epoch = receipt["convex_epoch"]
    generation = receipt["supabase_generation"]
    digest = receipt["supabase_scope_sha256"]
    if (receipt["mode"] != "fenced" or receipt["equal"] is not True
            or type(epoch) is not int or not 1 <= epoch <= 2**53 - 1
            or type(generation) is not int or not 0 <= generation < (1 << 63)-1
            or not re.fullmatch("[0-9a-f]{64}", digest)):
        raise ValueError("Activation requires a matching closed epoch, scope and authority generation.")
    snapshot = Path(__file__).with_suffix(".sql").read_text().strip().removesuffix(";")
    return f"""begin isolation level read committed;
set local lock_timeout = '5s';
set local statement_timeout = '30s';
-- Take locks in the order used by the Supabase review writers.
select backend from public.review_write_authority where singleton for update;
lock table public.papers, public.papers_external_reviews, public.readiness_metrics,
  public.rigor_events, public.paper_versions, paper_version_ops.bump_receipts,
  paper_version_ops.source_snapshots in share mode;
do $review_cutover$
declare
  actual text;
  actual_publication text;
  actual_archive text;
  previous_backend text;
  previous_generation bigint;
  next_generation bigint;
  writer record;
  target_table regclass;
begin
  select backend, generation into previous_backend, previous_generation
    from public.review_write_authority where singleton;
  if previous_backend is distinct from 'convex' then
    raise exception 'Supabase review writer is not closed';
  end if;
  if previous_generation is distinct from {generation} then
    raise exception 'Supabase review authority generation changed';
  end if;
  -- Check the review and version writers, including the version date parser.
  -- Pin their bodies and configuration before changing execution context.
  for writer in select * from (values
      ('public.post_review_verdict(text,text,text,date,text,double precision,double precision,text,text)',
       'cffb10a308379da3cd07863b13ec2c93a595f3c2417fba680a2f4768d80b743f'),
      ('public.record_review_wave(jsonb,boolean)',
       'ba9f108911cc075d16e37a42790c3d0d7ca60870375daca3cb8facf9131a4289'),
      ('public.seed_external_reviews(jsonb,boolean)',
       '9e3c20491a7b2e419a8b8ac58b499139e46c3323fb9c72cf9db1aa781f0093e8'),
      ('public.record_rigor_event(jsonb,boolean,double precision)',
       'c3136b6580cfba325a7e583649e335e4a2081447184e35d3df5bcef74ff3f393'),
      ('public.bump_working_paper_version(jsonb)',
       'ef787328bd31f312d2105a231e4ba710892bc3ead8fc5921d80f3863ca1b4874'),
      ('paper_version_ops.stamp(text)',
       '2ae6a6a343c74045305102b68442fd72478e73aa131f93fecf1ea534aebcddc1')
    ) as expected(signature, body_hash)
  loop
    if not exists (
      select 1 from pg_proc p
      where p.oid = to_regprocedure(writer.signature)
        and p.proowner = 'postgres'::regrole
        and p.prolang = (select oid from pg_language where lanname = 'plpgsql')
        and p.proconfig = case when writer.signature = 'paper_version_ops.stamp(text)'
          then array['search_path=""','TimeZone=UTC','DateStyle=ISO, MDY']
          else array['search_path=""'] end
        and encode(sha256(convert_to(p.prosrc, 'UTF8')), 'hex') = writer.body_hash
        and has_function_privilege('service_role', p.oid, 'EXECUTE')
        and not has_function_privilege('anon', p.oid, 'EXECUTE')
        and not has_function_privilege('authenticated', p.oid, 'EXECUTE')
        and not exists (
          select 1 from aclexplode(coalesce(p.proacl, acldefault('f',p.proowner))) acl
          where acl.grantee not in (p.proowner,'service_role'::regrole)
             or (acl.grantee = 'service_role'::regrole and acl.is_grantable)
        )
    ) then
      raise exception 'Supabase review writer entry points are not staged with the required permissions or definitions';
    end if;
  end loop;
  -- Do not silently re-enable a disabled version publisher on first switch.
  if not (select prosecdef from pg_proc
          where oid = 'public.bump_working_paper_version(jsonb)'::regprocedure)
     and not (
       has_schema_privilege('service_role','paper_version_ops','USAGE')
       and has_column_privilege('service_role','public.papers','site_pdf_path','UPDATE')
       and has_table_privilege('service_role','public.paper_versions','INSERT')
       and has_table_privilege('service_role','paper_version_ops.bump_receipts','INSERT')
     ) then
    raise exception 'Existing version publication grants missing';
  end if;
  if has_table_privilege('service_role','public.rigor_events','INSERT, UPDATE, DELETE, TRUNCATE') then
    raise exception 'Supabase review writer entry points are not staged with the required permissions';
  end if;
  select encode(sha256(convert_to(target.scope, 'UTF8')), 'hex'), target.publication_sha256,
         target.version_archive->>'sha256'
    into strict actual, actual_publication, actual_archive
  from (
{snapshot}
  ) as target;
  if actual_archive is distinct from '{archive}' then
    raise exception 'Private version archive changed after parity verification';
  end if;
  if actual is distinct from '{digest}' then
    raise exception 'Supabase review scope changed after parity verification';
  end if;
  if actual_publication is distinct from '{publication}' then
    raise exception 'Supabase publication data changed after parity verification';
  end if;
  -- Preserve service reads. Disable table writes, including changes to
  -- paper identities and caps, in the same transaction as activation.
  alter function public.post_review_verdict(text,text,text,date,text,double precision,double precision,text,text)
    security definer;
  alter function public.record_review_wave(jsonb,boolean) security definer;
  alter function public.seed_external_reviews(jsonb,boolean) security definer;
  alter function public.record_rigor_event(jsonb,boolean,double precision) security definer;
  alter function public.bump_working_paper_version(jsonb) security definer;
  revoke insert,update,delete,truncate,references,trigger
    on public.papers, public.papers_external_reviews, public.readiness_metrics, public.rigor_events,
       public.paper_versions, paper_version_ops.bump_receipts from service_role;
  if current_setting('server_version_num')::int >= 170000 then
    execute 'revoke maintain on public.papers, public.papers_external_reviews, public.readiness_metrics, public.rigor_events, public.paper_versions, paper_version_ops.bump_receipts from service_role';
  end if;
  revoke update(singleton) on public.review_write_authority from service_role;
  foreach target_table in array array['public.papers'::regclass,'public.papers_external_reviews'::regclass,
      'public.readiness_metrics'::regclass,'public.rigor_events'::regclass,'public.review_write_authority'::regclass,
      'public.paper_versions'::regclass,'paper_version_ops.bump_receipts'::regclass]
  loop
    if current_setting('server_version_num')::int >= 170000 then
      if has_table_privilege('service_role',target_table,'MAINTAIN') then
        raise exception 'Residual MAINTAIN on %',target_table;
      end if;
    end if;
    if has_table_privilege('service_role',target_table,'DELETE, TRUNCATE, TRIGGER')
       or has_any_column_privilege('service_role',target_table,'INSERT, UPDATE, REFERENCES') then
      raise exception 'Residual direct review writer privileges on %',target_table;
    end if;
  end loop;
  update public.review_write_authority set backend = 'supabase'
    where singleton and backend = 'convex' and generation = {generation}
    returning generation into next_generation;
  if next_generation is distinct from {generation + 1} then
    raise exception 'Review authority did not advance';
  end if;
end
$review_cutover$;
select backend, generation, {epoch} as verified_convex_epoch, '{digest}' as verified_scope_sha256
  from public.review_write_authority where singleton;
commit;
"""


def prepare_activation(receipt, target, epoch):
    """Require a fresh read at the serving deployment before producing operator SQL."""
    transaction = activation_sql(receipt)
    if reader.ENDPOINT != f"https://{DEPLOYMENT}.convex.cloud/api/function":
        raise ValueError("Unexpected serving deployment.")
    fresh = reader.call("reviewWriteAuthority:snapshot", {"expectedEpoch": epoch})
    if compare(fresh, target, epoch) != receipt:
        raise ValueError("The live closed source no longer matches the target.")
    return transaction


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("convex", type=Path)
    parser.add_argument("supabase", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--expected-epoch", type=int)
    mode.add_argument("--preflight", action="store_true")
    parser.add_argument("--activation-sql", type=Path, help="prepare the guarded operator transaction")
    args = parser.parse_args()
    try:
        if args.expected_epoch is not None and args.expected_epoch < 1:
            raise ValueError("A closed Convex fence has a positive epoch.")
        convex, supabase = args.convex.read_bytes(), args.supabase.read_bytes()
        target = json.loads(supabase)
        if not isinstance(target, list) or len(target) != 1:
            raise ValueError("The Supabase query must return exactly one snapshot row.")
        receipt = compare(json.loads(convex), target[0], args.expected_epoch)
        if args.activation_sql:
            transaction = prepare_activation(receipt, target[0], args.expected_epoch)
            receipt["confirmed_serving_deployment"] = DEPLOYMENT
            with args.activation_sql.open("x", encoding="utf-8") as output:
                output.write(transaction)
    except (ValueError, OSError):
        # JSON parser and file-system failures may include private values or paths.
        parser.exit(2, "Could not verify the review snapshots. Check schema, authority, epoch and inputs.\n")
    receipt["convex_sha256"] = hashlib.sha256(convex).hexdigest()
    receipt["supabase_sha256"] = hashlib.sha256(supabase).hexdigest()
    print(json.dumps(receipt, sort_keys=True))
    return 0 if receipt["equal"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
