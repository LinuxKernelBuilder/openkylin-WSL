#!/bin/bash
set -euo pipefail
export LC_ALL=C DEBIAN_FRONTEND=noninteractive
suite=$1 arch=$2 source_mode=$3 mirror=$4 profile=$5
keyring=/usr/share/keyrings/openkylin-archive-keyring.gpg
root=/build/root
mkdir -p "$root" /out /cache
cd /build
# shellcheck source=builder/archive.sh
source /builder/archive.sh
prepare_archive "$mirror" "$keyring" "$suite" "$arch"
sources=()
for pocket in "$suite" "$suite-updates" "$suite-security"; do
    sources+=("deb [arch=$arch signed-by=$keyring] $mirror $pocket main cross pty")
done
case "$source_mode" in
    packages)
        # Huanghe libc ships the x86-64 loader under /usr/lib64. The Ubuntu
        # merged-usr hook only creates aliases for existing top-level dirs.
        layout=()
        # The hook receives the target directory from mmdebstrap.
        # shellcheck disable=SC2016
        if [[ $suite == huanghe && $arch == amd64 ]]; then layout+=('--setup-hook=mkdir -p "$1/lib64"'); fi
        packages=apt,bash,ca-certificates,dbus,openkylin-keyring,passwd,sudo,systemd-sysv,util-linux
        if [[ $profile == network ]]; then packages+=,curl,iproute2,iputils-ping; fi
        mmdebstrap "${layout[@]}" --mode=root --variant=minbase --architectures="$arch" --keyring="$keyring" \
            --aptopt='Acquire::Retries "3"' --hook-dir=/usr/share/mmdebstrap/hooks/merged-usr \
            --include="$packages" \
            "$suite" "$root" "${sources[@]}"
        ;;
    official)
        asset=openKylin-3.0-wsl-amd64.wsl
        pinned_file "$asset" d6d0d708c54bbc643961aba21d74c0b18270715bdf2266ecec3bc55f486d07d4 \
            "https://mirror.nju.edu.cn/openkylin-cdimage/3.0/$asset" "https://releases.openkylin.top/3.0/$asset"
        tar --numeric-owner -xzf "$asset" -C "$root"
        # The official image omits systemd's dpkg file list and maintainer files.
        # Reinstall exactly its installed build from the verified Huanghe index.
        deb=systemd_259.5-ok1.5_amd64.deb
        pinned_file "$root/tmp/$deb" 955e2f3d5992c08accfcc7f4b6ade665a64e690aece3dd19f89974875b0765a2 \
            "https://files.build.openkylin.top/8580865/$deb" "https://archive.openkylin.top/openkylin/pool/main/s/systemd/$deb"
        # shellcheck disable=SC2016 # Version is expanded by dpkg-query.
        [[ $(chroot "$root" dpkg-query -W -f='${Version}' systemd) == 259.5-ok1.5 ]]
        # The maintainer scripts resolve descriptors via /proc/self/fd.
        mount -t proc proc "$root/proc"
        mount --bind /dev "$root/dev"
        SYSTEMD_OFFLINE=1 chroot "$root" dpkg -i "/tmp/$deb"
        umount "$root/dev" "$root/proc"
        rm "$root/tmp/$deb"
        chown 0:0 "$root"
        chmod 0755 "$root"
        [[ $(chroot "$root" id -u openkylin) == 1000 ]]
        chroot "$root" userdel --remove openkylin
        chroot "$root" usermod --password '!' root
        rm -rf "$root/debootstrap" "$root/root/.viminfo"
        ;;
    upstream)
        stem=openkylin-rootfs-amd64
        upstream=https://github.com/LinuxKernelBuilder/openkylin-rootfs/releases/download/v1.2.0
        fetch "$upstream/$stem.sha256" "$stem.sha256"
        cmp /builder/nile-amd64.sha256 "$stem.sha256"
        while read -r digest filename; do
            pinned_file "$filename" "$digest" "$upstream/$filename"
        done < /builder/nile-amd64.sha256
        sha256sum --check --strict "$stem.sha256"
        tar --numeric-owner -xzf "$stem.tar.gz" -C "$root"
        # shellcheck disable=SC2016 # dpkg-query expands the package fields.
        chroot "$root" dpkg-query -W -f='${db:Status-Status}\t${Package}\t${Version}\t${Architecture}\n' |
            awk -F '\t' '$1 == "installed" {print $2 "\t" $3 "\t" $4}' | sort > installed.tsv
        diff -u "$stem.manifest.tsv" installed.tsv
        ;;
    *) exit 2 ;;
esac

# Only the pinned distribution key can authorize the configured archives.
rm -f "$root/etc/apt/sources.list.d/"*.{sources,list}
install -m 0644 "$keyring" "$root$keyring"
printf '%s\n' "${sources[@]}" > "$root/etc/apt/sources.list"
cp -a /overlay/. "$root/"
chmod 0644 "$root/etc/"{wsl.conf,wsl-distribution.conf}
chmod 0755 "$root/usr/lib/wsl/openkylin-oobe"
for unit in systemd-resolved.service systemd-networkd.service NetworkManager.service \
    systemd-tmpfiles-{setup,clean,setup-dev-early,setup-dev}.service systemd-tmpfiles-clean.timer tmp.mount; do
    for scope in system user; do
        install -d "$root/etc/systemd/$scope"
        ln -sfn /dev/null "$root/etc/systemd/$scope/$unit"
    done
done
rm -f "$root/etc/resolv.conf"
cp -L /etc/resolv.conf "$root/etc/resolv.conf"
chroot "$root" apt-get -o APT::Update::Error-Mode=any -o Acquire::Retries=3 update
chroot "$root" apt-get check
chroot "$root" apt-get clean
rm -f "$root/var/log/"*.log
rm -f "$root/etc/"{hostname,resolv.conf,shadow-,gshadow-,passwd-,group-,subuid-,subgid-} "$root/var/lib/systemd/random-seed" \
    "$root/etc/ssh/"ssh_host_* "$root/var/lib/dbus/machine-id"
: > "$root/etc/machine-id"
/tests/image.sh "$root" "$suite" "$arch"
stem="openkylin-$suite-$arch"
if [[ $profile == network ]]; then
    stem+=-network
    chroot "$root" ip -V
    chroot "$root" ping -V
    chroot "$root" curl --version
fi
python3 /builder/sbom.py "$root" "$stem" > "/out/$stem.cdx.json"
python3 /builder/security_updates.py "$root" "$suite-security.release" "/out/$stem.cdx.json" "$suite" "$arch" > /out/security-updates.json
rm -rf "$root/var/lib/apt/lists/"*
python3 /builder/licenses.py "$root" "/out/$stem.cdx.json" > /out/package-licenses.json
archive_time=()
if [[ -n ${SOURCE_DATE_EPOCH:-} ]]; then archive_time+=("--mtime=@$SOURCE_DATE_EPOCH"); fi
tar "${archive_time[@]}" --numeric-owner --sort=name --one-file-system --exclude='./dev/*' --exclude='./run/*' --exclude='./tmp/*' \
    -C "$root" -cf - . | pigz -n > "/out/$stem.wsl"
cd /out
ln "$stem.wsl" "$stem.tar.gz"
sha256sum "$stem.wsl" "$stem.tar.gz" "$stem.cdx.json" package-licenses.json security-updates.json > SHA256SUMS
