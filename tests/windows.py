"""Exercise the exact downloaded images on a disposable Windows WSL2 runner."""
import hashlib
import json
import os
import platform
import statistics
import re
import secrets
import subprocess
import sys
import tempfile
import time
import uuid
import winreg
from pathlib import Path

from winpty import PtyProcess


def wsl(*args, capture=False):
    result = subprocess.run(["wsl.exe", *map(str, args)], check=True,
                            capture_output=capture, timeout=180)
    if not capture:
        return ""
    # WSL CLI messages can use UTF-16LE even when Linux commands emit UTF-8.
    encoding = "utf-16-le" if b"\x00" in result.stdout else "utf-8-sig"
    return result.stdout.decode(encoding).lstrip("\ufeff").strip()


def expect(proc, prompt):
    # Do not echo the terminal transcript or the generated test credential.
    deadline = time.monotonic() + 90
    buf = ""
    while prompt not in buf:
        proc.fileobj.settimeout(max(0.1, deadline - time.monotonic()))
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Waiting for {prompt!r}")
        buf = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", buf + proc.read())


def first_login(name, *, imported=False):
    args = ["wsl.exe", "-d", name]
    if imported:
        args.extend(["-u", "root", "--", "/usr/lib/wsl/openkylin-oobe"])
    proc = PtyProcess.spawn(args)
    try:
        password = secrets.token_urlsafe(24) + "aA2!"
        for prompt, value in [("New UNIX username:", "wslcheck"),
                              ("New password:", password), ("Retype new password:", password)]:
            expect(proc, prompt)
            proc.write(value + "\r")
        expect(proc, "Account setup complete.")
    finally:
        proc.close()


def check_account(name):
    for command, expected in [
        (["id", "-un"], "wslcheck"),
        (["id", "-u"], "1000"),
        (["stat", "-c", "%U:%G:%a", "/home/wslcheck"], "wslcheck:wslcheck:750"),
    ]:
        if wsl("-d", name, "--", *command, capture=True) != expected:
            raise ValueError(f"Unexpected account state for {command}")
    if "sudo" not in wsl("-d", name, "--", "id", "-nG", capture=True).split():
        raise ValueError("First user is missing the sudo group")


def check_backup(name, directory):
    restored = name + "-restore"
    backup = directory / "backup.tar"
    wsl("-d", name, "--", "sh", "-ec", "umask 077; echo restored > ~/wsl-backup-check")
    wsl("--terminate", name)
    wsl("--export", name, backup)
    try:
        wsl("--import", restored, directory / "restored", backup, "--version", "2")
        wsl("--manage", restored, "--set-default-user", "wslcheck")
        wsl("--terminate", restored)
        check_account(restored)
        wsl("-d", restored, "--", "sh", "-ec",
            'test "$(cat ~/wsl-backup-check)" = restored && '
            'test "$(stat -c %u:%a ~/wsl-backup-check)" = 1000:600')
    finally:
        subprocess.run(["wsl.exe", "--unregister", restored], timeout=60)


def check_local_manifest(dist):
    with tempfile.TemporaryDirectory() as temp:
        manifest = Path(temp) / "manifest.json"
        subprocess.run([sys.executable, "ci/report.py", dist, "--test-manifest", manifest], check=True)
        check_manifest(manifest.as_uri())


def check_manifest(url):
    name = "openKylin-manifest-" + uuid.uuid4().hex
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp)
        setting = "DistributionListUrl"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Lxss",
                            access=winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as key:
            try:
                previous = winreg.QueryValueEx(key, setting)
            except FileNotFoundError:
                previous = None
            winreg.SetValueEx(key, setting, 0, winreg.REG_SZ, url)
            try:
                if "openKylin-Huanghe" not in wsl("--list", "--online", capture=True):
                    raise ValueError("WSL did not discover the generated manifest")
                wsl("--install", "-d", "openKylin-Huanghe", "--name", name,
                    "--location", directory / "distro", "--no-launch")
                wsl("-d", name, "-u", "root", "--", "grep", "-Fx", "VERSION_CODENAME=huanghe", "/etc/os-release")
            finally:
                if previous is None:
                    winreg.DeleteValue(key, setting)
                else:
                    winreg.SetValueEx(key, setting, 0, previous[1], previous[0])
                subprocess.run(["wsl.exe", "--unregister", name], timeout=60)


def smoke(dist):
    stem = next(dist.glob("*.wsl")).stem
    checksums = {}
    for line in (dist / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        checksums[name] = digest
        with (dist / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"Checksum failed for {name}")
    os.environ["WSL_UTF8"] = "1"
    wsl_version = wsl("--version", capture=True)
    cold_starts = []
    for native in (True, False):
        name = "openKylin-test-" + uuid.uuid4().hex
        with tempfile.TemporaryDirectory() as temp:
            try:
                if native:
                    wsl("--install", "--from-file", dist / (stem + ".wsl"),
                        "--name", name, "--location", temp, "--no-launch")
                    first_login(name)
                else:
                    wsl("--import", name, temp, dist / (stem + ".tar.gz"), "--version", "2")
                    first_login(name, imported=True)
                    wsl("--manage", name, "--set-default-user", "wslcheck")
                wsl("--terminate", name)
                check_account(name)
                wsl("-d", name, "-u", "root", "--", "grep", "-Fx", "systemd", "/proc/1/comm")
                wsl("-d", name, "-u", "root", "--", "grep", "-i", "WSL2", "/proc/sys/kernel/osrelease")
                wsl("-d", name, "-u", "root", "--", "systemd-run", "--wait", "--collect", "/bin/true")
                audit = wsl("-d", name, "-u", "root", "--", "dpkg", "--audit", capture=True)
                if audit:
                    raise RuntimeError(audit)
                if native:
                    for _ in range(3):
                        wsl("--terminate", name)
                        start = time.monotonic()
                        if wsl("-d", name, "--", "id", "-u", capture=True) != "1000":
                            raise RuntimeError("Default user did not survive restart")
                        cold_starts.append(round(time.monotonic() - start, 3))
                else:
                    with tempfile.TemporaryDirectory() as backup_dir:
                        check_backup(name, Path(backup_dir))
            finally:
                subprocess.run(["wsl.exe", "--unregister", name], timeout=60)

    manifest_test = "outside_release_matrix"
    if stem == "openkylin-huanghe-amd64":
        check_local_manifest(dist)
        manifest_test = "passed"
    Path("wsl-test.json").write_text(json.dumps({
        "sha256": checksums[stem + ".wsl"], "windows_version": platform.version(),
        "local_manifest_install": manifest_test,
        "machine": platform.machine(), "wsl_version": wsl_version,
        "tar_default_user": "passed", "export_import_account": "passed",
        "native_install": "passed", "interactive_oobe": "passed", "tar_import": "passed",
        "systemd_transient_service": "passed", "restart_seconds": cold_starts,
        "median_restart_seconds": statistics.median(cold_starts)
    }, indent=2))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--public-manifest":
        os.environ["WSL_UTF8"] = "1"
        check_manifest(sys.argv[2])
    else:
        smoke(Path(sys.argv[1]).resolve())
