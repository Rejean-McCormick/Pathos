#!/usr/bin/env python3
"""Read-only validation of private rehearsal against pinned Framework and Kit."""
import argparse,json,sys,sqlite3,hashlib
from pathlib import Path
class FastList(list):
    def __init__(self,items):super().__init__(items);self._members=set(items)
    def __contains__(self,value):return value in self._members

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('workspace','framework','kit'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();w=a.workspace.resolve();f=a.framework.resolve();k=a.kit.resolve();r=w/'design/rehearsal-v11'
    def load(path):return json.loads(path.read_text(encoding='utf8'))
    pin=load(k/'contracts/v11-framework-pin.json');assert pin==load(w/'contracts/v11-framework-pin.json')
    assert (f/'VERSION').read_text().strip()==pin['version']
    for name,h in pin['files'].items():assert hashlib.sha256((f/name).read_bytes()).hexdigest()==h,name
    sys.path.insert(0,str(f/'tools/v11'));import validate_v11 as fw
    sys.path.insert(0,str(k/'tools'));import kristal_v11_core as kit
    reg=load(r/'identity-registry.json');graph=load(r/'semantic-graph.json');cross=load(r/'external-crosswalk.json');lex=load(r/'english-preview.json');cat=load(r/'dictionaries/catalog.json')
    assert all(x['status']=='provisional' for x in reg['identities']) and all(x['status']=='candidate' for x in cross['mappings'])
    # Preserve JSON list values, accelerate membership in the original validator.
    for key in ('entities','properties','sources'):graph[key]=FastList(graph[key])
    fw.validate_documents(registry=reg,graph=graph,crosswalk=cross,lexicons=[lex]);fw.validate_schema(cat,'kristal-dictionary-catalog.schema.json')
    ns,ids=kit.registry_check(reg);entities,props=kit.graph_check(graph,ns,ids);exact=kit.crosswalk_check(cross,ns,ids);assert not exact
    kit.catalog_check(r/'dictionaries/catalog.json',ns,ids,exact,entities|props)
    assert not load(w/'canon/state.index.json')['canonical_artifacts']
    assert not (w/'.kristal/v11/authoring.json').exists()
    db=sqlite3.connect((r/'staging-review.sqlite3').as_uri()+'?mode=ro',uri=True)
    assert db.execute('PRAGMA integrity_check').fetchone()==('ok',)
    evidence={row[0] for row in db.execute('select distinct ka from assertion_evidence')};assert evidence=={x['id'] for x in graph['assertions']}
    assert db.execute('select count(*) from rehearsal_decision').fetchone()==(0,)
    print(json.dumps({'status':'PASS','framework_pin_files':len(pin['files']),'framework_schema_and_reference_checks':'PASS','kit_registry_graph_crosswalk_catalog_checks':'PASS','indexed_list_membership_adapter':True,'assertions_with_evidence':len(evidence),'trusted_lexical_entries':0,'canonical_artifacts':0,'profile_enabled':False,'note':'Unregistered private rehearsal only, not full workspace qualification.'},indent=2))
if __name__=='__main__':main()
