# Short-Pipeline: Thema rein → 70-s-Short raus (0 € Kosten)

Erzeugt animierte Geschichts-Shorts (1080×1920, 30 fps, ~70 s) im Stil des Leitfadens
`../LEITFADEN_Historically-DNA.md`. Eigene Figuren, eigene Musik/SFX – nichts kopiert.

## Bausteine (alle Open Source, lokal, ohne Konto)

| Teil | Werkzeug | Lizenz |
|---|---|---|
| Sprecher | Kokoro-82M via `kokoro-onnx` (Stimme `am_michael`) | Apache-2.0 |
| Zeichnen/Animation | `pycairo` (Vektorgrafik, Kantenglättung) | LGPL/MPL |
| Musik & SFX | selbst synthetisiert (`engine/audio.py`, numpy) | eigener Code |
| Schrift | Inter Black | OFL |
| Schnitt/Encoding | ffmpeg (H.264, AAC, Loudnorm −14 LUFS) | LGPL/GPL |

Renderzeit: ~45 s pro 70-s-Short auf 4 CPU-Kernen.

## Start

```bash
./setup.sh                                          # einmalig
python3 validate.py episodes/001-kings-poison.json  # Vorlage prüfen
python3 make_short.py episodes/001-kings-poison.json
# -> output/001-kings-poison.mp4
./render_all.sh                                     # alle neuen Episoden
```

QC ohne volles Rendern: `python3 make_short.py <ep>.json --stills 2,10,30` → PNGs in `build/<ep>/`.

## Neues Thema = neue JSON-Datei

1. Thema aus `topics.md` wählen.
2. Episode schreiben lassen: Prompt aus `EPISODE_PROMPT.md` an Claude geben → `episodes/NNN-slug.json`.
3. `python3 validate.py episodes/NNN-slug.json` → `python3 make_short.py …`
4. Video prüfen, hochladen (Titel = `title`, Quellen in die Beschreibung).

## Episoden-Schema

```jsonc
{
  "title": "How KINGS survived POISON",
  "variant": "A-Eskalation",          // A-Eskalation | B-Countdown | C-What-if
  "voice": "am_michael", "speed": 1.05,
  "target_seconds": 70,                // Sprechtempo wird automatisch angepasst (0.88–1.3)
  "music": "playful",                  // playful | dark | none
  "sources": ["…"],                    // Pflicht: Belege für jeden Fakt
  "beats": [                           // 1 Beat = 1 Satz Sprechertext
    {
      "vo": "Armies are loud. | Assassins are not.",   // "|" = Schnitt an dieser Stelle
      "pause": 0.12,                                   // Pause davor (Pointen: 0.3)
      "shots": [                                       // Anzahl = Anzahl "|" + 1
        {
          "set": "battlefield",                        // Kulisse
          "cam": {"type": "pan", "dx": 120},           // push | pull | punch | pan | static (+ zoom, fx, fy)
          "label": "1. THE FOOD TASTER",               // große Einblendung oben ("|" = Zeilenumbruch)
          "shake": true, "flash": true,                // Wackler / Weißblitz am Schnittanfang
          "sfx": ["thud@0.3"],                         // Name@Sekunde
          "actors": [{"c": "soldier", "x": 540, "s": 1.2, "face": -1,
                      "act": "cheer", "emo": "angry", "hold": "sword",
                      "enter": "pop", "delay": 0.2, "talk": true, "label": "NAME"}],
          "props":  [{"p": "tombstone", "x": 540, "y": 1340, "s": 1.2,
                      "text": "RIP|KING", "anim": "drop", "glow": "#8E4CF0", "z": 1}]
        }
      ]
    }
  ]
}
```

**Koordinaten:** x 0–1080 (Mitte 540), Boden y = 1340. Figuren 1,1–1,5 groß; 2 Figuren bei x≈320/780.

### Bibliothek

| Typ | Werte |
|---|---|
| Figuren `c` | king, queen, taster, chef, assassin, soldier, emperor, servant, doctor, prisoner, mithridates, guard, peasant, wizard |
| Aktionen `act` | idle, talk, eat, drink, choke, fall, dead, panic, cheer, point, hold, hold2, shrug, think, sneak, swing |
| Emotionen `emo` | neutral, happy, angry, scared, sick, dead, sus, sad |
| Auftritt `enter` | pop, left, right, drop |
| Kulissen `set` | throne_room, banquet, kitchen, dungeon, battlefield, castle, graveyard, roman_hall, sea, parchment, burst, burst_dark, burst_red, burst_green, plain (+`param` Farbe) |
| Requisiten `p` / `hold` | drumstick, goblet, bottle, plate, skull, tombstone, sword, knife, horn, stone, coins, coin, scroll, clock, weight, sign, question, exclaim, table, bars, narwhal, goat, stopwatch, spark, tape, throne |
| Requisit-Animation `anim` | pop, drop, float, spin, shake, pulse |
| SFX | whoosh, pop, thud, ding, cash, zap, chomp, gulp, cough, boing, fall, sting, tick, sparkle, slash |

