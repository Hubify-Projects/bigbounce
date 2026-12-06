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
import socket
import subprocess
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

        pg('initdb', '-D', data, '-A', 'trust', '-U', 'postgres', '--no-locale', check=True)
        pg('pg_ctl', '-D', data, '-o', f"-p {db_port} -h 127.0.0.1 -k ''",
           '-l', temp / 'pg.log', '-w', 'start', check=True)
        server = None
        try:
            sql('create role anon; create role authenticated; create role service_role bypassrls;'
                'create role authenticator login noinherit; grant anon, authenticated, service_role to authenticator;'
                + '\n'.join(pg_schema(t) for t in ('papers', 'papers_external_reviews', 'readiness_metrics')))
            sql((MIGRATIONS / '20261206013035_review_source_creation_time.sql').read_text())
            sql((MIGRATIONS / '20261206020000_stage_review_verdict_writer.sql').read_text())
            sql((MIGRATIONS / '20261206023000_stage_review_wave_writer.sql').read_text())
            assert sql("select has_column_privilege('service_role','public.review_write_authority','backend','UPDATE');")=='f'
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
                       ('paper-4','colleague-private','Private Reviewer','December 4, 2026',0,0,0,'reject',101.5,null);
                insert into readiness_metrics (paper_slug,paper_id,wave_label,date_iso,seq,genuinely_new_count,
                  clean_wave_streak,open_compute_count,open_venue_count,verdicts,created_at)
                values ('paper-4','P4','Rich','2026-12-04',1,5,7,2,9,'[{"reviewer":"legacy"}]',1);
            """)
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

            class Proxy(BaseHTTPRequestHandler):
                def log_message(self, *args):
                    pass

                def do_POST(self):
                    assert self.path in {'/rest/v1/rpc/post_review_verdict', '/rest/v1/rpc/record_review_wave'}
                    req = Request(f'http://127.0.0.1:{rest_port}'+self.path.removeprefix('/rest/v1'),
                                  data=self.rfile.read(int(self.headers['Content-Length'])),
                                  headers={k:self.headers[k] for k in ('Authorization','content-type')})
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
                def request(command, role='service_role'):
                    env={**os.environ,'SUPABASE_URL':f'http://127.0.0.1:{proxy.server_port}',
                         'SUPABASE_SERVICE_ROLE_KEY':token(secret,role),'BIGBOUNCE_REVIEW_WRITE_SOURCE':'supabase'}
                    return subprocess.run(command, env=env,text=True,capture_output=True,timeout=15)

                def run(paper='P4',label='Rich-Grok',decision='accept',role='service_role', ok=True):
                    result=request([ROOT/'tools/post_verdict.sh',paper,label,decision,'0','1',raw],role)
                    if ok:
                        assert result.returncode==0,result.stderr
                        return json.loads(result.stdout)
                    assert result.returncode!=0

                try:
                    before='select count(*) from papers_external_reviews;'
                    assert sql(before)=='2'
                    run(ok=False)
                    assert sql(before)=='2'
                    sql("update review_write_authority set backend='supabase';")
                    for role in ('anon','authenticated'):
                        run(role=role,ok=False)
                    assert sql(before)=='2'
                    first=run()
                    assert first['readiness_cap']==73 and not first['wave_changed']
                    assert sql("select clean_wave_streak from readiness_metrics where wave_label='Rich';")=='7'
                    def fingerprint():
                        return sql("select string_agg(id::text || ':' || xmin::text,',' order by id) from papers_external_reviews;")
                    stable=fingerprint()
                    assert run()==first and fingerprint()==stable
                    update=run(decision='minor-revisions')
                    assert update['readiness_cap']==68 and update['review_id']==first['review_id']

                    # Two concurrent submissions of the same identity create one row.
                    with ThreadPoolExecutor(max_workers=2) as pool:
                        pair=list(pool.map(lambda _:run(label='Race-ChatGPT'),range(2)))
                    assert pair[0]['review_id']==pair[1]['review_id']
                    assert sorted(x['wave_changed'] for x in pair)==[False,True]
                    pending=run(label='Pending-Gemini',decision='pending')
                    assert not pending['wave_changed']
                    assert sql("select count(*) from readiness_metrics where wave_label='Pending';")=='0'
                    run(paper='paper-unregistered',ok=False)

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
                    assert 'Posted 0 rigorEvents.' in initial.stdout
                    assert sql("select verdicts->0->>'verdict' from readiness_metrics where wave_label='Rich';") == 'failed'
                    assert sql("select verdicts->1->>'verdict' from readiness_metrics where wave_label='Backfill';") == 'failed'
                    again = request(backfill)
                    assert again.returncode == 0 and 'Posted 0 readinessMetrics rows.' in again.stdout
                    sql("update review_write_authority set backend='convex';")
                    assert request(explicit).returncode != 0
                    assert request(backfill).returncode != 0
                    receipt={'checked_at':datetime.now(timezone.utc).isoformat(),'normal_shell_through_postgrest':True,
                             'default_authority_refused':True,'public_roles_denied':True,'rich_wave_preserved':True,
                             'existing_identity_updated':True,'repeat_no_row_churn':True,'same_key_race_serialized':True,
                             'pending_wave_skipped':True,'missing_clock_refused':True,'late_failure_rolled_back':True,
                             'explicit_wave_failed_leg_preserved':True,'wave_backfill_preserved_adjudication':True,
                             'historic_backfill_retry_no_changes':True,'wave_operations_respect_authority':True,
                             'hosted_writes':0}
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
