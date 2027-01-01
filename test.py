import argparse
import ctypes as c
import functools
import hashlib
import json
import math
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from fixtures import FORMATS, write_tone
from targets import TARGETS

STRING, FLAG = 1, 3
SHUTDOWN, LOG_MESSAGE, END_FILE, FILE_LOADED, SEEK, PLAYBACK_RESTART, PROPERTY_CHANGE = 1, 2, 7, 8, 20, 21, 22


class Event(c.Structure):
    _fields_ = [
        ("id", c.c_int),
        ("error", c.c_int),
        ("user", c.c_uint64),
        ("data", c.c_void_p),
    ]


class Property(c.Structure):
    _fields_ = [("name", c.c_char_p), ("format", c.c_int), ("data", c.c_void_p)]


class LogMessage(c.Structure):
    _fields_ = [("prefix", c.c_char_p), ("level", c.c_char_p), ("text", c.c_char_p)]


class Node(c.Structure):
    _fields_ = [("value", c.c_void_p), ("format", c.c_int)]


def test(library, path, output, version, *, codec=None, seek=False, benchmark=False):
    mpv = c.CDLL(str(library.resolve()))
    ptr, text, status = c.c_void_p, c.c_char_p, c.c_int

    def check(code, function, args):
        if code < 0:
            raise RuntimeError(f"{function.__name__}: {error_string(code).decode()}")
        return code

    def bind(name, result, *args):
        function = getattr(mpv, "mpv_" + name)
        function.restype = result
        function.argtypes = args
        if result == status:
            function.errcheck = check
        return function

    api_version = bind("client_api_version", c.c_ulong)()
    if api_version >> 16 != 2 or (api_version & 0xFFFF) < 6:
        raise RuntimeError(f"Expected libmpv client API 2.6 or newer 2.x, got {api_version:#x}")
    error_string = bind("error_string", text, status)
    create = bind("create", ptr)
    destroy = bind("terminate_destroy", None, ptr)
    initialize = bind("initialize", status, ptr)
    request_logs = bind("request_log_messages", status, ptr, text)
    set_property = bind("set_property_string", status, ptr, text, text)
    get_property = bind("get_property", status, ptr, text, status, ptr)
    observe = bind("observe_property", status, ptr, c.c_uint64, text, status)
    command = bind("command_ret", status, ptr, c.POINTER(text), c.POINTER(Node))
    free_node = bind("free_node_contents", None, c.POINTER(Node))
    free = bind("free", None, ptr)
    wait = bind("wait_event", c.POINTER(Event), ptr, c.c_double)
    wake = bind("wakeup", None, ptr)

    def read(name):
        value = text()
        get_property(handle, name.encode(), STRING, c.byref(value))
        try:
            return value.value.decode()
        finally:
            free(value)

    def run(*args):
        result = Node()
        command(handle, (text * (len(args) + 1))(*(arg.encode() for arg in args), None), c.byref(result))
        free_node(c.byref(result))

    started = time.perf_counter()
    handle = create()
    if not handle:
        raise RuntimeError("mpv_create failed")
    try:
        filters = (
            "@measure:lavfi=[aformat=sample_rates=48000:channel_layouts=stereo,"
            "equalizer@band0=f=1000:t=q:w=1:g=0,volume=-6dB,"
            "ebur128=metadata=1,astats=metadata=1:measure_perchannel=none:"
            "measure_overall=Peak_level]:o=[threads=1]"
        )
        for name, value in {
            "config": "no",
            "vid": "no",
            "ao": "null",
            "ao-null-untimed": "yes",
            "keep-open": "yes",
            "tls-verify": "yes",
            "af": filters,
        }.items():
            set_property(handle, name.encode(), value.encode())
        if seek:
            set_property(handle, b"pause", b"yes")
        request_logs(handle, b"error")
        initialize(handle)
        init_ms = (time.perf_counter() - started) * 1000
        if output and output not in read("option-info/ao/choices").split(","):
            raise RuntimeError(f"Missing {output} output")
        if version and read("mpv-version") != f"mpv {version}":
            raise RuntimeError(f"Expected mpv {version}, got {read('mpv-version')}")
        protocols = {"file", "http", "https", "httpproxy", "tls"}
        if missing := protocols.difference(read("protocol-list").split(",")):
            raise RuntimeError(f"Missing protocols: {missing}")
        codecs = {
            "aac",
            "aac_latm",
            "adpcm_ima_qt",
            "adpcm_g726",
            "alac",
            "flac",
            "mp2",
            "mp3",
            "opus",
            "vorbis",
            "wavpack",
            "wmav2",
        }
        if missing := codecs.difference(d["codec"] for d in json.loads(read("decoder-list"))):
            raise RuntimeError(f"Missing decoders: {missing}")

        observe(handle, 1, b"eof-reached", FLAG)
        started = time.perf_counter()
        run("loadfile", str(path))
        sought = False
        wake(handle)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            event = wait(handle, 0.5).contents
            if event.id == LOG_MESSAGE:
                message = LogMessage.from_address(event.data)
                raise RuntimeError(f"{message.prefix.decode()}: {message.text.decode().strip()}")
            if event.id in (SHUTDOWN, END_FILE):
                raise RuntimeError(f"Unexpected mpv event {event.id} during analysis")
            if seek and event.id == FILE_LOADED:
                run("seek", "15", "absolute+exact")
            if seek and event.id == SEEK:
                sought = True
            if sought and event.id == PLAYBACK_RESTART:
                if abs(float(read("time-pos")) - 15) > 0.1:
                    raise RuntimeError("Incorrect playback position after seeking")
                set_property(handle, b"pause", b"no")
                sought = False
            if event.id == PROPERTY_CHANGE:
                change = Property.from_address(event.data)
                if change.format == FLAG and c.c_int.from_address(change.data).value:
                    break
        else:
            raise TimeoutError("No EOF notification after 15 seconds")

        elapsed = time.perf_counter() - started
        if codec and read("current-tracks/audio/codec") != codec:
            raise RuntimeError(f"Expected {codec} in {path}")
        metadata = "af-metadata/measure/by-key/"
        loudness = float(read(metadata + "lavfi.r128.I"))
        peak = float(read(metadata + "lavfi.astats.Overall.Peak_level"))
        if not benchmark:
            print(f"{Path(str(path)).name}: {loudness} LUFS and {peak} dBFS")
        if codec is None:
            if not (-18.3 < loudness < -17.8 and abs(peak - (20 * math.log10(0.25) - 6)) < 0.01):
                raise RuntimeError("Incorrect loudness or peak for quarter-scale 1 kHz stereo tone at -6 dB")
        elif not (-19 < loudness < -17):
            raise RuntimeError(f"Incorrect loudness for {path}")
        if benchmark:
            duration = float(read("duration"))
            if abs(duration - 30) > 0.1:
                raise RuntimeError(f"Expected a 30 second FLAC benchmark, got {duration}")
            return init_ms, duration / elapsed
    finally:
        destroy(handle)


