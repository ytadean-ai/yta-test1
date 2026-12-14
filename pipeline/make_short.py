#!/usr/bin/env python3
"""Rendert einen Short aus einer Episoden-JSON.

  python3 make_short.py episodes/001-kings-poison.json            # volles Video
  python3 make_short.py episodes/001-kings-poison.json --stills 1,5,12   # nur Standbilder (QC)
  python3 make_short.py episodes/001-kings-poison.json --preview 10      # erste 10 s
"""
import argparse
import json
import time
from pathlib import Path

from engine.render import render_video

ROOT = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--out")
    ap.add_argument("--preview", type=float)
    ap.add_argument("--stills")
    a = ap.parse_args()
    ep_path = Path(a.episode)
    ep = json.loads(ep_path.read_text())
    out = Path(a.out) if a.out else ROOT / "output" / (ep_path.stem + ".mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    stills = [float(x) for x in a.stills.split(",")] if a.stills else None
    t = time.time()
    tl = render_video(ep, ROOT, out, preview=a.preview, stills=stills)
    print(f"Dauer {tl.duration:.1f}s | Shots {len(tl.shots)} | Tempo {getattr(tl, 'speed', 0):.2f} | "
          f"Renderzeit {time.time() - t:.0f}s")
    if not stills:
        print(f"-> {out}")


if __name__ == "__main__":
    main()
