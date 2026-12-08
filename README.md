# Soundbank Editor

**Sorts and renames your loops and one-shots.** Point it at a messy folder of samples, packs and resamples. You get one clean output folder that looks like a real sound bank.

[![Download](https://img.shields.io/badge/DOWNLOAD-Windows%20(latest)-ff7a1a?style=for-the-badge)](../../releases/latest)

Free, by **ANKS Labs**.

---

## What it does

`ITC Drum Pack Art Techno 53 Kick atmosphérique Barocco 22.wav` → **`Kicks/Kick Techno Atmo 01.wav`**
`BASS_Acid_Groovy_C#m_128bpm.wav` → **`Loops Bass/Bass Loop Acid Groovy C#m 01.wav`**
`Audio 0012.wav` (no useful name) → the app listens to it → **`Hats/Hat Closed 01.wav`**

- **Your original files are never changed.** Everything is copied.
- **One folder per category, no sub-folders:**
  Kicks, Snares, Claps, Hats, Toms, Cymbals, Percs, Bass, Pads, Plucks, Leads, Keys, Vox, FX, Loops Drums, Loops Bass, Loops Melodic
- **Short names:** category + up to 2 useful words (Techno, Indus, Acid, Disto, Dark, Open…) + key + number. Pack names, brands and BPM are dropped.
- **Key** added to melodic sounds (bass, pads, plucks, leads, keys…): taken from the name, or detected.
- **Loop or one-shot**, detected from the name or the sound.
- **To Check** folder: sounds the app is not sure about. Listen and move them yourself.
- **Exact duplicates** are copied only once.
- `_Soundbank_Editor_report.csv` in the output folder lists every **old name → new name**.

Formats: WAV, AIFF, FLAC.

## Install (Windows)

1. Click **DOWNLOAD** above and get `Soundbank-Editor-vX.X.X-Windows.zip` (the highest number is the latest).
2. Right-click the zip → **Extract All**.
3. Open the folder and double-click **Soundbank Editor.exe**.
   If Windows shows "Windows protected your PC": click **More info** → **Run anyway** (the app is not signed, it is free).

No Python and no install needed. Works on a laptop without a graphics card.

## Use

1. **Input folder**: your samples (sub-folders are read too).
2. **Output folder**: an empty folder for the sorted bank.
3. Click **SORT**.
4. Check the **To Check** folder by ear.

## How it recognises sounds

1. The **file name** and **folder names** (kick, bd, hh, oh, snare, clap, 808, bass, pad, vox, fx… English and French).
2. If the name says nothing, it **listens** with CLAP, an open-source AI model that runs on the CPU.
3. Number of attacks + length → loop or one-shot.

---

## FR — En bref

Trie et renomme tes loops et one-shots. Tu choisis un dossier d'entrée et un dossier de sortie, puis tu cliques sur **SORT**. Tes fichiers d'origine ne sont jamais modifiés. Les sons douteux vont dans **To Check**, pour que tu les écoutes. Installation : télécharge le zip (le plus grand numéro est le plus récent), fais **Extraire tout**, puis double-clique sur **Soundbank Editor.exe**.

---

## Credits

- **CLAP**: LAION, `laion/clap-htsat-unfused`, Apache-2.0. ONNX conversion by Xenova (`Xenova/clap-htsat-unfused`).
- Key detection: Krumhansl-Schmuckler key profiles. Note detection: YIN (de Cheveigné & Kawahara).
- Built with Python, NumPy, SciPy, soundfile (libsndfile), ONNX Runtime and PyInstaller.

## For developers

```
pip install -r requirements.txt huggingface_hub tokenizers
python tools/prepare_model.py   # downloads the model into models/
python main.py
```

To publish a new version, change `__version__` in `anks_sorter/__init__.py` and push to main. GitHub Actions then builds the zip and publishes the release (about 10 minutes).

The word lists live in `anks_sorter/naming.py`, and the AI descriptions and thresholds live in `anks_sorter/classifier.py`.

## Attribution / Paternité

**Aniki Shad / ANKS Labs — SOUNDBANK-EDITOR.** Si vous réutilisez les contributions originales d'ANKS Labs lorsque la licence le permet, merci de citer leur auteur et [le projet source](https://github.com/olivershadd-star/SOUNDBANK-EDITOR). Respectez les licences et crédits des tiers. Cette mention ne change pas la licence du dépôt.

If you reuse original ANKS Labs contributions where permitted, please credit **Aniki Shad / ANKS Labs** and link to the original project. Preserve third-party notices and applicable licences. This notice does not grant additional rights or change the project's licence.
