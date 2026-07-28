#!/usr/bin/env python3
"""
iridescent_dither.py — Filtre "dithering + gradient pétrole/iridescent" en CLI.

Usage :
    python3 iridescent_dither.py input.mp4 output.mp4
    python3 iridescent_dither.py input.mp4 output.mp4 --levels 6 --bayer 8
    python3 iridescent_dither.py input.mp4 output.mp4 --scale 0.5

Toute la logique de traitement vit dans dither_core.py (partagée avec
l'interface web dans webapp/). Ce fichier n'est qu'une interface en
ligne de commande autour de dither_core.run().
"""

import argparse
import sys

import dither_core


def report(cur, total):
    if total:
        pct = 100 * cur / total
        print(f"\r  {cur}/{total} frames ({pct:.0f}%)", end="", file=sys.stderr)
    else:
        print(f"\r  {cur} frames", end="", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--levels", type=int, default=8, help="Paliers de gris avant dithering (4-16 conseillé, défaut 8)")
    ap.add_argument("--bayer", type=int, default=4, choices=[2, 4, 8, 16], help="Taille matrice Bayer (défaut 4)")
    ap.add_argument("--scale", type=float, default=1.0, help="Résolution de traitement, ex 0.5 = grain 2x plus gros (défaut 1.0)")
    ap.add_argument("--crf", type=int, default=18, help="Qualité x264, plus bas = meilleur (défaut 18)")
    args = ap.parse_args()

    try:
        n = dither_core.run(
            args.input, args.output,
            levels=args.levels, bayer_size=args.bayer,
            scale=args.scale, crf=args.crf,
            progress_callback=report,
        )
    except RuntimeError as exc:
        sys.exit(str(exc))

    print(f"\nOK — {n} frames traitées -> {args.output}")


if __name__ == "__main__":
    main()
