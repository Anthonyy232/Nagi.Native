import argparse
import hashlib
import json
import os
import re
import urllib.request
from pathlib import Path


def version(tag):
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise ValueError(f"Invalid mpv release tag: {tag}")
    return tuple(map(int, tag[1:].split(".")))


def update(pin, published=None):
    current, checksum = pin.read_text().split()
    request = urllib.request.Request("https://api.github.com/repos/mpv-player/mpv/releases/latest")
    if token := os.getenv("GH_TOKEN"):
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        release = json.load(response)
    tag = release["tag_name"]
    if release["draft"] or release["prerelease"] or version(tag) < version(current):
        return "skip"
    if published:
        upstream, _, revision = published.rpartition("-")
        if not revision.isdecimal():
            raise ValueError(f"Invalid native release tag: {published}")
        if version(upstream) >= version(tag):
            return "skip"
    elif tag == current:
        return "skip"

    url = f"https://github.com/mpv-player/mpv/archive/refs/tags/{tag}.tar.gz"
    with urllib.request.urlopen(url, timeout=60) as response:
        digest = hashlib.file_digest(response, "sha256").hexdigest()
    if tag == current:
        if digest != checksum:
            raise ValueError(f"Archive checksum changed for {tag}")
        return "publish"

    pin.write_text(f"{tag} {digest}\n", newline="\n")
    return "upgrade"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--published", help="Latest Nagi.Native release tag")
    args = parser.parse_args()
    print(update(Path(__file__).with_name("mpv.lock"), args.published))
