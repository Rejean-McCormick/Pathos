#!/usr/bin/env python3
"""Export a reviewed hierarchy subset to native v11-shaped draft documents.
The owner must supply a ratified namespace, explicit reviews and persistent KA/KS allocations.
No register/activate/publish operations. Only P279 candidates supported here.
"""
import argparse,json,re,sqlite3,sys
from pathlib import Path
from pathos_compile import read_only,QID,sha

def build(c,ledger):
    ns=ledger['namespace_id']; snapshot=ledger['source_snapshot']
    if not ns or not snapshot:raise ValueError('Namespace and source snapshot required')
    if ledger.get('status')!='owner_reviewed_export_request':raise ValueError('Explicit reviewed export request required')
    metadata=dict(c.execute('SELECT key,value FROM metadata'))
    if json.loads(metadata['wikidata_scan']).get('status')!='completed':raise ValueError('No completed Wikidata claim extraction')
    scan=json.loads(metadata['wikidata_scan'])
    if snapshot!=scan.get('source_sha256'):raise ValueError('Reviewed Wikidata snapshot must equal extracted dump SHA-256')
    ids={}; sources={}; refs={}; cross=[]; assertions=[]; provenance=[]
    def identity(i,kind):
        prefix={'entity':'KQ','property':'KP','source':'KS','assertion':'KA'}[kind]
        if not re.fullmatch(prefix+r'[1-9][0-9]*',i):raise ValueError('Invalid '+kind+' allocation')
        if i in ids and ids[i]['kind']!=kind:raise ValueError('Identity collision')
        ids[i]={'id':i,'kind':kind,'status':'provisional'}
    for x in ledger['sources']:
        if x['source_id'] in sources or x['ks'] in sources.values():raise ValueError('Duplicate source allocation')
        identity(x['ks'],'source');sources[x['source_id']]=x['ks']
    wd_source=sources['wikidata:'+snapshot]
    def reviewed(x):
        if not x.get('decision_id') or not x.get('evidence_source_ids'):raise ValueError('Review evidence missing')
        evidence=[sources[v] for v in x['evidence_source_ids']]
        if wd_source not in evidence:raise ValueError('Wikidata source evidence required')
        return {'method':'human','decision_id':x['decision_id'],'evidence_refs':sorted(set(evidence))}
    cross_by_q={}
    for x in ledger['identities']:
        key,q=x['key'],x['qid'];
        if not QID.fullmatch(q) or key in refs:raise ValueError('Invalid/duplicate identity review')
        candidates={r[0] for r in c.execute("SELECT DISTINCT qid FROM wd_claim WHERE key=? AND rank<>'deprecated'",(key,))}
        if candidates!={q}:raise ValueError('Identity not uniquely matched; hold for review: '+key)
        kid='K'+q;identity(kid,'entity');refs[key]=kid
        review=reviewed(x)
        if q in cross_by_q:
            # One Wikidata crosswalk per local identity; all source-key decisions stay in provenance.
            if cross_by_q[q]['review']!=review:raise ValueError('Shared QID requires one consistent merge decision: '+q)
        else:
            m={'mapping_id':'map-'+q,'local_ref':{'namespace_id':ns,'id':kid},'external_ref':{'system':'wikidata','id':q},'relation':'exactMatch','status':'accepted','review':review};cross_by_q[q]=m;cross.append(m)
        provenance.append({'kind':'identity_review','review':x,'wikidata_claims':[dict(zip(['claim_id','rank','revision'],r)) for r in c.execute('SELECT claim_id,rank,revision FROM wd_claim WHERE key=? AND qid=?',(key,q))]})
    prop=ledger['subclass_property'];
    if prop['pid']!='P279':raise ValueError('Only subclass property supported')
    identity('KP279','property');cross.append({'mapping_id':'map-P279','local_ref':{'namespace_id':ns,'id':'KP279'},'external_ref':{'system':'wikidata','id':'P279'},'relation':'exactMatch','status':'accepted','review':reviewed(prop)})
    used_ka=set();used_edges=set()
    for x in ledger['assertions']:
        edge=(x['source_id'],x['locator'],x['ordinal']);ka=x['ka']
        if ka in used_ka or edge in used_edges or not x.get('decision_id'):raise ValueError('Missing/duplicate assertion review')
        used_ka.add(ka);used_edges.add(edge)
        row=c.execute('SELECT subject,object,wikidata_property_candidate,status FROM edge_candidate WHERE source_id=? AND locator=? AND ordinal=?',edge).fetchone()
        if not row or row[2:]!=('P279','identity_pending'):raise ValueError('Not a supported positive hierarchy edge')
        a,b=refs[row[0]],refs[row[1]]
        if a==b:raise ValueError('Review would create a self-loop')
        identity(ka,'assertion');assertions.append({'id':ka,'subject':a,'predicate':'KP279','object':{'kind':'entity','id':b},'sources':[sources[edge[0]]]});provenance.append({'kind':'assertion_review','review':x})
    if not assertions:raise ValueError('No reviewed assertions')
    # Deduplicated DAG cycle check: no assertion can introduce a hierarchy loop.
    from collections import defaultdict,deque
    adjacency=defaultdict(set);indeg=defaultdict(int)
    for a in assertions:
        u,v=a['subject'],a['object']['id'];indeg.setdefault(u,0)
        if v not in adjacency[u]:adjacency[u].add(v);indeg[v]+=1
    queue=deque(k for k,v in indeg.items() if v==0);seen=0
    while queue:
        u=queue.popleft();seen+=1
        for v in adjacency[u]:
            indeg[v]-=1
            if indeg[v]==0:queue.append(v)
    if seen!=len(indeg):raise ValueError('Reviewed hierarchy would contain a cycle')
    common={'schema_version':'11.0','namespace_id':ns}
    reg={**common,'artifact_type':'kristal_identity_registry','registry_id':ledger['registry_id'],'identities':sorted(ids.values(),key=lambda x:x['id'])}
    graph={**common,'artifact_type':'kristal_semantic_graph','graph_id':ledger['graph_id'],'entities':sorted(set(refs.values())),'properties':['KP279'],'sources':sorted(sources.values()),'assertions':sorted(assertions,key=lambda x:x['id'])}
    cw={'schema_version':'11.0','artifact_type':'kristal_external_crosswalk','crosswalk_id':ledger['crosswalk_id'],'source_snapshot':snapshot,'mappings':cross}
    cat={**common,'artifact_type':'kristal_dictionary_catalog','catalog_id':ledger['catalog_id'],'languages':[{'tag':'en','fallbacks':[],'layers':[]}]}
    return reg,graph,cw,cat,provenance

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--candidates',required=True,type=Path);p.add_argument('--review-ledger',required=True,type=Path);p.add_argument('--framework',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'scripts'));from qualify_framework_v11 import verify_pin
    framework=a.framework.resolve();verify_pin(framework);sys.path.insert(0,str(framework/'tools/v11'));import validate_v11 as v
    ledger=json.loads(a.review_ledger.read_text(encoding='utf-8'))
    if ledger['candidate_sha256']!=sha(a.candidates):raise ValueError('Reviewed candidate database hash mismatch')
    with read_only(a.candidates) as c:reg,graph,cw,cat,prov=build(c,ledger)
    v.validate_documents(registry=reg,graph=graph,crosswalk=cw,lexicons=[]);v.validate_schema(cat,'kristal-dictionary-catalog.schema.json')
    if a.output.exists():raise ValueError('Output already exists')
    a.output.mkdir(parents=True)
    for name,data in [('registry',reg),('graph',graph),('crosswalk',cw),('catalog',cat),('review-provenance',{'status':'private_draft_unregistered','sources':ledger['sources'],'decisions':prov})]:
        (a.output/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Schema- and reference-valid private native drafts; no registration, activation or clinical qualification.')
if __name__=='__main__':main()
