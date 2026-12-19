#!/usr/bin/env python3
"""Private Pathos source intake. Not a canonical authoring engine or clinical runtime."""
import argparse, collections, hashlib, json, sqlite3, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

SCHEMA = '''
CREATE TABLE intake_source(id TEXT PRIMARY KEY, sha256 TEXT NOT NULL, provenance TEXT NOT NULL, scope TEXT NOT NULL);
CREATE TABLE source_record(source_id TEXT NOT NULL REFERENCES intake_source(id), locator TEXT NOT NULL, kind TEXT NOT NULL, external_id TEXT, locale TEXT, label TEXT, payload TEXT NOT NULL, PRIMARY KEY(source_id,locator));
CREATE TABLE relation(source_id TEXT NOT NULL REFERENCES intake_source(id), locator TEXT NOT NULL, ordinal INTEGER NOT NULL, subject TEXT NOT NULL, predicate TEXT NOT NULL, object TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(source_id,locator,ordinal));
CREATE TABLE unresolved_relation(source_id TEXT NOT NULL REFERENCES intake_source(id), locator TEXT NOT NULL, ordinal INTEGER NOT NULL, subject TEXT, predicate TEXT NOT NULL, object TEXT, payload TEXT NOT NULL, PRIMARY KEY(source_id,locator,ordinal));
CREATE TABLE icd_row(source_id TEXT NOT NULL REFERENCES intake_source(id), locator TEXT NOT NULL, locale TEXT NOT NULL, linearization_uri TEXT, foundation_uri TEXT, parent_ref TEXT, code TEXT, class_kind TEXT, chapter TEXT, residual TEXT, PRIMARY KEY(source_id,locator));
CREATE TABLE icd_parent_candidate(source_id TEXT NOT NULL, child_locator TEXT NOT NULL, parent_locator TEXT NOT NULL, PRIMARY KEY(source_id,child_locator,parent_locator));
CREATE TABLE icd_parent_status(source_id TEXT NOT NULL, child_locator TEXT NOT NULL, status TEXT NOT NULL, candidate_count INTEGER NOT NULL, PRIMARY KEY(source_id,child_locator));
CREATE TABLE intake_metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
'''

def j(v): return json.dumps(v,ensure_ascii=False,separators=(',',':'),sort_keys=True)
def sha(f):
    h=hashlib.sha256()
    for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def xml(e): return ET.tostring(e,encoding='unicode')
def orpha(n): return 'ORPHA:'+n if n else None
def text(e,p): return e.findtext(p) or ''

class Inputs:
    def __init__(self, path):
        self.path=path;self.z=zipfile.ZipFile(path) if path.is_file() else None
    def open(self,rel):
        if self.z:return self.z.open(rel)
        return (self.path/Path(rel).relative_to('Sources')).open('rb')
    def close(self):
        if self.z:self.z.close()

