#!/usr/bin/env python3
"""Compile private intake into a loss-aware Wikidata alignment candidate index.
No canonical writes, no Git, no network. Source occurrences retain evidence locators.
"""
import argparse, bz2, collections, csv, hashlib, json, re, sqlite3, time
from pathlib import Path

PIDS={'MONDO':'P5270','ORPHA':'P1550','HP':'P3841','ICD11F':'P7807','ICD11MMS':'P7329','OMIM':'P492','DOID':'P699'}
REVERSE={v:k for k,v in PIDS.items()}
PREDICATES={'is_a':'P279','hpo:is_a':'P279'}  # candidate only, never used for auto-admission
QID=re.compile(r'Q[1-9][0-9]*\Z')

def norm(v):
    if not v: return None
    v=v.strip()
    m=re.fullmatch(r'https?://purl.obolibrary.org/obo/(MONDO|HP|DOID)_(\d+)',v)
    if m: v=m[1]+':'+m[2]
    m=re.fullmatch(r'https?://id.who.int/icd/entity/(\d+)',v)
    if m:v='ICD11F:'+m[1]
    if ':' not in v:return None
    system,value=v.split(':',1)
    system={'Orphanet':'ORPHA','ORPHANET':'ORPHA','HPO':'HP','icd11.foundation':'ICD11F'}.get(system,system)
    if system not in PIDS or not value:return None
    if system in {'MONDO','HP'}:
        if not re.fullmatch(r'\d{7}',value):return None
    elif system=='ICD11MMS':
        if not re.fullmatch(r'[A-Z0-9]{2,8}(?:\.[A-Z0-9]{1,6})?',value):return None
    elif not re.fullmatch(r'[0-9]+',value):return None
    return system+':'+value

def external_value(pid,value):
    system=REVERSE[pid]
    if system in {'MONDO','HP','DOID'} and value.startswith(system+':'):return norm(value)
    return norm(system+':'+value)

def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def j(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))

def read_only(p):return sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)

SCHEMA='''
CREATE TABLE key_candidate(key TEXT PRIMARY KEY, system TEXT NOT NULL, property TEXT NOT NULL);
CREATE TABLE key_evidence(key TEXT NOT NULL REFERENCES key_candidate(key), source_id TEXT NOT NULL, locator TEXT NOT NULL, role TEXT NOT NULL, PRIMARY KEY(key,source_id,locator,role));
CREATE TABLE english_label(key TEXT NOT NULL REFERENCES key_candidate(key), label TEXT NOT NULL, source_id TEXT NOT NULL, locator TEXT NOT NULL, PRIMARY KEY(key,label,source_id,locator));
CREATE TABLE mapping_candidate(subject TEXT NOT NULL, object TEXT NOT NULL, relation TEXT NOT NULL, source_id TEXT NOT NULL, locator TEXT NOT NULL, PRIMARY KEY(subject,object,relation,source_id,locator));
CREATE TABLE edge_candidate(source_id TEXT NOT NULL, locator TEXT NOT NULL, ordinal INTEGER NOT NULL, subject TEXT NOT NULL, predicate TEXT NOT NULL, object TEXT NOT NULL, wikidata_property_candidate TEXT, status TEXT NOT NULL, PRIMARY KEY(source_id,locator,ordinal));
CREATE TABLE wd_claim(key TEXT NOT NULL REFERENCES key_candidate(key), qid TEXT NOT NULL, property TEXT NOT NULL, claim_id TEXT NOT NULL, rank TEXT NOT NULL, revision TEXT, PRIMARY KEY(key,qid,claim_id));
CREATE TABLE wd_item(qid TEXT PRIMARY KEY, english_label TEXT, revision TEXT);
CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
'''

def add_key(c,key,source,loc,role,label=None):
    if not key:return
    sys=key.split(':',1)[0];c.execute('INSERT OR IGNORE INTO key_candidate VALUES(?,?,?)',(key,sys,PIDS[sys]))
    c.execute('INSERT OR IGNORE INTO key_evidence VALUES(?,?,?,?)',(key,source,loc,role))
    if label:c.execute('INSERT OR IGNORE INTO english_label VALUES(?,?,?,?)',(key,label,source,loc))

