"""Test synthetic imports on an ephemeral loopback Convex backend only."""
import json, os, secrets, socket, subprocess as sp, tempfile, time, urllib.request, pathlib

def check_projection(snapshot, put, read):
    from review_rollback import bind_review_readback, FIELDS
    import struct

    scope = json.loads(snapshot['scope'])
    ids = json.loads(snapshot['rollback_ids'])
    rows = scope[0]
    docs = [{name: struct.unpack('>d', bytes.fromhex(row[key]))[0] if kind else row[key]
             for key, name, kind in FIELDS['reviews'] if key != 'convex_id' and row[key] is not None}
            for row in rows]
    linked = next(i for i, doc in enumerate(docs) if doc.get('paperVersionReviewed'))
    doc = docs[linked]
    rounds = put([dict(paperSlug=doc['paperSlug'], paperVersionReviewed=doc['paperVersionReviewed'],
                       roundLabel='fixture', source='direct', vendors=['fixture'], dispatchedAt=1)],
                 '--replace', 'r_rounds')
    rows[linked]['r_round_id'] = doc['rRoundId'] = rounds[0]['_id']
    # PostgreSQL fixtures use placeholder IDs. Obtain real legacy IDs before adding native rows.
    legacy = put([doc for row, doc in zip(rows, docs) if row['convex_id']], '--replace')
    keys = {doc['_creationTime']: doc['_id'] for doc in legacy}
    for row, pair, doc in zip(rows, ids[0], docs, strict=True):
        if row['convex_id']:
            pair[1] = row['convex_id'] = doc['_id'] = keys[doc['_creationTime']]
    snapshot = dict(snapshot, scope=json.dumps(scope), rollback_ids=json.dumps(ids))
    readback = put(docs, '--replace')
    mapping = bind_review_readback(snapshot, readback, rounds=rounds)
    assert len(mapping) == len(rows)
    retry = put(readback, '--replace')
    assert bind_review_readback(snapshot, retry[::-1], prior=mapping, rounds=rounds) == mapping
    for bad in (retry[1:], retry + retry[:1],
                [dict(retry[0], paperVersionReviewed='wrong')] + retry[1:],
                retry[:-1] + [dict(retry[-1], _id=retry[0]['_id'])],
                retry[:-1] + [dict(retry[-1], _id='changed')],
                retry[:-1] + [dict(retry[-1], _creationTime=retry[0]['_creationTime'])],
                put(docs, '--replace')):
        try:
            bind_review_readback(snapshot, bad, prior=mapping, rounds=rounds)
        except ValueError:
            continue
        raise AssertionError('Accepted corrupt or blindly replayed review')
    assert bind_review_readback(snapshot, put(retry, '--replace'), prior=mapping, rounds=rounds) == mapping
    assert read('r_rounds') == rounds
    for invalid in ([], rounds * 2, [dict(rounds[0], paperSlug='other')],
                    [dict(rounds[0], paperVersionReviewed='other')]):
        try:
            bind_review_readback(snapshot, retry, prior=mapping, rounds=invalid)
        except ValueError as error:
            assert 'round' in str(error)
        else:
            raise AssertionError('Accepted mismatched round')
    counts = {'reviews': len(mapping)}
    for index, (kind, table) in enumerate([('waves', 'readinessMetrics'),
                                          ('events', 'rigorEvents'), ('caps', 'papers')], 1):
        documents = []
        for row in scope[index]:
            item = {name: struct.unpack('>d', bytes.fromhex(row[key]))[0] if number else row[key]
                    for key, name, number in FIELDS[kind] if key != 'convex_id' and row[key] is not None}
            if kind == 'caps':
                item.update(number=item['slug'][-1], title='Fixture', shortTitle='Fixture',
                            targetJournal='PRD', status='active-drive-to-100', texPath='fixture.tex',
                            sitePdfPath='fixture.pdf', focusAreas=[])
            documents.append(item)
        assert documents
        saved = put(documents, '--replace', table)
        def canonical(values):
            def normalize(value):
                if type(value) in (int, float):
                    return ('number', struct.pack('>d', value).hex())
                if isinstance(value, list):
                    return tuple(map(normalize, value))
                if isinstance(value, dict):
                    return tuple((k, normalize(v)) for k, v in sorted(value.items()))
                return (type(value).__name__, value)
            return sorted(map(normalize, values), key=repr)
        assert canonical([{k: v for k, v in entry.items() if k not in ('_id', '_creationTime')}
                          for entry in saved]) == canonical(documents)
        assert canonical(put(saved, '--replace', table)) == canonical(saved)
        counts[kind] = len(saved)
    return counts


