import hashlib
import json
import re
import urllib.request
from pathlib import Path


def version(tag):
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise ValueError(f"Invalid mpv release tag: {tag}")
    return tuple(map(int, tag[1:].split(".")))


def update(pin):
    current, _ = pin.read_text().split()
    with urllib.request.urlopen("https://api.github.com/repos/mpv-player/mpv/releases/latest", timeout=30) as response:
        release = json.load(response)
    tag = release["tag_name"]
    if release["draft"] or release["prerelease"] or version(tag) <= version(current):
        print(f"Keeping mpv {current}")
        return

    url = f"https://github.com/mpv-player/mpv/archive/refs/tags/{tag}.tar.gz"
    with urllib.request.urlopen(url, timeout=60) as response:
        digest = hashlib.file_digest(response, "sha256").hexdigest()
    pin.write_text(f"{tag} {digest}\n", newline="\n")
    print(f"Updated mpv from {current} to {tag}")


if __name__ == "__main__":
    update(Path(__file__).with_name("mpv.lock"))