def exercise(library, output, version, fixtures, metrics):
    with tempfile.TemporaryDirectory() as folder:
        tone = Path(folder) / "reference.wav"
        write_tone(tone)
        test(library, tone, output, version)
    if fixtures:
        for codec, (name, _) in FORMATS.items():
            test(library, fixtures / name, output, version, codec=codec, seek=codec == "flac")
        opus = FORMATS["opus"][0]
        handler = functools.partial(SimpleHTTPRequestHandler, directory=str(fixtures))
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                test(library, f"http://127.0.0.1:{server.server_port}/{opus}", output, version, codec="opus")
            finally:
                server.shutdown()
                thread.join()
        if metrics:
            flac = fixtures / FORMATS["flac"][0]
            samples = [test(library, flac, output, version, codec="flac", benchmark=True) for _ in range(5)]
            init, decode = map(statistics.median, zip(*samples, strict=True))
            metrics.write_text(json.dumps([library.stat().st_size, init, decode]))


def test_package(path, rid, version, fixtures):
    platform, _ = TARGETS[rid]
    with tempfile.TemporaryDirectory() as folder:
        with zipfile.ZipFile(path) as archive:
            expected = [platform.library, "LICENSE.LGPL", "NOTICE.txt"]
            if sorted(archive.namelist()) != sorted(expected):
                raise ValueError(f"Unexpected contents of {path}")
            archive.extractall(folder)
        with path.open("rb") as package:
            digest = hashlib.file_digest(package, "sha256").hexdigest()
        size = (Path(folder) / platform.library).stat().st_size
        print(f"{rid}: {size:,} library bytes, {path.stat().st_size:,} ZIP bytes. SHA-256: `{digest}`", flush=True)

        # Windows keeps a loaded DLL locked until the test process exits.
        command = [sys.executable, __file__, Path(folder) / platform.library, "--output", platform.output]
        if version:
            command.extend(["--version", version])
        if fixtures:
            command.extend(["--fixtures", fixtures])
            metrics = Path(folder) / "metrics.json"
            command.extend(["--metrics", metrics])
        subprocess.run(command, check=True)
        if fixtures:
            return json.loads(metrics.read_text())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--rid", choices=TARGETS, help="Verify a packaged ZIP for this runtime")
    mode.add_argument("--output", help="Expected audio backend when testing a library directly")
    parser.add_argument("--version")
    parser.add_argument("--fixtures", type=Path)
    parser.add_argument("--metrics", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--baseline", type=Path)
    args = parser.parse_args()
    if args.baseline:
        if not args.rid or not args.fixtures:
            parser.error("--baseline requires --rid and --fixtures")
        baseline = test_package(args.baseline, args.rid, None, args.fixtures)
        result = test_package(args.path, args.rid, args.version, args.fixtures)
        print("\n| Metric | Published | Candidate | Change |\n|---|---:|---:|---:|")
        for label, old, new in zip(
            ("DLL bytes", "Initialization (ms)", "FLAC (x real time)"), baseline, result, strict=True
        ):
            fmt = ",d" if isinstance(old, int) else ",.3f"
            print(f"| {label} | {old:{fmt}} | {new:{fmt}} | {new / old - 1:+.2%} |")
    elif args.rid:
        test_package(args.path, args.rid, args.version, args.fixtures)
    else:
        exercise(args.path, args.output, args.version, args.fixtures, args.metrics)
