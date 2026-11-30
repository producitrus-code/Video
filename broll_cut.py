"""Lay video/still cutaways over the talking-head video, keeping the original audio.

Usage: python3 broll_cut.py <main_video> <edl.json> <out_video>

edl.json: [{"t": 15.3, "end": 18.5, "file": "path", "src": 13.0, "fx": 0.5, "fy": 0.5}, ...]
  t/end : timeline window (seconds, main video time)
  src   : start second inside the cutaway clip (ignored for stills)
  fx/fy : crop focus when the cutaway is not 9:16 (0..1)
Stills (.jpg/.png) get a slow push-in. Cutaway audio is discarded.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

W, H, FPS = 1080, 1920, 30
STILL = {".jpg", ".jpeg", ".png", ".webp"}


def cover(fx: float, fy: float) -> str:
    return (f"scale={W}:{H}:force_original_aspect_ratio=increase,"
            f"crop={W}:{H}:(iw-{W})*{fx}:(ih-{H})*{fy},setsar=1")


def main():
    main_video, edl_path, out = sys.argv[1:4]
    edl = json.loads(Path(edl_path).read_text())
    args, chains = ["-i", main_video], []
    prev = "[0:v]"
    for k, c in enumerate(edl, start=1):
        d = c["end"] - c["t"]
        fx, fy = c.get("fx", 0.5), c.get("fy", 0.5)
        if Path(c["file"]).suffix.lower() in STILL:
            args += ["-loop", "1", "-framerate", str(FPS), "-t", f"{d:.3f}", "-i", c["file"]]
            frames = round(d * FPS)
            src = (f"[{k}:v]scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,"
                   f"crop={W * 2}:{H * 2}:(iw-{W * 2})*{fx}:(ih-{H * 2})*{fy},"
                   f"zoompan=z='1+0.08*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},setsar=1")
        else:
            args += ["-ss", f"{c['src']:.3f}", "-t", f"{d:.3f}", "-i", c["file"]]
            src = f"[{k}:v]fps={FPS},{cover(fx, fy)}"
        chains.append(f"{src},format=yuv420p,setpts=PTS-STARTPTS+{c['t']:.3f}/TB[c{k}];")
        nxt = f"[o{k}]"
        chains.append(f"{prev}[c{k}]overlay=enable='between(t,{c['t']:.3f},{c['end'] - 0.001:.3f})':eof_action=pass{nxt};")
        prev = nxt
    graph = "".join(chains).rstrip(";")
    script = Path(out).with_suffix(".filter.txt")
    script.write_text(graph)
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex_script", str(script),
                    "-map", prev, "-map", "0:a", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                    "-pix_fmt", "yuv420p", "-c:a", "copy", out], check=True)
    script.unlink()
    print(f"{len(edl)} cutaways -> {out}")


if __name__ == "__main__":
    main()
