"""Compare the installed SBOM with the authenticated security pocket used for this build."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def newer(left, right):
    status = subprocess.run(["dpkg", "--compare-versions", left, "gt", right]).returncode
    if status not in (0, 1):
        raise ValueError(f"Invalid Debian versions: {left!r}, {right!r}")
    return status == 0


def fields(paragraph):
    return dict(line.split(": ", 1) for line in paragraph.splitlines()
                if line and not line[0].isspace() and ": " in line)


def inventory(root, release, sbom, suite, arch):
    text = release.read_text()
    metadata = fields(text)
    pocket = suite + "-security"
    if metadata["Suite"] != pocket or metadata["Codename"] != suite or metadata["Origin"] != "openKylin":
        raise ValueError("Unexpected security pocket identity")
    hashes = {}
    for line in text.split("\nSHA256:\n", 1)[1].splitlines():
        if not line.startswith(" "):
            break
        digest, size, path = line.split()
        hashes[path] = (digest, int(size))
    versions = {}
    indices = []
    for component in ("main", "cross", "pty"):
        path = f"{component}/binary-{arch}/Packages"
        digest, size = hashes[path]
        data = b""
        if size:
            lists = root / "var/lib/apt/lists"
            matches = list(lists.glob(f"*_dists_{pocket}_{component}_binary-{arch}_Packages*"))
            if len(matches) != 1:
                raise ValueError(f"Expected one authenticated local index for {path}, got {matches}")
            data = subprocess.check_output(["/usr/lib/apt/apt-helper", "cat-file", str(matches[0])])
        if hashlib.sha256(data).hexdigest() != digest or len(data) != size:
            raise ValueError(f"APT index differs from the verified InRelease for {path}")
        indices.append({"path": path, "sha256": digest, "bytes": size})
        for paragraph in data.decode().split("\n\n"):
            if not paragraph.strip():
                continue
            pkg = fields(paragraph)
            key = (pkg["Package"], pkg["Architecture"])
            if key not in versions or newer(pkg["Version"], versions[key]):
                versions[key] = pkg["Version"]
    updates, matched = [], 0
    for pkg in sbom["components"]:
        pkg_arch = pkg["purl"].rsplit("?arch=", 1)[1]
        version = versions.get((pkg["name"], pkg_arch))
        if version is None:
            continue
        matched += 1
        if newer(version, pkg["version"]):
            updates.append({"package": pkg["name"], "architecture": pkg_arch,
                            "installed": pkg["version"], "security_pocket": version})
    return {"pocket": pocket, "date": metadata["Date"], "architecture": arch,
            "indices": indices, "indexed_package_arch_pairs": len(versions),
            "installed_packages": len(sbom["components"]), "matched_installed_packages": matched,
            "newer_security_versions": updates,
            "coverage": "Installed dpkg packages compared with this signed pocket only; advisory coverage is unknown."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "release", "sbom"):
        parser.add_argument(key, type=Path)
    parser.add_argument("suite")
    parser.add_argument("arch")
    args = parser.parse_args()
    result = inventory(args.root, args.release, json.loads(args.sbom.read_text()), args.suite, args.arch)
    print(json.dumps(result, indent=2))
