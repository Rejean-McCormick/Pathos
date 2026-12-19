"""Read source-key evidence; no diagnostic ranking, exclusion or identity admission."""
import argparse,json,sqlite3
from pathlib import Path

def open_read(path):
    c=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True);c.row_factory=sqlite3.Row;return c

def rows(c,sql,args=()):return [dict(r) for r in c.execute(sql,args)]

def profile(c,key,base=None):
    ident=rows(c,'SELECT * FROM identity_candidate WHERE key=?',(key,))
    ann=rows(c,'SELECT * FROM annotation_index WHERE disease_key=? ORDER BY aspect,active_feature_key,source,locator',(key,))
    details=rows(c,'SELECT * FROM medical_detail WHERE disease_key=? ORDER BY kind,source_id,locator,ordinal',(key,))
    for r in details:r['detail']=json.loads(r.pop('detail_json'))
    relations=rows(c,'SELECT * FROM relation_index WHERE subject_key=? ORDER BY kind,source_id,locator,ordinal',(key,))
    logical=rows(c,'SELECT * FROM logical_definition WHERE entity_key=? ORDER BY source_id,locator',(key,))
    groups=rows(c,'SELECT * FROM evidence_group WHERE disease_key=? ORDER BY aspect,feature_key',(key,))
    if base is not None:
        with open_read(base) as b:
            for r in ann:
                raw=b.execute('SELECT raw_json FROM annotation WHERE source=? AND locator=?',(r['source'],r['locator'])).fetchone()
                if raw is None:raise ValueError('Source annotation missing')
                r['original']=json.loads(raw[0])
            for r in details:
                raw=b.execute("SELECT payload FROM source_document WHERE source_id=? AND locator=? AND kind='orphanet_disorder_record'",(r['source_id'],r['locator'])).fetchone()
                if raw is None:raise ValueError('Source document missing')
                r['original_disorder_xml']=raw[0]
            for r in logical:
                raw=b.execute("SELECT payload FROM source_document WHERE source_id=? AND locator=? AND kind='logicalDefinitionAxioms'",(r['source_id'],r['locator'])).fetchone()
                if raw is None:raise ValueError('Source axiom missing')
                r['original']=json.loads(raw[0])
    return {'status':'private_candidate_evidence_only','clinical_use':False,'formal_exclusion_enabled':False,'identity_admitted':False,'source_key':key,'identity_candidates':ident,'annotations':ann,'details':details,'relations':relations,'logical_definitions':logical,'evidence_groups':groups,'interpretation':'Missing annotation is unknown. No pooling, no diagnostic probabilities, no identity equivalence inferred.'}

def feature(c,key):
    return {'status':'private_candidate_evidence_only','clinical_use':False,'feature_key':key,'evidence_groups':rows(c,'SELECT * FROM evidence_group WHERE feature_key=? ORDER BY disease_key,aspect',(key,)),'interpretation':'Groups are not ranked diseases. Missing evidence is unknown.'}

def qid(c,key):
    return {'status':'identity_candidates_only','qid':key,'source_keys':rows(c,'SELECT * FROM identity_candidate WHERE qid=? ORDER BY status,key',(key,)),'interpretation':'Separate source-key profiles; do not merge on candidate QID.'}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--db',type=Path,default=Path(__file__).with_name('medical-read-model.sqlite3'));p.add_argument('--base',type=Path,help='Optional verified Staging 01 source DB, for original evidence');p.add_argument('--out',type=Path);s=p.add_subparsers(dest='mode',required=True)
    for mode in ('profile','feature','qid'):s.add_parser(mode).add_argument('key')
    a=p.parse_args()
    with open_read(a.db) as c:
        data=profile(c,a.key,a.base) if a.mode=='profile' else feature(c,a.key) if a.mode=='feature' else qid(c,a.key)
    text=json.dumps(data,ensure_ascii=False,indent=2)+'\n'
    if a.out:
        with a.out.open('x',encoding='utf-8') as f:f.write(text)
    else:print(text)
