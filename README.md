# Flute Coach

A flute practice app for Windows, macOS and Linux. It listens through the
microphone, shows a guitar-tuner style dial, scores exercises note by note, and
plays a tabla loop at the speed you choose.

**No AI and no internet are used at runtime.** Pitch detection is the YIN
algorithm in plain numpy, the feedback is a fixed rule table, and the tabla
sounds are synthesised. The same sound always gives the same feedback.

## Install and run

### Option A: pip install (easiest)

```bash
pip install flute_coach-1.3.2-py3-none-any.whl
flute-coach                  # or: python -m flute_coach
```

### Option B: from the source folder

Requires Python 3.9 or newer.

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Linux only: install PortAudio first (`sudo apt install libportaudio2`).
macOS: the first time, allow microphone access for Terminal (or your Python app)
in System Settings > Privacy & Security > Microphone.

## Using it

1. **Use headphones.** Otherwise the microphone hears the tabla and confuses the
   pitch detection. Start with the volume low.
2. Set **Sa (key)** in the top bar to the note you want to treat as Sa. The default is
   A#4, for a bansuri in A#. The default
   notation is Indian sargam (Sa Re Ga Ma Pa Dha Ni Sa'), tuned in just
   intonation as on a bansuri. Switch to **Western** for C D E F G A B.
   Sargam names: lower case = komal (re, ga, dha, ni), `MA` = tivra Ma,
   `'` = upper octave, `,` = lower octave. On the lanes the upper Sa has a dot
   above it, as in written Indian notation.
3. Press **Free play** to listen without the tabla. The tuner shows the swara you play, and
   the arc tuner shows the nearest note and
   how many cents sharp or flat you are, and the glowing cursor on the
   highway follows your pitch.
4. Choose a **taal** and **speed**, press **Play tabla**. Speed can be changed
   at any time.
5. Pick an exercise and press **Start exercise**. After a 4-beat count-in the
   notes fall down the highway toward the strike line, like Guitar Hero. Move
   your cursor into the right lane as each note reaches the line (the dashed
   ring marks the target). Each note is scored on the middle of its length, so
   the attack and the release do not count against you. The pad flashes green,
   amber, red or grey as each note is scored, and your streak and accuracy
   are shown at the top.

**Hold meter.** While a note sounds, the top of its block fills with green,
amber or red showing how much of the note so far has been in tune. Holding a
note steady keeps it green.

**Air meter.** The bar under the tuner shows how strongly you are blowing. The
green band is where the air is usually well supported. A microphone cannot
measure air pressure, so this is an estimate from loudness. Playing too hard
is flagged, because the pitch climbs when you push.

**Finger position.** In sargam mode, a diagram under the tuner shows which
bansuri holes are open for the note you are playing or the note the exercise
asks for. Holes open and close with an animation. Tick "Mouth-piece on the
right" if you hold the flute to your left. The chart covers Sa, Re, Ga, Pa,
Dha, Ni and tivra Ma. Shuddh Ma and komal notes need half-hole fingering,
which is not drawn yet. The chart uses the convention "all holes covered = Pa".
Check it against your teacher's chart, because some flutes use another one.

**Alankaras.** The Alankara practice type builds pyramid, up-only and down-only
patterns in groups of 3 to 6 swaras. You can also type your own pattern, and the
app moves it up the scale one scale degree at a time. Each row is played one
note per beat, with a one-beat breath after it.

Note statuses: OK, sharp, flat, wrong note, not heard. Extra comments appear
for an airy tone, wobbly pitch, fading air, pitch climbing with volume, or a
very quiet note.

If you use Bluetooth headphones, the tabla arrives late. The app compensates
for the latency the device reports. If scoring still seems early or late, adjust
**Tabla sync offset** in Settings (the gear icon, top right, in milliseconds). Wired headphones avoid the problem.

## Tuning the feedback

All thresholds live in one place: `Thresholds` in `flute_coach/feedback/rules.py`
(in-tune window, airy tone, wobble, and so on). They were set using synthetic
tones and have not been tried with a real flute and microphone, so expect to
adjust them after the first few sessions, especially `quiet_db` (depends on the
microphone) and `airy_clarity`.

## Project layout

```
main.py                         entry point
flute_coach/
  tuning.py                     note names, cents, Western / just-intonation tuning
  audio/pitch.py                YIN pitch detector
  audio/breath.py               per-note statistics (pitch, steadiness, level, clarity)
  audio/engine.py               microphone capture + analysis thread
  audio/devices.py              device listing
  tabla/synth.py                synthesised bols and taals (Teental, Keherwa, Dadra, Rupak, Jhaptal)
  tabla/player.py               tabla playback + sample-accurate beat clock
  exercises/library.py          the exercises (add your own here)
  exercises/session.py          scoring of one exercise run
  feedback/rules.py             fixed feedback rules and thresholds
  ui/theme.py                   dark theme and style sheet
  ui/widgets.py                 arc tuner and note highway (custom painted)
  fingering/bansuri.py          bansuri hole table (check before relying on it)
  ui/fingering_widget.py        animated finger diagram
  ui/lanes.py                   lane, notation and air-meter helpers (pure, tested)
  ui/main_window.py             the window (top bar, one scrollable right-hand panel)
  ui/settings_dialog.py         settings window (gear icon): devices, A4, sync, noise gate
  ui/cards.py                   shared card layout helpers
  notation.py                   how swara names are shown (dots, flat and sharp signs)
tests/                          unit, end-to-end and headless GUI tests
```

Adding an exercise: append an `Exercise` to `build_library()`. Notes are
semitone offsets from the key note, so one exercise works in both modes. Avoid
two identical notes in a row without a rest between them, because the app
cannot detect re-tonguing a repeated note.

## Tests

```bash
python -m unittest discover -s tests -t .
```

## Limits

* It hears pitch, loudness and tone clarity. It cannot see embouchure, posture,
  fingering or breathing, so the advice is a hint based on what it hears.
* Pitch range is about 120 Hz to 2300 Hz (G3 to about C7 and a bit lower).
* The exercise count-in starts on the next beat, not on the sam of the taal.
* Very breathy playing (more noise than tone) is reported as "not heard".

## Packaging (optional)

```bash
pip install pyinstaller
pyinstaller --windowed --name FluteCoach main.py
```

Run it once on each operating system you want to support.
# fluteCoach
# fluteCoach
