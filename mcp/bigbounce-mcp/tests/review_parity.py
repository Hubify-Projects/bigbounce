"""Compare bracketed Convex exports against atomic SQL digests, without logging contents."""
import hashlib,json,re,sys
from pathlib import Path

schema={
 'findings':'round_id paper_slug reviewer_name finding_id classification location claim proposed_fix truth_audit_verdict truth_audit_evidence closure_status closure_commit closure_artifact closure_note closed_at',
 'r_rounds':'paper_slug paper_version_reviewed round_label source vendors dispatched_at completed_at prompt_text',
 'pathc_caveats':'paper_slug label description status closure_method closure_artifact closure_commit closure_note closed_at'}
def digest(kind,row):
    fields={re.sub('[A-Z]',lambda m:'_'+m[0].lower(),k):v for k,v in row.items() if k not in ['_id','_creationTime']}
    names=schema[kind].split()
    if len(fields)!=len(row)-2 or not set(fields)<=set(names):raise ValueError('schema drift')
    body={k:fields.get(k) for k in sorted(names,key=lambda x:(len(x),x))}
    return hashlib.sha256(json.dumps(body,ensure_ascii=False,allow_nan=False).encode()).hexdigest()

def check(before,sql,after):
    if set(before)!=set(schema) or before!=after:raise ValueError('unstable export')
    expected={}
    for kind,rows in before.items():
        if not rows or len(rows)>=1000:raise ValueError('empty or potentially truncated')
        for r in rows:
            key=(kind,r['_id'])
            if not key[1] or key in expected:raise ValueError('source identity')
            expected[key]=digest(kind,r)
    rounds={r['_id']:r['paperSlug'] for r in before['r_rounds']}
    if any(not r['paperSlug'] or rounds.get(r['roundId'])!=r['paperSlug'] for r in before['findings']):
        raise ValueError('round linkage')
    actual={}
    for r in sql:
        key=(r['kind'],r['convex_id'])
        if not key[1] or key in actual:raise ValueError('unmapped or duplicate SQL identity')
        actual[key]=r['digest']
    if actual!=expected:raise ValueError('record drift')
    return {k:len(v) for k,v in before.items()}

def read(ext):
    return {k:json.loads(Path(k+'.'+ext).read_text()) for k in schema}
if __name__=='__main__':
    print(check(read('json'),json.loads(Path('sql.json').read_text()),read('after')))
