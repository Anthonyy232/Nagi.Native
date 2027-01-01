import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path


def github(path):
    request = urllib.request.Request("https://api.github.com/repos/" + path)
    if token := os.getenv("GH_TOKEN"):
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def digest(url):
    with urllib.request.urlopen(url, timeout=120) as response:
        return hashlib.file_digest(response, "sha256").hexdigest()


def version(tag):
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise ValueError(f"Invalid mpv release tag: {tag}")
    return tuple(map(int, tag[1:].split(".")))


def revision(pin, published, changed):
    current, checksum = pin.read_text().split()
    upstream, _, number = published.rpartition("-")
    if not re.fullmatch(r"[1-9][0-9]*", number):
        raise ValueError(f"Invalid native release tag: {published}")
    if version(upstream) > version(current):
        raise ValueError(f"Refusing to roll back {published} to {current}")
    if current == upstream and not changed:
        return None
    if digest(mpv_url(current)) != checksum:
        raise ValueError(f"Archive checksum changed for {current}")
    return f"{current}-{int(number) + 1 if current == upstream else 1}"


def mpv_url(tag):
    return f"https://github.com/mpv-player/mpv/archive/refs/tags/{tag}.tar.gz"


def update(pin):
    current, _ = pin.read_text().split()
    release = github("mpv-player/mpv/releases/latest")
    tag = release["tag_name"]
    if release["draft"] or release["prerelease"] or version(tag) <= version(current):
        return
    pin.write_text(f"{tag} {digest(mpv_url(tag))}\n", newline="\n")
    print(f"- mpv {current} to {tag}")


def candidate(current, tags, review, *, manual=False):
    prefix = re.match(r"(?:VER-|v|n)?", current)[0]
    separator = "-" if prefix == "VER-" else "."
    sep = re.escape(separator)
    pattern = re.compile(rf"{prefix}[0-9]+{sep}[0-9]+(?:{sep}[0-9]+)?")

    def parts(tag):
        return tuple(map(int, tag.removeprefix(prefix).split(separator)))

    base = parts(current)
    candidates = []
    for tag in tags:
        if not pattern.fullmatch(tag):
            continue
        number = parts(tag)
        requires_review = manual or number[:2] != base[:2]
        if number > base and requires_review == review:
            candidates.append(tag)
    return max(candidates, key=parts, default=None)


def update_submodules(repo, tag, lines):
    tree = github(f"{repo}/git/trees/{tag}?recursive=1")
    submodules = {item["path"]: item["sha"] for item in tree["tree"] if item["type"] == "commit"}
    for i, line in enumerate(lines):
        scope, path, _, url = line.split()
        if not path.startswith("placebo/"):
            continue
        sha = submodules[path.removeprefix("placebo/")]
        target = f"{url.rsplit('/', 1)[0]}/{sha}.tar.gz"
        if target != url:
            lines[i] = f"{scope} {path} {digest(target)} {target}"


def native_updates(lock, review, monthly):
    lines = lock.read_text().splitlines()
    for i, line in enumerate(lines):
        scope, name, _, url = line.split()
        if name == "llvm":
            if not (review and monthly):
                continue
            repo = url.removeprefix("https://github.com/").split("/releases/")[0]
            release = github(f"{repo}/releases/latest")
            current = url.split("/")[-2]
            tag = release["tag_name"]
            if not re.fullmatch("[0-9]{8}", tag) or tag <= current:
                continue
            new_url = url.replace(current, tag)
            if new_url not in {asset["browser_download_url"] for asset in release["assets"]}:
                raise ValueError(f"No matching LLVM-MinGW toolchain for {tag}")
        elif name.startswith("placebo/"):
            continue
        else:
            repo, _, ref = url.removeprefix("https://github.com/").partition("/archive/")
            current = ref.removeprefix("refs/tags/").removesuffix(".tar.gz")
            refs = github(f"{repo}/git/matching-refs/tags/")
            tags = (entry["ref"].removeprefix("refs/tags/") for entry in refs)
            tag = candidate(current, tags, review, manual=name == "placebo")
            if not tag:
                continue
            if name == "placebo":
                update_submodules(repo, tag, lines)
            new_url = f"https://github.com/{repo}/archive/refs/tags/{tag}.tar.gz"
        lines[i] = f"{scope} {name} {digest(new_url)} {new_url}"
        print(f"- {name} {current} to {tag}")
    lock.write_text("\n".join(lines) + "\n", newline="\n")


def python_updates(lock, review):
    lines = lock.read_text().splitlines()
    for i, line in enumerate(lines):
        name, current = line.split()[0].split("==")
        with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/json", timeout=30) as response:
            releases = json.load(response)["releases"]
        versions = (v for v, files in releases.items() if any(not f["yanked"] for f in files))
        tag = candidate(current, versions, review)
        if not tag:
            continue
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pip",
                    "--isolated",
                    "download",
                    "--quiet",
                    "--no-deps",
                    "--only-binary=:all:",
                    "--dest",
                    folder,
                    f"{name}=={tag}",
                ],
                check=True,
            )
            (wheel,) = Path(folder).glob("*.whl")
            with wheel.open("rb") as file:
                sha = hashlib.file_digest(file, "sha256").hexdigest()
        lines[i] = f"{name}=={tag} --hash=sha256:{sha}"
        print(f"- {name} {current} to {tag}")
    lock.write_text("\n".join(lines) + "\n", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--monthly", action="store_true")
    parser.add_argument("--review", action="store_true")
    parser.add_argument("--published")
    args = parser.parse_args()
    pin = Path("mpv.lock")
    if args.published:
        changed = subprocess.run(
            [
                "git",
                "diff",
                "--name-only",
                f"refs/tags/{args.published}",
                "HEAD",
                "--",
                "dependencies.lock",
                "requirements.txt",
                "mpv.lock",
            ],
            check=True,
            capture_output=True,
        ).stdout
        print(revision(pin, args.published, bool(changed)) or "")
    else:
        if not args.review:
            update(pin)
        native_updates(Path("dependencies.lock"), args.review, args.monthly)
        if args.monthly:
            python_updates(Path("requirements.txt"), args.review)
