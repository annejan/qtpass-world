# Renderen bij anderen

De film rendert shot voor shot. Elke shot kan op een andere machine. Op één
machine duurt de hele film zo'n 16 uur. Met drie machines duurt hij 5 à 6 uur.

## Wat een machine nodig heeft

- Linux op x86-64.
- Een GPU die Blender's EEVEE kan draaien zonder scherm (NVIDIA, AMD of
  Intel met recente drivers). Een server zonder GPU werkt niet.
- 10 GB vrije schijf: 1 GB voor Blender en de kit, de rest voor de frames
  (zo'n 3,5 MB per frame, en nog eens zoveel voor het tar-bestand).
- `python3`, `curl`, `tar` en `sha256sum`.

## Voor de maker: de kit maken

1. Commit alles wat in de film moet. De kit is wat in `HEAD` staat.
2. Maak de kit:

   ```sh
   farm/pack.sh
   ```

   Dit maakt `renders/qtpass-render-kit.tar.gz`: de repository plus
   `stars/app/` (de schermafbeeldingen van de app, die niet in git staan).
3. Geef elke helper de kit en een lijst shots (zie de verdeling hieronder).

## Voor de helper: renderen

1. Pak de kit uit en ga erin:

   ```sh
   tar -xzf qtpass-render-kit.tar.gz
   cd qtpass-render
   ```

2. Render jouw shots. Heb je geen Blender 5.1, dan haalt `--get-blender`
   Blender 5.1.2 op van blender.org (in `farm/blender/`, met controle van de
   checksum):

   ```sh
   farm/render.sh --get-blender party
   ```

   Heb je Blender 5.1 al, geef dan het pad:

   ```sh
   BLENDER=/pad/naar/blender farm/render.sh party
   ```

   Het script zet Pillow in Blender's eigen Python als dat er nog niet is.

3. Wacht. Een frame duurt 10 tot 20 seconden. Stopt het halverwege (een
   crash, een reboot), start dan hetzelfde commando opnieuw: het gaat verder
   na het laatste frame dat klaar is.
4. Stuur het bestand terug dat het script aan het eind noemt, bijvoorbeeld
   `renders/frames-jouwpc-party.tar`.

Elke shot heeft een log: `renders/party/shot_<naam>.log`. Stuur die mee als er iets
fout gaat.

## De shots

| shot | frames | | shot | frames |
|---|---|---|---|---|
| `first` | 200 | | `1.4` | 240 |
| `early` | 160 | | `stay` | 160 |
| `builders` | 240 | | `machines` | 240 |
| `fixes` | 160 | | `everyone` | 240 |
| `weblate` | 320 | | `app` | 320 |
| `wait` | 160 | | `party` | 1000 |

Een verdeling over drie machines, ongeveer even lang:

- A: `first early builders fixes weblate wait`
- B: `1.4 stay machines everyone app`
- C: `party` (de zwaarste frames: alle gezichten en het vuurwerk)

## Voor de maker: de film maken

1. Pak alle tar-bestanden uit in `renders/party/`. Ze bevatten
   `frames/f_NNNN.png`:

   ```sh
   mkdir -p renders/party
   for t in frames-*.tar; do tar -xf "$t" -C renders/party; done
   ls renders/party/frames | wc -l      # 3440
   ```

2. Maak de film. `BAKED=1` is nodig: de glow en het vignet zitten al in de
   frames.

   ```sh
   python3 films/party/audio.py
   BAKED=1 ./finish.sh renders/party/frames qtpass-2.0.mp4
   ```

## Instellingen

`PCT` en `SAMPLES` zijn standaard 50 en 48: 2160x1080, zoals de film. Gebruik
op elke machine dezelfde waarden, anders past het niet. `NOBLUR=1` rendert
zonder motion blur (zo'n 20% sneller); doe ook dat overal of nergens.

`farm/REVISION` in de kit zegt van welke commit hij is. Frames van twee
verschillende kits horen niet in één film.
