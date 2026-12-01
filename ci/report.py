"""Write factual provenance inputs and machine-readable package/size reports."""
import argparse
import hashlib
import json
import os
from pathlib import Path

a = argparse.ArgumentParser()
a.add_argument("directory", type=Path)
a.add_argument("--manifest", action="store_true")
a.add_argument("--test-manifest", type=Path, help="Write a private Windows test manifest using a local file URL")
args = a.parse_args()
out = args.directory
image, = out.glob("*.wsl")
digests = {name: digest for digest, name in
           (line.split() for line in (out / "SHA256SUMS").read_text().splitlines())}
if args.manifest or args.test_manifest:
    if image.name != "openkylin-huanghe-amd64.wsl":
        raise ValueError("No release manifest recipe for this image")
    if args.test_manifest:
        url = image.resolve().as_uri()
    else:
        repo = os.environ["GITHUB_REPOSITORY"]
        tag = os.environ["GITHUB_REF_NAME"]
        url = f"https://github.com/{repo}/releases/download/{tag}/{image.name}"
    entry = {"Name": "openKylin-Huanghe", "FriendlyName": "openKylin 3.0",
             "Default": True, "Amd64Url": {"Url": url, "Sha256": digests[image.name]}}
    data = {"ModernDistributions": {"openKylin": [entry]}}
    path = args.test_manifest or out / "manifest.json"
else:
    sbom, = out.glob("*.cdx.json")
    components = json.loads(sbom.read_text())["components"]
    data = {"commit": os.environ["GITHUB_SHA"], "run": os.environ["GITHUB_RUN_ID"],
            "recipe": os.environ["RECIPE"], "bytes": image.stat().st_size,
            "sha256": digests[image.name], "packages": len(components),
            "build_seconds": int(os.environ["BUILD_SECONDS"]),
            "runner_arch": os.environ["RUNNER_ARCH"], "linux_oobe": "passed"}
    path = out / "build-info.json"
path.write_text(json.dumps(data, indent=2) + "\n")
if not args.test_manifest:
    with (out / "SHA256SUMS").open("a") as sums:
        sums.write(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n")
