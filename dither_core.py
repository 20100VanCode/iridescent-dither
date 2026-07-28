#!/usr/bin/env python3
"""
dither_core.py — Cœur du filtre "dithering + gradient pétrole/iridescent".

Importable depuis un script CLI ou une app web (voir app.py).
Toute la logique de traitement d'image/vidéo vit ici ; ce fichier ne dépend
que de ffmpeg (en sous-processus) et de numpy.
"""

import subprocess
import shutil
import sys
import numpy as np

# --- Palette iridescente / "pétrole" -----------------------------------
# (position 0-1 sur le dégradé, couleur RGB). Modifie ces stops pour changer
# le mood du filtre.
DEFAULT_GRADIENT_STOPS = [
    (0.00, (6, 8, 18)),        # noir bleuté profond
    (0.18, (8, 38, 58)),       # bleu pétrole
    (0.38, (18, 90, 108)),     # teal
    (0.55, (70, 58, 140)),     # violet
    (0.72, (185, 58, 150)),    # magenta
    (0.88, (232, 128, 88)),    # or rosé
    (1.00, (255, 226, 182)),   # blanc chaud
]


def build_lut(stops, size=256):
    stops_arr = np.array([s[0] for s in stops])
    colors = np.array([s[1] for s in stops], dtype=np.float32)
    xs = np.linspace(0, 1, size)
    lut = np.zeros((size, 3), dtype=np.float32)
    for c in range(3):
        lut[:, c] = np.interp(xs, stops_arr, colors[:, c])
    return lut


def bayer_matrix(n):
    if n == 2:
        return np.array([[0, 2], [3, 1]])
    m = bayer_matrix(n // 2)
    return np.block([
        [4 * m, 4 * m + 2],
        [4 * m + 3, 4 * m + 1],
    ])


def normalized_bayer(n):
    m = bayer_matrix(n).astype(np.float32)
    return (m + 0.5) / (n * n)


def tile_threshold(shape, bayer_norm):
    h, w = shape
    n = bayer_norm.shape[0]
    tiled = np.tile(bayer_norm, (h // n + 1, w // n + 1))
    return tiled[:h, :w]


def process_frame(frame_rgb, levels, threshold_map, lut):
    gray = (0.299 * frame_rgb[..., 0] +
            0.587 * frame_rgb[..., 1] +
            0.114 * frame_rgb[..., 2]) / 255.0

    scaled = gray * (levels - 1)
    lower = np.floor(scaled)
    frac = scaled - lower
    dithered_level = lower + (frac > threshold_map).astype(np.float32)
    dithered_level = np.clip(dithered_level, 0, levels - 1)

    lut_index = (dithered_level / (levels - 1) * 255).astype(np.uint8)
    return lut[lut_index].astype(np.uint8)


def probe_video(input_path):
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,r_frame_rate,duration",
         "-of", "csv=p=0", input_path],
        capture_output=True, text=True, check=True,
    )
    parts = probe.stdout.strip().split(",")
    width, height = int(parts[0]), int(parts[1])
    num, den = parts[2].split("/")
    fps = float(num) / float(den)
    duration = None
    if len(parts) > 3 and parts[3] not in ("", "N/A"):
        try:
            duration = float(parts[3])
        except ValueError:
            duration = None
    if duration is None:
        fmt = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", input_path],
            capture_output=True, text=True, check=True,
        )
        try:
            duration = float(fmt.stdout.strip())
        except ValueError:
            duration = 0.0
    return width, height, fps, duration


def run(input_path, output_path, levels=8, bayer_size=4, scale=1.0, crf=18,
        gradient_stops=None, progress_callback=None):
    """
    Applique le filtre à toute la vidéo.

    progress_callback(current_frame, total_frames_estimate) est appelé après
    chaque frame traitée, si fourni.
    """
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        raise RuntimeError("ffmpeg/ffprobe introuvable dans le PATH.")

    stops = gradient_stops or DEFAULT_GRADIENT_STOPS
    lut = build_lut(stops)

    src_w, src_h, fps, duration = probe_video(input_path)
    total_frames_estimate = max(1, int(duration * fps)) if duration else None

    proc_w = max(2, int(src_w * scale)) // 2 * 2
    proc_h = max(2, int(src_h * scale)) // 2 * 2

    bayer_norm = normalized_bayer(bayer_size)
    threshold_map = tile_threshold((proc_h, proc_w), bayer_norm)

    reader = subprocess.Popen(
        ["ffmpeg", "-i", input_path, "-vf", f"scale={proc_w}:{proc_h}",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )

    writer = subprocess.Popen(
        ["ffmpeg", "-y",
         "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{proc_w}x{proc_h}", "-r", str(fps), "-i", "-",
         "-i", input_path,
         "-map", "0:v:0", "-map", "1:a:0?",
         "-vf", f"scale={src_w}:{src_h}:flags=neighbor",
         "-c:v", "libx264", "-crf", str(crf), "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-shortest", "-movflags", "+faststart", output_path],
        stdin=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )

    frame_bytes = proc_w * proc_h * 3
    count = 0
    try:
        while True:
            buf = reader.stdout.read(frame_bytes)
            if len(buf) < frame_bytes:
                break
            frame = np.frombuffer(buf, dtype=np.uint8).reshape((proc_h, proc_w, 3))
            out = process_frame(frame, levels, threshold_map, lut)
            writer.stdin.write(out.tobytes())
            count += 1
            if progress_callback:
                progress_callback(count, total_frames_estimate)
    finally:
        reader.stdout.close()
        writer.stdin.close()
        reader.wait()
        writer.wait()

    return count


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--levels", type=int, default=8)
    ap.add_argument("--bayer", type=int, default=4, choices=[2, 4, 8, 16])
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--crf", type=int, default=18)
    args = ap.parse_args()

    def report(cur, total):
        if total:
            pct = 100 * cur / total
            print(f"\r  {cur}/{total} frames ({pct:.0f}%)", end="", file=sys.stderr)
        else:
            print(f"\r  {cur} frames", end="", file=sys.stderr)

    n = run(args.input, args.output, args.levels, args.bayer, args.scale, args.crf,
            progress_callback=report)
    print(f"\nOK — {n} frames traitées -> {args.output}")
