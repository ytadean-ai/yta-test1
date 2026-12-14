#!/usr/bin/env python3
"""Prüft Episoden-JSONs gegen die Vorlage, bevor gerendert wird.

  python3 validate.py episodes/*.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine.draw import CAST  # noqa: E402

SETS = {"throne_room", "banquet", "kitchen", "dungeon", "battlefield", "castle", "graveyard", "roman_hall",
        "sea", "parchment", "burst", "burst_dark", "burst_red", "burst_green", "plain", "void"}
PROPS = {"drumstick", "goblet", "bottle", "plate", "skull", "tombstone", "sword", "knife", "horn", "stone",
         "coins", "coin", "scroll", "clock", "weight", "sign", "question", "exclaim", "table", "bars",
         "narwhal", "goat", "stopwatch", "spark", "tape", "throne",
         "document", "typebox", "cursor", "hand", "ring", "dotbanner", "neon"}
ACTS = {"idle", "talk", "eat", "drink", "choke", "fall", "dead", "panic", "cheer", "point", "hold", "hold2",
        "shrug", "think", "sneak", "swing"}
EMOS = {"neutral", "happy", "angry", "scared", "sick", "dead", "sus", "sad"}
CAMS = {"push", "pull", "punch", "pan", "static"}
SFX = {"whoosh", "pop", "thud", "ding", "cash", "zap", "chomp", "gulp", "cough", "boing", "fall", "sting",
       "tick", "sparkle", "slash", "slap", "drum", "rustle"}


def check(path: Path) -> list[str]:
    e = json.loads(path.read_text())
    err, warn = [], []
    beats = e.get("beats", [])
    words = sum(len([w for w in b["vo"].split() if w != "|"]) for b in beats)
    shots = sum(len(b.get("shots", [])) for b in beats)
    tgt = e.get("target_seconds", 70)
    if not 165 <= words <= 205:
        warn.append(f"Wortzahl {words} (Ziel 170-200 für {tgt}s)")
    if shots < tgt / 2.5:
        warn.append(f"nur {shots} Shots (Ziel >= {int(tgt / 2.2)}, ein Schnitt alle ~2 s)")
    if not e.get("sources"):
        warn.append("keine Quellen angegeben")
    if beats and len(beats[0]["vo"].split()) > 16:
        warn.append("Hook-Satz länger als 16 Wörter")
    for i, b in enumerate(beats):
        n_cut = b["vo"].split().count("|")
        sh = b.get("shots", [])
        if not sh:
            err.append(f"Beat {i}: keine Shots")
        if n_cut and n_cut != len(sh) - 1:
            err.append(f"Beat {i}: {n_cut} Schnittmarker '|' aber {len(sh)} Shots")
        for j, s in enumerate(sh):
            where = f"Beat {i} Shot {j}"
            if s.get("set", "burst") not in SETS:
                err.append(f"{where}: Kulisse '{s.get('set')}' unbekannt")
            if s.get("cam", {}).get("type", "push") not in CAMS:
                err.append(f"{where}: Kamera '{s['cam'].get('type')}' unbekannt")
            for a in s.get("actors", []):
                if "p" in a:
                    err.append(f"{where}: Requisite in 'actors' statt 'props'")
                    continue
                if a.get("c") not in CAST:
                    err.append(f"{where}: Figur '{a.get('c')}' unbekannt")
                if a.get("act", "idle") not in ACTS:
                    err.append(f"{where}: Aktion '{a.get('act')}' unbekannt")
                if a.get("emo", "neutral") not in EMOS:
                    err.append(f"{where}: Emotion '{a.get('emo')}' unbekannt")
                if a.get("hold") and a["hold"] not in PROPS:
                    err.append(f"{where}: gehaltenes Objekt '{a['hold']}' unbekannt")
            for p in s.get("props", []):
                if p.get("p") not in PROPS:
                    err.append(f"{where}: Requisite '{p.get('p')}' unbekannt")
            for x in s.get("sfx", []):
                if x.split("@")[0] not in SFX:
                    err.append(f"{where}: SFX '{x}' unbekannt")
    print(f"{path.name}: {words} Wörter, {len(beats)} Beats, {shots} Shots")
    for w in warn:
        print("  WARN ", w)
    for x in err:
        print("  FEHLER", x)
    return err


if __name__ == "__main__":
    bad = 0
    for p in sys.argv[1:]:
        bad += len(check(Path(p)))
    sys.exit(1 if bad else 0)
