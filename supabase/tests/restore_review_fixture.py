"""Exercise a frozen review backup in the disposable verdict test cluster only."""
import json


def rehearse(pg, port, temp):
    if not __debug__:
        raise RuntimeError('Run fixture with assertions enabled')
    connection = ['-h', '127.0.0.1', '-p', str(port), '-U', 'postgres']
    source, restored = 'postgres', 'restored_reviews'

    def query(database, statement):
        result = pg('psql', *connection, '-d', database, '-XqAtv', 'ON_ERROR_STOP=1',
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
    pg('createdb', *connection, '-T', 'template0', restored, check=True, timeout=15)
    loaded = pg('pg_restore', *connection, '--exit-on-error', '-d', restored, archive, timeout=30)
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
            c.relforcerowsecurity,pg_get_userbyid(c.relowner),array(select row(grantor,grantee,privilege_type,is_grantable)::text
             from aclexplode(coalesce(c.relacl,acldefault(case when c.relkind='S'
                then 's'::"char" else 'r'::"char" end,c.relowner))) order by 1))
            from pg_class c join pg_namespace n on n.oid=c.relnamespace
            where n.nspname in ('public','paper_version_ops') and c.relkind in ('r','S')
            order by n.nspname,c.relname;
            commit;""")
        return [json.loads(line) for line in query(database,'\n'.join(statements)).splitlines()]

    expected = snapshot(source)
    actual = snapshot(restored)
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
    assert snapshot(source) == expected
    return dict(tables=len(tables),sequences=len(sequences),sequence_drift_detected=True,
                review_edit_detected=True, grant_drift_detected=True)
