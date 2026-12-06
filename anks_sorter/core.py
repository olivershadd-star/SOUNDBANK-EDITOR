"""Sorting pipeline: scan -> analyse -> name -> copy. Originals are never touched."""
import csv
import hashlib
import os
import shutil
from dataclasses import dataclass, field

from . import audio, naming
from .classifier import Listener, CATEGORIES

AUDIO_EXT = {".wav", ".aif", ".aiff", ".flac"}
REPORT_NAME = "_Soundbank_Editor_report.csv"


@dataclass
class Item:
    src: str
    ext: str
    category: str = None
    is_loop: bool = False
    key: str = None
    base: str = ""
    folder: str = naming.CHECK_FOLDER
    method: str = ""
    confidence: float = 1.0
    note: str = ""
    dest: str = ""
    duplicate_of: str = None


@dataclass
class Options:
    use_ai: bool = True
    detect_key: bool = True
    skip_duplicates: bool = True


@dataclass
class Summary:
    total: int = 0
    sorted: int = 0
    to_check: int = 0
    duplicates: int = 0
    errors: int = 0
    per_folder: dict = field(default_factory=dict)


def scan(root, exclude=None):
    files = []
    exclude = os.path.abspath(exclude) if exclude else None
    for d, dirs, names in os.walk(root):
        ad = os.path.abspath(d)
        if exclude and (ad == exclude or ad.startswith(exclude + os.sep)):
            dirs[:] = []
            continue
        dirs.sort()
        for n in sorted(names):
            if os.path.splitext(n)[1].lower() in AUDIO_EXT and not n.startswith("._"):
                files.append(os.path.join(d, n))
    return files


