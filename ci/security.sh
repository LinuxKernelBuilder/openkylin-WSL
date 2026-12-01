#!/bin/bash
# Scan only the packaged SBOM selected by this job. openKylin advisory coverage is partial.
set -euo pipefail
sbom=$1
dest=$2
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL --retry 2 https://github.com/anchore/grype/releases/download/v0.122.1/grype_0.122.1_linux_amd64.tar.gz -o "$tmp/grype.tar.gz"
echo "f1ba7e2917ee1395618de20a98da0aa7c0fb1788927797651047c50502a37538  $tmp/grype.tar.gz" | sha256sum -c -
tar xzf "$tmp/grype.tar.gz" -C "$tmp" grype
GRYPE_CHECK_FOR_APP_UPDATE=false "$tmp/grype" "sbom:$sbom" -o json > "$dest"
python3 - "$dest" <<'PY'
import collections, json, sys
matches = json.load(open(sys.argv[1]))["matches"]
counts = collections.Counter(item["vulnerability"]["severity"] for item in matches)
print("Grype matches by severity:", dict(counts))
print("The database does not establish complete openKylin advisory coverage.")
PY
