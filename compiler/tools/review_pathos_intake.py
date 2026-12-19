#!/usr/bin/env python3
"""Read-only review of a private Pathos intake database. No admission or KQ allocation."""
import argparse,hashlib,json,sqlite3
from pathlib import Path

def report(path):
    c=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
    try:
        def rows(sql,args=()):return c.execute(sql,args).fetchall()
        def scalar(sql,args=()):return c.execute(sql,args).fetchone()[0]
        metadata=dict(rows('SELECT key,value FROM intake_metadata'))
        if metadata.get('status')!='private_unadmitted_source_intake':raise ValueError('Unexpected database status')
        # Source-specific ID lookup only. No identity equivalence implied.
        result={'status':metadata['status'],'canonical_identity_count':0,'clinical_use':False,
          'source_count':scalar('SELECT count(*) FROM intake_source'),
          'records_total':scalar('SELECT count(*) FROM source_record'),
          'relations_total':scalar('SELECT count(*) FROM relation'),
          'record_counts':dict(rows('SELECT kind,count(*) FROM source_record GROUP BY kind')),
          'relation_counts':dict(rows('SELECT predicate,count(*) FROM relation GROUP BY predicate')),
          'unresolved_relations':dict(rows('SELECT predicate,count(*) FROM unresolved_relation GROUP BY predicate')),
          'icd_parent_status':[{ 'source_id':s,'status':k,'count':n} for s,k,n in rows('SELECT source_id,status,count(*) FROM icd_parent_status GROUP BY source_id,status')],
          'orphanet_catalog_distinct':scalar("SELECT count(DISTINCT external_id) FROM source_record WHERE kind='orphanet_product1'"),
          'orphanet_classification_distinct_edges':scalar("SELECT count(*) FROM (SELECT DISTINCT subject,object FROM relation WHERE predicate='orphanet:classification_parent')"),
          'orphanet_phenotype_occurrence_counts':dict(rows("SELECT source_id,count(*) FROM relation WHERE predicate='orphanet:phenotype_annotation' GROUP BY source_id")),
          'legacy_index_sha256':scalar("SELECT json_extract(provenance,'$.index_sha256') FROM intake_source WHERE id LIKE 'legacy-index/%' LIMIT 1")}
        result['orpha_to_mondo_exact_candidates']=dict(rows('''WITH mappings AS (
          SELECT DISTINCT subject,object FROM relation WHERE predicate='orphanet:external_mapping'
            AND object LIKE 'MONDO:%' AND json_extract(payload,'$.relation') LIKE 'E (%'
        ), targets AS (SELECT external_id,json_extract(payload,'$.meta.deprecated') AS deprecated FROM source_record WHERE kind='mondo_node' AND external_id LIKE 'http://purl.obolibrary.org/obo/MONDO_%')
        SELECT CASE WHEN targets.external_id IS NULL THEN 'not_found' WHEN targets.deprecated=1 THEN 'obsolete' ELSE 'present_not_reviewed' END AS status,count(*) FROM mappings LEFT JOIN targets ON targets.external_id='http://purl.obolibrary.org/obo/MONDO_'||substr(mappings.object,7) GROUP BY status'''))
        result['integrity_check']=scalar('PRAGMA integrity_check')
        result['foreign_key_violations']=len(rows('PRAGMA foreign_key_check'))
        return result
    finally:c.close()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('database',type=Path);p.add_argument('--output',type=Path);a=p.parse_args();r=report(a.database);s=json.dumps(r,indent=2,ensure_ascii=False)+'\n'
    if a.output:
        with a.output.open('x',encoding='utf-8') as f:f.write(s)
    else:print(s,end='')
if __name__=='__main__':main()