class Intake:
    def __init__(self,c):self.c=c; self.counts=collections.Counter()
    def source(self,s,h,p,scope):self.c.execute('INSERT INTO intake_source VALUES(?,?,?,?)',(s,h,j(p),scope))
    def record(self,s,l,k,id,lang,label,payload):
        self.c.execute('INSERT INTO source_record VALUES(?,?,?,?,?,?,?)',(s,str(l),k,id,lang,label,j(payload)));self.counts[k]+=1
    def edge(self,s,l,n,a,p,b,data):
        if not a or not b:
            self.c.execute('INSERT INTO unresolved_relation VALUES(?,?,?,?,?,?,?)',(s,str(l),n,a,p,b,j(data)));return
        self.c.execute('INSERT INTO relation VALUES(?,?,?,?,?,?,?)',(s,str(l),n,a,p,b,j(data)))
    def mondo(self,s,f):
        gs=json.load(f)['graphs']
        for gi,g in enumerate(gs):
            self.record(s,f'graphs/{gi}/meta','mondo_graph_metadata',g.get('id'),None,None,g.get('meta',{}))
            for i,n in enumerate(g['nodes']): self.record(s,f'graphs/{gi}/nodes/{i}','mondo_node',n['id'],'en',n.get('lbl'),n)
            for i,e in enumerate(g['edges']):self.edge(s,f'graphs/{gi}/edges/{i}',0,e['sub'],e['pred'],e['obj'],e)
            for key in ('logicalDefinitionAxioms','domainRangeAxioms','propertyChainAxioms'):
                for i,a in enumerate(g.get(key,[])):self.record(s,f'graphs/{gi}/{key}/{i}','mondo_'+key,a.get('definedClassId'),None,None,a)
    def orphanet(self,s,f):
        root=ET.parse(f).getroot(); name=Path(s).name;lang=name[:2]
        self.record(s,'root','orphanet_metadata',None,lang,None,{'attributes':root.attrib,'availability':xml(root.find('Availability')) if root.find('Availability') is not None else None})
        if 'product3_' in name:
            for ci,cl in enumerate(root.findall('./ClassificationList/Classification')):
                cid='ORPHA-CLASSIFICATION:'+cl.attrib['id'];self.record(s,f'classification/{ci}','orphanet_classification',cid,lang,text(cl,'Name'),{'attributes':cl.attrib,'orpha_number':text(cl,'OrphaNumber')})
                def walk(n,loc,parent=None):
                    d=n.find('Disorder');q=orpha(text(d,'OrphaCode'));self.record(s,loc,'orphanet_classification_occurrence',q,lang,text(d,'Name'),{'xml':xml(d)})
                    self.edge(s,loc,0,q,'orphanet:classification_parent' if parent else 'orphanet:classification_root',parent or cid,{'classification':cid})
                    for i,ch in enumerate(n.findall('./ClassificationNodeChildList/ClassificationNode')):walk(ch,f'{loc}/{i}',q)
                for i,n in enumerate(cl.findall('./ClassificationNodeRootList/ClassificationNode')):walk(n,f'classification/{ci}/root/{i}')
            return
        disorders=root.findall('./DisorderList/Disorder')
        local_codes=collections.defaultdict(set)
        if 'product7.' in name:
            for d in root.iter():
                if d.tag in ('Disorder','RootDisorder','TargetDisorder') and d.get('id') and text(d,'OrphaCode'):
                    local_codes[d.get('id')].add(text(d,'OrphaCode'))
        def resolve(e):
            if e is None:return None
            direct=text(e,'OrphaCode')
            candidates=local_codes.get(e.get('id'),set())
            if direct:return orpha(direct)
            return orpha(next(iter(candidates))) if len(candidates)==1 else None
        for i,d in enumerate(disorders):
            loc=f'disorder/{i}';q=orpha(text(d,'OrphaCode'));self.record(s,loc,'orphanet_'+name[3:-4],q,lang,text(d,'Name'),{'xml':xml(d)})
            if 'product1.' in name:
                for k,e in enumerate(d.findall('./ExternalReferenceList/ExternalReference')):
                    self.edge(s,loc,k,q,'orphanet:external_mapping',text(e,'Source')+':'+text(e,'Reference'),{'reference_id':e.get('id'),'relation':text(e,'DisorderMappingRelation/Name'),'validation':text(e,'DisorderMappingValidationStatus/Name'),'admission':'candidate'})
            elif 'product7.' in name:
                for k,e in enumerate(d.findall('./DisorderDisorderAssociationList/DisorderDisorderAssociation')):
                    self.edge(s,loc,k,resolve(e.find('RootDisorder')),'orphanet:linearisation_association',resolve(e.find('TargetDisorder')),{'xml':xml(e),'type':text(e,'DisorderDisorderAssociationType/Name')})
            elif 'product6.' in name:
                for k,e in enumerate(d.findall('./DisorderGeneAssociationList/DisorderGeneAssociation')):
                    g=e.find('Gene'); self.edge(s,loc,k,q,'orphanet:gene_association','ORPHA-GENE:'+g.attrib['id'],{'type':text(e,'DisorderGeneAssociationType/Name'),'source_of_validation':text(e,'SourceOfValidation'),'status':text(e,'DisorderGeneAssociationStatus/Name')})
            # Prevalence and natural history are retained in full XML; typed counts below.
    def old_index(self,path):
        with path.open('rb') as f:index_hash=sha(f)
        old=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
        try:
            files={r[0]:r for r in old.execute("SELECT id,source,filename,sha256,provenance FROM source_file WHERE source IN ('cim-11','hpo','orphadata')")}
            if {r[2] for r in files.values()}!={'hp.obo','phenotype.hpoa','SimpleTabulation-ICD-11-MMS-fr.zip','SimpleTabulation-ICD-11-MMS-en.zip','fr_product4.xml','en_product4.xml'}:raise ValueError('Unexpected legacy medical source inventory')
            for fid,source,name,digest,prov in files.values():self.source('legacy-index/'+name,digest,{'source_file':json.loads(prov),'index_sha256':index_hash,'record_id_scope':'exact legacy index bytes'},'legacy_index_receipt_not_raw_archive')
            for rid,fid,kind,code,label,data in old.execute('SELECT id,file_id,kind,code,label,data FROM record WHERE file_id IN ('+','.join('?'*len(files))+')',tuple(files)):
                _,system,name,_,_=files[fid];s='legacy-index/'+name;loc=str(rid);p=json.loads(data);lang='fr' if '-fr.' in name or name.startswith('fr_') else 'en';qid=code
                if system=='orphadata':qid=orpha(code)
                self.record(s,loc,kind,qid,lang,label,p)
                if system=='cim-11':
                    self.c.execute('INSERT INTO icd_row VALUES(?,?,?,?,?,?,?,?,?,?)',(s,loc,lang,p.get('Linearization URI'),p.get('Foundation URI'),p.get('Parent'),p.get('Code'),p.get('ClassKind'),p.get('ChapterNo'),p.get('IsResidual')))
                elif kind=='hpo-terme':
                    for n,v in enumerate(p.get('is_a',[])):
                        self.edge(s,loc,n,code,'hpo:is_a',v.split()[0],{'original':v})
                elif kind=='hpo-annotation':
                    self.edge(s,loc,0,p['database_id'],'hpo:annotation_negative' if p.get('qualifier')=='NOT' else 'hpo:annotation',p['hpo_id'],p)
                elif system=='orphadata':
                    e=ET.fromstring(p['xml'])
                    for n,a in enumerate(e.findall('./HPODisorderAssociationList/HPODisorderAssociation')):self.edge(s,loc,n,qid,'orphanet:phenotype_annotation',text(a,'HPO/HPOId'),{'association_id':a.get('id'),'frequency':text(a,'HPOFrequency/Name'),'diagnostic_criteria':text(a,'DiagnosticCriteria')})
            print('Resolving ICD parents',flush=True);self.c.executescript('''CREATE INDEX icd_uri ON icd_row(source_id,linearization_uri); CREATE INDEX icd_foundation ON icd_row(source_id,foundation_uri);
            INSERT OR IGNORE INTO icd_parent_candidate SELECT c.source_id,c.locator,p.locator FROM icd_row c JOIN icd_row p ON c.source_id=p.source_id AND c.parent_ref=p.linearization_uri WHERE c.parent_ref IS NOT NULL AND c.parent_ref<>'';
            INSERT OR IGNORE INTO icd_parent_candidate SELECT c.source_id,c.locator,p.locator FROM icd_row c JOIN icd_row p ON c.source_id=p.source_id AND c.parent_ref=p.foundation_uri WHERE c.parent_ref IS NOT NULL AND c.parent_ref<>'';
            INSERT INTO icd_parent_status SELECT r.source_id,r.locator,CASE WHEN coalesce(r.parent_ref,'')='' THEN 'no_parent_reference' WHEN count(c.parent_locator)=0 THEN 'unresolved' WHEN count(c.parent_locator)=1 THEN 'unique_candidate' ELSE 'ambiguous' END,count(c.parent_locator) FROM icd_row r LEFT JOIN icd_parent_candidate c ON r.source_id=c.source_id AND r.locator=c.child_locator GROUP BY r.source_id,r.locator;''')
        finally:old.close()

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--sources',type=Path,required=True);ap.add_argument('--medical-index',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    if a.output.exists():raise SystemExit('Refusing to overwrite existing intake database')
    a.output.parent.mkdir(parents=True,exist_ok=True)
    audit=json.loads((Path(__file__).resolve().parents[1]/'sources/acquisition-audit.json').read_text())
    inp=Inputs(a.sources);tmp=a.output.with_name(a.output.name+'.part');
    if tmp.exists():raise SystemExit('Partial output exists; review manually')
    c=sqlite3.connect(tmp);c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA journal_mode=MEMORY');c.execute('PRAGMA synchronous=OFF');c.execute('PRAGMA cache_size=-65536');c.executescript(SCHEMA);obj=Intake(c)
    try:
        for x in audit['files']:
            s=x['path']
            with inp.open(s) as f: actual=sha(f)
            if actual.lower()!=x['sha256'].lower():raise ValueError('Source digest mismatch: '+s)
            obj.source(s,actual,x,'downloaded_source_verified')
            if s.endswith('/mondo.json'):
                with inp.open(s) as f:obj.mondo(s,f)
            elif s.endswith('.xml'):
                with inp.open(s) as f:obj.orphanet(s,f)
            # OBO is an alternate serialization; MSI is an installer, not knowledge.
            print('verified',s,flush=True)
        print('Importing legacy medical index (read-only)',flush=True);obj.old_index(a.medical_index);print('Legacy medical rows imported',flush=True)
        c.executescript('''CREATE INDEX record_lookup ON source_record(external_id,kind,locale); CREATE INDEX relation_subject ON relation(subject,predicate); CREATE INDEX relation_object ON relation(object,predicate);''')
        c.executemany('INSERT INTO intake_metadata VALUES(?,?)',[('status','private_unadmitted_source_intake'),('canonical_identity_count','0'),('clinical_use','false'),('source_audit_sha256',hashlib.sha256((Path(__file__).resolve().parents[1]/'sources/acquisition-audit.json').read_bytes()).hexdigest())]);c.commit()
        assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not c.execute('PRAGMA foreign_key_check').fetchall()
        summary={'source_count':c.execute('SELECT count(*) FROM intake_source').fetchone()[0],'records':dict(c.execute('SELECT kind,count(*) FROM source_record GROUP BY kind')),'relations':dict(c.execute('SELECT predicate,count(*) FROM relation GROUP BY predicate')),'icd_parent_resolution':dict(c.execute('SELECT status,count(*) FROM icd_parent_status GROUP BY status')),'unresolved_relations':dict(c.execute('SELECT predicate,count(*) FROM unresolved_relation GROUP BY predicate')),'canonical_identity_count':0,'clinical_use':False}
        c.close();tmp.rename(a.output);print(json.dumps(summary,indent=2,ensure_ascii=False))
    except BaseException:
        c.close();tmp.unlink(missing_ok=True);raise
    finally:inp.close()

if __name__=='__main__':main()
