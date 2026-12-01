#!/bin/bash
# Verify downloaded release assets with an exact signer, tag and source commit.
set -euo pipefail
directory=$1 tag=$2 commit=$3
repository=${GITHUB_REPOSITORY:?}
binary=${RUNNER_TEMP:?}/cosign
cd "$directory"
"$binary" verify-blob --bundle SHA256SUMS.sigstore.json \
    --certificate-identity "https://github.com/$repository/.github/workflows/release.yml@refs/tags/$tag" \
    --certificate-oidc-issuer https://token.actions.githubusercontent.com SHA256SUMS
sha256sum --check --strict SHA256SUMS
# Every distributed file except the signed list and its signature must be covered.
diff -u <(awk '{print $2}' SHA256SUMS | LC_ALL=C sort) \
    <(find . -maxdepth 1 -type f ! -name SHA256SUMS ! -name SHA256SUMS.sigstore.json -printf '%f\n' | LC_ALL=C sort)
gh attestation verify openkylin-huanghe-amd64.wsl --repo "$repository" \
    --signer-workflow "$repository/.github/workflows/release.yml" --source-ref "refs/tags/$tag" --source-digest "$commit"
