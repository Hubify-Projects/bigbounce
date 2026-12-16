"""Exercise the normal verdict shell entry point on disposable PostgREST and PostgreSQL."""
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import select
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
PG = Path(os.environ.get('POSTGRES_BIN', ''))
REST = os.environ.get('POSTGREST', 'postgrest')
MIGRATIONS = ROOT / 'supabase/migrations'
BASELINE = (MIGRATIONS / '20261130000000_init.sql').read_text()

sys.path.insert(0, str(ROOT / 'tools'))
from verify_review_cutover import activation_sql, compare, FIELDS, prepare_activation, reader
from unittest.mock import patch


def available_port():
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        return listener.getsockname()[1]


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=')


def token(secret, role):
    message = b'.'.join((b64(b'{"alg":"HS256","typ":"JWT"}'),
                         b64(json.dumps({'role': role}).encode())))
    return b'.'.join((message, b64(hmac.new(secret.encode(), message, hashlib.sha256).digest()))).decode()


def pg_schema(table):
    start = BASELINE.index(f'create table {table} (')
    return BASELINE[start:BASELINE.index('\ncreate index ', start)]


def guarded_activation(sql, connection, check_import):
    versions = [{"_id": "historical", "paperSlug": "p5", "_creationTime": 1, "version": "old"}]
    payload = json.dumps(versions)
    seed = ("insert into paper_version_ops.source_snapshots(sha256,source_deployment,row_count,payload)"
            f" values ('{hashlib.sha256(payload.encode()).hexdigest()}','brilliant-panther-471',1,'{payload}');")
    sql(seed)
    snapshot_query = (ROOT/'tools/verify_review_cutover.sql').read_text().strip().removesuffix(';')
    snapshot = json.loads(sql(f"select row_to_json(target) from ({snapshot_query}) target;"))
    source = {"schema": "bigbounce/review-cutover/v1", "fence": {"state": "fenced", "epoch": 1}}
    for (table, columns), rows in zip(FIELDS.items(), json.loads(snapshot['scope']), strict=True):
        source[table] = [
            {field: struct.unpack(">d", bytes.fromhex(row[column]))[0] if kind and row[column] is not None
             else row[column] for column, field, kind in columns}
            for row in rows
        ]
    source["versions"] = [{**versions[0], "_creationTime": 1.0}]
    for bad in ([], versions * 2, [{**versions[0], "paperSlug": "paper-5"}],
                [{**versions[0], "_creationTime": True}], [{**versions[0], "version": "rewritten"}]):
        try:
            compare(dict(source, versions=bad), snapshot, 1)
        except ValueError:
            pass
        else:
            raise AssertionError("Allowed incomplete or altered source history")
    receipt = compare(source, snapshot, 1)
    transaction = activation_sql(receipt)
    def with_epoch(value):
        return {**source, "fence": {"state": "fenced", "epoch": value}}

    epoch = 1797120519161
    wire = with_epoch(float(epoch))
    verified = compare(wire, snapshot, epoch)
    assert type(verified["convex_epoch"]) is int
    with patch.object(reader, "call", return_value=wire):
        assert prepare_activation(verified, snapshot, epoch) == activation_sql(verified)
    for value, expected in ((True, 1), ("1", 1), (1.5, 1), (1.0, True), (1.0, 1.0),
                            (0, 0), (2**53, 2**53), (float("nan"), 1), (float("inf"), 1)):
        try:
            compare(with_epoch(value), snapshot, expected)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid fence epoch accepted")

    assert sql("set timezone='America/Los_Angeles'; set datestyle='SQL, DMY'; set extra_float_digits=0;"
               f"select publication_sha256 from ({snapshot_query}) target;") == receipt["supabase_publication_sha256"]
    for bad in (None, 42, "0" * 63, "0" * 63 + "'"):
        for verify, args in (
            (compare, (source, dict(snapshot, publication_sha256=bad), 1)),
            (activation_sql, (dict(receipt, supabase_publication_sha256=bad),)),
        ):
            try:
                verify(*args)
            except ValueError as error:
                assert "publication digest" in str(error)
            else:
                raise AssertionError("Allowed malformed publication digest")

    with patch.object(reader, "call", return_value=source) as fetch:
        assert prepare_activation(receipt, snapshot, 1) == transaction
        fetch.assert_called_once_with("reviewWriteAuthority:snapshot", {"expectedEpoch": 1})
        with patch.object(reader, "ENDPOINT", "https://wrong.example/api/function"):
            try:
                prepare_activation(receipt, snapshot, 1)
            except ValueError as error:
                assert "deployment" in str(error)
            else:
                raise AssertionError("Allowed a different deployment")
            assert fetch.call_count == 1
        try:
            prepare_activation({**receipt, "supabase_generation": 2}, snapshot, 1)
        except ValueError:
            pass
        else:
            raise AssertionError("Allowed mismatched target generation")
        for changed in (
            {**source, "fence": {"state": "fenced", "epoch": 3}},
            {**source, "fence": {"state": "open", "epoch": 1}},
            {**source, "caps": [{**row, "readinessCap": 99} for row in source["caps"]]},
        ):
            fetch.return_value = changed
            try:
                prepare_activation(receipt, snapshot, 1)
            except ValueError:
                pass
            else:
                raise AssertionError("Allowed stale source state")

    with subprocess.Popen(connection, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as editor:
        editor.stdin.write("begin; update rigor_events set description='Concurrent correction'; select 'held';\n")
        editor.stdin.flush()
        assert select.select([editor.stdout], [], [], 4)[0]
        assert editor.stdout.readline().strip() == 'held'
        with ThreadPoolExecutor(max_workers=1) as workers:
            activation = workers.submit(sql, transaction)
            try:
                until = time.monotonic() + 4
                while not sql("select exists(select from pg_stat_activity "
                              "where wait_event_type='Lock' and query like 'lock table public.papers,%');") == 't':
                    assert time.monotonic() < until
                    time.sleep(.03)
            finally:
                editor.stdin.write("commit;\n")
                editor.stdin.flush()
                editor.stdin.close()
            try:
                activation.result(timeout=8)
            except RuntimeError as error:
                assert 'scope changed after parity' in str(error)
            else:
                raise AssertionError("Activation accepted a concurrent scope change.")
        editor.wait(timeout=4)
    assert sql("select backend from review_write_authority where singleton;") == 'convex'
    sql("update rigor_events set description='Operator adjudication';")
    sql("revoke execute on function record_rigor_event(jsonb,boolean,double precision) from service_role;")
    try:
        sql(transaction)
    except RuntimeError as error:
        assert 'writer entry points are not staged' in str(error)
    else:
        raise AssertionError("Activation accepted a missing writer grant.")
    assert sql("select backend from review_write_authority where singleton;") == 'convex'
    sql("grant execute on function record_rigor_event(jsonb,boolean,double precision) to service_role;")
    def rejected(statement, reason):
        try:
            sql(statement)
        except RuntimeError as error:
            assert reason in str(error), str(error)
        else:
            raise AssertionError(f"Expected refusal for {reason}")

    sql("delete from paper_version_ops.source_snapshots;")
    rejected(transaction, 'Private version archive changed')
    sql(seed)
    sql("update papers set site_pdf_path='replaced.pdf' where slug='paper-2';")
    rejected(transaction, 'publication data changed')
    sql("update papers set site_pdf_path='pdf' where slug='paper-2';")
    sql("""insert into paper_versions
        (paper_slug,version,datestamp,tex_commit,pdf_md5,pdf_pages,pdf_size_bytes,changelog,created_at)
        values ('paper-2','publication-drift','2026-12-12','fixture','fixture',1,10,'fixture',42);""")
    rejected(transaction, 'publication data changed')
    revised = json.loads(sql(f"select row_to_json(target) from ({snapshot_query}) target;"))
    with_version = activation_sql(compare(source, revised, 1))
    sql("""insert into paper_version_ops.bump_receipts(paper_slug,version,version_id,request)
        select paper_slug,version,id,'{}'::jsonb from paper_versions where version='publication-drift';""")
    rejected(with_version, 'publication data changed')
    sql("delete from paper_version_ops.bump_receipts where version='publication-drift';"
        "delete from paper_versions where version='publication-drift';")
    assert sql("select backend from review_write_authority where singleton;") == 'convex'

    wave = 'public.record_review_wave(jsonb,boolean)'
    sql('create role fixture_cap_editor;')
    sql(f'grant execute on function {wave} to fixture_cap_editor;')
    rejected(transaction, 'writer entry points are not staged')
    sql(f'revoke execute on function {wave} from fixture_cap_editor;')
    sql(f'alter function {wave} set search_path=public;')
    rejected(transaction, 'writer entry points are not staged')
    sql(f"alter function {wave} set search_path='';")
    if int(sql('show server_version_num;')) >= 170000:
        sql("grant maintain on public.papers to service_role;")
    sql("grant update(readiness_cap) on public.papers to fixture_cap_editor;"
        "grant fixture_cap_editor to service_role;")
    rejected(transaction, 'Residual direct review writer privileges')
    assert sql("select backend, generation from review_write_authority;") == 'convex|0'
    assert sql(f"select prosecdef from pg_proc where oid='{wave}'::regprocedure;") == 'f'
    sql("revoke fixture_cap_editor from service_role;")
    assert sql("select has_table_privilege('service_role','public.papers','UPDATE');") == 't'

    def check_version_writer():
        request = json.dumps(dict(paperSlug="paper-2", version="fixture-release", datestamp="2026-12-12",
            texCommit="fixture", pdfMd5="fixture", pdfPages=1, pdfSizeBytes=10, changelog="fixture",
            expectedParentId=None, sitePdfPath="/papers/fixture.pdf"))
        # Exercise the staged function, including the row lock, replay and PDF pointer.
        call = f"select public.bump_working_paper_version('{request}'::jsonb);"
        result = sql("begin; set local role service_role;" + call + call +
                     "select site_pdf_path from public.papers where slug='paper-2'; rollback;").splitlines()
        assert result[0].startswith('sql-paper-version:') and result[0] == result[1]
        assert result[2] == '/papers/fixture.pdf'

    check_version_writer()
    sql("revoke insert on paper_version_ops.bump_receipts from service_role;")
    rejected(transaction, 'Existing version publication grants missing')
    sql("grant insert on paper_version_ops.bump_receipts to service_role;")
    sql("alter function paper_version_ops.stamp(text) set timezone='America/Los_Angeles';")
    rejected(transaction, 'writer entry points are not staged')
    sql("alter function paper_version_ops.stamp(text) set timezone='UTC';")
    sql("grant update(version) on public.paper_versions to fixture_cap_editor;"
        "grant fixture_cap_editor to service_role;")
    rejected(transaction, 'Residual direct review writer privileges')
    assert sql("select prosecdef from pg_proc where oid="
               "'public.bump_working_paper_version(jsonb)'::regprocedure;") == 'f'
    sql("revoke fixture_cap_editor from service_role;")

    def check_direct_denials():
        check_version_writer()
        for table in ('public.paper_versions', 'paper_version_ops.bump_receipts'):
            assert sql(f"select has_any_column_privilege('service_role','{table}','INSERT, UPDATE');") == 'f'
        for command in (
            'update public.papers set readiness_cap=readiness_cap',
            'update public.papers set slug=slug',
            'update public.papers set site_pdf_path=site_pdf_path',
            'update public.paper_versions set version=version',
            'delete from public.paper_versions',
            'delete from paper_version_ops.bump_receipts',
            'update public.review_write_authority set singleton=singleton',
            'delete from public.papers_external_reviews',
            'delete from public.readiness_metrics',
            'delete from public.rigor_events',
        ):
            rejected(f'begin; set local role service_role; {command} where false; rollback;', 'permission denied')
        sql('set role service_role; select readiness_cap from public.papers limit 1;')

    assert sql(transaction).splitlines() == ['convex', f"supabase|1|1|{receipt['supabase_scope_sha256']}"]
    check_direct_denials()
    check_import(False)
    check_import(False, tables="activity_feed,paper_versions")
    try:
        sql(transaction)
    except RuntimeError as error:
        assert 'writer is not closed' in str(error)
    else:
        raise AssertionError("Activation accepted a stale authority.")
    assert sql("update review_write_authority set backend='convex' returning generation;") == '2'
    assert sql("update review_write_authority set backend='convex' returning generation;") == '2'
    try:
        sql(transaction)
    except RuntimeError as error:
        assert 'generation changed' in str(error)
    else:
        raise AssertionError("Activation replayed a file prepared before rollback.")
    check_direct_denials()
    check_import(False)
    check_import(False, tables="activity_feed,paper_versions")
    fresh = json.loads(sql(f"select row_to_json(target) from ({snapshot_query}) target;"))
    source['fence']['epoch'] = 3
    after_rollback = compare(source, fresh, 3)
    assert after_rollback['supabase_scope_sha256'] == receipt['supabase_scope_sha256']
    # An installation that already removed the PDF grant must never gain it.
    sql('revoke update(site_pdf_path) on public.papers from service_role;')
    rehearsal = activation_sql(after_rollback).rstrip().removesuffix('commit;')
    assert sql(rehearsal + "select has_any_column_privilege('service_role',"
               "'public.papers','UPDATE'); rollback;").splitlines()[-1] == 'f'
    sql('grant update(site_pdf_path) on public.papers to service_role;')
    assert sql(activation_sql(after_rollback)).splitlines() == [
        'convex', f"supabase|3|3|{receipt['supabase_scope_sha256']}"
    ]
    check_direct_denials()
    return fresh


def main():
    db_port, rest_port = available_port(), available_port()
    secret = secrets.token_hex(32)
    with tempfile.TemporaryDirectory(dir=ROOT, prefix='verdict-fixture-') as folder:
        temp = Path(folder)
        data = temp / 'db'
        raw = temp / 'raw-review.txt'
        raw.write_text('VERDICT: ACCEPT\nDisposable review evidence\n')

        def pg(cmd, *args, **kwargs):
            return subprocess.run([str(PG / cmd), *args], text=True, capture_output=True, **kwargs)

        def sql(query):
            result = pg('psql', '-h', '127.0.0.1', '-p', str(db_port), '-U', 'postgres', '-XqAtv',
                        'ON_ERROR_STOP=1', input=query, timeout=15)
            if result.returncode:
                raise RuntimeError(result.stderr)
            return result.stdout.strip()

        pg('initdb', '-D', data, '-A', 'trust', '-U', 'postgres', '--no-locale', '--encoding=UTF8', check=True)
        pg('pg_ctl', '-D', data, '-o', f"-p {db_port} -h 127.0.0.1 -k ''",
           '-l', temp / 'pg.log', '-w', 'start', check=True)
        server = None
        try:
            sql('create role anon; create role authenticated; create role service_role bypassrls;'
                'create role authenticator login noinherit; grant anon, authenticated, service_role to authenticator;'
                + '\n'.join(pg_schema(t) for t in ('papers', 'papers_external_reviews', 'readiness_metrics', 'rigor_events', 'paper_versions')))
            sql((MIGRATIONS / '20261204220000_stage_paper_version_bump.sql').read_text())
            sql((MIGRATIONS / '20261213001956_private_paper_version_source_snapshots.sql').read_text())
            sql((MIGRATIONS / '20261206013035_review_source_creation_time.sql').read_text())
            sql((MIGRATIONS / '20261206015730_stage_review_verdict_writer.sql').read_text())
            sql((MIGRATIONS / '20261206015731_stage_review_wave_writer.sql').read_text())
            sql((MIGRATIONS / '20261206015733_stage_bulk_review_writer.sql').read_text())
            sql('grant select,insert,update,delete,truncate on public.rigor_events to service_role;')
            sql((MIGRATIONS / '20261211115300_stage_rigor_event_writer.sql').read_text())
            sql((MIGRATIONS / '20261211124012_stage_review_authority_generation.sql').read_text())
            sql((MIGRATIONS / '20261216083200_fence_review_requests.sql').read_text())
            sql((MIGRATIONS / '20261216083300_probe_review_transport.sql').read_text())
            for privilege in ('INSERT', 'UPDATE', 'DELETE', 'TRUNCATE'):
                assert sql(f"select has_table_privilege('service_role','public.rigor_events','{privilege}');") == 'f'
            assert sql("select has_column_privilege('service_role','public.review_write_authority','backend','UPDATE');")=='f'
            assert sql("select has_column_privilege('service_role','public.review_write_authority','generation','UPDATE');")=='f'
            sql("""grant select, insert, update on public.papers, public.papers_external_reviews,
                  public.readiness_metrics to service_role;
                grant usage, select on all sequences in schema public to service_role;
                insert into papers (slug, number, title, short_title, target_journal, status,
                                    tex_path, site_pdf_path, focus_areas)
                values ('paper-4','P4','Fixture','Fixture','MNRAS','active-drive-to-100','tex','pdf','[]'),
                       ('paper-2','P2','Other','Other','PRD','active-drive-to-100','tex','pdf','[]');
                insert into papers_external_reviews (paper_slug,source,reviewer_label,received_at,blocker_count,
                  major_count,minor_count,recommendation,source_created_at_ms,paper_version_reviewed)
                values ('paper-4','internal-stage3','Baseline-Gemini','December 4, 2026',0,0,0,'major-revisions',100.25,'fixture-old'),
                       ('paper-4','colleague-private','Private Reviewer','December 4, 2026',0,0,0,'reject',4102444800000.5,null);
                insert into rigor_events (convex_id, label, date_iso, description, source, created_at)
                values ('legacy-event','Integrity gate','2026-06-26','Operator adjudication','Fixture source',100);
                insert into readiness_metrics (paper_slug,paper_id,wave_label,date_iso,seq,genuinely_new_count,
                  clean_wave_streak,open_compute_count,open_venue_count,verdicts,created_at)
                values ('paper-4','P4','Rich','2026-12-04',1,5,7,2,9,'[{"reviewer":"legacy"}]',1);
                update papers set convex_id = 'paper-fixture-' || id;
                update papers_external_reviews set convex_id = 'review-fixture-' || id;
                update readiness_metrics set convex_id = 'wave-fixture-' || id;
            """)
            # Reproduce the hosted table grants before restricting both browser roles.
            sql('grant select, delete, truncate, references, trigger on papers, readiness_metrics '
                'to anon, authenticated; grant insert, update on papers, readiness_metrics to authenticated;')
            maintain = int(sql("show server_version_num;")) >= 170000
            if maintain:
                sql("grant maintain on papers, readiness_metrics to anon, authenticated;")
                assert sql("select has_table_privilege('anon','papers','maintain');") == 't'
            restriction = (MIGRATIONS / '20261212154900_restrict_review_reader_grants.sql').read_text()
            for _ in range(2):
                sql(restriction)
                if maintain:
                    assert sql("""select bool_and(not has_table_privilege(r,t,'maintain'))
                        from unnest(array['anon','authenticated']) r
                        cross join unnest(array['public.papers','public.readiness_metrics']) t;""") == 't'
                assert sql("""select bool_and(
                    has_table_privilege(r,t,'select')
                    and not has_table_privilege(r,t,'delete,truncate,trigger')
                    and not has_any_column_privilege(r,t,'insert,update,references'))
                    from unnest(array['anon','authenticated']) r
                    cross join unnest(array['public.papers','public.readiness_metrics']) t;""") == 't'
            try:
                sql('begin; create role fixture_writer; grant update(title) on papers to fixture_writer; '
                    'grant fixture_writer to anon; ' + restriction + ' rollback;')
            except RuntimeError as error:
                assert 'Unexpected residual grant for anon' in str(error)
            else:
                raise AssertionError('Missed inherited column grant')
            if maintain:
                try:
                    sql('begin; create role fixture_maintainer; grant maintain on readiness_metrics '
                        'to fixture_maintainer; grant fixture_maintainer to authenticated; '
                        + restriction + ' rollback;')
                except RuntimeError as error:
                    assert 'Unexpected residual grant for authenticated' in str(error) and 'MAINTAIN' in str(error)
                else:
                    raise AssertionError('Missed inherited maintenance grant')
            archive = (MIGRATIONS / '20261212170300_restrict_archive_reader_grants.sql').read_text()
            sql("grant all on paper_versions to authenticated, service_role; "
                "grant select,delete,truncate,references,trigger on paper_versions to anon; "
                "grant select,references,trigger on rigor_events to anon,authenticated;")
            if maintain:
                sql("grant maintain on paper_versions, rigor_events to anon, authenticated;")
            for _ in range(2):
                sql(archive)
                for target in ['paper_versions', 'rigor_events']:
                    for role in ['anon', 'authenticated']:
                        forbidden = 'delete,truncate,trigger' + (',maintain' if maintain else '')
                        assert sql(f"""select has_table_privilege('{role}','{target}','select')
                            and not has_table_privilege('{role}','{target}','{forbidden}')
                            and not has_any_column_privilege('{role}','{target}','insert,update,references')""") == 't'
                assert sql("select has_table_privilege('service_role','paper_versions','update')") == 't'
                assert sql("select has_table_privilege('service_role','rigor_events','update')") == 'f'
            try:
                sql('begin; create role history_editor; grant update(version) on paper_versions '
                    'to history_editor; grant history_editor to authenticated; ' + archive + ' rollback;')
            except RuntimeError as error:
                assert 'Unexpected residual grant for authenticated' in str(error)
            else:
                raise AssertionError('Missed inherited archive column grant')
            sql("create table activity_feed(convex_id text primary key, label text not null);"
                "grant select, insert, update on activity_feed to service_role;")
            log = (temp / 'rest.log').open('w')
            server = subprocess.Popen([REST], stdout=log, stderr=log, env={
                **os.environ, 'PGRST_DB_URI': f'postgresql://authenticator@127.0.0.1:{db_port}/postgres',
                'PGRST_DB_ANON_ROLE': 'anon', 'PGRST_DB_SCHEMAS': 'public',
                'PGRST_JWT_SECRET': secret, 'PGRST_SERVER_PORT': str(rest_port),
                'PGRST_SERVER_HOST': '127.0.0.1'})
            for _ in range(75):
                try:
                    with urlopen(f'http://127.0.0.1:{rest_port}/', timeout=1):
                        break
                except URLError:
                    assert server.poll() is None, (temp / 'rest.log').read_text()
                    time.sleep(.1)
            else:
                raise RuntimeError('PostgREST did not become ready.')

            # An earlier alphabetic table must stay untouched on mixed import refusal.
            importer = temp / 'import.mjs'
            shutil.copyfile(ROOT / 'site/scripts/supabase/import.mjs', importer)
            (temp / 'snapshot').mkdir()
            for table in ('papers', 'readiness_metrics', 'paper_versions'):
                (temp / 'snapshot' / f'{table}.json').write_text('[]')

            sentinel = temp / 'snapshot/activity_feed.json'
            sentinel.write_text('[{"_id":"canary","label":"fixture"}]')

            def check_import(initial, role='service_role', tables='activity_feed,papers, readiness_metrics', failure='authority'):
                env = {**os.environ, 'SUPABASE_REST_URL': f'http://127.0.0.1:{rest_port}',
                       'SUPABASE_SERVICE_ROLE_KEY': token(secret, role),
                       'IMPORT_ONLY': tables}
                result = subprocess.run(['node', importer], env=env, text=True, capture_output=True, timeout=8)
                if initial:
                    assert result.returncode == 0 and 'activity_feed: 1' in result.stdout, result.stderr
                    assert sql('select label from activity_feed;') == 'fixture'
                    sql('truncate activity_feed;')
                else:
                    assert result.returncode != 0 and failure in result.stderr, result.stderr
                    assert sql('select count(*) from activity_feed;') == '0'

            check_import(True)
            check_import(True, tables='activity_feed,paper_versions')
            # A Git-only release can exist even while the review generation
            # is zero. An old snapshot must not rewind its PDF or write the sentinel.
            sql("""insert into paper_versions
                (paper_slug,version,datestamp,tex_commit,pdf_md5,pdf_pages,pdf_size_bytes,changelog,created_at)
                values ('paper-2','git-only','2026-12-12','fixture','fixture',1,10,'fixture',42);""")
            check_import(False, tables='activity_feed,papers', failure='native paper versions')
            check_import(True, tables='activity_feed')
            sql("delete from paper_versions where version='git-only';")
            check_import(False, 'anon')
            sentinel.write_text('[{"_id":"invalid"}]')
            check_import(False, tables='activity_feed', failure='activity_feed [0]: 400')
            sentinel.write_text('[{"_id":"canary","label":"fixture"}]')

            class Proxy(BaseHTTPRequestHandler):
                def log_message(self, *args):
                    pass

                def do_POST(self):
                    assert self.path in {'/rest/v1/rpc/post_review_verdict', '/rest/v1/rpc/record_review_wave',
                                         '/rest/v1/rpc/seed_external_reviews', '/rest/v1/rpc/record_rigor_event',
                                         '/rest/v1/rpc/check_review_transport'}
                    req = Request(f'http://127.0.0.1:{rest_port}'+self.path.removeprefix('/rest/v1'),
                                  data=self.rfile.read(int(self.headers['Content-Length'])),
                                  headers={k:self.headers[k] for k in ('Authorization','content-type','X-Review-Generation')})
                    if getattr(self.server, 'strip_generation', False):
                        req.remove_header('X-review-generation')
                    try:
                        response = urlopen(req, timeout=10)
                    except HTTPError as error:
                        response = error
                    with response:
                        result = response.read()
                        self.send_response(response.code)
                        self.send_header('Content-Type','application/json')
                        self.end_headers()
                        self.wfile.write(result)

            with ThreadingHTTPServer(('127.0.0.1',0), Proxy) as proxy:
                thread = threading.Thread(target=proxy.serve_forever,daemon=True)
                thread.start()
                def request(command, role='service_role', body=None, generation='3'):
                    env={**os.environ,'BIGBOUNCE_REVIEW_GENERATION':generation,'SUPABASE_URL':f'http://127.0.0.1:{proxy.server_port}',
                         'SUPABASE_SERVICE_ROLE_KEY':token(secret,role),'BIGBOUNCE_REVIEW_WRITE_SOURCE':'supabase'}
                    return subprocess.run(command, env=env,input=body,text=True,capture_output=True,timeout=15)

                def run(paper='P4',label='Rich-Grok',decision='accept',role='service_role', ok=True):
                    result=request([ROOT/'tools/post_verdict.sh',paper,label,decision,'0','1',raw],role)
                    if ok:
                        assert result.returncode==0,result.stderr
                        return json.loads(result.stdout)
                    assert result.returncode!=0

                try:
                    probe = [sys.executable, ROOT/'tools/check_review_transport.py']
                    result = request(probe)
                    assert result.returncode == 0, result.stderr
                    assert json.loads(result.stdout)==dict(direct=True,queued=True,mismatch_rejected=True)
                    for role in ('anon','authenticated'):
                        denied = request(probe, role)
                        assert denied.returncode and 'HTTP' in denied.stderr
                    proxy.strip_generation = True
                    try:
                        missing = request(probe)
                        assert missing.returncode and 'missing or altered' in missing.stderr
                    finally:
                        proxy.strip_generation = False
                    event_command = [sys.executable, ROOT/'tools/post_rigor_event.py']
                    event_args = {'label':'Fixture event','dateISO':'2026-12-11',
                                  'description':'Initial evidence','source':'Fixture source'}
                    def event_request(changes=None, role='service_role', expected_clock=None):
                        return request(event_command, role,
                                       json.dumps({'args':{**event_args, **(changes or {})},
                                                   'expectedClockMs':expected_clock}))

                    assert event_request().returncode != 0
                    before='select count(*) from papers_external_reviews;'
                    assert sql(before)=='2'
                    run(ok=False)
                    assert sql(before)=='2'
                    baseline = guarded_activation(sql, [str(PG/'psql'), '-h', '127.0.0.1', '-p', str(db_port),
                                               '-U', 'postgres', '-XqAtv', 'ON_ERROR_STOP=1'], check_import)
                    for bad in ('', '03', '1', '5'):
                        rejected = request(event_command, body=json.dumps({'args':event_args}), generation=bad)
                        assert rejected.returncode != 0
                        assert ('HTTP' if bad in ('1','5') else 'BIGBOUNCE_REVIEW_GENERATION') in rejected.stderr, rejected.stderr
                    check_import(True, tables='activity_feed')
                    for role in ('anon','authenticated'):
                        run(role=role,ok=False)
                    assert sql(before)=='2'
                    for role in ('anon','authenticated'):
                        assert event_request(role=role).returncode != 0
                    assert event_request({'dateISO':'2026-02-30'}).returncode != 0
                    assert event_request({'label':17}).returncode != 0
                    with ThreadPoolExecutor(max_workers=2) as writers:
                        duplicate = [job.result() for job in [writers.submit(event_request) for _ in range(2)]]
                    assert all(response.returncode == 0 for response in duplicate)
                    attempts = [json.loads(response.stdout) for response in duplicate]
                    assert attempts[0]['event_id'] == attempts[1]['event_id']
                    assert sum(response['changed'] for response in attempts) == 1
                    event_id = attempts[0]['event_id']
                    # Capture once and retry through the real proxy with the original authority.
                    job = [sys.executable, ROOT/'tools/review_job.py']
                    path = temp/'saved-event.json'
                    capture = job + ['prepare', 'record_rigor_event', path]
                    payload = json.dumps({'p_event':event_args, 'p_insert_only':True})
                    saved = request(capture, body=payload)
                    assert saved.returncode == 0, saved.stderr
                    assert path.stat().st_mode & 0o077 == 0
                    assert request(capture, body=payload).returncode != 0
                    dispatch = job + ['deliver', path, saved.stdout.strip()]
                    assert 'Quarantine' in request(dispatch,generation='5').stderr
                    assert 'Quarantine' in request(dispatch[:-1]+['0'*64]).stderr
                    for _ in range(2):
                        retry = request(dispatch)
                        assert retry.returncode == 0, retry.stderr
                        assert json.loads(retry.stdout)['event_id'] == event_id
                        assert not json.loads(retry.stdout)['changed']
                    event_before = sql(f"select xmin::text || ':' || created_at::text from rigor_events where id={event_id};")
                    clock = attempts[0]['clock_ms']
                    assert attempts[1]['clock_ms'] == clock
                    assert json.loads(event_request().stdout) == {'event_id':event_id,'changed':False,'clock_ms':clock}
                    assert sql(f"select xmin::text || ':' || created_at::text from rigor_events where id={event_id};") == event_before
                    assert event_request({'description':'Missing correction clock'}).returncode != 0
                    revised = event_request({'description':'Corrected evidence'}, expected_clock=clock)
                    assert revised.returncode == 0, revised.stderr
                    revision = json.loads(revised.stdout)
                    assert revision['event_id'] == event_id and revision['changed'] and revision['clock_ms'] > clock
                    assert json.loads(event_request({'description':'Corrected evidence'}, expected_clock=clock).stdout) == {
                        **revision, 'changed':False}
                    assert event_request(expected_clock=clock).returncode != 0
                    assert event_request({'description':'Stale correction'}, expected_clock=clock).returncode != 0
                    assert event_request({'label':'Missing event'}, expected_clock=clock).returncode != 0
                    assert sql(f"select description from rigor_events where id={event_id};") == 'Corrected evidence'
                    first=run()
                    assert first['readiness_cap']==73 and not first['wave_changed']
                    assert sql("select clean_wave_streak from readiness_metrics where wave_label='Rich';")=='7'
                    def fingerprint():
                        return sql("select string_agg(id::text || ':' || xmin::text,',' order by id) from papers_external_reviews;")
                    stable=fingerprint()
                    assert run()==first and fingerprint()==stable
                    saved_verdict = temp/'saved-verdict.json'
                    original = sql(f'''select json_build_object('p_paper_slug',paper_slug,
                        'p_reviewer_label',reviewer_label,'p_received_at',received_at,
                        'p_review_date','2026-12-15','p_recommendation',recommendation,
                        'p_major_count',major_count,'p_minor_count',minor_count,
                        'p_notes',notes,'p_pdf_url',pdf_url) from papers_external_reviews
                        where id={first['review_id']};''')
                    captured = request(job+['prepare','post_review_verdict',saved_verdict],body=original)
                    assert captured.returncode==0, captured.stderr
                    replay = job+['deliver',saved_verdict,captured.stdout.strip()]
                    assert json.loads(request(replay).stdout)==first and fingerprint()==stable
                    update=run(decision='minor-revisions')
                    assert update['readiness_cap']==68 and update['review_id']==first['review_id']

                    updated = fingerprint()
                    stale = request(replay)
                    assert stale.returncode and 'HTTP' in stale.stderr and fingerprint()==updated
                    assert sql(f"select recommendation from papers_external_reviews where id={first['review_id']};")=='minor-revisions'
                    def delayed_rpc(operation, payload):
                        packet = temp/(operation+'.json')
                        saved = request(job+['prepare',operation,packet],body=json.dumps(payload))
                        assert saved.returncode == 0, saved.stderr
                        return request(job+['deliver',packet,saved.stdout.strip()])
                    prior_wave = sql("select to_jsonb(t) from readiness_metrics t where wave_label='Rich';")
                    late_wave = delayed_rpc('record_review_wave', {'p_wave':dict(
                        paperSlug='paper-4',waveLabel='Rich',dateISO='2026-12-01',seq=1,
                        genuinelyNewCount=0,cleanWaveStreak=0,openComputeCount=0,
                        openVenueCount=0,verdicts=[dict(reviewer='Old',channel='INT',verdict='reject')],note='obsolete')})
                    assert late_wave.returncode == 0, late_wave.stderr
                    assert not json.loads(late_wave.stdout)['changed']
                    assert sql("select to_jsonb(t) from readiness_metrics t where wave_label='Rich';")==prior_wave
                    old = json.loads(original)
                    replacement = delayed_rpc('seed_external_reviews',dict(p_replace_existing=True,
                        p_reviews=[dict(paperSlug='paper-4',reviewerLabel=old['p_reviewer_label'],
                        receivedAt=old['p_received_at'],source='internal-stage3',recommendation='accept',
                        blockerCount=0,majorCount=0,minorCount=1)]))
                    assert replacement.returncode and 'HTTP' in replacement.stderr and fingerprint()==updated
                    assert not json.loads(request(dispatch).stdout)['changed']
                    assert sql(f"select description from rigor_events where id={event_id};")=='Corrected evidence'
                    # Two concurrent submissions of the same identity create one row.
                    with ThreadPoolExecutor(max_workers=2) as pool:
                        pair=list(pool.map(lambda _:run(label='Race-ChatGPT'),range(2)))
                    assert pair[0]['review_id']==pair[1]['review_id']
                    assert sorted(x['wave_changed'] for x in pair)==[False,True]
                    pending=run(label='Pending-Gemini',decision='pending')
                    assert not pending['wave_changed']
                    assert sql("select count(*) from readiness_metrics where wave_label='Pending';")=='0'
                    run(paper='paper-unregistered',ok=False)

                    # Imported clocks can be ahead of wall time. P2 has no prior reviews.
                    high = float(sql("select max(source_created_at_ms) from papers_external_reviews;"))
                    run(paper='P2',label='Cross-paper-Gemini')
                    assert float(sql("select source_created_at_ms from papers_external_reviews where paper_slug='paper-2';")) == high + 1
                    # Fail after inserting a review and its cap, then prove rollback.
                    sql("""alter table readiness_metrics add constraint block_wave_fixture check(wave_label <> 'Rollback');
                           insert into papers_external_reviews (paper_slug,source,reviewer_label,received_at,
                             blocker_count,major_count,minor_count,recommendation,source_created_at_ms)
                           values ('paper-2','internal-stage3','Missing clock','fixture',0,0,0,'reject',null);""")
                    count=sql(before)
                    cap=sql("select readiness_cap from papers where slug='paper-4';")
                    run(label='Rollback-Gemini',ok=False)
                    assert sql(before)==count
                    assert sql("select readiness_cap from papers where slug='paper-4';")==cap
                    run(paper='P2',ok=False)
                    assert sql(before)==count

                    explicit = [ROOT/'tools/record_wave.sh','paper-4','Rich','2026-12-05',
                                '2','5','3','4','Grok:EXT:failed,Gemini:INT:minor-revisions','adjudicated fixture']
                    adjudicated = request(explicit)
                    assert adjudicated.returncode == 0, adjudicated.stderr
                    details = json.loads(adjudicated.stdout)
                    assert details['changed']
                    assert sql("select clean_wave_streak || ':' || open_venue_count from readiness_metrics where wave_label='Rich';") == '5:4'
                    assert sql("select verdicts->0->>'verdict' from readiness_metrics where wave_label='Rich';") == 'failed'
                    repeat = request(explicit)
                    assert repeat.returncode == 0 and json.loads(repeat.stdout) == {**details, 'changed': False}
                    assert request(explicit, 'anon').returncode != 0
                    assert request(explicit, 'authenticated').returncode != 0

                    ext, intr = temp/'ext.json', temp/'int.json'
                    ext.write_text(json.dumps([{'roundId':'Rich','dateISO':'2026-12-03',
                      'verdicts':{'P4':['ACCEPT','ACCEPT','ACCEPT']}},
                      {'roundId':'Backfill','dateISO':'2026-12-03','verdicts':{'P4':['ACCEPT','NO_VERDICT','MINOR']}}]))
                    intr.write_text('[]')
                    backfill = [ROOT/'tools/backfill_readiness_metrics.py',
                                '--ext-rounds',ext,'--int-verdicts',intr]
                    initial = request(backfill)
                    assert initial.returncode == 0, initial.stderr
                    assert 'Posted 1 readinessMetrics rows.' in initial.stdout
                    assert 'Posted 5 rigorEvents.' in initial.stdout
                    assert sql("select description || ':' || created_at::text from rigor_events "
                               "where convex_id='legacy-event';") == 'Operator adjudication:100'
                    assert sql("select verdicts->0->>'verdict' from readiness_metrics where wave_label='Rich';") == 'failed'
                    assert sql("select verdicts->1->>'verdict' from readiness_metrics where wave_label='Backfill';") == 'failed'
                    again = request(backfill)
                    assert again.returncode == 0 and 'Posted 0 readinessMetrics rows.' in again.stdout
                    assert 'Posted 0 rigorEvents.' in again.stdout
                    sources = temp/'project-context/peer-reviews/findings-archive'
                    sources.mkdir(parents=True)
                    destination = temp/'tools'
                    destination.mkdir()
                    for entry in ('seed_external_reviews.mjs','seed_external_reviews_supabase.py','supabase_review_client.py'):
                        shutil.copy2(ROOT/'tools'/entry,destination/entry)
                    fixture = sources/'2026-12-03-bulk-fixture.json'
                    report = {'round_label':'Bulk fixture','date':'2026-12-03','papers':{'P4':{
                        'reviewers':{'Fixture':[{'raw_classification':'minor','truth_audit_verdict':'VERIFIED'}]},
                        'summary':{'by_audit_verdict':{'VERIFIED':1}}}}}
                    fixture.write_text(json.dumps(report))
                    seed = [destination/'seed_external_reviews.mjs']
                    dry = request([*seed,'--dry-run'])
                    assert dry.returncode == 0 and json.loads(dry.stdout) == {'candidateRows':1,'wrote':False}
                    assert request(seed,'anon').returncode != 0
                    high = float(sql("select max(source_created_at_ms) from papers_external_reviews;"))
                    first_seed = request(seed)
                    assert first_seed.returncode == 0, first_seed.stderr
                    assert json.loads(first_seed.stdout) == {'inserted':1,'updated':0,'preserved':0}
                    assert sql("select minor_count from papers_external_reviews where reviewer_label='Bulk fixture (Fixture)';")=='1'
                    sql("update papers_external_reviews set paper_version_reviewed='v-fixture' where reviewer_label='Bulk fixture (Fixture)';")
                    clock = sql("select source_created_at_ms from papers_external_reviews where reviewer_label='Bulk fixture (Fixture)';")
                    assert float(clock) == high + 1
                    report['papers']['P4']['reviewers']['Fixture'].append({'raw_classification':'minor','truth_audit_verdict':'VERIFIED'})
                    fixture.write_text(json.dumps(report))
                    preserved = request(seed)
                    assert preserved.returncode == 0 and json.loads(preserved.stdout)['preserved']==1
                    assert sql("select minor_count from papers_external_reviews where reviewer_label='Bulk fixture (Fixture)';")=='1'
                    replacement = request([*seed,'--replace-existing'])
                    assert replacement.returncode==0 and json.loads(replacement.stdout)['updated']==1
                    assert sql("select minor_count from papers_external_reviews where reviewer_label='Bulk fixture (Fixture)';")=='2'
                    assert sql("select source_created_at_ms from papers_external_reviews where reviewer_label='Bulk fixture (Fixture)';")==clock
                    assert sql("select paper_version_reviewed from papers_external_reviews where reviewer_label='Bulk fixture (Fixture)';")=='v-fixture'
                    assert sql("select readiness_cap from papers where slug='paper-4';")==cap

                    row={'paperSlug':'paper-4','reviewerLabel':'Bulk atomic leading fixture','receivedAt':'2026-12-04',
                         'source':'internal-stage3','recommendation':'accept','blockerCount':0,'majorCount':0,'minorCount':0}
                    batch=[row,{**row,'reviewerLabel':'Bulk atomic invalid fixture','minorCount':-1}]
                    before_batch=sql(before)
                    helper=['python3',destination/'seed_external_reviews_supabase.py']
                    assert request(helper,body=json.dumps(batch)).returncode!=0
                    assert sql(before)==before_batch
                    assert request(helper,body=json.dumps([row,row])).returncode!=0
                    conflict={**row,'reviewerLabel':'Bulk fixture (Fixture)','receivedAt':'2026-12-03','source':'houston-paste'}
                    assert request([*helper,'--replace-existing'],body=json.dumps([conflict])).returncode!=0
                    assert sql(before)==before_batch
                    # Pause a real API verdict after it has acquired the authority row's
                    # shared lock. Its rollback counterpart must wait for that write to drain.
                    sql("""
                        create function fixture_hold_new_verdict() returns trigger language plpgsql as $$
                        begin
                          if new.reviewer_label = 'Authority drain fixture' then
                            perform pg_advisory_xact_lock(68125);
                          end if;
                          return new;
                        end $$;
                        create trigger fixture_hold_verdict before insert on papers_external_reviews
                        for each row execute function fixture_hold_new_verdict();
                    """)
                    with subprocess.Popen(
                        [str(PG / 'psql'), '-h', '127.0.0.1', '-p', str(db_port), '-U', 'postgres',
                         '-XqAtv', 'ON_ERROR_STOP=1'],
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                    ) as blocker, ThreadPoolExecutor(max_workers=3) as workers:
                        def wait_for_lock(predicate):
                            end = time.monotonic() + 4
                            while time.monotonic() < end:
                                if sql(f"select exists(select from pg_stat_activity where {predicate});") == 't':
                                    return
                                time.sleep(.03)
                            raise AssertionError(f"Expected database lock not observed: {predicate}")

                        blocker.stdin.write("select 'held' from pg_advisory_lock(68125);\n")
                        blocker.stdin.flush()
                        assert select.select([blocker.stdout], [], [], 4)[0]
                        assert blocker.stdout.readline().strip() == 'held'
                        high = float(sql("select max(source_created_at_ms) from papers_external_reviews;"))
                        accepted = workers.submit(run, label='Authority drain fixture')
                        try:
                            wait_for_lock("wait_event_type = 'Lock' and wait_event = 'advisory'")
                            # The first writer holds the global clock while its insert is paused.
                            # A different paper and RPC must queue behind that exact lock.
                            other = dict(row, paperSlug='paper-2', reviewerLabel='Concurrent bulk')
                            bulk = workers.submit(request, helper, body=json.dumps([other]))
                            wait_for_lock("pid in (select pid from pg_locks where locktype='advisory' "
                                          "and classid=16612 and objid=1 and objsubid=2 and not granted)")
                            assert not bulk.done()
                            revoke = workers.submit(sql, "/* fixture authority rollback */ "
                                "update review_write_authority set backend='convex' where singleton;")
                            wait_for_lock("wait_event_type = 'Lock' and cardinality(pg_blocking_pids(pid)) > 0 "
                                          "and query like '/* fixture authority rollback */%'")
                            assert not revoke.done()
                        finally:
                            blocker.stdin.close()  # Ending this session releases the fixture lock.
                        blocker.wait(timeout=4)
                        accepted_id = accepted.result(timeout=8)['review_id']
                        result = bulk.result(timeout=8)
                        assert result.returncode == 0, result.stderr
                        assert json.loads(result.stdout)['inserted'] == 1
                        revoke.result(timeout=8)
                        clocks = sql("select source_created_at_ms from papers_external_reviews "
                                     "where reviewer_label in ('Authority drain fixture','Concurrent bulk') "
                                     "order by reviewer_label collate \"C\";")
                        assert list(map(float, clocks.splitlines())) == [high + 1, high + 2]
                    assert sql("select backend from review_write_authority where singleton;") == 'convex'
                    assert sql("select id from papers_external_reviews "
                               "where reviewer_label='Authority drain fixture';") == str(accepted_id)
                    run(label='Rejected after authority rollback', ok=False)
                    assert sql("select count(*) from papers_external_reviews "
                               "where reviewer_label='Rejected after authority rollback';") == '0'
                    assert request(seed).returncode != 0
                    assert request(explicit).returncode != 0
                    assert request(backfill).returncode != 0
                    assert event_request({'label':'Rejected after rollback'}).returncode != 0
                    from review_rollback import reconcile
                    query = (ROOT/'tools/verify_review_cutover.sql').read_text().strip().removesuffix(';')
                    after = json.loads(sql(f"select row_to_json(target) from ({query}) target;"))
                    try:
                        reconcile(baseline, after)
                    except ValueError as error:
                        assert 'review clock' in str(error)
                    else:
                        raise AssertionError('Accepted missing review clock')
                    # Remove only the deliberate malformed fixture after proving rejection.
                    assert sql("delete from papers_external_reviews where reviewer_label='Missing clock' returning 1;").splitlines()[0] == '1'
                    after = json.loads(sql(f"select row_to_json(target) from ({query}) target;"))
                    inventory = reconcile(baseline, after)
                    assert not inventory['reopen_authorized']
                    assert all(inventory['counts'][k]['unmapped'] for k in ('reviews','waves','events'))
                    missing = json.loads(after['scope'])
                    missing[0] = [r for r in missing[0] if r['convex_id'] is None]
                    swapped = json.loads(after['rollback_ids'])
                    a, b = swapped[0][:2]
                    a[0], b[0] = b[0], a[0]
                    duplicate = json.loads(after['rollback_ids'])
                    duplicate[0][-1][0] = duplicate[0][0][0]
                    for bad in (dict(after, rollback_ids=json.dumps(swapped)),
                                dict(after, rollback_ids=json.dumps(duplicate)),
                                dict(after, generation='6'), dict(after, authority='supabase'),
                                dict(after, scope=json.dumps(missing))):
                        try:
                            reconcile(baseline, bad)
                        except ValueError:
                            continue
                        raise AssertionError('Accepted invalid rollback evidence')
                    from restore_review_fixture import rehearse
                    def check_restored(read):
                        copy = json.loads(read(f"select row_to_json(target) from ({query}) target;"))
                        assert reconcile(baseline, copy) == inventory

                    restored = rehearse(pg, db_port, temp, available_port(), check_restored)
                    imported = None
                    if os.environ.get('CONVEX_LOCAL_BACKEND'):
                        from test_local_review_import import main as local_import
                        imported = local_import(after)
                    receipt={'local_convex_projection_counts':imported,'cross_paper_clock_contention':True,'rollback_inventory':inventory,'restore':restored,'checked_at':datetime.now(timezone.utc).isoformat(),'normal_shell_through_postgrest':True,'review_transport_checked':True,
                             'default_authority_refused':True,'guarded_activation_rejects_concurrent_scope_change':True,
                             'guarded_activation_rejects_replay_after_rollback':True,
                             'guarded_activation_requires_writer_grants':True,
                             'snapshot_refused_after_activation_and_rollback':True,
                             'version_lock_pointer_and_replay_preserved':True,
                             'direct_pdf_version_and_receipt_changes_denied':True,
                             'version_helper_timezone_drift_refused':True,
                             'mixed_version_import_preflight':True,
                             'activation_rejects_pdf_version_and_receipt_drift':True,
                             'native_release_blocks_paper_snapshot_at_generation_zero':True,
                             'unexpected_executor_and_search_path_refused':True,
                             'inherited_cap_update_aborts_activation':True,
                             'service_direct_writes_denied_after_switch_and_return':True,
                             'public_roles_denied':True,'rich_wave_preserved':True,
                             'existing_identity_updated':True,'repeat_no_row_churn':True,'same_key_race_serialized':True,
                             'pending_wave_skipped':True,'missing_clock_refused':True,'late_failure_rolled_back':True,
                             'explicit_wave_failed_leg_preserved':True,'wave_backfill_preserved_adjudication':True,
                             'historic_backfill_retry_no_changes':True,'wave_operations_respect_authority':True,
                             'delayed_review_conflict_checks':True,'real_bulk_seeder_fixture':True,'bulk_batch_late_failure_rolled_back':True,
                             'bulk_replacement_preserved_review_provenance':True,'bulk_refused_source_conflict':True,
                             'authority_rollback_waited_for_inflight_verdict':True,
                             'rigor_event_routing_and_fence':True,'rigor_event_same_key_race_and_replay':True,
                             'rigor_history_preserved':True,'hosted_writes':0}
                    print(json.dumps(receipt))
                finally:
                    proxy.shutdown()
                    thread.join()
        finally:
            if server is not None:
                server.terminate()
                server.wait(timeout=10)
                log.close()
            pg('pg_ctl','-D',data,'-w','stop','-m','fast')


if __name__ == '__main__':
    main()
