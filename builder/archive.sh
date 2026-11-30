#!/bin/bash
# Sourced by assemble.sh in the disposable builder.
fetch() {
    curl --fail --silent --show-error --location --retry 3 --connect-timeout 15 \
        --max-time 600 --proto '=https' --proto-redir '=https' "$1" -o "$2"
}
check_digest() { printf '%s  %s\n' "$1" "$2" | sha256sum --check --strict; }

# Only content-addressed, rehashed files may enter the verified input cache.
pinned_file() {
    local dest=$1 digest=$2 uri
    shift 2
    if [[ -f /cache/$digest ]] && check_digest "$digest" "/cache/$digest"; then
        cp "/cache/$digest" "$dest"
        return
    fi
    for uri in "$@"; do
        if fetch "$uri" "$dest" && check_digest "$digest" "$dest"; then
            cp "$dest" "/cache/$digest"
            return
        fi
    done
    echo "No verified copy available for $dest" >&2
    return 1
}

prepare_archive() {
    local mirror=$1 keyring=$2 suite=$3 arch=$4 pocket
    local deb=openkylin-keyring_2022.05.12-ok3_all.deb
    pinned_file "$deb" b98ea294fa06d583c5950818b7fd5932ad1f5ced4f6987da3e04aae0f9d46ea6 "$mirror/pool/main/o/openkylin-keyring/$deb"
    dpkg-deb -x "$deb" trust
    check_digest 5743a461eaad03a40caddfb115d8dc77663e6565c2161c470dc5a94ea98df1f2 "trust$keyring"
    install -m 0644 "trust$keyring" "$keyring"
    for pocket in "$suite" "$suite-updates" "$suite-security"; do
        fetch "$mirror/dists/$pocket/InRelease" "$pocket.signed"
        gpgv --keyring "$keyring" --output "$pocket.release" "$pocket.signed"
        grep -Fx "Suite: $pocket" "$pocket.release"
        grep -Fx "Codename: $suite" "$pocket.release"
        grep -Fx 'Origin: openKylin' "$pocket.release"
        grep -Eq "^Architectures: (.* )?$arch( |$)" "$pocket.release"
    done
}
