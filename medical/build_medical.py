"""Build a private evidence read model from the immutable Staging 01 inputs."""
import argparse, collections, hashlib, json, re, sqlite3, time
from pathlib import Path
from xml.etree import ElementTree as ET

EXPECTED={'pathos-layered.sqlite3':'dabec937fba520476e4964de59efe8b033028de404b5f64127228a054848a60b','identity-overlay.sqlite3':'1d4106f5058efc463edc1aef4ecfb2879fe99f731dd003749fc4f8ecb54419ca'}
HPO_FREQ={f'HP:004028{i}':v for i,v in enumerate([(100,100),(80,99),(30,79),(5,29),(1,4),(0,0)])}
ORPHA_FREQ={'Obligate (100%)':(100,100),'Very frequent (99-80%)':(80,99),'Frequent (79-30%)':(30,79),'Occasional (29-5%)':(5,29),'Excluded (0%)':(0,0)}
ASPECT={'P':'phenotype','C':'clinical_course','I':'inheritance','M':'clinical_modifier','H':'past_medical_history'}

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def frequency(source, raw):
    if not raw:return ('unknown',None,None,None,None)
    if source=='HPOA' and raw in HPO_FREQ:
        return ('source_category',*HPO_FREQ[raw],None,None)
    if source=='Orphanet' and raw in ORPHA_FREQ:
        return ('source_category',*ORPHA_FREQ[raw],None,None)
    if source=='Orphanet':return ('source_category_unparsed',None,None,None,None)
    m=re.fullmatch(r'(\d+)/(\d+)',raw)
    if m:
        n,d=map(int,m.groups())
        if 0<=n<=d and d>0:return ('observed_count',None,None,n,d)
    m=re.fullmatch(r'(\d+(?:\.\d+)?)%',raw)
    if m and 0<=float(m[1])<=100:
        return ('reported_percent',float(m[1]),float(m[1]),None,None)
    return ('unparsed_review',None,None,None,None)

def polarity(qualifier, freq):
    k,lo,hi,n,d=freq
    if qualifier=='NOT':
        return 'explicit_negative'
    if k=='observed_count' and n==0:return 'observed_zero'
    if hi==0 and lo==0:return 'reported_zero'
    return 'positive_association'

def xml_fields(node):
    return {'id':node.get('id'),'label':node.findtext('Name'),'text':node.text.strip() if node.text and node.text.strip() else None}

