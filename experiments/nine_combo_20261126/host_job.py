import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path

work=Path(__file__).resolve().parent
os.chdir(work)
os.environ.update(PYTHONUTF8="1",PYTHONUNBUFFERED="1",HF_HOME=str(work.parent/"hf"),HF_HUB_OFFLINE="1")
python=work.parent/"venv/Scripts/python.exe"

def main(log):
    import json
    sizes=json.loads((work/"sizes.json").read_bytes())
    deadline=time.monotonic()+3*3600
    while any(not (work/"raw"/name).is_file() or (work/"raw"/name).stat().st_size!=size
              for name,size in sizes.items()):
        if time.monotonic()>deadline:
            raise TimeoutError("Recording transfer timed out")
        time.sleep(10)

    # This process is created on the training host and survives the SSH session.
    for line in (work/"recordings.sha256").read_text("ascii").splitlines():
        digest,name=line.split("  ",1)
        path=work/"raw"/name
        with path.open("rb") as stream:
            actual=hashlib.sha256()
            for chunk in iter(lambda: stream.read(4*1024*1024),b""):
                actual.update(chunk)
        if actual.hexdigest()!=digest:
            raise ValueError(f"Source checksum mismatch: {name}")
    log.write("All source file digests match the recording host.\n")
    for file in ("prepare_nine.py","run_nine.py"):
        subprocess.run([python,"-u",work/file],check=True,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)

if __name__=="__main__":
    import traceback
    with (work/"job.log").open("a",encoding="utf8",buffering=1) as log:
        try:
            main(log)
        except Exception:
            traceback.print_exc(file=log)
            sys.exit(1)