def _hash(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _parents(path, root):
    rel = os.path.relpath(os.path.dirname(path), root)
    parts = [] if rel == "." else rel.replace("\\", "/").split("/")
    parts = list(reversed(parts)) + [os.path.basename(os.path.abspath(root))]
    return [p for p in parts if p]


def _clean_original(stem):
    return " ".join(naming.tokens(stem))[:60] or "Sample"


def analyse(path, root, listener, opts):
    stem, ext = os.path.splitext(os.path.basename(path))
    it = Item(src=path, ext=ext.lower())
    info = naming.analyse_name(stem, _parents(path, root))

    try:
        x, sr, duration = audio.load_mono(path)
    except Exception as e:  # unreadable file
        it.folder = naming.CHECK_FOLDER
        it.base = _clean_original(stem)
        it.method = "error"
        it.note = f"unreadable: {e}"
        return it

    onsets = audio.count_onsets(x, sr) if len(x) else 1
    it.is_loop = info.loop_hint if info.loop_hint is not None else audio.is_loop(duration, onsets)

    cat, method = info.category, "name"
    if cat is None and info.folder_category:
        cat, method = info.folder_category, "folder"
    check = False
    needs_ai = cat is None or (cat == "Drum" and not it.is_loop)

    if needs_ai:
        if listener is not None and listener.ok and len(x):
            sims = listener.scores(audio.clap_features(x, sr))
            if cat == "Drum":  # a drum one-shot: which drum?
                allowed = ["Kick", "Snare", "Clap", "Hat", "Tom", "Cymbal", "Perc"]
            elif it.is_loop:
                allowed = CATEGORIES
            else:
                allowed = [c for c in CATEGORIES if c != "Drum"]
            guess, p, confident = Listener.decide(sims, allowed)
            cat, method, it.confidence = guess, "AI", p
            check = not confident
        else:
            check = True
            method = "unknown"

    it.category = cat
    it.method = method

    hat_state = info.hat_state
    if cat == "Hat" and not hat_state and not it.is_loop and len(x):
        hat_state = "Open" if audio.decay_time(x, sr) > 0.25 else "Closed"

    key = info.key
    if key is None and opts.detect_key and cat in naming.TONAL_CATS and len(x) and not check:
        try:
            if not it.is_loop and cat in ("Bass", "Pluck", "Lead"):
                key = audio.detect_note(x, sr)
            elif it.is_loop or cat in ("Pad", "Keys"):
                key = audio.detect_key(x, sr)
        except Exception:
            key = None
    it.key = key

    if cat is None:
        it.base = _clean_original(stem)
        it.folder = naming.CHECK_FOLDER
        return it
    it.base = naming.build_base_name(cat, it.is_loop, info.subtype, info.descriptors, key, hat_state)
    folder = naming.folder_for(cat, it.is_loop)
    it.folder = naming.CHECK_FOLDER if check else folder
    if check:
        it.note = f"AI guess {cat} ({it.confidence:.0%})"
    return it


def assign_names(items, out_root):
    groups = {}
    for it in items:
        if it.duplicate_of:
            continue
        groups.setdefault((it.folder, it.base), []).append(it)
    for (folder, base), group in groups.items():
        width = 3 if len(group) > 99 else 2
        n = 1
        dest_dir = os.path.join(out_root, folder)
        for it in group:
            while True:
                name = f"{base} {n:0{width}d}{it.ext}"
                dest = os.path.join(dest_dir, name)
                n += 1
                if not os.path.exists(dest):
                    break
            it.dest = dest


def run(in_root, out_root, opts, progress=None, log=None, stop=None, listener=None):
    progress = progress or (lambda i, n, msg: None)
    log = log or (lambda msg: None)
    files = scan(in_root, exclude=out_root)
    summary = Summary(total=len(files))
    if not files:
        log("No audio files found (WAV, AIFF, FLAC).")
        return summary

    if opts.use_ai and listener is None:
        log("Loading the AI model...")
        listener = Listener()
    if opts.use_ai and not listener.ok:
        log(listener.error)

    items, seen = [], {}
    for i, path in enumerate(files):
        if stop is not None and stop.is_set():
            log("Stopped.")
            break
        progress(i, len(files), os.path.basename(path))
        try:
            if opts.skip_duplicates:
                h = _hash(path)
                if h in seen:
                    it = Item(src=path, ext=os.path.splitext(path)[1].lower(), duplicate_of=seen[h])
                    it.method = "duplicate"
                    items.append(it)
                    summary.duplicates += 1
                    continue
                seen[h] = path
            it = analyse(path, in_root, listener if opts.use_ai else None, opts)
        except Exception as e:
            stem, ext = os.path.splitext(os.path.basename(path))
            it = Item(src=path, ext=ext.lower(), base=_clean_original(stem), method="error", note=str(e))
            summary.errors += 1
        items.append(it)

    assign_names(items, out_root)
    progress(len(files), len(files), "Copying...")
    for it in items:
        if it.duplicate_of or not it.dest:
            continue
        try:
            os.makedirs(os.path.dirname(it.dest), exist_ok=True)
            shutil.copy2(it.src, it.dest)
            if it.folder == naming.CHECK_FOLDER:
                summary.to_check += 1
            else:
                summary.sorted += 1
            summary.per_folder[it.folder] = summary.per_folder.get(it.folder, 0) + 1
        except Exception as e:
            it.note = f"copy failed: {e}"
            summary.errors += 1

    os.makedirs(out_root, exist_ok=True)
    report = os.path.join(out_root, REPORT_NAME)
    write_header = not os.path.exists(report)
    with open(report, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        if write_header:
            w.writerow(["original", "new", "folder", "category", "loop", "key", "found by", "confidence", "note"])
        for it in items:
            w.writerow([it.src, it.dest if not it.duplicate_of else "", it.folder if not it.duplicate_of else "",
                        it.category or "", "yes" if it.is_loop else "no", it.key or "", it.method,
                        f"{it.confidence:.2f}", it.note or (f"duplicate of {it.duplicate_of}" if it.duplicate_of else "")])
    return summary
