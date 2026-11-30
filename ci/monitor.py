"""Observe signed package indices and upstream release feeds without adopting new inputs."""
import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path

MIRROR = "https://mirrors.dotsrc.org/openkylin"
KEY_DEB = "openkylin-keyring_2022.05.12-ok3_all.deb"
DEB_SHA256 = "b98ea294fa06d583c5950818b7fd5932ad1f5ced4f6987da3e04aae0f9d46ea6"


def fetch(url, dest):
    subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location",
                    "--proto", "=https", "--proto-redir", "=https", "--max-time", "90",
                    "--retry", "2", url, "-o", dest], check=True)


def gh(path):
    return json.loads(subprocess.check_output(["gh", "api", path]))


def snapshot():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        deb = root / "key.deb"
        fetch(f"{MIRROR}/pool/main/o/openkylin-keyring/{KEY_DEB}", deb)
        if hashlib.sha256(deb.read_bytes()).hexdigest() != DEB_SHA256:
            raise ValueError("Archive keyring package digest changed")
        subprocess.run(["dpkg-deb", "-x", deb, root], check=True)
        key = root / "usr/share/keyrings/openkylin-archive-keyring.gpg"
        packages = {}
        for suite in ("huanghe", "nile"):
            for pocket in (suite, suite + "-security", suite + "-updates"):
                signed, verified = root / (pocket + ".signed"), root / pocket
                fetch(f"{MIRROR}/dists/{pocket}/InRelease", signed)
                subprocess.run(["gpgv", "--keyring", key, "--output", verified, signed], check=True)
                release = verified.read_text()
                if f"\nSuite: {pocket}\n" not in release or f"\nCodename: {suite}\n" not in release:
                    raise ValueError(f"Unexpected release identity for {pocket}")
                hashes = release.split("\nSHA256:\n", 1)[1].split("\nSHA", 1)[0]
                indices = dict((path, digest) for digest, path in re.findall(
                    r"^ ([0-9a-f]{64}) +\d+ +(\S+/binary-(?:amd64|arm64)/Packages)$", hashes, re.M))
                if not all(f"main/binary-{a}/Packages" in indices for a in ("amd64", "arm64")):
                    raise ValueError(f"Missing signed index in {pocket}")
                packages[pocket] = indices
        listing = root / "versions.html"
        try:
            fetch("https://releases.openkylin.top/", listing)
        except subprocess.CalledProcessError:
            fetch("https://mirror.nju.edu.cn/openkylin-cdimage/", listing)
        versions = sorted(set(re.findall(r'href="(\d+\.\d+[^"/]*)/"', listing.read_text())))
        if not versions:
            raise ValueError("Official release directory format changed")
    upstream = gh("repos/LinuxKernelBuilder/openkylin-rootfs/releases?per_page=5")
    return {"packages": packages, "official_versions": versions,
            "rootfs": [{k: r[k] for k in ("tag_name", "published_at")} |
                       {"assets": [(a["name"], a["id"], a["updated_at"]) for a in r["assets"]]}
                       for r in upstream if not r["draft"]],
            "wsl": gh("repos/microsoft/WSL/releases/latest")["tag_name"],
            "kernel": gh("repos/microsoft/WSL2-Linux-Kernel/commits/HEAD")["sha"]}


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("output", type=Path)
    args = a.parse_args()
    start = time.monotonic()
    current = snapshot()
    args.output.write_text(json.dumps(current, sort_keys=True, indent=2) + "\n")
    print(f"Verified six signed pockets in {time.monotonic()-start:.1f}s")
