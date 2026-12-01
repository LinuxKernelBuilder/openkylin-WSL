#!/bin/bash
set -euo pipefail
root=$1 suite=$2 arch=$3
[[ $(chroot "$root" dpkg --print-architecture) == "$arch" ]]
grep -Fxi 'ID=openkylin' "$root/usr/lib/os-release"
case $suite in huanghe) version=3.0 ;; nile) version=2.0 ;; *) exit 2 ;; esac
grep -Eq "^VERSION_ID=\"?${version//./\\.}\"?$" "$root/usr/lib/os-release"
grep '^PRETTY_NAME=' "$root/usr/lib/os-release"
grep -Fx "VERSION_CODENAME=$suite" "$root/usr/lib/os-release"
awk -F: '$2 !~ /^[!*]+$/ {bad=1} END {exit (NR==0 || bad)}' "$root/etc/shadow"
awk -F: '$1=="root" && $3==0 {root++} ($3>=1000 && $3<65534) || ($3==0 && $1!="root") {bad=1} END {exit (root!=1 || bad)}' "$root/etc/passwd"
[[ ! -e $root/etc/hostname && ! -L $root/etc/hostname ]]
[[ ! -e $root/etc/resolv.conf && ! -L $root/etc/resolv.conf ]]
[[ -z $(find "$root/boot" -type f -print -quit) ]]
for file in wsl.conf wsl-distribution.conf; do
    [[ $(stat -c '%u:%g:%a' "$root/etc/$file") == 0:0:644 ]]
done
chroot "$root" test -x /sbin/init
chroot "$root" test -x /usr/lib/wsl/openkylin-oobe
chroot "$root" visudo -c
audit=$(chroot "$root" dpkg --audit)
if [[ -n $audit ]]; then echo "$audit" >&2; exit 1; fi
chroot "$root" getent group sudo
grep -Fx 'systemd=true' "$root/etc/wsl.conf"
grep -Fx 'defaultUid=1000' "$root/etc/wsl-distribution.conf"
