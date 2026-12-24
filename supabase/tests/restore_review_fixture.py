"""Exercise a frozen review backup in the disposable verdict test cluster only."""
import json


def rehearse(pg, port, temp, recovery_port, check_restored):
    if not __debug__ or port == recovery_port:
        raise RuntimeError('Require distinct disposable clusters and assertions')
    data = temp/'recovery'
    pg('initdb', '-D', data, '-A', 'trust', '-U', 'postgres', '--no-locale', '--encoding=UTF8', check=True)
    pg('pg_ctl', '-D', data, '-o', f"-p {recovery_port} -h 127.0.0.1 -k ''",
       '-l', temp/'recovery.log', '-w', 'start', check=True)
    try:
        return compare(pg, port, temp, recovery_port, check_restored)
    finally:
        pg('pg_ctl', '-D', data, '-m', 'fast', '-w', 'stop', check=True)


def compare(pg, port, temp, recovery_port, check_restored):
    if not __debug__:
        raise RuntimeError('Run fixture with assertions enabled')
    connection = ['-h', '127.0.0.1', '-p', str(port), '-U', 'postgres']
    target = ['-h', '127.0.0.1', '-p', str(recovery_port), '-U', 'postgres']
    source, restored = 'postgres', 'restored_reviews'

    def query(database, statement):
        result = pg('psql', *(connection if database == source else target), '-d', database, '-XqAtv', 'ON_ERROR_STOP=1',
                    input=statement, timeout=25)
        if result.returncode:
            raise RuntimeError(result.stderr)
        return result.stdout.strip()

    assert query(source, 'show data_directory') == str((temp/'db').resolve())
    assert query(source, 'select backend from public.review_write_authority') == 'convex'
    # A failed transaction consumes a sequence value without creating a row.
    query(source, """begin; select nextval(pg_get_serial_sequence(
        'public.papers_external_reviews','id')); rollback;""")
    archive = temp/'frozen.dump'
    pg('pg_dump', *connection, '-Fc', '-f', archive, source, check=True, timeout=30)
    roles = pg('pg_dumpall', *connection, '--roles-only', '--no-role-passwords',
               check=True, timeout=15).stdout
    # Both initdb runs create the bootstrap account. Retain its ALTER ROLE.
    assert roles.count('CREATE ROLE postgres;') == 1
    pg('createdb', *target, '-T', 'template0', restored, check=True, timeout=15)
    assert query(restored, 'show data_directory') == str((temp/'recovery').resolve())
    assert query(restored, "select count(*) from pg_roles where rolname='service_role'") == '0'
    query(restored, roles.replace('CREATE ROLE postgres;', ''))
    loaded = pg('pg_restore', *target, '--exit-on-error', '-d', restored, archive, timeout=30)
    if loaded.returncode:
        raise RuntimeError(loaded.stderr)

    tables = query(source, """select format('%I.%I',schemaname,tablename) from pg_tables
      where schemaname in ('public','paper_version_ops') order by 1""").splitlines()
    required = {'public.'+t for t in ('papers','paper_versions','papers_external_reviews',
                'readiness_metrics','rigor_events','review_write_authority')}
    assert required | {'paper_version_ops.bump_receipts'} <= set(tables)
    sequences = query(source, """select format('%I.%I',schemaname,sequencename) from pg_sequences
      where schemaname in ('public','paper_version_ops') order by 1""").splitlines()
    assert sequences

    def snapshot(database):
        statements = ['begin isolation level repeatable read read only;']
        for table in tables:
            statements.append(f"""select json_build_array('{table}',count(*),
                json_agg(h order by h collate "C")) from
                (select encode(sha256(record_send(t)),'hex') h from {table} t) r;""")
        for sequence in sequences:
            statements.append(f"""select json_build_array('{sequence}',last_value,is_called,
                seqincrement,seqcache,seqcycle,seqmin,seqmax) from {sequence}
                cross join pg_sequence where seqrelid='{sequence}'::regclass;""")
        statements.append("""select json_build_array(n.nspname,c.relname,c.relrowsecurity,
            c.relforcerowsecurity,pg_get_userbyid(c.relowner),array(select row(pg_get_userbyid(grantor),
                case when grantee=0 then 'PUBLIC' else pg_get_userbyid(grantee) end,
                privilege_type,is_grantable)::text
             from aclexplode(coalesce(c.relacl,acldefault(case when c.relkind='S'
                then 's'::"char" else 'r'::"char" end,c.relowner))) order by 1))
            from pg_class c join pg_namespace n on n.oid=c.relnamespace
            where n.nspname in ('public','paper_version_ops') and c.relkind in ('r','S')
            order by n.nspname,c.relname;
            select json_build_array('role',rolname,rolsuper,rolinherit,rolcreaterole,
                rolcreatedb,rolcanlogin,rolreplication,rolbypassrls,rolconnlimit,rolconfig)
                from pg_roles where rolname !~ '^pg_' order by rolname;
            select json_build_array('membership',pg_get_userbyid(member),pg_get_userbyid(roleid),
                admin_option,inherit_option,set_option) from pg_auth_members
                where pg_get_userbyid(member) !~ '^pg_'
                order by pg_get_userbyid(member),pg_get_userbyid(roleid);
            commit;""")
        return [json.loads(line) for line in query(database,'\n'.join(statements)).splitlines()]

    # Exercise inherited role selection after restore, including the closed writer fence.
    for database in (source, restored):
        for role in ('anon', 'authenticated', 'service_role'):
            result = query(database, f"""set session authorization authenticator;
                set role {role};
                select current_user, has_function_privilege(
                   'public.record_rigor_event(jsonb,boolean,double precision)','EXECUTE'),
                   has_table_privilege('public.rigor_events','INSERT');""")
            assert result == role + ('|t|f' if role == 'service_role' else '|f|f'), result
            query(database, f"""begin;
                set local session authorization authenticator;
                set local role {role};
                do $test$
                begin
                  perform public.record_rigor_event('{{}}'::jsonb);
                  raise exception 'unexpected review write';
                exception when sqlstate '{"55000" if role == "service_role" else "42501"}' then
                  null;
                end
                $test$;
                rollback;""")
    expected = snapshot(source)
    actual = snapshot(restored)
    check_restored(lambda statement: query(restored, statement))
    if actual != expected:
        raise AssertionError([(x[:2],y[:2]) for x,y in zip(expected,actual) if x!=y])
    query(restored, """select nextval(pg_get_serial_sequence('public.papers_external_reviews','id'));""")
    advanced = snapshot(restored)
    assert advanced != expected
    query(restored, "update papers_external_reviews set notes='changed in copy' "
                    "where reviewer_label='Authority drain fixture'")
    edited = snapshot(restored)
    assert [x[0] for x,y in zip(advanced,edited,strict=True) if x!=y] == ['public.papers_external_reviews']
    query(restored, "grant truncate on public.rigor_events to anon")
    altered = snapshot(restored)
    assert [x[:2] for x,y in zip(edited,altered,strict=True) if x!=y] == [['public','rigor_events']]
    query(restored, 'alter role service_role nobypassrls')
    restricted = snapshot(restored)
    assert [x[:2] for x,y in zip(altered,restricted,strict=True) if x!=y] == [['role','service_role']]
    assert snapshot(source) == expected
    return dict(rollback_inventory_matched=True, independent_cluster=True, restored_fence_checked=True,
                roles=sum(x[0]=='role' for x in actual),
                memberships=sum(x[0]=='membership' for x in actual), role_drift_detected=True,
                tables=len(tables),sequences=len(sequences),sequence_drift_detected=True,
                review_edit_detected=True, grant_drift_detected=True)