def build(base,overlay,out):
    start=time.monotonic()
    for p in (base,overlay):
        if sha(p)!=EXPECTED[p.name]:raise ValueError(f'Staging 01 input hash mismatch: {p}')
    if out.exists():raise FileExistsError(out)
    c=sqlite3.connect(out);c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA journal_mode=DELETE');c.execute('PRAGMA synchronous=NORMAL')
    c.execute('ATTACH DATABASE ? AS src',(base.resolve().as_uri()+'?mode=ro',));c.execute('ATTACH DATABASE ? AS ids',(overlay.resolve().as_uri()+'?mode=ro',))
    c.executescript('''
CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE identity_candidate(key TEXT PRIMARY KEY, qid TEXT, status TEXT NOT NULL, group_key TEXT NOT NULL, exact_conflict INTEGER NOT NULL, partial_search INTEGER NOT NULL);
CREATE TABLE annotation_index(source TEXT,locator TEXT,disease_key TEXT,feature_key TEXT,active_feature_key TEXT,feature_status TEXT,aspect TEXT,branch_status TEXT,polarity TEXT,frequency_raw TEXT,frequency_kind TEXT,percent_lower REAL,percent_upper REAL,observed_n INTEGER,observed_d INTEGER,criterion TEXT,sex TEXT,onset TEXT,modifier TEXT,reference_text TEXT,evidence_code TEXT,PRIMARY KEY(source,locator));
CREATE TABLE medical_detail(source_id TEXT,locator TEXT,ordinal INTEGER,disease_key TEXT,kind TEXT,detail_json TEXT,PRIMARY KEY(source_id,locator,kind,ordinal));
CREATE TABLE relation_index(source_id TEXT,locator TEXT,ordinal INTEGER,subject_key TEXT,predicate TEXT,object_key TEXT,kind TEXT,PRIMARY KEY(source_id,locator,ordinal));
CREATE TABLE logical_definition(source_id TEXT,locator TEXT,entity_key TEXT,PRIMARY KEY(source_id,locator));
CREATE TABLE evidence_group(disease_key TEXT,feature_key TEXT,aspect TEXT,occurrences INTEGER,source_families INTEGER,positive_count INTEGER,negative_count INTEGER,PRIMARY KEY(disease_key,feature_key,aspect));
''')
    c.execute('INSERT INTO identity_candidate SELECT key,qid_candidate,new_status,group_key,exact_conflict,partial_search FROM ids.entity')
    def ann():
        for s,l,d,f,a,fs,aspect,branch,kind,q,fr,criterion,raw in c.execute('SELECT * FROM src.annotation'):
            obj=json.loads(raw);v=frequency(s,fr);pol=polarity(q,v)
            yield (s,l,d,f,a,fs,ASPECT.get(aspect,'unknown_review'),branch,pol,fr,*v,criterion,obj.get('sex',''),obj.get('onset',''),obj.get('modifier',''),obj.get('reference',''),obj.get('evidence',''))
    c.executemany('INSERT INTO annotation_index VALUES('+','.join('?'*21)+')',ann())
    def details():
        for s,l,d,p in c.execute("SELECT source_id,locator,entity_key,payload FROM src.source_document WHERE kind='orphanet_disorder_record' AND source_id LIKE '%/en_%'"):
            root=ET.fromstring(p)
            for kind,path in [('epidemiology','PrevalenceList/Prevalence'),('genetic_association','DisorderGeneAssociationList/DisorderGeneAssociation'),('onset','AverageAgeOfOnsetList/AverageAgeOfOnset'),('inheritance','TypeOfInheritanceList/TypeOfInheritance')]:
                for i,node in enumerate(root.findall(path)):
                    if kind=='epidemiology':
                        data={'record_id':node.get('id'),'source':node.findtext('Source'),'reported_value_raw':node.findtext('ValMoy'),'fields':{x.tag:xml_fields(x) for x in node if x.tag not in ('Source','ValMoy')},'interpretation':'source_value_only_units_not_inferred'}
                    elif kind=='genetic_association':
                        g=node.find('Gene');data={'gene_key':'ORPHA-GENE:'+g.get('id'),'symbol':g.findtext('Symbol'),'name':g.findtext('Name'),'references':[{ 'source':x.findtext('Source'),'value':x.findtext('Reference')} for x in g.findall('ExternalReferenceList/ExternalReference')], 'association_type':xml_fields(node.find('DisorderGeneAssociationType')), 'association_status':xml_fields(node.find('DisorderGeneAssociationStatus')), 'validation_source':node.findtext('SourceOfValidation')}
                    else:data=xml_fields(node)
                    yield (s,l,i,d,kind,json.dumps(data,ensure_ascii=False,separators=(',',':')))
    c.executemany('INSERT INTO medical_detail VALUES(?,?,?,?,?,?)',details())
    c.execute('INSERT INTO relation_index SELECT * FROM src.source_relation')
    c.execute("INSERT INTO logical_definition SELECT source_id,locator,entity_key FROM src.source_document WHERE kind='logicalDefinitionAxioms'")
    c.executescript('''
CREATE INDEX ann_disease ON annotation_index(disease_key,aspect);
CREATE INDEX ann_feature ON annotation_index(active_feature_key,aspect);
CREATE INDEX detail_disease ON medical_detail(disease_key,kind);
CREATE INDEX rel_subject ON relation_index(subject_key,kind);
CREATE INDEX rel_object ON relation_index(object_key,kind);
CREATE INDEX logical_entity ON logical_definition(entity_key);
CREATE INDEX identity_qid ON identity_candidate(qid);
INSERT INTO evidence_group SELECT disease_key,CASE WHEN feature_status='active' THEN active_feature_key ELSE feature_key END,aspect,count(*),count(distinct source),sum(polarity='positive_association'),sum(polarity!='positive_association') FROM annotation_index GROUP BY 1,2,3;
CREATE INDEX evidence_feature ON evidence_group(feature_key,aspect);
''')
    meta={'format':'pathos.medical-read-model/1','status':'private_candidate_only','formal_exclusion_enabled':False,'clinical_use':False,'probability_inference_enabled':False,'inputs':EXPECTED,'identity_policy':'source keys are authoritative locators; QID candidates are not equivalence; no admission','frequency_policy':'reported values only; no pooling or posterior','evidence_policy':'same source disease key + feature + aspect groups occurrences, never establishes independence'}
    c.executemany('INSERT INTO metadata VALUES(?,?)',[(k,json.dumps(v)) for k,v in meta.items()]);c.commit()
    def counts(q):return dict(c.execute(q))
    def one(q):return c.execute(q).fetchone()[0]
    report={'metadata':meta,'annotations':one('select count(*) from annotation_index'),'annotation_aspects':counts('select aspect,count(*) from annotation_index group by 1'),'polarity':counts('select polarity,count(*) from annotation_index group by 1'),'frequency_types':counts('select frequency_kind,count(*) from annotation_index group by 1'),'details':counts('select kind,count(*) from medical_detail group by 1'),'relations':counts('select kind,count(*) from relation_index group by 1'),'logical_definitions':one('select count(*) from logical_definition'),'disease_keys_with_annotations':one('select count(distinct disease_key) from annotation_index'),'evidence_groups':one('select count(*) from evidence_group'),'groups_with_multiple_source_families':one('select count(*) from evidence_group where source_families>1'),'groups_with_positive_and_negative_evidence':one('select count(*) from evidence_group where positive_count>0 and negative_count>0'),'annotation_pairs_with_unique_candidate_qids':one("select count(*) from annotation_index a join identity_candidate d on d.key=a.disease_key join identity_candidate f on f.key=a.active_feature_key where d.status='single_exact_candidate_review' and f.status='single_exact_candidate_review' and a.feature_status='active' and a.branch_status='consistent'"),'identity_status':counts('select status,count(*) from identity_candidate group by 1'),'checks':{}}
    report['checks']={'annotation_count_preserved':report['annotations']==one('select count(*) from src.annotation'),'relation_count_preserved':one('select count(*) from relation_index')==one('select count(*) from src.source_relation'),'all_annotation_locators_resolve':one('select count(*) from annotation_index a left join src.annotation b using(source,locator) where b.source is null')==0,'all_detail_locators_resolve':one("select count(*) from medical_detail a left join src.source_document b on a.source_id=b.source_id and a.locator=b.locator and b.kind='orphanet_disorder_record' where b.source_id is null")==0,'all_logical_locators_resolve':one("select count(*) from logical_definition a left join src.source_document b on a.source_id=b.source_id and a.locator=b.locator and b.kind='logicalDefinitionAxioms' where b.source_id is null")==0,'unknown_frequency_unquantified':one("select count(*) from annotation_index where frequency_kind='unknown' and (percent_lower is not null or percent_upper is not null or observed_n is not null or observed_d is not null)")==0,'negative_not_promoted':one("select count(*) from annotation_index a join src.annotation b using(source,locator) where b.kind='negative_or_zero_frequency_evidence' and a.polarity='positive_association'")==0,'no_invalid_counts':one('select count(*) from annotation_index where observed_d<=0 or observed_n<0 or observed_n>observed_d')==0,'integrity':one('pragma main.integrity_check')=='ok'}
    report['elapsed_seconds']=round(time.monotonic()-start,2);c.close()
    if not all(report['checks'].values()):raise RuntimeError(report['checks'])
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--base',type=Path,required=True);p.add_argument('--identities',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();r=build(a.base,a.identities,a.out);a.out.with_suffix('.report.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8');print(json.dumps(r,indent=2))
