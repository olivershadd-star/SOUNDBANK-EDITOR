"""Listening with CLAP (LAION, Apache-2.0), run through ONNX Runtime on the CPU.

The text side is pre-computed at build time (tools/prepare_model.py) into labels.npz, so the
app only ships the audio encoder.
"""
import os
import sys
import numpy as np

# Descriptions given to the model for each category. Several per category, averaged.
PROMPTS = {
    "Kick": ["a kick drum", "a bass drum hit", "a techno kick drum one-shot", "a punchy electronic kick"],
    "Snare": ["a snare drum", "a snare drum hit", "an electronic snare"],
    "Clap": ["a hand clap", "an electronic clap sound", "a drum machine clap"],
    "Hat": ["a hi-hat", "a closed hi-hat", "an open hi-hat", "a hi-hat cymbal tick"],
    "Tom": ["a tom drum", "a floor tom hit", "an electronic tom"],
    "Cymbal": ["a crash cymbal", "a ride cymbal", "a cymbal"],
    "Perc": ["a percussion hit", "a shaker", "a conga", "a cowbell", "a rimshot", "a wood block"],
    "Bass": ["a bass synth", "a bass note", "a deep sub bass", "an acid bass line", "a bass guitar"],
    "Pad": ["a synth pad", "an ambient pad", "a sustained atmospheric chord", "a drone"],
    "Pluck": ["a synth pluck", "a short plucked synth note", "a synth stab"],
    "Lead": ["a synth lead", "a lead synth melody", "a synth arpeggio"],
    "Keys": ["a piano", "an electric piano", "an organ", "piano chords"],
    "Vox": ["a human voice", "a vocal sample", "someone singing", "a spoken word vocal"],
    "FX": ["a sound effect", "a riser sound effect", "a white noise sweep", "an impact sound effect", "a glitch noise"],
    "Drum": ["a drum loop", "a drum beat", "a breakbeat", "a techno drum groove"],
}
CATEGORIES = list(PROMPTS)

TEMPERATURE = 30.0      # softmax sharpness on cosine similarities
MIN_CONFIDENCE = 0.40   # below -> "To Check"
MIN_MARGIN = 0.10       # best minus second below -> "To Check"


def resource_dir():
    if getattr(sys, "frozen", False):
        return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable)), "models")
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")


class Listener:
    def __init__(self):
        self.ok = False
        self.error = None
        d = resource_dir()
        model = os.path.join(d, "clap_audio.onnx")
        labels = os.path.join(d, "labels.npz")
        if not (os.path.exists(model) and os.path.exists(labels)):
            self.error = "AI model not found (models folder missing): sorting by names only."
            return
        try:
            import onnxruntime as ort
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = max(1, (os.cpu_count() or 2) - 1)
            self.sess = ort.InferenceSession(model, opts, providers=["CPUExecutionProvider"])
            self.inp = self.sess.get_inputs()[0].name
            outs = [o.name for o in self.sess.get_outputs()]
            self.out = "audio_embeds" if "audio_embeds" in outs else outs[0]
            data = np.load(labels, allow_pickle=False)
            self.names = [str(n) for n in data["names"]]
            self.emb = data["emb"].astype(np.float32)
            self.ok = True
        except Exception as e:  # noqa
            self.error = f"AI model could not start ({e}): sorting by names only."

    def scores(self, features):
        """features: (1, 1001, 64). Returns dict category -> cosine similarity."""
        x = features[None, ...].astype(np.float32)  # (1, 1, 1001, 64)
        emb = self.sess.run([self.out], {self.inp: x})[0][0]
        emb = emb / (np.linalg.norm(emb) + 1e-9)
        sims = self.emb @ emb
        return dict(zip(self.names, sims.tolist()))

    @staticmethod
    def decide(sims, allowed):
        """Pick among allowed categories. Returns (category, probability, confident)."""
        cats = [c for c in allowed if c in sims]
        if not cats:
            return None, 0.0, False
        v = np.array([sims[c] for c in cats]) * TEMPERATURE
        p = np.exp(v - v.max())
        p /= p.sum()
        order = np.argsort(-p)
        best = cats[order[0]]
        pb = float(p[order[0]])
        p2 = float(p[order[1]]) if len(order) > 1 else 0.0
        return best, pb, (pb >= MIN_CONFIDENCE and pb - p2 >= MIN_MARGIN)
