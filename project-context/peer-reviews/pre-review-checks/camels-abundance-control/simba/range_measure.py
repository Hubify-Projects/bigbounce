"""Reproduce with Python 3.12, h5py and numpy, from the CAMELS control directory."""
import hashlib
import io
import json
import math
from pathlib import Path
import time
from urllib.request import Request, urlopen

import h5py
import numpy as np

root = Path(__file__).resolve().parent
start = time.monotonic()
# Include the downloaded manifest and both earlier five-file eight-byte size probes.
prior = (root/'parameters.txt').stat().st_size + 2 * 5 * 8
budget = 120_000_000
transported = prior
cuts = [1e9, 1e10, 1e11]
names = [f'1P_p2_{s}' for s in ('n2','n1','0','1','2')]
base = 'https://users.flatironinstitute.org/~camels/FOF_Subfind/SIMBA/L25n256/1P/'
lines = (root/'parameters.txt').read_text().splitlines()
keys = lines[0].lstrip('#').split()
rows = {v[0]:dict(zip(keys,v,strict=True)) for line in lines[1:] if (v:=line.split()) and v[0] in names}
assert all(len({r[k] for r in rows.values()})==1 for k in keys[1:] if k!='sigma8')
amplitudes = [float(rows[n]['sigma8']) for n in names]
assert amplitudes==[.6,.7,.8,.9,1.] and rows[names[0]]['seed']=='67'

class RemoteFile(io.RawIOBase):
    def __init__(self,url):
        self.url=url
        self.pos=0
        self.cache={}
        self.bytes=0
        self.requests=0
        with urlopen(Request(url,method='HEAD'),timeout=30) as r:
            self.size=int(r.headers['Content-Length'])
            self.etag=r.headers['ETag']
            self.modified=r.headers['Last-Modified']
            assert self.etag and not self.etag.startswith('W/') and r.headers['Accept-Ranges']=='bytes'

    def tell(self):
        return self.pos

    def seek(self,offset,whence=0):
        self.pos=(0,self.pos,self.size)[whence]+offset
        assert self.pos>=0
        return self.pos

    def readinto(self,target):
        global transported
        limit=min(self.size,self.pos+len(target))
        initial=self.pos
        while self.pos<limit:
            first=self.pos//65536*65536
            last=min(self.size,first+65536)-1
            if first not in self.cache:
                length=last-first+1
                assert transported+length<=budget
                headers={'Range':f'bytes={first}-{last}','If-Match':self.etag,'Accept-Encoding':'identity'}
                with urlopen(Request(self.url,headers=headers),timeout=30) as r:
                    assert r.status==206 and r.headers['ETag']==self.etag
                    assert r.headers['Last-Modified']==self.modified
                    assert r.headers['Content-Range']==f'bytes {first}-{last}/{self.size}'
                    assert int(r.headers['Content-Length'])==length
                    data=r.read(length)
                    self.bytes+=len(data)
                    transported+=len(data)
                    self.requests+=1
                    assert len(data)==length
                    self.cache[first]=data
            stop=min(limit,last+1)
            target[self.pos-initial:stop-initial]=self.cache[first][self.pos-first:stop-first]
            self.pos=stop
        return self.pos-initial

receipts=[]
for name in names:
    remote=RemoteFile(f'{base}{name}/groups_090.hdf5')
    with h5py.File(remote,'r') as f:
        h=f['Header'].attrs
        assert h['NumFiles']==1 and abs(h['Redshift'])<1e-8 and h['BoxSize']==25000
        assert h['HubbleParam']==float(rows[name]['HubbleParam']) and h['Omega0']==float(rows[name]['Omega0'])
        m=f['Subhalo/SubhaloMassType']
        assert m.shape==(h['Nsubgroups_Total'],6)
        stars=m[:,4].astype('<f8')*1e10
        assert np.all(np.isfinite(stars) & (stars>=0))
        counts=[int((stars>=cut).sum()) for cut in cuts]
        receipts.append(dict(run=name,url=remote.url,etag=remote.etag,last_modified=remote.modified,
                             catalog_bytes=remote.size,range_payload_bytes=remote.bytes,range_requests=remote.requests,
                             redshift=float(h['Redshift']),box_ckpc_h=float(h['BoxSize']),subhalos=len(stars),
                             h=float(h['HubbleParam']),omega_m=float(h['Omega0']),
                             stellar_mass_Msun_h_le_f64_sha256=hashlib.sha256(stars.tobytes()).hexdigest(),
                             counts=counts))
    print(name,counts,remote.bytes,flush=True)
tng=json.loads((root.parent/'illustristng'/'step-sensitivity.json').read_text())
assert tng['sigma8']==amplitudes and tng['seed']==67
results=[]
for cut,c,t in zip(cuts,zip(*(r['counts'] for r in receipts)),tng['results'],strict=True):
    assert cut==t['cut']
    row=dict(cut=cut,counts=c,decreasing_intervals=[[amplitudes[i],amplitudes[i+1]] for i in range(4) if c[i]>c[i+1]])
    if min(c[0],c[1],c[3],c[4])>=20:
        narrow=2*math.log(c[3]/c[1])/math.log(.9/.7)
        wide=2*math.log(c[4]/c[0])/math.log(1/.6)
        row.update(narrow=narrow,wide=wide,delta=wide-narrow)
        if 'narrow' in t:
            row.update(narrow_minus_TNG=narrow-t['narrow'],wide_minus_TNG=wide-t['wide'])
    results.append(row)
output=dict(sigma8=amplitudes,seed=67,independent_seeds=1,results=results,receipts=receipts,
            prior_payload_bytes=prior,cumulative_HTTP_payload_bytes=transported,seconds=time.monotonic()-start,
            manifest_sha256=hashlib.sha256((root/'parameters.txt').read_bytes()).hexdigest())
(root/'range-result.json').write_text(json.dumps(output,indent=2)+'\n')
print(results,transported)
