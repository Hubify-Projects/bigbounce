"""Disposable PostgreSQL and built MCP stdio acceptance. Run from the MCP package."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,os,subprocess,tempfile
pkg=Path(__file__).resolve().parents[1]
migrations=pkg.parents[1]/'supabase/migrations'
with tempfile.TemporaryDirectory(dir=pkg) as tmp:
    root=Path(tmp)
    env=dict(os.environ,PGHOST=tmp,PGPORT="54867",PGUSER="postgres",PGDATABASE="postgres")
    def run(sql,ok=True):
        r=subprocess.run(['psql','-XqAt','-v','ON_ERROR_STOP=1','-c',sql],env=env,capture_output=True,text=True)
        if ok: assert r.returncode==0,r.stderr
        else: assert r.returncode,r.stdout
        return r.stdout.strip() if ok else r.stderr
    subprocess.run(['initdb','-A','trust','-U','postgres','-D',root/'db'],check=True,stdout=subprocess.DEVNULL)
    subprocess.run(['pg_ctl','-D',root/'db','-l',root/'log','-o',f"-h '' -k {root} -p 54867",'-w','start'],check=True,stdout=subprocess.DEVNULL)
    try:
        for f in ['20261130000000_init.sql','20261204220000_stage_paper_version_bump.sql','20261204221000_stage_mcp_paper_reads.sql','20261204223000_stage_mcp_review_reads.sql']:
            run((migrations/f).read_text())
        run("""insert into papers(slug,number,title,short_title,target_journal,status,tex_path,site_pdf_path,focus_areas)
               values('fixture','1','Example','Ex.','other','in-revision','x','/old.pdf','[]');""")
        run("""insert into papers(convex_id,slug,number,title,short_title,target_journal,status,tex_path,site_pdf_path,focus_areas,readiness_cap)
               values('original-paper','bulk','10','Imported','Imported','other','in-revision','y','/bulk.pdf','[]',90);
               insert into paper_versions(id,convex_id,paper_slug,version,datestamp,tex_commit,pdf_md5,pdf_pages,pdf_size_bytes,changelog,created_at)
               overriding system value select 10000+i,'old-'||i,'bulk','v'||i,
               case when i=1 then 'December 2, 2026' else '2026-11-01' end,'tex','hash',1,12,'fixture',i from generate_series(1,1005)i;
               insert into r_rounds(paper_slug,paper_version_reviewed,round_label,source,vendors,dispatched_at)
               values('bulk','v1','R1','direct','[]',2);
               insert into pathc_caveats(paper_slug,label,description,status) values('bulk','c','c','deferred');""")
        for role in ['anon','authenticated']:
            for fn in ['staged_mcp_paper_states','staged_mcp_paper_caveats','staged_mcp_review_inputs']:
                assert 'permission denied' in run(f"set role {role};select {fn}('bulk')",False)
        subprocess.run(['node','tests/stdio-bump.mjs'],cwd=pkg,env=env,check=True)
        p=dict(paperSlug='fixture',version='two',datestamp='December 4, 2026',texCommit='def',pdfMd5='00'*16,pdfPages=3,pdfSizeBytes=120,changelog='next',expectedParentId='sql-paper-version:1')
        def query(p,role='service_role'):
            return f"set role {role};select public.bump_working_paper_version(convert_from(decode('{json.dumps(p).encode().hex()}','hex'),'UTF8')::jsonb)"
        for role in ['anon','authenticated']: assert 'permission denied' in run(query(p,role),False)
        def race(v):
            r=subprocess.run(['psql','-XqAt','-v','ON_ERROR_STOP=1','-c',query(dict(p,version=v))],env=env,capture_output=True,text=True)
            return r.returncode,r.stdout.strip(),r.stderr
        with ThreadPoolExecutor(2) as ex:results=list(ex.map(race,['two','other']))
        assert sorted(r[0]==0 for r in results)==[False,True] and any('Stale expected parent' in r[2] for r in results)
        assert run("select count(*)||':'||count(convex_id) from paper_versions where paper_slug='fixture'")=='2:0'
        assert run("select site_pdf_path from papers where slug='fixture'")=='/one.pdf'
        run("insert into paper_versions(paper_slug,version,datestamp,tex_commit,pdf_md5,pdf_pages,pdf_size_bytes,changelog,created_at,convex_id) values('fixture','legacy','July 1, 2026','old','x',1,1,'older',1,'legacy-provider-id')")
        assert 'Existing historical' in run(query(dict(p,version='legacy')),False)
        assert 'Backdated' in run(query(dict(p,version='old',expectedParentId='sql-paper-version:3',datestamp='2020-01-01')),False)
        run("alter table papers add constraint fixture_pointer check(site_pdf_path!='/reject.pdf')")
        run(query(dict(p,version='rollback',expectedParentId='sql-paper-version:3',sitePdfPath='/reject.pdf')),False)
        assert run("select count(*) from paper_versions where version='rollback'")=='0'
        assert run("select count(*) from paper_version_ops.bump_receipts where paper_slug='fixture'")=='2'
        winner=next(v for v,r in zip(['two','other'],results) if r[0]==0)
        third=dict(p,version='three',expectedParentId='sql-paper-version:3',sitePdfPath='/three.pdf')
        assert run(query(third)).startswith('sql-paper-version:')
        assert run(query(dict(p,version=winner)))=='sql-paper-version:3'
        assert run("select site_pdf_path from papers where slug='fixture'")=='/three.pdf'
        parent=run("select 'sql-paper-version:'||id from paper_versions where version='three'")
        run("select setval(pg_get_serial_sequence('public.paper_versions','id'),1,false)")
        assert 'duplicate key' in run(query(dict(p,version='collision',expectedParentId=parent)),False)
        assert run("select site_pdf_path from papers where slug='fixture'")=='/three.pdf'
        assert run("select paper_version_ops.stamp('2026-12-04 PDT')=timestamptz '2026-12-04 07:00 UTC'")=='t'
        rounds = next(migrations.glob('*_restrict_round_reader_grants.sql')).read_text()
        run("grant all on r_rounds to authenticated,service_role; "
            "grant select,delete,references,trigger,truncate on r_rounds to anon")
        for _ in range(2):
            run(rounds)
            for reader in ('anon', 'authenticated'):
                assert run(f"set role {reader}; select count(*) from r_rounds") == '1'
                assert 'permission denied' in run(f"set role {reader}; truncate r_rounds",False)
            assert run("select has_table_privilege('service_role','r_rounds','insert')") == 't'
        assert 'Unexpected residual grant' in run(
            "create role round_editor; grant round_editor to authenticated; grant update(prompt_text) on r_rounds to round_editor; " + rounds, False)
        for name in ['20261206015730_stage_review_verdict_writer.sql',
                     '20261211124012_stage_review_authority_generation.sql']:
            run((migrations/name).read_text())
        run("""create schema auth;
          create table auth.users(id uuid primary key, deleted_at timestamptz, banned_until timestamptz, is_anonymous boolean default false);
          create table auth.identities(user_id uuid, provider text, provider_id text);
          create table auth.sessions(id uuid, user_id uuid, not_after timestamptz);
          insert into auth.users(id) values ('00000000-0000-4000-8000-000000000001'),('00000000-0000-4000-8000-000000000003');
          insert into auth.identities select id,'github',case when id::text like '%1' then '1001' else '1003' end from auth.users;
          insert into auth.sessions select id,id,null from auth.users;""")
        run((pkg/'staged/review-operations.sql').read_text())
        # Synthetic bytes only. The actual operator uses binary protocol parameters.
        digest = hashlib.sha256(b'%PDF-test').hexdigest()
        prepare = 'prepare enroll(bigint,text,text,bytea,text) as ' + (pkg/'staged/register-review-artifact.sql').read_text()
        seed = """begin;
            insert into paper_versions(id,paper_slug,version,datestamp,tex_commit,pdf_md5,pdf_pages,pdf_size_bytes,changelog,created_at)
            overriding system value values(98001,'archive','test','July 1, 2026','abc',md5('%PDF-test'),1,9,'test',1);"""
        enroll = f"execute enroll(98001,'archive','test','%PDF-test','{digest}');"
        for invalid in (enroll.replace('archive','other'),enroll.replace(digest,'0'*64),
                        enroll.replace('%PDF-test','%PDF-fake'),enroll.replace('98001','98002')):
            assert run(seed+prepare+invalid+'rollback;')==''
        for change in ("pdf_size_bytes=8","pdf_md5='abc'"):
            assert run(seed+f"update paper_versions set {change} where id=98001;"+prepare+enroll+'rollback;')==''
        assert run(seed+prepare+enroll+'rollback;')==f'98001|{digest}'
        assert 'duplicate key' in run(seed+prepare+enroll+enroll,False)
        for role in ('anon','authenticated','service_role'):
            assert 'permission denied' in run(seed+f'set local role {role};'+prepare+enroll,False)
        assert run('select count(*) from paper_version_ops.review_artifacts')=='0'
        subject = '00000000-0000-4000-8000-000000000001'
        claims = json.dumps(dict(sub=subject,session_id=subject))
        def read_as(token):
            return f"set role authenticated;set request.jwt.claims='{token}';select stage_review_operation('findings','{{}}')"
        run("""insert into paper_version_ops.review_bindings(subject,github_id,session_id)
               select user_id,provider_id,user_id from auth.identities""")
        run("""insert into paper_version_ops.review_operators select '00000000-0000-4000-8000-000000000001',cap,case when cap='read' then null else 1 end from unnest(array['read','audit','close_finding','close_caveat']) cap;
          insert into paper_version_ops.review_operators values('00000000-0000-4000-8000-000000000003','read',null);
          insert into findings(convex_id,round_id,paper_slug,reviewer_name,finding_id,classification,location,claim,proposed_fix,closure_status)
          values('old-fixture-finding','fixture-round','fixture','fixture','F1','MAJOR','p1','claim','fix','open');""")
        assert 'old-fixture-finding' in run(read_as(claims))
        for token in [json.dumps(dict(sub=subject)), json.dumps(dict(sub=subject, session_id=subject[:-1]+'3'))]:
            assert 'Verified operator session required' in run(read_as(token),False)
        for change in [
            "update auth.identities set provider_id='1009'",
            "update auth.identities set provider='email'",
            "delete from auth.sessions",
            "update auth.sessions set not_after=now()-interval '1 hour'",
            "update auth.users set banned_until=now()+interval '1 hour'",
            "update auth.users set deleted_at=now()",
            "update auth.users set is_anonymous=true",
            "delete from paper_version_ops.review_bindings"
        ]:
            assert 'Verified operator session required' in run(f"begin;{change};"+read_as(claims),False)
        for role in ['anon','authenticated','service_role']:
            assert 'permission denied' in run(f"set role {role};select * from paper_version_ops.review_bindings",False)
        assert 'Revoke the previous' in run("update paper_version_ops.review_bindings set session_id=gen_random_uuid()",False)
        assert run(f"""begin;
          delete from paper_version_ops.review_bindings where subject='{subject}';
          insert into paper_version_ops.review_bindings values('{subject}','1001',gen_random_uuid());
          select count(*) from paper_version_ops.review_operators where subject='{subject}';
          rollback;""") == '0'
        # A new login by the same human must not inherit the old grants.
        sid = '22222222-2222-4222-8222-222222222222'
        fresh = json.dumps(dict(sub=subject, session_id=sid))
        login = f"begin; insert into auth.sessions values ('{sid}','{subject}',null);"
        rebind = login + f"""
          delete from paper_version_ops.review_bindings where subject='{subject}';
          insert into paper_version_ops.review_bindings values('{subject}','1001','{sid}');"""
        grant_read = rebind + f"insert into paper_version_ops.review_operators values('{subject}','read',null);"
        denied = 'Verified operator session required'
        assert denied in run(login + read_as(fresh), False)
        assert denied in run(rebind + read_as(claims), False)
        assert 'Current review' in run(rebind + read_as(fresh), False)
        assert 'old-fixture-finding' in run(grant_read + read_as(fresh) + ';rollback;')
        # Only use fixture constants in these prepared statement executions.
        def reader_sql(name, session=sid, github='1001', paper='fixture'):
            statement=(pkg/'staged'/name).read_text()
            return (f"prepare reader(uuid,uuid,text,text) as {statement}"
                    f"execute reader('{subject}','{session}','{github}','{paper}');")
        def enroll(**kw):
            return reader_sql('enroll-paper-reader.sql',**kw)
        def ready(**kw):
            return reader_sql('paper-reader-ready.sql',**kw)
        unbound=login+f"delete from paper_version_ops.review_bindings where subject='{subject}';"
        assert run(ready(session=subject))=='f'  # unrestricted operator
        assert run(login+enroll()+'rollback;')=='f'  # never replace a binding
        for mismatch in [dict(session=subject[:-1]+'3'),dict(github='9999'),dict(paper='absent')]:
            assert run(unbound+enroll(**mismatch)+'rollback;')=='f'
        reader=unbound+enroll()+'deallocate reader;'
        assert run(reader+ready()+'rollback;')=='t\nt'
        for mismatch in [dict(session=subject),dict(github='9999'),dict(paper='bulk')]:
            assert run(reader+ready(**mismatch)+'rollback;')=='t\nf'
        extra=f"insert into paper_version_ops.review_operators values('{subject}','audit',1);"
        assert run(reader+extra+ready()+'rollback;')=='t\nf'
        print('Single-paper enrollment and exact readiness passed')
        # A scoped binding can never be broadened by a query or a write grant.
        scoped = login + f"""
          delete from paper_version_ops.review_bindings where subject='{subject}';
          insert into paper_version_ops.review_bindings(subject,github_id,session_id,read_only_paper)
            values('{subject}','1001','{sid}','fixture');
          insert into paper_version_ops.review_operators values('{subject}','read',null);
          insert into findings(convex_id,round_id,paper_slug,reviewer_name,finding_id,classification,location,claim,proposed_fix,closure_status)
            values('other-finding','fixture-round','bulk','fixture','F2','MAJOR','p2','claim','fix','open');"""
        def scoped_call(op, args):
            return f"set role authenticated;set request.jwt.claims='{fresh}';select stage_review_operation('{op}','{json.dumps(args)}')"
        for op in ('findings','caveats'):
            for args in ({}, {'paperSlug':None}, {'paperSlug':'bulk'}, {'paperSlug':['fixture']}):
                assert denied in run(scoped + scoped_call(op,args),False)
            result = json.loads(run(scoped + scoped_call(op,{'paperSlug':'fixture'}) + ';rollback;'))
            if op=='findings':
                assert [row['_id'] for row in result]==['old-fixture-finding']
        foreign = scoped_call('findings',{'paperSlug':'fixture','findingId':'other-finding'})
        assert run(scoped + foreign + ';rollback;')=='[]'
        with_write = scoped + f"""
          update public.review_write_authority set backend='supabase';
          insert into paper_version_ops.review_operators
            select '{subject}','audit',generation from public.review_write_authority;"""
        assert denied in run(with_write + scoped_call('audit',{'paperSlug':'fixture'}),False)
        expired = scoped + f"delete from auth.sessions where id='{sid}';"
        assert denied in run(expired + scoped_call('findings',{'paperSlug':'fixture'}),False)
        revoked = scoped + f"delete from paper_version_ops.review_operators where subject='{subject}';"
        assert 'Current review' in run(revoked + scoped_call('findings',{'paperSlug':'fixture'}),False)
        print('Scoped binding, two papers, omitted scope, cross-paper ID and revocation passed')
        audit = read_as(fresh).replace("'findings'", "'audit'")
        assert 'Current review' in run(grant_read + audit, False)
        revoke = grant_read + f"delete from auth.sessions where id='{sid}';"
        assert denied in run(revoke + read_as(fresh), False)
        assert 'old-fixture-finding' in run(read_as(claims))
        print("Verified operator binding, session, provider and revocation checks passed.")
        for role in ['anon','service_role']:
            assert 'permission denied' in run(f"set role {role};select stage_review_operation('findings','{{}}')",False)
        subprocess.run(['node','tests/review-ops.mjs'],cwd=pkg,env=env,check=True)
        assert int(run("select count(*) from paper_version_ops.round_artifacts"))>0
        assert "foreign key" in run("delete from paper_version_ops.review_artifacts",False)
        # The stdio suite leaves Convex at generation 4. Exercise real
        # transaction contention on a new synthetic finding before teardown.
        run(f"delete from paper_version_ops.review_operators where subject='{subject}' and capability='audit'")
        run('''insert into findings(convex_id,round_id,paper_slug,reviewer_name,finding_id,classification,location,claim,proposed_fix,closure_status)
          values('rollback-fixture','fixture-round','fixture','fixture','F99','MAJOR','p1','claim','fix','open')''')
        def switch(name):
            return "update public.review_write_authority set backend='"+name+"' returning generation"
        def grant(g):
            run(f"insert into paper_version_ops.review_operators values('{subject}','audit',{g})")
        def read():
            rows=json.loads(run(read_as(claims)))
            return next(r for r in rows if r['_id']=='rollback-fixture')
        def audit(stamp,evidence):
            args=dict(findingId='rollback-fixture',verdict='VERIFIED',evidence=evidence,expectedRevision=stamp)
            return read_as(claims).replace("'findings','{}'", "'audit','"+json.dumps(args)+"'")
        initial=read()
        first=audit(initial['revision'],'synthetic one')
        assert run("select backend,generation from review_write_authority")=='convex|4'
        assert 'Current review operator grant' in run(first,False)
        assert run(switch('supabase'))=='5'
        grant(5)
        assert run(switch('supabase'))=='5'
        assert run('begin;'+first+';rollback')=='null'
        assert read()==initial
        with subprocess.Popen(['psql','-XqAt','-v','ON_ERROR_STOP=1'],env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as tx:
            try:
                tx.stdin.write("set statement_timeout='5s'; set idle_in_transaction_session_timeout='15s'; begin;"+first+';\n\\echo HELD\n')
                tx.stdin.flush()
                assert tx.stdout.readline().strip()=='null'
                assert tx.stdout.readline().strip()=='HELD'
                assert read()==initial
                for change in [switch('convex'),f"delete from paper_version_ops.review_operators where subject='{subject}' and capability='audit'"]:
                    assert 'lock timeout' in run("set lock_timeout='250ms';"+change,False)
                tx.stdin.write('commit;\n\\q\n')
                tx.stdin.flush()
                assert tx.wait(timeout=5)==0
            finally:
                if tx.poll() is None: tx.terminate()
        after=read()
        assert after['truthAuditEvidence']=='synthetic one' and after['revision']!=initial['revision']
        assert run(switch('convex'))=='6'
        assert read()==after
        second=audit(after['revision'],'synthetic two')
        assert 'Current review operator grant' in run(second,False)
        assert run(switch('supabase'))=='7'
        assert 'Current review operator grant' in run(second,False)
        assert read()==after
        run(f"delete from paper_version_ops.review_operators where subject='{subject}' and capability='audit'")
        grant(7)
        assert 'Stale or closed' in run(audit(initial['revision'],'synthetic two'),False)
        assert run(second)=='null'
        assert read()['truthAuditEvidence']=='synthetic two'
        assert run(switch('convex'))=='8'
        assert read()['truthAuditEvidence']=='synthetic two'
        run(f"delete from paper_version_ops.review_operators where subject='{subject}' and capability='audit'")
        print('PASS aborted write, two lock conflicts, committed evidence, generations 4-8, stale grant and stale revision')
        print('Passed stdio dispatch, idempotence, expected-parent race, role denials, legacy collision, identity collision, rollback and mixed dates.')
    finally: subprocess.run(['pg_ctl','-D',root/'db','-m','fast','-w','stop'],check=True,stdout=subprocess.DEVNULL)
