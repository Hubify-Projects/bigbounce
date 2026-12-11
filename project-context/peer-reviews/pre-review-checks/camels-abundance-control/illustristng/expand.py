import hashlib
import json
import math
from pathlib import Path
import shutil
import time
import urllib.request

import h5py
import numpy as np

root = Path(__file__).resolve().parent
names = [f'1P_p2_{x}' for x in ['n2', 'n1', '0', '1', '2']]
new = [names[i] for i in [0, 2, 4]]
base = 'https://users.flatironinstitute.org/~camels/FOF_Subfind/IllustrisTNG/L25n256/1P/'
lines = (root / 'parameters.txt').read_text().splitlines()
keys = lines[0].lstrip('#').split()
rows = {v[0]: dict(zip(keys, v, strict=True)) for line in lines[1:] if (v := line.split()) and v[0] in names}
for key in keys[1:]:
    if key != 'sigma8':
        assert len({r[key] for r in rows.values()}) == 1
amplitudes = [float(rows[n]['sigma8']) for n in names]
assert amplitudes == [0.6, 0.7, 0.8, 0.9, 1.0] and rows[names[0]]['seed'] == '67'
sizes = {}
for name in new:
    url = f'{base}{name}/groups_090.hdf5'
    with urllib.request.urlopen(urllib.request.Request(url, headers={'Range':'bytes=0-7'}), timeout=30) as r:
        assert r.status == 206 and r.read(8) == b'\x89HDF\r\n\x1a\n'
        sizes[name] = int(r.headers['Content-Range'].split('/')[1])
assert sum(sizes.values()) + 24 <= 100_000_000
receipts = []
for name in new:
    url = f'{base}{name}/groups_090.hdf5'
    start = time.monotonic()
    tmp = root / (name + '.part')
    with urllib.request.urlopen(url, timeout=30) as r, tmp.open('wb') as out:
        assert r.status == 200
        for _ in range(0, sizes[name], 1024*1024):
            out.write(r.read(min(1024*1024,sizes[name]-out.tell())))
    assert tmp.stat().st_size == sizes[name]
    tmp.rename(root / (name + '.hdf5'))
    with (root / (name + '.hdf5')).open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    receipts.append(dict(name=name,url=url,bytes=sizes[name],sha256=digest,seconds=time.monotonic()-start))
(root/'expansion-acquisition.json').write_text(json.dumps(receipts,indent=2)+'\n')
cuts = [1e9, 1e10, 1e11]
counts = []
for name in names:
    with h5py.File(root / (name + '.hdf5'),'r') as f:
        h=f['Header'].attrs
        assert h['NumFiles']==1 and abs(h['Redshift'])<1e-8 and h['BoxSize']==25000
        assert h['HubbleParam']==0.6711 and h['Omega0']==0.3
        m=f['Subhalo/SubhaloMassType']
        assert m.shape==(h['Nsubgroups_Total'],6)
        stars=m[:,4].astype(float)*1e10
        assert np.all(np.isfinite(stars) & (stars>=0))
        counts.append([int(np.sum(stars>=cut)) for cut in cuts])
results=[]
for cut, c in zip(cuts,zip(*counts),strict=True):
    violations=[[amplitudes[i],amplitudes[i+1]] for i in range(4) if c[i]>c[i+1]]
    row=dict(cut=cut,counts=c,decreasing_intervals=violations)
    if min(c[0],c[1],c[3],c[4])>=20:
        narrow=2*math.log(c[3]/c[1])/math.log(.9/.7)
        wide=2*math.log(c[4]/c[0])/math.log(1/.6)
        row.update(narrow=narrow,wide=wide,delta=wide-narrow,
                   fractional_delta=(wide-narrow)/narrow if narrow else None)
    results.append(row)
output=dict(sigma8=amplitudes,results=results,seed=67,independent_seeds=1)
(root/'step-sensitivity.json').write_text(json.dumps(output,indent=2)+'\n')
print(output)
