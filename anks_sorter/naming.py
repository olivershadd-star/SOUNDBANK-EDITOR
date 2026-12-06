"""Name analysis: category keywords, descriptors and key, read from file and folder names.

Everything here is plain tables so it is easy to extend: add a word to a list and rebuild.
"""
import re
import unicodedata

# ---------------------------------------------------------------------------
# Categories (singular name used in file names) and their output folders
# ---------------------------------------------------------------------------
ONESHOT_FOLDERS = {
    "Kick": "Kicks", "Snare": "Snares", "Clap": "Claps", "Hat": "Hats", "Tom": "Toms",
    "Cymbal": "Cymbals", "Perc": "Percs", "Bass": "Bass", "Pad": "Pads", "Pluck": "Plucks",
    "Lead": "Leads", "Keys": "Keys", "Vox": "Vox", "FX": "FX",
}
DRUM_CATS = {"Kick", "Snare", "Clap", "Hat", "Tom", "Cymbal", "Perc", "Drum"}
MELODIC_CATS = {"Pad", "Pluck", "Lead", "Keys", "Vox"}
TONAL_CATS = {"Bass", "Pad", "Pluck", "Lead", "Keys", "Vox"}
CHECK_FOLDER = "To Check"


def folder_for(cat, is_loop):
    if is_loop:
        if cat in DRUM_CATS:
            return "Loops Drums"
        if cat == "Bass":
            return "Loops Bass"
        if cat in MELODIC_CATS:
            return "Loops Melodic"
        if cat == "FX":
            return "FX"
        return CHECK_FOLDER
    return ONESHOT_FOLDERS.get(cat, CHECK_FOLDER)


# Highest priority first: when a name holds several category words, the first one wins
# ("Kick Bass" -> Kick, "Vox FX" -> Vox, "Drum Loop Hats" -> Hat).
PRIORITY = ["Kick", "Snare", "Clap", "Hat", "Tom", "Cymbal", "Perc",
            "Bass", "Vox", "Pad", "Pluck", "Keys", "Lead", "FX", "Drum"]

# word -> (category, subtype word kept in the name or None)
CAT_WORDS = {}


def _add(cat, words, subtype=False):
    for w in words.split():
        CAT_WORDS[w] = (cat, w if subtype else None)


_add("Kick", "kick kicks kik kck kickdrum bassdrum bd")
_add("Snare", "snare snares snr sd sn")
_add("Clap", "clap claps clp cp snap snaps")
_add("Hat", "hat hats hihat hihats hh hhat hhats")
_add("Tom", "tom toms floortom")
_add("Cymbal", "cymbal cymbals cym cymbale cymbales")
_add("Cymbal", "crash ride splash china", subtype=True)
_add("Perc", "perc percs percussion percussions")
_add("Perc", "conga bongo shaker tambourine tamb cowbell clave rim rimshot woodblock block "
             "triangle guiro agogo timbale cabasa", subtype=True)
_add("Bass", "bass basses bassline basse bs")
_add("Bass", "sub reese 808", subtype=True)
_add("Pad", "pad pads nappe nappes")
_add("Pad", "drone texture", subtype=True)
_add("Pluck", "pluck plucks")
_add("Pluck", "stab pizz", subtype=True)
_add("Lead", "lead leads synth synths melody melodie seq sequence")
_add("Lead", "arp", subtype=True)
_add("Keys", "keys")
_add("Keys", "piano rhodes organ orgue epiano wurli clav chord chords", subtype=True)
_add("Vox", "vox vocal vocals voice voices voix acapella spoken shout phrase")
_add("Vox", "choir chant", subtype=True)
_add("FX", "fx sfx transition foley")
_add("FX", "riser uplifter downlifter sweep impact whoosh noise zap laser", subtype=True)
_add("Drum", "drum drums beat beats groove break breaks breakbeat toploop top fill fills")

# Plural / variant forms of subtype words shown in the name
SUBTYPE_NAMES = {"arps": "Arp", "stabs": "Stab", "chords": "Chord", "chord": "Chord",
                 "risers": "Riser", "impacts": "Impact", "epiano": "EPiano", "808": "808",
                 "sub": "Sub", "rimshot": "Rim", "tambourine": "Tamb", "woodblock": "Block"}
for _w, _cat in (("arps", "Lead"), ("stabs", "Pluck"), ("risers", "FX"), ("impacts", "FX")):
    CAT_WORDS[_w] = (_cat, _w)

# Two-word phrases checked before single words
PHRASES = [
    ("bass drum", "Kick", None), ("kick drum", "Kick", None), ("grosse caisse", "Kick", None),
    ("caisse claire", "Snare", None), ("hi hat", "Hat", None), ("open hat", "Hat", "open"),
    ("closed hat", "Hat", "closed"), ("drum loop", "Drum", None), ("top loop", "Drum", None),
    ("sub bass", "Bass", "sub"), ("e piano", "Keys", "epiano"),
]

