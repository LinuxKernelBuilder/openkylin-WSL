"""Attribute differences between two WSL images without extracting either root filesystem."""
import argparse
import collections
import hashlib
import json
import tarfile
from pathlib import Path


def members(path):
    result = {}
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            if member.name in result:
                raise ValueError(f"Duplicate tar entry {member.name}")
            content = None
            if member.isfile():
                with archive.extractfile(member) as stream:
                    content = hashlib.file_digest(stream, "sha256").hexdigest()
            result[member.name] = (content, member.type, member.mode, member.uid, member.gid,
                                   member.uname, member.gname, member.mtime, member.linkname,
                                   member.devmajor, member.devminor, member.pax_headers)
    return result


def compare(first, second):
    hashes = []
    for path in (first, second):
        with path.open("rb") as stream:
            hashes.append(hashlib.file_digest(stream, "sha256").hexdigest())
    report = {"sha256": hashes, "byte_identical": hashes[0] == hashes[1]}
    if report["byte_identical"]:
        return report
    left, right = members(first), members(second)
    counts = collections.Counter()
    examples = []
    for name in sorted(left.keys() | right.keys()):
        if name not in left:
            reason = "added"
        elif name not in right:
            reason = "removed"
        elif left[name][0] != right[name][0]:
            reason = "content"
        elif left[name] != right[name]:
            reason = "metadata"
        else:
            continue
        counts[reason] += 1
        if len(examples) < 30:
            examples.append({"path": name, "difference": reason})
    report.update(member_differences=counts, first_differences=examples,
                  entry_order_changed=list(left) != list(right))
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("first", type=Path)
    cli.add_argument("second", type=Path)
    args = cli.parse_args()
    print(json.dumps(compare(args.first, args.second), indent=2))