def main(snapshot=None):
    if not __debug__:
        raise RuntimeError('Assertions required')
    root = pathlib.Path.cwd()
    cli = pathlib.Path(os.environ['CONVEX_CLI']).absolute()
    backend = pathlib.Path(os.environ['CONVEX_LOCAL_BACKEND']).absolute()
    with tempfile.TemporaryDirectory(dir=root) as d:
        import contextlib
        with contextlib.chdir(d):
            pathlib.Path('package.json').write_text(json.dumps({'dependencies': {'convex': '*'}}))
            args = ['--instance-name', 'replay', '--instance-secret', secrets.token_hex(32)]
            key = sp.check_output([backend, 'keygen', 'admin-key', *args], text=True).strip()

            def port():
                with socket.socket() as s:
                    s.bind(('127.0.0.1', 0))
                    return str(s.getsockname()[1])
            p = port()
            url = 'http://127.0.0.1:' + p
            env = dict(PATH=os.environ['PATH'], HOME=d, CONVEX_SELF_HOSTED_URL=url, CONVEX_SELF_HOSTED_ADMIN_KEY=key, CI='1')

            def run(*cmd):
                r = sp.run([cli, *cmd], env=env, capture_output=True, text=True, timeout=22)
                if r.returncode:
                    raise RuntimeError('Local fixture CLI failed ' + r.stderr.replace(key, '[redacted]')[-350:])
                return r.stdout

            def put(rows, mode, table='papers_externalReviews'):
                pathlib.Path('rows.json').write_text(json.dumps(rows))
                run('import', '--table', table, mode, '--yes', 'rows.json')
                return read(table)

            def read(table):
                return json.loads(run('data', table, '--format', 'jsonArray', '--order', 'asc'))
            server = sp.Popen([backend, *args, '--disable-beacon', '-i', '127.0.0.1', '-p', p, '--site-proxy-port', port()], stdout=sp.DEVNULL, stderr=sp.DEVNULL)
            try:
                for i in range(80):
                    try:
                        urllib.request.urlopen(url + '/version', timeout=1).read()
                        assert server.poll() is None
                        break
                    except OSError:
                        time.sleep(0.1)
                else:
                    raise RuntimeError('startup')
                if snapshot is not None:
                    schema = root / 'convex/schema.ts'
                    content = schema.read_bytes() if schema.exists() else sp.check_output(
                        ['git', 'show', 'HEAD:convex/schema.ts'], cwd=root)
                    pathlib.Path('convex').mkdir()
                    pathlib.Path('convex/schema.ts').write_bytes(content)
                    pathlib.Path('node_modules').mkdir()
                    pathlib.Path('node_modules/convex').symlink_to(cli.resolve().parents[1])
                    run('deploy', '--yes', '--typecheck', 'disable', '--codegen', 'disable')
                    try:
                        put([{'test': 'invalid'}], '--append')
                    except RuntimeError as error:
                        assert 'reviewerLabel: v.string()' in str(error), str(error)
                    else:
                        raise AssertionError('Application schema did not reject invalid review')
                    return check_projection(snapshot, put, read)
                first = put([{'_creationTime': 100.25, 'test': 'original'}], '--append')
                print('initial clock', first[0]['_creationTime'])
                rows = first + [{'_creationTime': 1790000000000.125, 'test': 'native'}]
                second = put(rows, '--replace')
                print('retained', second[0] == first[0], 'native clock', second[1]['_creationTime'])
                assert second == put(second, '--replace')
                print('replay matched')
                assert first[0]['_creationTime'] == 100.25 and second[0] == first[0] and (second[1]['_creationTime'] == 1790000000000.125)
                retry = put(rows, '--replace')
                assert retry[1]['_id'] != second[1]['_id']
                assert put(second, '--replace') == second
                future = put(second + [{'_creationTime': 4102444800000.5, 'test': 'future'}], '--replace')
                assert future[-1]['_creationTime'] == 4102444800000.5
                print('Fractional timestamps preserved. Missing destination ID changed identity. Bound retry restored exact rows.')
            finally:
                server.terminate()
                server.wait(timeout=12)
if __name__ == '__main__':
    main()
