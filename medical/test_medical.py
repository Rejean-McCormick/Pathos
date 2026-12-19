import unittest,sqlite3,json
from pathlib import Path
from build_medical import frequency,polarity,EXPECTED,sha
from read_medical import open_read,profile,feature,qid
ROOT=Path(__file__).parent
class Tests(unittest.TestCase):
    def test_unknown(self):self.assertEqual(frequency('HPOA',''),('unknown',None,None,None,None))
    def test_observed(self):self.assertEqual(frequency('HPOA','0/7'),('observed_count',None,None,0,7))
    def test_invalid(self):self.assertEqual(frequency('HPOA','4/3')[0],'unparsed_review');self.assertEqual(frequency('HPOA','0/0')[0],'unparsed_review')
    def test_polarity(self):
        self.assertEqual(polarity('NOT',frequency('HPOA','')),'explicit_negative');self.assertEqual(polarity('',frequency('HPOA','0/7')),'observed_zero');self.assertEqual(polarity('',frequency('Orphanet','Excluded (0%)')),'reported_zero')
    def test_category(self):self.assertEqual(frequency('HPOA','HP:0040284'),('source_category',1,4,None,None));self.assertEqual(frequency('Orphanet','Very rare (<4-1%)')[0],'source_category_unparsed')
    def test_report(self):self.assertTrue(all(json.loads((ROOT/'medical-read-model.report.json').read_text())['checks'].values()))
    def test_profile(self):
        with open_read(ROOT/'medical-read-model.sqlite3') as c:
            p=profile(c,'ORPHA:586');self.assertEqual(len(p['annotations']),70);self.assertEqual(len(p['details']),83);self.assertFalse(p['formal_exclusion_enabled']);self.assertFalse(p['identity_admitted'])
    def test_feature(self):
        with open_read(ROOT/'medical-read-model.sqlite3') as c:
            p=feature(c,'HP:0002069');self.assertTrue(p['evidence_groups']);self.assertTrue(all(r['feature_key']=='HP:0002069' for r in p['evidence_groups']))
    def test_qid(self):
        with open_read(ROOT/'medical-read-model.sqlite3') as c:
            p=qid(c,'Q178194');self.assertTrue(p['source_keys']);self.assertTrue(all(r['qid']=='Q178194' for r in p['source_keys']))
    def test_missing(self):
        with open_read(ROOT/'medical-read-model.sqlite3') as c:
            p=profile(c,'NOT-A-REAL-KEY');self.assertEqual(p['annotations'],[]);self.assertIn('unknown',p['interpretation'])
    def test_read_only(self):
        with open_read(ROOT/'medical-read-model.sqlite3') as c:
            with self.assertRaises(sqlite3.OperationalError):c.execute('delete from identity_candidate')
if __name__=='__main__':unittest.main(verbosity=2)
