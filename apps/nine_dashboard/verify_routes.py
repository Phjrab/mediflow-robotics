"""Verify dry/live selection and inherited config on Jetson without starting a controller."""
import importlib.util
import json
from pathlib import Path
import tempfile
from common import CASES, LIVE, MOTION, ROOT, model, stage, verify

def main():
    module=importlib.util.spec_from_file_location('selection',MOTION/'select_policy.py')
    selection=importlib.util.module_from_spec(module)
    module.loader.exec_module(selection)
    base=json.loads((LIVE/'config.yaml').read_bytes())
    rows=[]
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        for case, card in CASES.items():
            verify(case)
            live=stage(Path(tmp)/case,case)
            cfg=json.loads((live/'config.yaml').read_bytes())
            assert cfg==dict(base,task=card['task'],model_sha256=card['sha'],checkpoint=str(model(case)))
            assert (live/'run.sh').resolve()==(LIVE/'run.sh').resolve()
            assert (live/'stream_live.py').resolve()==(MOTION/'stream_live.py').resolve()
            args=selection.flags_for_task(card['task'])
            assert args==['--mode','legacy','--live','--execute','--operator-present','--speed',str(card['speed']),'--duration','180']
            rows.append(dict(case=case,sha=card['sha'],speed=card['speed'],flags=args))
    print(json.dumps(rows))
if __name__=='__main__': main()
