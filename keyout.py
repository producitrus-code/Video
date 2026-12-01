"""Cut the person out of a video span and place them over a designed background (no green screen).

Usage: python3 keyout.py <video> <start> <end> <background.png> <out.mp4>

Per-frame person matte from rembg (u2net_human_seg), lightly smoothed over time to avoid edge flicker,
then composited over the background. Output has no audio (lay it back with broll_cut.py).
"""
from __future__ import annotations

import subprocess
import sys

import numpy as np
from PIL import Image, ImageFilter
from rembg import new_session, remove

W, H, FPS = 1080, 1920, 30


def main():
    video, start, end, bg_path, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4], sys.argv[5]
    bg = Image.open(bg_path).convert("RGB").resize((W, H))
    session = new_session("u2net_human_seg")
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", video,
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", out],
                           stdin=subprocess.PIPE)
    prev = None
    n = 0
    while True:
        raw = dec.stdout.read(W * H * 3)
        if len(raw) < W * H * 3:
            break
        frame = Image.frombytes("RGB", (W, H), raw)
        small = frame.resize((540, 960))
        m = np.asarray(remove(small, session=session, only_mask=True, post_process_mask=True), np.float32)
        m = 0.65 * m + 0.35 * prev if prev is not None else m  # temporal smoothing
        prev = m
        mask = Image.fromarray(m.astype(np.uint8)).resize((W, H), Image.BILINEAR).filter(ImageFilter.GaussianBlur(1.5))
        enc.stdin.write(Image.composite(frame, bg, mask).tobytes())
        n += 1
    enc.stdin.close()
    enc.wait()
    print(f"{n} frames keyed -> {out}")


if __name__ == "__main__":
    main()
