"""Restore the compatibility filename from a compact CI download (including older full bundles)."""
import argparse
import hashlib
import os
import shutil
from pathlib import Path


def restore(directory):
    image, = directory.glob("*.wsl")
    tar = image.with_suffix(".tar.gz")
    sums = directory / "SHA256SUMS"
    entries = {name: digest for digest, name in (s.split() for s in sums.read_text().splitlines())}
    with image.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if entries[image.name] != digest or entries.get(tar.name, digest) != digest:
        raise ValueError("Image and compatibility checksums must match")
    if tar.exists():
        with tar.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError("Existing compatibility image does not match")
    else:
        try:
            os.link(image, tar)
        except OSError:
            shutil.copyfile(image, tar)
    if tar.name not in entries:
        with sums.open("a", encoding="ascii", newline="\n") as stream:
            stream.write(f"{digest}  {tar.name}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    restore(parser.parse_args().directory)
