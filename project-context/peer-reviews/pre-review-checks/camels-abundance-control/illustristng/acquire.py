import hashlib
import json
import shutil
import time
import urllib.request
from pathlib import Path

root = Path(__file__).resolve().parent
base = 'https://users.flatironinstitute.org/~camels/'
files = {'parameters.txt': 'Parameters/IllustrisTNG/CosmoAstroSeed_IllustrisTNG_L25n256_1P.txt'}
for suffix in ['n1', '1']:
    run = f'1P_p2_{suffix}'
    files[run + '.hdf5'] = f'FOF_Subfind/IllustrisTNG/L25n256/1P/{run}/groups_090.hdf5'

receipts = []
for name, path in files.items():
    start = time.monotonic()
    with urllib.request.urlopen(base + path, timeout=60) as response:
        if response.status != 200:
            raise RuntimeError(f'{name} unexpected HTTP {response.status}')
        tmp = root / (name + '.part')
        with tmp.open('wb') as out:
            shutil.copyfileobj(response, out)
    tmp.replace(root / name)
    with (root / name).open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    receipts.append(dict(file=name, url=base + path, bytes=(root / name).stat().st_size,
                         sha256=digest, seconds=time.monotonic()-start))
(root / 'acquisition.json').write_text(json.dumps(receipts, indent=2)+'\n')
