"""Compare observed upstream inputs and request only recipes for affected suites."""
import json
import sys
from pathlib import Path

old_file, new_file = map(Path, sys.argv[1:])
current = json.loads(new_file.read_text())
affected = set()
if old_file.is_file():
    old = json.loads(old_file.read_text())
    for pocket, digests in current["packages"].items():
        if old["packages"].get(pocket) != digests:
            affected.add(pocket.split("-")[0])
    if old["official_versions"] != current["official_versions"]:
        affected.add("huanghe")
    if old["rootfs"] != current["rootfs"]:
        affected.add("nile")
    if any(old[key] != current[key] for key in ("kernel", "wsl")):
        affected.update(("huanghe", "nile"))
else:
    affected.update(("huanghe", "nile"))
print("changed=" + ("true" if affected else "false"))
print("suite=" + (affected.pop() if len(affected) == 1 else "all"))
