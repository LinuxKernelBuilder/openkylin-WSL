# openKylin on WSL 2

Build a gzip-compressed Linux root filesystem with WSL first-run configuration. The native `.wsl` package and the importable `.tar.gz` contain identical bytes. The default build bootstraps Nile 2.0 from signed package repositories. Huanghe 3.0 uses the checksum-pinned official WSL image, removes its preconfigured account, locks root and reinstalls the same systemd build to recover its dpkg metadata. An optional preset consumes a pinned Nile 2.0 archive from LinuxKernelBuilder/openkylin-rootfs.

## Build

Use Bash and a native Linux Docker engine matching the requested architecture. The builder installs its dependencies in a disposable container. It needs mount capabilities for mmdebstrap. No host filesystem is mounted into that container. Select an unused output directory.

```bash
./build-wsl.sh --help
./build-wsl.sh --suite huanghe --arch amd64 --source official --output dist-3
./build-wsl.sh --suite nile --arch amd64 --source upstream --output dist-2
(cd dist-3 && sha256sum -c SHA256SUMS)
```

Nile has a native ARM64 Linux base build and an AMD64 network profile. Windows x64 installation is required. A separate Windows ARM64 job probes its WSL 2 kernel and only records an image pass after real installation. The suite, architecture and source combinations are explicitly enumerated in the CLI. Use the Actions manual build form to select suite, architecture, source and profile. A mirror override must use HTTPS, for example `--mirror https://mirrors.hust.edu.cn/openkylin`.

## Install

In PowerShell, compare `Get-FileHash .\openkylin-huanghe-amd64.wsl -Algorithm SHA256` with the matching entry in `SHA256SUMS`. With WSL 2.4.4 or newer, run the following and create a UNIX username and password when prompted.

```powershell
wsl --install --from-file .\openkylin-huanghe-amd64.wsl
wsl -d openKylin
```

The new UID 1000 account can use sudo. Run `id`, `ps -p 1 -o comm=` and `sudo apt update` inside WSL. For tar import, verify the tar checksum, then select a new distribution name and empty directory.

```powershell
# For a compact Actions download, copy the verified image to its import name.
if (!(Test-Path .\openkylin-huanghe-amd64.tar.gz)) {
    Copy-Item .\openkylin-huanghe-amd64.wsl .\openkylin-huanghe-amd64.tar.gz
}
mkdir C:\WSL\openKylin-import
wsl --import openKylin-import C:\WSL\openKylin-import .\openkylin-huanghe-amd64.tar.gz --version 2
wsl -d openKylin-import -u root -- /usr/lib/wsl/openkylin-oobe
```

Set the default user with `wsl --manage openKylin-import --set-default-user YOUR_NAME` where available. Alternatively add a `[user]` section with `default=YOUR_NAME` to `/etc/wsl.conf` while preserving the boot section, then run `wsl --terminate openKylin-import`.

## Tests and release

Review the Jobs view for the exact commit. Linux jobs check signed APT updates, package dependencies, identity, locked accounts and filesystem configuration. Windows jobs exercise native installation, interactive first login, default UID after restart, systemd as PID 1 and tar import. A skipped or unavailable Windows job leaves runtime compatibility unverified.

Windows test reports identify the image digest, Windows and WSL versions, and test the tar default account and backup/restore. The Huanghe AMD64 candidate also installs using a local copy of the generated WSL catalog on the disposable Windows runner. A published RC requires a maintainer tag in the form `wsl-vX.Y.Z-rc.N`, a commit on the default branch, and approval in the configured `release` environment. The workflow downloads its staged assets, verifies the Cosign bundle and GitHub attestation, and checks the public download after publication. A fresh Windows runner installs the public manifest before the RC workflow completes. A stable tag `wsl-vX.Y.Z` promotes the latest public RC for that version after verifying its source commit and its successful RC workflow. The maintainer reviews the resulting stable draft before publication.

Each build includes `security-updates.json` with the signed security pocket date and index digests, the number of indexed and matched packages, and newer pocket versions for installed packages. Empty or old pockets have limited coverage. The release gate checks this evidence alongside the Grype report. The repository does not promise byte-reproducible releases. Monthly experiments compare a fixed RootFS and a from-packages build separately with normalized archive timestamps and report differing paths.

The historic Yangtze command remains `bash build.sh` in the repository root, followed by `sudo tar -cf yangtze-rootfs.tar -C /yangtze-rootfs .`. Use a disposable Linux environment with the historic dependencies. This legacy path installs packages on that system.

[Security and sources](../SECURITY.md) · [Microsoft WSL distribution specification](https://learn.microsoft.com/windows/wsl/build-custom-distro)
