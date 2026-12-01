"""Regression tests for checksum transport, pocket coverage and candidate promotion."""
import hashlib
import io
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

from builder.security_updates import inventory, newer
from ci.candidate import check
from ci.compare_images import compare
from ci.restore_tar import restore


class PipelineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_builder_omits_empty_epoch_from_package_tools(self):
        docker = self.root / "docker"
        docker.write_text("""#!/bin/sh
case "$1" in
    version) echo amd64 ;;
    build) echo test > "$3" ;;
    create)
        shift
        while [ "$#" -gt 0 ]; do
            case "$1" in
                -e|--env)
                    case "$2" in
                        SOURCE_DATE_EPOCH) echo "${SOURCE_DATE_EPOCH-unset}" > "$TRACE" ;;
                        SOURCE_DATE_EPOCH=*) echo "${2#*=}" > "$TRACE" ;;
                    esac
                    shift ;;
            esac
            shift
        done
        exit 97 ;;
esac
""")
        docker.chmod(0o755)
        trace = self.root / "epoch"
        for value, expected in ((None, "unset"), ("", "unset"), ("1234", "1234")):
            with self.subTest(value=value):
                trace.write_text("unset")
                env = dict(os.environ, PATH=f"{self.root}:{os.environ['PATH']}", TRACE=str(trace))
                env.pop("SOURCE_DATE_EPOCH", None)
                if value is not None:
                    env["SOURCE_DATE_EPOCH"] = value
                result = subprocess.run(["bash", "build-wsl.sh", "--arch", "amd64",
                                         "--output", str(self.root / "out")], env=env, capture_output=True)
                self.assertEqual(result.returncode, 97)
                self.assertEqual(trace.read_text().strip(), expected)

    def test_restore_from_compact_bundle_and_reject_changed_files(self):
        image = self.root / "test.wsl"
        image.write_bytes(b"image")
        digest = hashlib.sha256(image.read_bytes()).hexdigest()
        sums = self.root / "SHA256SUMS"
        sums.write_text(f"{digest}  test.wsl\n")
        restore(self.root)
        restore(self.root)
        self.assertEqual(sums.read_text().count("test.tar.gz"), 1)
        alias = self.root / "test.tar.gz"
        alias.unlink()
        alias.write_bytes(b"old")
        with self.assertRaises(ValueError):
            restore(self.root)
        alias.unlink()
        image.write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            restore(self.root)
        self.assertFalse(alias.exists())

    def test_pocket_empty_and_corrupt(self):
        empty = hashlib.sha256(b"").hexdigest()
        release = self.root / "security.release"
        text = "Origin: openKylin\nSuite: nile-security\nCodename: nile\nDate: example\nSHA256:\n"
        for component in ("main", "cross", "pty"):
            text += f" {empty} 0 {component}/binary-amd64/Packages\n"
        release.write_text(text)
        data = inventory(self.root, release, {"components": []}, "nile", "amd64")
        self.assertEqual(data["indexed_package_arch_pairs"], 0)
        self.assertEqual(len(data["indices"]), 3)
        release.write_text(text.replace(empty, "0" * 64, 1))
        with self.assertRaises(ValueError):
            inventory(self.root, release, {"components": []}, "nile", "amd64")

    @unittest.skipUnless(shutil.which("dpkg") and Path("/usr/lib/apt/apt-helper").exists(),
                         "requires Debian package tools")
    def test_signed_package_version_includes_epoch_and_revision(self):
        lists = self.root / "var/lib/apt/lists"
        lists.mkdir(parents=True)
        data = b"Package: sample\nVersion: 1:2.0~rc1-2\nArchitecture: amd64\n\n"
        (lists / "example_dists_nile-security_main_binary-amd64_Packages").write_bytes(data)
        release = self.root / "release"
        text = "Origin: openKylin\nSuite: nile-security\nCodename: nile\nDate: example\nSHA256:\n"
        for name, content in (("main", data), ("cross", b""), ("pty", b"")):
            text += f" {hashlib.sha256(content).hexdigest()} {len(content)} {name}/binary-amd64/Packages\n"
        release.write_text(text)
        sbom = {"components": [{"name": "sample", "version": "3.0", "purl": "pkg:deb/sample?arch=amd64"}]}
        result = inventory(self.root, release, sbom, "nile", "amd64")
        self.assertEqual(result["newer_security_versions"][0]["security_pocket"], "1:2.0~rc1-2")
        self.assertFalse(newer("2.0~rc1", "2.0"))

    def test_image_comparison_attributes_changed_content(self):
        def image(name, data):
            path = self.root / name
            with tarfile.open(path, "w:gz") as archive:
                info = tarfile.TarInfo("etc/test")
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
            return path
        left = image("first.wsl", b"first")
        self.assertTrue(compare(left, left)["byte_identical"])
        details = compare(left, image("second.wsl", b"second"))
        self.assertEqual(details["first_differences"], [{"path": "etc/test", "difference": "content"}])

    def test_candidate_requires_matching_evidence_and_no_known_pending_update(self):
        def save(name, value):
            path = self.root / name
            path.write_text(json.dumps(value))
            return path
        image = self.root / "openkylin-huanghe-amd64.wsl"
        image.write_bytes(b"test")
        digest = hashlib.sha256(image.read_bytes()).hexdigest()
        (self.root / "SHA256SUMS").write_text(f"{digest}  {image.name}\n")
        save("build-info.json", {"recipe": "huanghe-amd64-official-base", "commit": "abc", "sha256": digest})
        tests = dict.fromkeys(("native_install", "interactive_oobe", "tar_import", "tar_default_user",
                               "export_import_account", "systemd_transient_service", "local_manifest_install"), "passed")
        windows = save("wsl-test.json", dict(tests, sha256=digest))
        save("security-report.json", {"matches": []})
        updates = {"pocket": "huanghe-security", "architecture": "amd64", "date": "example",
                   "matched_installed_packages": 0, "installed_packages": 1, "newer_security_versions": []}
        save("security-updates.json", updates)
        check(self.root, windows, "abc")
        with self.assertRaises(ValueError):
            check(self.root, windows, "other-commit")
        save("wsl-test.json", dict(tests, sha256="wrong"))
        with self.assertRaises(ValueError):
            check(self.root, windows, "abc")
        save("wsl-test.json", dict(tests, sha256=digest))
        save("security-updates.json", dict(updates, newer_security_versions=[{"package": "example"}]))
        with self.assertRaises(ValueError):
            check(self.root, windows, "abc")