# Hat shortcuts that also tell open/closed
HAT_STATE = {"oh": "Open", "ohh": "Open", "ch": "Closed", "chh": "Closed",
             "open": "Open", "closed": "Closed", "ouvert": "Open", "ferme": "Closed"}
for _w in ("oh", "ohh", "ch", "chh"):
    CAT_WORDS[_w] = ("Hat", None)

LOOP_WORDS = {"loop", "loops", "boucle", "boucles"}
ONESHOT_WORDS = {"oneshot", "oneshots", "shot", "shots", "hit", "hits", "one"}

# ---------------------------------------------------------------------------
# Descriptors kept in the name (anything else is pack / brand noise and is dropped)
# ---------------------------------------------------------------------------
DESCRIPTORS = {}


def _desc(out, words):
    for w in words.split():
        DESCRIPTORS[w] = out


_desc("Techno", "techno")
_desc("Indus", "indus indu industrial industriel industrielle")
_desc("Acid", "acid acide")
_desc("Disto", "disto dist distorted distortion distordu sature saturee saturated sat overdrive fuzz")
_desc("Groovy", "groovy")
_desc("Dark", "dark sombre")
_desc("Deep", "deep")
_desc("Hard", "hard")
_desc("Soft", "soft doux douce")
_desc("Punchy", "punchy punch")
_desc("Atmo", "atmo atmos atmosphere atmospheric atmospherique")
_desc("Ambient", "ambient")
_desc("Analog", "analog analogue analogique")
_desc("Digital", "digital")
_desc("Lofi", "lofi")
_desc("Dirty", "dirty sale")
_desc("Clean", "clean")
_desc("Short", "short court courte")
_desc("Long", "long longue")
_desc("Tight", "tight")
_desc("Open", "open ouvert")
_desc("Closed", "closed ferme")
_desc("Wide", "wide")
_desc("Warm", "warm")
_desc("Bright", "bright")
_desc("Metal", "metal metallic metallique")
_desc("Noisy", "noisy")
_desc("Rev", "reverse reversed rev")
_desc("Vinyl", "vinyl vinyle")
_desc("Tape", "tape")
_desc("Wobble", "wobble")
_desc("Glitch", "glitch glitchy")
_desc("Minimal", "minimal")
_desc("House", "house")
_desc("Trap", "trap")
_desc("Dub", "dub")
_desc("Rave", "rave")
_desc("Gabber", "gabber")
_desc("Hardcore", "hardcore")
_desc("EBM", "ebm")
_desc("Electro", "electro")
_desc("909", "909")
_desc("808", "808")
_desc("707", "707")
_desc("606", "606")
_desc("Rolling", "rolling")
_desc("Rumble", "rumble")
_desc("Boomy", "boomy")
_desc("Crunchy", "crunchy crunch")
_desc("Gritty", "gritty")
_desc("Filtered", "filtered filter filtre")
_desc("Fat", "fat")
_desc("Heavy", "heavy lourd lourde")
_desc("Big", "big huge")
_desc("Layered", "layered")
_desc("Organic", "organic")
_desc("Acoustic", "acoustic acoustique")
_desc("Snappy", "snappy")
_desc("Crisp", "crisp")
_desc("Dry", "dry sec")
_desc("Verb", "reverb verb")
_desc("Tribal", "tribal")
_desc("Latin", "latin")
_desc("Funky", "funky funk")
_desc("Chill", "chill")
_desc("FM", "fm")
_desc("Detuned", "detuned")
_desc("Stereo", "stereo")
_desc("Mono", "mono")
_desc("Bounce", "bouncy bounce")

MAX_DESCRIPTORS = 2

# ---------------------------------------------------------------------------
# Tokenising
# ---------------------------------------------------------------------------
_CAMEL = re.compile(r"(?<=[a-z])(?=[A-Z])")
_LETTER_DIGIT = re.compile(r"(?<=[A-Za-z])(?=\d)|(?<=\d)(?=[A-Za-z])")
_SPLIT = re.compile(r"[^A-Za-z0-9#]+")


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def tokens(text):
    """Original-case tokens: 'ITC_KickAtmo-C#m 03' -> ['ITC','Kick','Atmo','C#m','03']."""
    text = strip_accents(text)
    text = text.replace("-", " ").replace("_", " ").replace(".", " ")
    text = _CAMEL.sub(" ", text)
    out = []
    for t in _SPLIT.split(text):
        if not t:
            continue
        # keep 808/909 glued to letters apart: "TR808" -> TR 808, but keep "C#m" intact
        for p in _LETTER_DIGIT.split(t):
            if p:
                out.append(p)
    return out


