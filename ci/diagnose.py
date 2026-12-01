"""Group the first actionable build errors while preserving the original exit code."""
import re
import sys
from pathlib import Path

log = Path(sys.argv[1]).read_text(errors="replace")
rules = [
    ("Signature or checksum", r"BAD signature|NO_PUBKEY|checksum did NOT match|Hash Sum mismatch|FAILED$"),
    ("Storage", r"No space left on device"),
    ("Transport", r"curl: \(|Could not connect|timed out|Temporary failure resolving"),
    ("Package dependencies", r"unmet dependencies|Depends: .*but|held broken packages"),
    ("Package configuration", r"dpkg: error|post-installation script|maintainer scripts"),
]
for name, pattern in rules:
    matches = re.findall(r"^.*(?:" + pattern + r").*$", log, flags=re.M | re.I)
    if matches:
        print(f"### {name}\n")
        for line in matches[-3:]:
            print("    " + line[:400])
        break
else:
    print("### Unclassified build failure\n\nInspect the failing step log.")
