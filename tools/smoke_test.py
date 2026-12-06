"""Quick check that the AI model runs: synthetic kick, hat, bass note, pad chord."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from anks_sorter import audio  # noqa: E402
from anks_sorter.classifier import Listener, CATEGORIES  # noqa: E402

sr = 44100
t = np.arange(int(sr * 1.0)) / sr
rng = np.random.default_rng(1)
sounds = {
    "kick": np.sin(2 * np.pi * (50 + 150 * np.exp(-t * 30)) * t) * np.exp(-t * 6),
    "hat": rng.standard_normal(len(t)) * np.exp(-t * 60),
    "bass": np.sign(np.sin(2 * np.pi * 55 * t)) * 0.5 * np.exp(-t * 1.5),
    "pad": sum(np.sin(2 * np.pi * f * t) for f in (220, 261.6, 329.6)) * 0.3,
}
L = Listener()
if not L.ok:
    sys.exit("model failed: " + str(L.error))
for name, x in sounds.items():
    s = L.scores(audio.clap_features(x.astype(np.float32), sr))
    cat, p, ok = Listener.decide(s, [c for c in CATEGORIES if c != "Drum"])
    top = sorted(s.items(), key=lambda kv: -kv[1])[:3]
    print(f"{name:5s} -> {cat} ({p:.0%}, confident={ok})  top3={[(k, round(v, 3)) for k, v in top]}")