# ---------------------------------------------------------------------------
# Key in the name
# ---------------------------------------------------------------------------
NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
_FLAT = {"Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#", "Bb": "A#", "Cb": "B", "Fb": "E"}
_KEY_TOKEN = re.compile(r"^([A-G])(#|b|sharp|flat)?(m|min|minor|Min|Minor|MIN|maj|major|Maj|Major|MAJ)?$")
_MODE_WORDS_MIN = {"m", "min", "minor", "mineur"}
_MODE_WORDS_MAJ = {"maj", "major", "majeur"}


def _norm_note(letter, acc):
    if acc in ("b", "flat"):
        return _FLAT.get(letter + "b", letter)
    if acc in ("#", "sharp"):
        n = letter + "#"
        return {"E#": "F", "B#": "C"}.get(n, n)
    return letter


def key_from_tokens(toks):
    for i, t in enumerate(toks):
        m = _KEY_TOKEN.match(t)
        if not m:
            continue
        letter, acc, mode = m.groups()
        nxt = toks[i + 1].lower() if i + 1 < len(toks) else ""
        if mode is None and nxt in _MODE_WORDS_MIN | _MODE_WORDS_MAJ:
            mode = "min" if nxt in _MODE_WORDS_MIN else "maj"
        prev = toks[i - 1].lower() if i > 0 else ""
        if acc is None and mode is None and prev != "key":
            continue  # a lone capital letter is too ambiguous
        minor = mode is not None and mode.lower() in ("m", "min", "minor")
        return _norm_note(letter, acc) + ("m" if minor else "")
    return None


# ---------------------------------------------------------------------------
# Full name analysis
# ---------------------------------------------------------------------------
class NameInfo:
    def __init__(self):
        self.category = None      # from the file name
        self.folder_category = None  # from parent folders
        self.subtype = None
        self.descriptors = []
        self.key = None
        self.loop_hint = None     # True / False / None


def _find_category(low_tokens):
    joined = " " + " ".join(low_tokens) + " "
    found = []  # (cat, subtype)
    for phrase, cat, sub in PHRASES:
        if " " + phrase + " " in joined:
            found.append((cat, sub))
    for t in low_tokens:
        if t in CAT_WORDS:
            found.append(CAT_WORDS[t])
    if not found:
        return None, None
    found.sort(key=lambda cs: PRIORITY.index(cs[0]))
    cat = found[0][0]
    sub = next((s for c, s in found if c == cat and s), None)
    return cat, sub


def _loop_hint(low_tokens):
    s = set(low_tokens)
    joined = " ".join(low_tokens)
    if s & LOOP_WORDS:
        return True
    if "one shot" in joined or s & {"oneshot", "oneshots", "shots", "hits"}:
        return False
    return None


def analyse_name(stem, parent_folders):
    """stem: file name without extension. parent_folders: nearest folder first."""
    info = NameInfo()
    toks = tokens(stem)
    low = [t.lower() for t in toks]
    info.category, info.subtype = _find_category(low)
    info.loop_hint = _loop_hint(low)
    for folder in parent_folders:
        flow = [t.lower() for t in tokens(folder)]
        if info.folder_category is None:
            c, _ = _find_category(flow)
            if c:
                info.folder_category = c
        if info.loop_hint is None:
            info.loop_hint = _loop_hint(flow)
    info.key = key_from_tokens(toks)

    seen = set()
    hat_state = None
    for t in low:
        if t in HAT_STATE and hat_state is None:
            hat_state = HAT_STATE[t]
        d = DESCRIPTORS.get(t)
        if d and d not in seen:
            seen.add(d)
            info.descriptors.append(d)
    if " open hat" in " " + " ".join(low):
        hat_state = "Open"
    info.hat_state = hat_state
    return info


def subtype_word(sub):
    if not sub:
        return None
    return SUBTYPE_NAMES.get(sub, sub.capitalize())


def build_base_name(cat, is_loop, subtype, descriptors, key, hat_state=None):
    """'Kick Techno Atmo', 'Bass Loop Acid F#m', 'Hat Open'..."""
    parts = [cat]
    if is_loop:
        parts.append("Loop")
    words = []
    if cat == "Hat" and hat_state:
        words.append(hat_state)
    sw = subtype_word(subtype)
    if sw and sw.lower() != cat.lower():
        words.append(sw)
    for d in descriptors:
        if d.lower() == cat.lower() or d in words:
            continue
        if cat == "Hat" and d in ("Open", "Closed"):
            continue
        words.append(d)
    parts += words[:MAX_DESCRIPTORS + (1 if cat == "Hat" and hat_state else 0)]
    if key:
        parts.append(key)
    return " ".join(parts)
