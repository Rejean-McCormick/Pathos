#!/usr/bin/env python3
"""Build a PRIVATE v11-shaped rehearsal, never allocate or activate identities.
The proposed numeric Q/P correspondence is the owner's target, not a ratified
Framework allocation. All emitted IDs belong to a disposable rehearsal scope.
"""
import argparse, collections, hashlib, json, re, sqlite3, time, unicodedata
from pathlib import Path
import networkx as nx

NS='urn:kristal:rehearsal:pathos:01'
PROPS={'P279':'subclass of','P31':'instance of','P780':'symptoms and signs','P828':'has cause','P927':'anatomical location','P923':'medical examination','P924':'possible treatment','P5642':'risk factor','P1995':'health specialty'}
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def ro(p):return sqlite3.connect(Path(p).resolve().as_uri()+'?mode=ro',uri=True)
def write(p,v):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
def proposed(i):
    if not re.fullmatch('[QP][1-9][0-9]*',i):raise ValueError(i)
    return 'K'+i

def stage(layer,overlay,scope,out):
    start=time.monotonic();out.mkdir(parents=True,exist_ok=False)
    hashes={k:sha(v) for k,v in [('layered',layer),('overlay',overlay),('scope',scope)]}
    c=ro(layer);c.execute('ATTACH DATABASE ? AS ov',(Path(overlay).resolve().as_uri()+'?mode=ro',));c.execute('ATTACH DATABASE ? AS sc',(Path(scope).resolve().as_uri()+'?mode=ro',))
    nodes={q:(l,d,t) for q,l,d,t in c.execute("SELECT qid,english_label,english_description,tier FROM node WHERE tier!='review_periphery'")}
    db=sqlite3.connect(out/'staging-review.sqlite3');db.executescript('''
    CREATE TABLE assertion_evidence(ka TEXT, qid TEXT, pid TEXT, object_qid TEXT, claim_id TEXT, rank TEXT, claim_json TEXT, PRIMARY KEY(ka,claim_id));
    CREATE TABLE wikidata_review(qid TEXT,pid TEXT,object_qid TEXT,claim_id TEXT,reason TEXT,PRIMARY KEY(qid,pid,claim_id));
    CREATE TABLE annotation_projection(source TEXT,locator TEXT,disease_key TEXT,feature_key TEXT,active_feature_key TEXT,kind TEXT,disease_qid TEXT,feature_qid TEXT,disposition TEXT,PRIMARY KEY(source,locator));
    CREATE TABLE relation_projection(source_id TEXT,locator TEXT,ordinal INTEGER,subject_key TEXT,object_key TEXT,predicate TEXT,kind TEXT,subject_qid TEXT,object_qid TEXT,disposition TEXT,PRIMARY KEY(source_id,locator,ordinal));
    CREATE TABLE label_preview(qid TEXT PRIMARY KEY,proposed_kq TEXT,english_label TEXT,english_description TEXT,tier TEXT);
    CREATE TABLE source_provenance(ks TEXT PRIMARY KEY,source_system TEXT,snapshot TEXT,evidence_database_sha256 TEXT);
    CREATE TABLE rehearsal_decision(decision_id TEXT PRIMARY KEY,local_id TEXT,decision TEXT CHECK(decision IN ('accept','reject','defer')),reviewer TEXT,rationale TEXT,evidence_ref TEXT);
    ''')
    db.executemany('INSERT INTO label_preview VALUES(?,?,?,?,?)',((q,proposed(q),*v) for q,v in sorted(nodes.items())))
    candidates=collections.defaultdict(list);counts=collections.Counter()
    for q,p,o,cid,rank,status,raw in c.execute('SELECT qid,pid,object_qid,claim_id,rank,status,claim_json FROM wd_evidence'):
        reason=status
        if status=='typed_candidate' and q in nodes and o in nodes and q!=o and p in PROPS:
            claim=json.loads(raw);snak=claim.get('mainsnak',{});val=snak.get('datavalue',{}).get('value',{})
            if rank in ('normal','preferred') and claim.get('rank')==rank and snak.get('property')==p and snak.get('snaktype')=='value' and isinstance(val,dict) and val.get('id')==o and not claim.get('qualifiers'):
                candidates[q,p,o].append((cid,rank,raw));continue
            reason='raw_statement_mismatch_or_qualified'
        elif status=='typed_candidate':reason='outside_priority_or_self'
        counts[reason]+=1;db.execute('INSERT INTO wikidata_review VALUES(?,?,?,?,?)',(q,p,o,cid,reason))
    # Keep all cyclic components in a separate review queue. Do not pick a winner.
    tax=nx.DiGraph((q,o) for q,p,o in candidates if p=='P279');cyc={q:i for i,group in enumerate(nx.strongly_connected_components(tax)) if len(group)>1 for q in group}
    assertions=[];pc=collections.Counter();removed=0
    for (q,p,o),rows in sorted(candidates.items()):
        if p=='P279' and q in cyc and cyc.get(o)==cyc[q]:
            removed+=1
            for cid,rank,raw in rows:db.execute('INSERT INTO wikidata_review VALUES(?,?,?,?,?)',(q,p,o,cid,'taxonomy_cycle_review'));counts['taxonomy_cycle_review']+=1
            continue
        # deterministic REHEARSAL-only token, not persistent KA allocation
        ka='KA'+str(int(hashlib.sha256((NS+'|'+q+'|'+p+'|'+o).encode()).hexdigest()[:32],16))
        assertions.append({'id':ka,'subject':proposed(q),'predicate':proposed(p),'object':{'kind':'entity','id':proposed(o)},'sources':['KS1']});pc[p]+=1
        db.executemany('INSERT INTO assertion_evidence VALUES(?,?,?,?,?,?,?)',((ka,q,p,o,cid,rank,raw) for cid,rank,raw in rows))
    assert nx.is_directed_acyclic_graph(nx.DiGraph((a['subject'],a['object']['id']) for a in assertions if a['predicate']=='KP279'))
    db.execute('INSERT INTO source_provenance VALUES(?,?,?,?)',('KS1','Wikidata','2026-09-22 local scoped extraction',hashes['scope']))
    valid={k:q for k,q in c.execute("SELECT key,qid_candidate FROM ov.entity WHERE new_status='single_exact_candidate_review' AND partial_search=0 AND exact_conflict=0 AND qid_candidate IS NOT NULL")}
    def disposition(a,b,kind,branch='consistent'):
        if kind=='negative_or_zero_frequency_evidence':return 'negative_evidence_only'
        if branch!='consistent':return 'source_semantics_review'
        if not a or not b:return 'identity_review'
        if a==b:return 'self_relation_review'
        if kind=='phenotypic_abnormality':return 'typed_phenotype_candidate'
        return 'typed_source_review'
    ac=collections.Counter();rc=collections.Counter()
    for s,l,d,f,af,k,br in c.execute('SELECT source,locator,disease_key,feature_key,active_feature_key,kind,branch_status FROM annotation'):
        a,b=valid.get(d),valid.get(af or f); st=disposition(a,b,k,br);ac[k,st]+=1
        db.execute('INSERT INTO annotation_projection VALUES(?,?,?,?,?,?,?,?,?)',(s,l,d,f,af,k,a,b,st))
    for s,l,i,a,p,b,k in c.execute('SELECT source_id,locator,ordinal,subject_key,predicate,object_key,kind FROM source_relation'):
        q,o=valid.get(a),valid.get(b);st=disposition(q,o,k);rc[k,st]+=1
        db.execute('INSERT INTO relation_projection VALUES(?,?,?,?,?,?,?,?,?,?)',(s,l,i,a,b,p,k,q,o,st))
    db.commit();assert db.execute('PRAGMA integrity_check').fetchone()==('ok',)
    en=sorted(proposed(q) for q in nodes);pr=sorted(proposed(p) for p in pc);ids=[{'id':i,'kind':k,'status':'provisional'} for seq,k in [(en,'entity'),(pr,'property'),(['KS1'],'source'),([a['id'] for a in assertions],'assertion')] for i in seq]
    assert len({x['id'] for x in ids})==len(ids)
    base={'schema_version':'11.0','namespace_id':NS}
    registry={**base,'artifact_type':'kristal_identity_registry','registry_id':'pathos-rehearsal-registry-01','identities':ids}
    graph={**base,'artifact_type':'kristal_semantic_graph','graph_id':'pathos-rehearsal-graph-01','entities':en,'properties':pr,'sources':['KS1'],'assertions':assertions}
    cross={'schema_version':'11.0','artifact_type':'kristal_external_crosswalk','crosswalk_id':'pathos-rehearsal-crosswalk-01','source_snapshot':hashes['scope'],'mappings':[{'mapping_id':'candidate-'+i,'local_ref':{'namespace_id':NS,'id':i},'external_ref':{'system':'wikidata','id':i[1:]},'relation':'exactMatch','status':'candidate'} for i in en+pr]}
    catalog={**base,'artifact_type':'kristal_dictionary_catalog','catalog_id':'pathos-rehearsal-catalog-01','languages':[{'tag':'en','fallbacks':[],'layers':[]}]}
    # English preview is deliberately NOT a trusted catalog layer.
    lex={**base,'artifact_type':'kristal_lexical_dictionary','lexicon_id':'pathos-rehearsal-english-preview','language':'en','entries':[{'semantic_id':proposed(q),'status':'resolved','preferred_term':unicodedata.normalize('NFC',v[0])} if v[0] and v[0].strip() else {'semantic_id':proposed(q),'status':'missing'} for q,v in sorted(nodes.items())]+[{'semantic_id':proposed(p),'status':'resolved','preferred_term':PROPS[p]} for p in sorted(pc)]}
    for name,doc in [('identity-registry.json',registry),('semantic-graph.json',graph),('external-crosswalk.json',cross),('dictionaries/catalog.json',catalog),('english-preview.json',lex)]:write(out/name,doc)
    evidence=db.execute('select count(*) from assertion_evidence').fetchone()[0];wdreview=db.execute('select count(*) from wikidata_review').fetchone()[0];db.close();c.close()
    report={'status':'unregistered_private_rehearsal','namespace':NS,'input_sha256':hashes,'canonical_allocations':0,'accepted_crosswalks':0,'clinical_use':False,'publication_authorized':False,'entities':len(en),'properties':len(pr),'registry_provisional_ids':len(ids),'assertion_candidates':len(assertions),'wikidata_evidence_rows':evidence,'wikidata_review_rows':wdreview,'assertions_by_property':dict(pc),'wikidata_review_reasons':dict(counts),'cycle_components':len(set(cyc.values())),'cycle_nodes':len(cyc),'cycle_edges_held':removed,'english_preview_labels':sum(x['status']=='resolved' for x in lex['entries']),'trusted_english_entries':0,'annotation_projection':[[*k,v] for k,v in sorted(ac.items())],'relation_projection':[[*k,v] for k,v in sorted(rc.items())],'elapsed_seconds':round(time.monotonic()-start,2)}
    assert evidence+wdreview==182353 and sum(ac.values())==403315 and sum(rc.values())==215464
    write(out/'report.json',report);print(json.dumps(report,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('layer','overlay','scope','out'):p.add_argument('--'+n,type=Path,required=True)
    stage(**vars(p.parse_args()))
