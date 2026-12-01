"""Check that Windows tested the image, security inventory and commit being staged."""
import argparse
import json
from pathlib import Path


def check(directory, windows, commit):
    def report(name):
        return json.loads((directory / name).read_text(encoding="utf-8"))

    build = report("build-info.json")
    tests = json.loads(windows.read_text(encoding="utf-8"))
    image, = directory.glob("*.wsl")
    sums = {name: digest for digest, name in
            (line.split() for line in (directory / "SHA256SUMS").read_text().splitlines())}
    if (build["recipe"] != "huanghe-amd64-official-base" or build["commit"] != commit
            or build["sha256"] != sums[image.name] or tests["sha256"] != sums[image.name]):
        raise ValueError("Build, commit and Windows test evidence must identify the same candidate")
    for field in ("native_install", "interactive_oobe", "tar_import", "tar_default_user",
                  "export_import_account", "systemd_transient_service", "local_manifest_install"):
        if tests[field] != "passed":
            raise ValueError(f"Missing Windows acceptance result: {field}")
    if any(match["vulnerability"]["severity"] == "Critical" for match in report("security-report.json")["matches"]):
        raise ValueError("Critical vulnerability match requires review")
    updates = report("security-updates.json")
    if updates["pocket"] != "huanghe-security" or updates["architecture"] != "amd64":
        raise ValueError("Unexpected security pocket for this candidate")
    if updates["newer_security_versions"]:
        raise ValueError("Candidate contains older versions than its signed security pocket")
    print(f"Verified candidate {sums[image.name]} against Windows evidence and pocket dated {updates['date']}")
    print(f"Security pocket covers {updates['matched_installed_packages']} of {updates['installed_packages']} installed packages")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("directory", type=Path)
    args.add_argument("windows", type=Path)
    args.add_argument("commit")
    opts = args.parse_args()
    check(opts.directory, opts.windows, opts.commit)