def compile_intake(old,c):
    count=collections.Counter()
    for s,l,k,e,lang,label,payload in old.execute('SELECT source_id,locator,kind,external_id,locale,label,payload FROM source_record'):
        key=norm(e)
        # Only entity-like records are direct identity evidence. Annotation rows are occurrences, not entities.
        if k in {'mondo_node','hpo-terme','orphanet_product1','orphanet_classification_occurrence','orphadata-maladie'}:
            p=json.loads(payload) if k=='mondo_node' else {}
            if k=='mondo_node' and (p.get('type')!='CLASS' or p.get('meta',{}).get('deprecated')):
                count['mondo_nonactive_or_nonclass']+=1;continue
            add_key(c,key,s,l,'source_concept',label if lang=='en' else None)
            if k=='mondo_node' and key and key.startswith('MONDO:'):
                # xrefs do NOT imply equivalence. Exact/close SKOS assertions are separate.
                for x in p.get('meta',{}).get('xrefs',[]):
                    target=norm(x.get('val'))
                    if target:
                        add_key(c,target,s,l,'xref_target');c.execute('INSERT OR IGNORE INTO mapping_candidate VALUES(?,?,?,?,?)',(key,target,'source_xref_unspecified',s,l))
                for x in p.get('meta',{}).get('basicPropertyValues',[]):
                    pred=x.get('pred','');target=norm(x.get('val'))
                    if target and pred in {'http://www.w3.org/2004/02/skos/core#exactMatch','http://www.w3.org/2004/02/skos/core#closeMatch','http://www.w3.org/2004/02/skos/core#broadMatch','http://www.w3.org/2004/02/skos/core#narrowMatch','http://www.w3.org/2004/02/skos/core#relatedMatch'}:
                        add_key(c,target,s,l,'mapping_target');c.execute('INSERT OR IGNORE INTO mapping_candidate VALUES(?,?,?,?,?)',(key,target,pred,s,l))
    for s,l,lang,f,code in old.execute('SELECT source_id,locator,locale,foundation_uri,code FROM icd_row'):
        add_key(c,norm(f),s,l,'icd_foundation_reference')
        add_key(c,norm('ICD11MMS:'+code) if code else None,s,l,'icd_mms_code')
    for s,l,n,a,p,b,data in old.execute('SELECT source_id,locator,ordinal,subject,predicate,object,payload FROM relation'):
        ka,kb=norm(a),norm(b)
        if p=='orphanet:external_mapping':
            if ka and kb:
                add_key(c,ka,s,l,'mapping_subject');add_key(c,kb,s,l,'mapping_target')
                rel=json.loads(data).get('relation') or 'unspecified'
                c.execute('INSERT OR IGNORE INTO mapping_candidate VALUES(?,?,?,?,?)',(ka,kb,rel,s,l))
            continue
        if ka:add_key(c,ka,s,l,'relation_endpoint')
        if kb:add_key(c,kb,s,l,'relation_endpoint')
        prop=PREDICATES.get(p)
        status='identity_pending' if ka and kb and prop else 'semantic_review_required'
        if p=='hpo:annotation_negative':status='negative_annotation_not_exclusion'
        c.execute('INSERT INTO edge_candidate VALUES(?,?,?,?,?,?,?,?)',(s,l,n,ka or a,p,kb or b,prop,status))
    c.commit();return count

def dump_items(path):
    opener=bz2.open if path.suffix=='.bz2' else open
    # One decompression pass. Scan literal property tokens before parsing full entities.
    # Hash of original compressed bytes is computed separately for the acquisition receipt.
    tokens=tuple(('"'+v+'"').encode('ascii') for v in PIDS.values())
    with opener(path,'rb') as f:
        for raw in f:
            raw=raw.strip().rstrip(b',')
            if not raw or raw in (b'[',b']'):continue
            # Official line-oriented JSON dump; not arbitrary pretty-printed JSON.
            yield json.loads(raw) if any(t in raw for t in tokens) else None

def align_dump(c,path):
    wanted={r[0] for r in c.execute('SELECT key FROM key_candidate')}
    rows=0; matched=0
    for item in dump_items(path):
        rows+=1
        if rows%1000000==0: print(f'Wikidata entities scanned: {rows:,}; matched items: {matched:,}',flush=True)
        if item is None:continue
        q=item.get('id','')
        if not QID.fullmatch(q):continue
        rev=item.get('lastrevid');hit=False
        for pid in PIDS.values():
            for claim in item.get('claims',{}).get(pid,[]):
                snak=claim.get('mainsnak',{});v=snak.get('datavalue',{}).get('value');rank=claim.get('rank','unknown');cid=claim.get('id')
                if snak.get('snaktype')!='value' or not isinstance(v,str) or rank not in {'normal','preferred','deprecated'} or not cid:continue
                key=external_value(pid,v)
                if key not in wanted:continue
                c.execute('INSERT OR IGNORE INTO wd_claim VALUES(?,?,?,?,?,?)',(key,q,pid,cid,rank,str(rev) if rev else None));hit=True
        if hit:
            matched+=1;c.execute('INSERT OR REPLACE INTO wd_item VALUES(?,?,?)',(q,item.get('labels',{}).get('en',{}).get('value'),str(rev) if rev else None))
        if rows%1000000==0:c.commit()
    c.commit();return rows,matched

