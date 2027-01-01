import argparse
import json
from typing import NamedTuple


class Platform(NamedTuple):
    recipe: str
    library: str
    output: str


WINDOWS = Platform("windows", "libmpv-2.dll", "wasapi")
TARGETS = {
    "win-x64": (WINDOWS, "windows-2025"),
    "win-arm64": (WINDOWS, "windows-11-arm"),
}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("rid", nargs="?", choices=TARGETS, default=next(iter(TARGETS)))
    parser.add_argument("--matrix", action="store_true")
    args = parser.parse_args()
    if args.matrix:
        matrix = [{"rid": rid, "runner": runner, "arch": rid.rsplit("-", 1)[1]} for rid, (_, runner) in TARGETS.items()]
        print(json.dumps(matrix))
    else:
        platform, _ = TARGETS[args.rid]
        print(args.rid, platform.recipe, platform.library)
