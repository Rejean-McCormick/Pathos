import json,sqlite3,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import pathos_compile as p
from pathos_native_draft import build

class TestCompile(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:');self.c.execute('PRAGMA foreign_keys=ON');self.c.executescript(p.SCHEMA)
    def tearDown(self):self.c.close()
    def test_normalization(self):
        self.assertEqual(p.norm('http://purl.obolibrary.org/obo/MONDO_0009061'),'MONDO:0009061')
        self.assertEqual(p.norm('Orphanet:586'),'ORPHA:586')
        self.assertEqual(p.norm('http://id.who.int/icd/entity/514403112'),'ICD11F:514403112')
        self.assertIsNone(p.norm('a cystic fibrosis label'))
        self.assertIsNone(p.norm('MONDO:9061'))
    def sample(self):
        p.add_key(self.c,'MONDO:0000001','s','a','source_concept','A');p.add_key(self.c,'MONDO:0000002','s','b','source_concept','B')
        self.c.execute('INSERT INTO edge_candidate VALUES(?,?,?,?,?,?,?,?)',('s','e',0,'MONDO:0000001','is_a','MONDO:0000002','P279','identity_pending'))
        def item(q,v,rank='normal'):
            return {'id':q,'lastrevid':42,'labels':{'en':{'value':q}},'claims':{'P5270':[{'id':q+'$claim','rank':rank,'mainsnak':{'snaktype':'value','datavalue':{'value':v}}}]}}
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'test.json';f.write_text('[\n'+',\n'.join(json.dumps(x) for x in [item('Q1','MONDO:0000001'),item('Q2','MONDO:0000002'),item('Q3','MONDO:0000001','deprecated')])+'\n]')
            self.assertEqual(p.align_dump(self.c,f),(3,3))
        self.c.execute('INSERT INTO metadata VALUES(?,?)',('wikidata_scan',json.dumps({'status':'completed','source_sha256':'fixture'})))
    def ledger(self):
        common={'decision_id':'fictional-review','evidence_source_ids':['wikidata:fixture']}
        return {'status':'owner_reviewed_export_request','namespace_id':'test.invalid/fictional','source_snapshot':'fixture','candidate_sha256':'fixture','registry_id':'r','graph_id':'g','crosswalk_id':'c','catalog_id':'d','sources':[{'source_id':'wikidata:fixture','ks':'KS1'},{'source_id':'s','ks':'KS2'}],'identities':[{'key':'MONDO:0000001','qid':'Q1',**common},{'key':'MONDO:0000002','qid':'Q2',**common}],'subclass_property':{'pid':'P279',**common},'assertions':[{'source_id':'s','locator':'e','ordinal':0,'ka':'KA1','decision_id':'fictional-edge-review'}]}
    def test_native_reviewed_fixture(self):
        self.sample();r,g,w,cat,prov=build(self.c,self.ledger());self.assertEqual(g['assertions'][0]['subject'],'KQ1');self.assertEqual(g['assertions'][0]['object']['id'],'KQ2');self.assertEqual(len(w['mappings']),3);self.assertEqual(cat['languages'][0]['tag'],'en')
    def test_conflict_refused(self):
        self.sample();self.c.execute('INSERT INTO wd_claim VALUES(?,?,?,?,?,?)',('MONDO:0000001','Q9','P5270','x','normal','1'))
        with self.assertRaisesRegex(ValueError,'not uniquely'):build(self.c,self.ledger())
    def test_negative_refused(self):
        self.sample();self.c.execute("UPDATE edge_candidate SET status='negative_annotation_not_exclusion'")
        with self.assertRaisesRegex(ValueError,'Not a supported'):build(self.c,self.ledger())
    def test_missing_scan_refused(self):
        self.c.execute('INSERT INTO metadata VALUES(?,?)',('wikidata_scan','{"status":"not_run_missing_local_dump"}'))
        with self.assertRaisesRegex(ValueError,'No completed'):build(self.c,self.ledger())
if __name__=='__main__':unittest.main()