Automatisch: Whoosh auf jedem Schnitt, Pop bei `enter: pop`/Labels, Kau-/Schluck-/Husten-/Aufprall-Geräusche
bei eat/drink/choke/fall, Wort-für-Wort-Untertitel, Mundbewegung bei `talk: true`, Mini-Zoom auf jedem Schnitt.

Neue Figuren: Eintrag in `CAST` (`engine/draw.py`) mit Kleidungsfarbe, Hut, Bart.
Neue Kulissen/Requisiten: Funktion in `draw_set` / `draw_prop_shape` ergänzen und in `validate.py` eintragen.

## Effekt-Bibliothek 2 (aus Motion-Design-Referenz gelernt)

Aus einem Referenzvideo (Motion-Graphics-Tutorial) übernommene, auf Geschichts-Shorts angepasste Techniken.
Demo: `python3 make_short.py episodes/fx-demo.json` (nicht zum Hochladen gedacht).

| Effekt | Einsatz im JSON | Geschichts-Nutzen |
|---|---|---|
| **Panel-Fenster** (Szene-in-Szene, slidet ein) | `"panels": [{"set":…, "x","y","w","h","fx","fy","zoom","props":[…],"actors":[…]}]` | Detail einblenden: Dokument, Karte, Nahaufnahme, während die Hauptszene weiterläuft |
| **Dokument mit Text-Markierung** | Requisite `document`: `"text":"Zeile1\|Zeile2"`, `"hl":[2,3]`, `"hl_t0"`, `"skin":"parchment\|dark"`, `"scroll"` | Gesetze, Briefe, Verträge – Schlüsselzeile wird markiert |
| **Typewriter-Textbox** | Requisite `typebox`: `"text"`, `"cps"`, `"t0"`, `"skin"` | Erlasse, Telegramme, Briefe tippen sich selbst |
| **Hand / Cursor** (greift, zieht, klickt) | Requisiten `hand` (`"grab":true`), `cursor` (`"click":0.35`) + `"move":{"to":[x,y],"t0","dur"}` | Objekte „ziehen“, Gold übergeben, Zeigegesten |
| **Requisiten-Bewegung** | jede Requisite: `"move"`, `"t_end"` (ausblenden) | gleitende Bewegung zwischen zwei Punkten |
| **Punkt-Matrix-Titel** (Streu-Reveal) | Shot: `"label_style":"dots"`, `"label_color"`; oder Requisite `dotbanner` | Kapitel-/Titelkarten |
| **Neon-Glow-Wort** | Shot: `"label_style":"neon"`; oder Requisite `neon` (`"text"`,`"glow"`,`"size"`) | Betonung („IT DOESN'T“) |
| **Leuchtender Ring** | Requisite `ring` (`"glow"`,`"r"`) + Kulisse `void` | Energie/Spannung hinter Titel oder Objekt |
| **Partikel-Übergang** | Shot: `"trans":"particles"`, `"trans_color"` | Szenenwechsel mit Funkenflug |
| **Ring-Wipe** | Shot: `"trans":"ringwipe"`, `"trans_color"` | Betonter Szenenwechsel |
| **Pill-Untertitel** | Episode: `"caption":"pill"` | ruhiger, kompakter Untertitel statt großem Gelb (für ernste Themen, Variante B) |

Lern-Hinweis: Das Referenzvideo war ein Software-Tutorial. Übernommen wurde nur die Bewegungssprache, kein Inhalt und
keine Marke. UI-spezifische Elemente (Chat-Fenster, Datei-Icons, Logos) wurden nicht nachgebaut.

## Grenzen (ehrlich)

- Figuren sind einfache Puppen-Rigs: weniger lebendig als handanimierte Shorts.
- Untertitel-Timing ist geschätzt (nach Wortlänge verteilt), nicht erkannt. Abweichung meist < 0,3 s.
- Karten sind nur stilisiert (keine echten Grenzen), für Karten-Themen fehlt noch eine Kartenbibliothek.
- Hochladen ist nicht automatisiert. YouTube-API ist kostenlos, braucht aber ein eigenes Google-Cloud-OAuth-Projekt.
