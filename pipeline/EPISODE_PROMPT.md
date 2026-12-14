# Prompt: neue Episode schreiben

An Claude (z. B. in Claude Code im Repo `yta-test1`) geben, `<THEMA>` ersetzen:

---

Schreibe eine neue Short-Episode zum Thema **<THEMA>** als `pipeline/episodes/NNN-<slug>.json`
(NNN = nächste freie Nummer).

Regeln:
1. Lies `LEITFADEN_Historically-DNA.md` (Kap. 3) und `pipeline/README.md` (Schema + Bibliothek).
   Nutze `pipeline/episodes/001-kings-poison.json` als Muster.
2. Wähle die passende Variante: A-Eskalation (How/Why-Fragen), B-Countdown (Tragödie, `music: dark`,
   keine Witze), C-What-if.
3. Englischer Sprechertext, 170–200 Wörter, Sätze ≤ 15 Wörter, ein Fakt pro Satz,
   Hook in Satz 1 (≤ 16 Wörter), Twist in der Mitte, mindestens 7 Gags/Twists, letzter Satz loopt zum Anfang.
4. Jeder Fakt muss stimmen: recherchiere und trage die Belege in `sources` ein. Nichts erfinden;
   unsichere Angaben vorsichtig formulieren („historians suspect …“).
5. Ein Schnitt alle ~2 s: lange Sätze mit `|` teilen, pro Teil ein Shot. Ziel: 30–40 Shots.
   Jeder Shot zeigt wörtlich, was gesagt wird. Nummerierte Abschnitte als `label` auf `burst`-Kulisse.
6. Nur Figuren, Kulissen, Requisiten und SFX aus der Bibliothek verwenden. Fehlt etwas Wichtiges,
   ergänze es im Code (`engine/draw.py`, `validate.py`) im bestehenden Stil.
7. Danach: `python3 pipeline/validate.py <datei>`, Standbilder rendern (`--stills`), ansehen,
   korrigieren, dann voll rendern.

---