def audit(c,scan,counts,elapsed):
    scalar=lambda s:c.execute(s).fetchone()[0]
    result={'status':'private_alignment_candidates_not_canon','wikidata_scan':scan,'canonical_identities_allocated':0,'clinical_use':False,'elapsed_seconds':round(elapsed,2),'keys_by_system':dict(c.execute('SELECT system,count(*) FROM key_candidate GROUP BY system')),'key_evidence':scalar('SELECT count(*) FROM key_evidence'),'english_labeled_keys':scalar('SELECT count(DISTINCT key) FROM english_label'),'mapping_candidates':scalar('SELECT count(*) FROM mapping_candidate'),'edge_candidates':scalar('SELECT count(*) FROM edge_candidate'),'edge_status':dict(c.execute('SELECT status,count(*) FROM edge_candidate GROUP BY status')),'mapped_keys_non_deprecated_claims':scalar("SELECT count(DISTINCT key) FROM wd_claim WHERE rank<>'deprecated'"),'ambiguous_keys':scalar("SELECT count(*) FROM (SELECT key FROM wd_claim WHERE rank<>'deprecated' GROUP BY key HAVING count(DISTINCT qid)>1)"),'wikidata_claims':scalar('SELECT count(*) FROM wd_claim'),'skipped':dict(counts),'integrity_check':scalar('PRAGMA integrity_check'),'foreign_key_violations':len(c.execute('PRAGMA foreign_key_check').fetchall())}
    return result

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--intake',required=True,type=Path);ap.add_argument('--output',required=True,type=Path);ap.add_argument('--wikidata-dump',type=Path);a=ap.parse_args()
    if a.output.exists():raise SystemExit('Output exists; choose new directory')
    a.output.mkdir(parents=True);db=a.output/'alignment-candidates.sqlite3';t=time.perf_counter();old=read_only(a.intake);c=sqlite3.connect(db);c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA journal_mode=MEMORY');c.execute('PRAGMA cache_size=-65536');c.executescript(SCHEMA)
    try:
        counts=compile_intake(old,c)
        scan={'status':'not_run_missing_local_dump'}
        if a.wikidata_dump:
            # Full original dump is local to user; this is an optional one-pass extraction, not download.
            rows,hits=align_dump(c,a.wikidata_dump);scan={'status':'completed','file':a.wikidata_dump.name,'bytes':a.wikidata_dump.stat().st_size,'items_scanned':rows,'matched_items':hits,'source_sha256':sha(a.wikidata_dump)}
        c.executescript('CREATE INDEX wd_key_rank ON wd_claim(key,rank,qid); CREATE INDEX edge_subject ON edge_candidate(subject); CREATE INDEX edge_object ON edge_candidate(object);')
        c.executemany('INSERT INTO metadata VALUES(?,?)',[('intake_sha256',sha(a.intake)),('wikidata_scan',j(scan)),('status','private_alignment_candidates_not_canon')]);c.commit()
        r=audit(c,scan,counts,time.perf_counter()-t)
        r['total_lookup_keys']=sum(r['keys_by_system'].values())
        r['source_concept_keys_by_system']=dict(c.execute("SELECT k.system,count(DISTINCT k.key) FROM key_candidate k JOIN key_evidence e ON k.key=e.key WHERE e.role='source_concept' GROUP BY k.system"))
        r['source_relation_occurrences']=old.execute('SELECT count(*) FROM relation').fetchone()[0]
        r['source_record_occurrences']=old.execute('SELECT count(*) FROM source_record').fetchone()[0]
        r['mapping_occurrences_in_intake']=old.execute("SELECT count(*) FROM relation WHERE predicate='orphanet:external_mapping'").fetchone()[0]
        r['icd_parent_resolution']=dict(old.execute('SELECT status,count(*) FROM icd_parent_status GROUP BY status'))
        r['mapping_relation_counts']=dict(c.execute('SELECT relation,count(*) FROM mapping_candidate GROUP BY relation'))
        r['distinct_hierarchy_triples']=c.execute("SELECT count(*) FROM (SELECT DISTINCT subject,predicate,object FROM edge_candidate WHERE wikidata_property_candidate='P279' AND status='identity_pending')").fetchone()[0]
        r['input_source_count']=old.execute('SELECT count(*) FROM intake_source').fetchone()[0]
        r['coverage_note']='Wikidata coverage is not measured when scan status is not_run; absence of a nondeprecated exact ID claim is not absence of a Wikidata concept. No canonical identities admitted.'
        r['timing_note']='Compile elapsed excludes source intake and TSV export; includes optional Wikidata scan and hash if run.'
        r['source_scope']='Disease-focused intake; medication data, WHO Foundation full export and MONDO OBO duplicate serialization not processed as independent facts.'
        if r['integrity_check']!='ok' or r['foreign_key_violations']:raise ValueError('Integrity failure')
        with (a.output/'wikidata-lookup-keys.tsv').open('w',encoding='utf-8',newline='') as f:
            w=csv.writer(f,delimiter='\t');w.writerow(['key','wikidata_property','english_label_example','candidate_qids','status'])
            for key,pid,label,qids,n in c.execute('''SELECT k.key,k.property,(SELECT min(label) FROM english_label l WHERE l.key=k.key),group_concat(DISTINCT w.qid),count(DISTINCT w.qid) FROM key_candidate k LEFT JOIN wd_claim w ON k.key=w.key AND w.rank<>'deprecated' GROUP BY k.key ORDER BY k.key'''):
                w.writerow([key,pid,label or '',qids or '',('not_scanned' if not a.wikidata_dump else 'no_match' if n==0 else 'single_candidate' if n==1 else 'ambiguous')])
        (a.output/'report.json').write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');print(json.dumps(r,indent=2))
    finally:c.close();old.close()
if __name__=='__main__':main()
