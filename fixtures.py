import math
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

FORMATS = {
    "flac": ("tone.flac", "flac"),
    "mp3": ("tone.mp3", "libmp3lame"),
    "aac": ("aac.m4a", "aac"),
    "opus": ("tone.opus", "libopus"),
    "vorbis": ("tone.ogg", "libvorbis"),
    "alac": ("alac.m4a", "alac"),
}


def write_tone(path, seconds=1):
    samples = [round(8192 * math.sin(2 * math.pi * n / 48)) for n in range(48)]
    with wave.open(str(path), "wb") as wav:
        wav.setparams((2, 2, 48000, 0, "NONE", ""))
        wav.writeframes(b"".join(struct.pack("<hh", s, s) for s in samples) * 1000 * seconds)


if __name__ == "__main__":
    output = Path(sys.argv[1])
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "tone.wav"
        write_tone(source, seconds=30)
        for name, codec in FORMATS.values():
            duration = "30" if codec == "flac" else "2"
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", source, "-t", duration, "-c:a", codec, output / name],
                check=True,
            )
