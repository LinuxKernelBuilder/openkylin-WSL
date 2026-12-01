#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'HELP'
build-wsl.sh [--suite huanghe|nile] [--arch amd64|arm64]
             [--source packages|upstream|official] [--profile base|network] [--mirror HTTPS_URL] [--cache-dir DIR] [--output NEW_DIR]
Defaults: nile, native architecture, packages, suite-specific mirror, ./dist.
Optional fixed inputs: upstream (Nile amd64 v1.2.0), official (Huanghe amd64 WSL).
Optional SOURCE_DATE_EPOCH (Unix seconds) normalizes archive member timestamps.
Requires Docker with a native Linux engine for the selected architecture.
HELP
}
die() { echo "$*" >&2; exit 1; }
suite=nile
case $(uname -m) in x86_64) arch=amd64 ;; arm64|aarch64) arch=arm64 ;; *) arch=unsupported ;; esac
source_mode=packages
profile=base
mirror=
cache_dir=
output=dist
while (( $# )); do
    case $1 in
        --help|-h) usage; exit 0 ;;
        --suite|--arch|--source|--profile|--mirror|--cache-dir|--output)
            [[ -n ${2:-} ]] || die "Missing value for $1"
            case $1 in
                --profile) profile=$2 ;; --suite) suite=$2 ;; --arch) arch=$2 ;; --source) source_mode=$2 ;;
                --cache-dir) cache_dir=$2 ;; --mirror) mirror=${2%/} ;; --output) output=$2 ;;
            esac
            shift 2 ;;
        *) die "Unknown option: $1" ;;
    esac
done
case "$suite/$arch/$source_mode" in
    huanghe/amd64/packages|huanghe/arm64/packages|huanghe/amd64/official|nile/amd64/upstream|nile/amd64/packages|nile/arm64/packages) ;;
    *) die "Unconfigured suite/architecture/source combination" ;;
esac
case "$profile/$suite/$source_mode" in
    base/*|network/nile/packages) ;;
    *) die "Network profile requires signed Nile packages" ;;
esac
if [[ -z $mirror ]]; then
    case $suite/$source_mode in
        huanghe/packages) mirror=https://archive.build.openkylin.top/openkylin ;;
        *) mirror=https://mirrors.dotsrc.org/openkylin ;;
    esac
fi
[[ $mirror =~ ^https://[a-zA-Z0-9.-]+(/[a-zA-Z0-9._/-]+)?$ ]] || die "Expected an HTTPS mirror"
[[ ! -e $output && ! -L $output ]] || die "Output already exists: $output"
if [[ -z ${SOURCE_DATE_EPOCH:-} ]]; then
    unset SOURCE_DATE_EPOCH
elif [[ ! $SOURCE_DATE_EPOCH =~ ^[0-9]{1,10}$ ]]; then
    die "Invalid SOURCE_DATE_EPOCH"
fi
project=$(cd "$(dirname "$0")" && pwd)
native=$(docker version --format '{{.Server.Arch}}')
[[ $arch == "$native" ]] || die "Use a native $arch engine (found $native)"
tmp=$(mktemp -d)
container=
cleanup() {
    if [[ -n $container ]]; then docker rm -f "$container" >/dev/null || true; fi
    rm -rf -- "$tmp"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
docker build --iidfile "$tmp/image" -f "$project/builder/Dockerfile" "$project"
container=$(docker create --env SOURCE_DATE_EPOCH --cap-add SYS_ADMIN --security-opt apparmor=unconfined \
    "$(cat "$tmp/image")" "$suite" "$arch" "$source_mode" "$mirror" "$profile")
if [[ -n $cache_dir ]]; then
    mkdir -p -- "$cache_dir"
    for blob in "$cache_dir"/*; do
        if [[ -f $blob && ! -L $blob && ${blob##*/} =~ ^[a-f0-9]{64}$ ]]; then
            docker cp "$blob" "$container:/cache/${blob##*/}"
        fi
    done
fi
docker start --attach "$container"
[[ $(docker inspect --format '{{.State.ExitCode}}' "$container") == 0 ]] || die "Builder failed"
if [[ -n $cache_dir ]]; then
    # Keep the previous cache usable if a copy fails.
    stage=$(mktemp -d "$cache_dir/.staging.XXXXXXXX")
    docker cp "$container:/cache/." "$stage/"
    for blob in "$stage"/*; do
        [[ ${blob##*/} =~ ^[a-f0-9]{64}$ && -f $blob && ! -L $blob ]] || die "Invalid cache entry"
        mv -f "$blob" "$cache_dir/${blob##*/}"
    done
    rmdir "$stage"
fi
mkdir -p -- "$(dirname "$output")"
# Reserve the destination before copying to avoid mixing concurrent builds.
mkdir -- "$output"
if ! docker cp "$container:/out/." "$output/"; then
    rm -rf -- "$output"
    die "Could not copy artifacts"
fi
