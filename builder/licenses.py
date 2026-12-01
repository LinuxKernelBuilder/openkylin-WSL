"""Report package copyright notices and declared license labels without inferring grants."""
import json
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
components = json.loads(Path(sys.argv[2]).read_text())["components"]
rows = []
for component in components:
    name = component["name"]
    path = root / "usr/share/doc" / name / "copyright"
    labels = []
    # Do not follow an absolute symlink outside the staged Linux filesystem.
    if path.resolve().is_relative_to(root) and path.is_file():
        labels = sorted(set(re.findall(r"^License:\s*([^\r\n]+)", path.read_text(errors="replace"), re.M)))
        status = "declared-labels" if labels else "read-notice"
    else:
        status = "notice-not-located"
    rows.append({"package": name, "version": component["version"], "status": status,
                 "notice": f"/usr/share/doc/{name}/copyright", "labels": labels})
print(json.dumps(rows, indent=2))
