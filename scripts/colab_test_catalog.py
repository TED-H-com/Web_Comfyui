"""Offline fixture for admission tests that need no specific model."""
import json

def write_admission_bundle(tmp_path):
    from compute_parity.contracts import digest
    catalog=tmp_path/'compute-parity/bundles-r29';catalog.mkdir(parents=True,exist_ok=True)
    case={'schema_version':1,'case_id':'demo','feature':'dance','models':[],'inputs':[],
          'graph':{'1':{'class_type':'Demo','inputs':{}}}}
    case['graph_sha256']=digest(case['graph']);case['bundle_sha256']=digest(case)
    (catalog/'demo.json').write_text(json.dumps(case))
