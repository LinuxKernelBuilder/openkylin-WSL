"""Exercise the exact downloaded images on a disposable x64 Windows WSL2 runner."""
import hashlib
import json
import statistics
import re
import secrets
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from winpty import PtyProcess


def wsl(*args, capture=False):
    result = subprocess.run(["wsl.exe", *map(str, args)], check=True,
                            capture_output=capture, timeout=180)
    return result.stdout.decode("utf-8").strip() if capture else ""


def expect(proc, prompt):
    # Do not echo the terminal transcript or the generated test credential.
    deadline = time.monotonic() + 90
    buf = ""
    while prompt not in buf:
        proc.fileobj.settimeout(max(0.1, deadline - time.monotonic()))
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Waiting for {prompt!r}")
        buf = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", buf + proc.read())


def first_login(name):
    proc = PtyProcess.spawn(["wsl.exe", "-d", name])
    try:
        password = secrets.token_urlsafe(24) + "aA2!"
        for prompt, value in [("New UNIX username:", "wslcheck"),
                              ("New password:", password), ("Retype new password:", password)]:
            expect(proc, prompt)
            proc.write(value + "\r")
        expect(proc, "Account setup complete.")
    finally:
        proc.close()


def smoke(dist):
    stem = next(dist.glob("*.wsl")).stem
    for line in (dist / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        with (dist / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"Checksum failed for {name}")
    wsl("--version")
    cold_starts = []
    for native in (True, False):
        name = "openKylin-test-" + uuid.uuid4().hex
        with tempfile.TemporaryDirectory() as temp:
            try:
                if native:
                    wsl("--install", "--from-file", dist / (stem + ".wsl"),
                        "--name", name, "--location", temp, "--no-launch")
                    first_login(name)
                    wsl("--terminate", name)
                    uid = wsl("-d", name, "--", "id", "-u", capture=True)
                    if uid != "1000":
                        raise ValueError(f"Unexpected default UID {uid!r}")
                    groups = wsl("-d", name, "--", "id", "-nG", capture=True).split()
                    if "sudo" not in groups:
                        raise ValueError("First user is missing the sudo group")
                else:
                    wsl("--import", name, temp, dist / (stem + ".tar.gz"), "--version", "2")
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
            finally:
                subprocess.run(["wsl.exe", "--unregister", name], timeout=60)

    Path("wsl-test.json").write_text(json.dumps({
        "native_install": "passed", "interactive_oobe": "passed", "tar_import": "passed",
        "systemd_transient_service": "passed", "restart_seconds": cold_starts,
        "median_restart_seconds": statistics.median(cold_starts)
    }, indent=2))


if __name__ == "__main__":
    smoke(Path(sys.argv[1]).resolve())
