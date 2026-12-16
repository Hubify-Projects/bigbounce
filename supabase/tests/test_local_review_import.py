"""Test synthetic imports on an ephemeral loopback Convex backend only."""
import json, os, secrets, socket, subprocess as sp, tempfile, time, urllib.request, pathlib

def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    root = pathlib.Path.cwd()
    cli = pathlib.Path(os.environ['CONVEX_CLI']).absolute()
    backend = pathlib.Path(os.environ['CONVEX_LOCAL_BACKEND']).absolute()
    with tempfile.TemporaryDirectory(dir=root) as d:
        os.chdir(d)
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
                raise RuntimeError('Local fixture CLI failed')
            return r.stdout

        def put(rows, mode):
            pathlib.Path('rows.json').write_text(json.dumps(rows))
            run('import', '--table', 'reviews', mode, '--yes', 'rows.json')
            return json.loads(run('data', 'reviews', '--format', 'jsonArray', '--order', 'asc'))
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
