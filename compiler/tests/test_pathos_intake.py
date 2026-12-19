import io
import sqlite3
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from pathos_intake import Intake, SCHEMA

class SourceIntakeTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:');self.c.execute('PRAGMA foreign_keys=ON');self.c.executescript(SCHEMA);self.i=Intake(self.c)
    def tearDown(self): self.c.close()
    def test_linearisation_cycle_reference(self):
        s='Sources/Orphanet/Linearisation/en_product7.xml';self.i.source(s,'0'*64,{},'fixture')
        self.i.orphanet(s,io.BytesIO(b'''<JDBOR><DisorderList><Disorder id="1"><OrphaCode>101</OrphaCode><Name>parent</Name><DisorderDisorderAssociationList><DisorderDisorderAssociation><TargetDisorder id="1" cycle="true"/><RootDisorder id="2"><OrphaCode>102</OrphaCode></RootDisorder><DisorderDisorderAssociationType><Name>Preferential parent</Name></DisorderDisorderAssociationType></DisorderDisorderAssociation></DisorderDisorderAssociationList></Disorder></DisorderList></JDBOR>'''))
        self.assertEqual(self.c.execute('SELECT subject,object FROM relation').fetchall(),[('ORPHA:102','ORPHA:101')])
    def test_unresolved_endpoints_quarantined(self):
        s='fixture';self.i.source(s,'0'*64,{},'fixture');self.i.edge(s,'a',0,'ORPHA:1','mapping',None,{'reason':'missing'})
        self.assertEqual(self.c.execute('SELECT count(*) FROM relation').fetchone()[0],0)
        self.assertEqual(self.c.execute('SELECT count(*) FROM unresolved_relation').fetchone()[0],1)
    def test_mapping_kept_candidate(self):
        s='Sources/Orphanet/Alignments/en_product1.xml';self.i.source(s,'0'*64,{},'fixture');self.i.orphanet(s,io.BytesIO(b'''<JDBOR><DisorderList><Disorder><OrphaCode>101</OrphaCode><Name>label</Name><ExternalReferenceList><ExternalReference><Source>MONDO</Source><Reference>0011778</Reference><DisorderMappingRelation><Name>E (Exact mapping)</Name></DisorderMappingRelation></ExternalReference></ExternalReferenceList></Disorder></DisorderList></JDBOR>'''))
        self.assertEqual(self.c.execute("SELECT subject,object,json_extract(payload,'$.admission') FROM relation").fetchone(),('ORPHA:101','MONDO:0011778','candidate'))
    def test_multiple_parents_preserved(self):
        s='Sources/MONDO/mondo.json';self.i.source(s,'0'*64,{},'fixture');self.i.mondo(s,io.BytesIO(b'{"graphs":[{"nodes":[{"id":"a"},{"id":"b"},{"id":"c"}],"edges":[{"sub":"a","pred":"is_a","obj":"b"},{"sub":"a","pred":"is_a","obj":"c"}]}]}'))
        self.assertEqual(self.c.execute('SELECT count(*) FROM relation WHERE subject="a"').fetchone()[0],2)

if __name__=='__main__':unittest.main()
