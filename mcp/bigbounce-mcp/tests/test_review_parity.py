from review_parity import check,digest
from copy import deepcopy
a={
 'r_rounds':[dict(_id='r1',_creationTime=1,paperSlug='one',vendors=['v'],promptText='prompt'),
             dict(_id='r2',_creationTime=2,paperSlug='two',vendors=[])],
 'findings':[dict(_id='f1',_creationTime=1,paperSlug='one',roundId='r1',truthAuditEvidence='evidence')],
 'pathc_caveats':[dict(_id='c1',_creationTime=1,paperSlug='one',closureNote='note')]}
b=[dict(kind=k,convex_id=r['_id'],digest=digest(k,r)) for k,rows in a.items() for r in rows]
c=deepcopy(a)
def reject(label,x,y,z,expected):
    try:check(x,y,z)
    except ValueError as e:
        if str(e)!=expected:raise
        print(label,'denied')
    else:raise RuntimeError(label)
print(check(a,b,c))
reject('missing SQL row',a,b[1:],c,'record drift')
reject('duplicate SQL row',a,b+b[:1],c,'unmapped or duplicate SQL identity')
reject('new SQL-only row',a,b+[dict(b[0],convex_id=None)],c,'unmapped or duplicate SQL identity')
for kind,field in [('findings','truthAuditEvidence'),('r_rounds','promptText'),('pathc_caveats','closureNote')]:
    x=deepcopy(a)
    x[kind][0][field]='synthetic change'
    reject(field,x,b,x,'record drift')
    reject('concurrent change',a,b,x,'unstable export')
x=deepcopy(a)
x['findings'][0]['roundId']='unmapped'
reject('orphan',x,b,x,'round linkage')
x['findings'][0]['roundId']=next(r['_id'] for r in x['r_rounds'] if r['paperSlug']!=x['findings'][0]['paperSlug'])
reject('cross-paper link',x,b,x,'round linkage')
