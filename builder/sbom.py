"""Emit a CycloneDX package inventory from the installed dpkg database."""
import json
import subprocess
import sys
from urllib.parse import quote

root, name = sys.argv[1:]
rows = subprocess.check_output([
    "chroot", root, "dpkg-query", "-W",
    "-f=${Status}\\t${Package}\\t${Version}\\t${Architecture}\\n",
], text=True)
components = []
for row in sorted(rows.splitlines()):
    status, package, version, arch = row.split("\t")
    if status != "install ok installed":
        continue
    purl = f"pkg:deb/openkylin/{package}@{quote(version, safe='')}?arch={arch}"
    components.append({"type": "library", "name": package, "version": version,
                       "purl": purl, "bom-ref": purl})
if not components:
    raise SystemExit("Empty dpkg inventory")
json.dump({"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
           "metadata": {"component": {"type": "operating-system", "name": name}},
           "components": components}, sys.stdout, indent=2)
print()
