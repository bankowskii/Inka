#!/usr/bin/env python3
"""Build a versioned WoW-ready archive from the current addon source."""
import argparse, pathlib, re, zipfile, json, hashlib
root=pathlib.Path(__file__).resolve().parents[1]
src=root/"addon"/"InkaSync"
p=argparse.ArgumentParser()
p.add_argument("--output",type=pathlib.Path,default=root/"downloads")
args=p.parse_args()
out=args.output
out.mkdir(parents=True,exist_ok=True)
toc=(src/"InkaSync.toc").read_text(encoding="utf-8-sig")
version=re.search(r"^## Version:\s*([^\r\n]+)",toc,re.M).group(1).strip()
files=sorted(x for x in src.rglob("*") if x.is_file() and not any(y.startswith(".") for y in x.relative_to(src).parts))
archive=out/"InkaSync.zip"
with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED) as z:
    for x in files:
        z.write(x, "InkaSync/"+x.relative_to(src).as_posix())
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    assert "InkaSync/InkaSync.toc" in z.namelist()
    assert "InkaSync/InkaSync.lua" in z.namelist()
meta={"version":version,"file":archive.name,"sha256":hashlib.sha256(archive.read_bytes()).hexdigest(),"size":archive.stat().st_size}
(out/"addon-version.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf-8")
print("Packaged",version,archive,meta["size"],"bytes")
