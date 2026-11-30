"""Select the maintained build recipes, never the Cartesian product of labels."""
import argparse
import json

RECIPES = [
    ("huanghe", "amd64", "official", "base"),
    ("nile", "amd64", "packages", "base"),
    ("nile", "arm64", "packages", "base"),
    ("nile", "amd64", "packages", "network"),
    ("nile", "amd64", "upstream", "base"),
]


def select(suite, arch, profile, source):
    linux, windows = [], []
    for s, a, src, p in RECIPES:
        if any(want not in ("all", actual) for want, actual in
               [(suite, s), (arch, a), (profile, p), (source, src)]):
            continue
        name = "-".join((s, a, src, p))
        linux.append(dict(suite=s, arch=a, source=src, profile=p, artifact=name,
                          runner="ubuntu-24.04" + ("-arm" if a == "arm64" else "")))
        if a == "amd64":
            windows.append(dict(artifact=name))
    if not linux:
        raise ValueError("No maintained recipe matches these choices")
    return {"linux": {"include": linux}, "windows": {"include": windows}}


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    for field in ("suite", "arch", "profile", "source"):
        args.add_argument("--" + field, default="all")
    matrices = select(**vars(args.parse_args()))
    for job, matrix in matrices.items():
        print(f"{job}=" + json.dumps(matrix, separators=(",", ":")))
    print("has_arm=" + str(any(row["arch"] == "arm64" for row in matrices["linux"]["include"])).lower())
    print("has_windows=" + str(bool(matrices["windows"]["include"])).lower())
