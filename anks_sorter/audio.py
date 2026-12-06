"""Audio analysis with numpy/scipy only: loading, attacks (loop or one-shot), note, key, CLAP features."""
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from math import gcd

MAX_ANALYSIS_S = 30.0


def load_mono(path, max_seconds=MAX_ANALYSIS_S):
    """Return (mono float32 signal, sample rate, full duration in seconds)."""
    with sf.SoundFile(path) as f:
        sr = f.samplerate
        total = f.frames
        n = min(total, int(sr * max_seconds)) if total > 0 else int(sr * max_seconds)
        data = f.read(frames=n, dtype="float32", always_2d=True)
    mono = data.mean(axis=1)
    duration = total / sr if total > 0 else len(mono) / sr
    return mono, sr, duration


def resample(x, sr, target):
    if sr == target:
        return x
    g = gcd(int(sr), int(target))
    return resample_poly(x, target // g, sr // g).astype(np.float32)


def _stft_mag(x, n_fft, hop):
    if len(x) < n_fft:
        x = np.pad(x, (0, n_fft - len(x)))
    win = np.hanning(n_fft + 1)[:-1].astype(np.float32)
    n_frames = 1 + (len(x) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(n_frames)[:, None]
    return np.abs(np.fft.rfft(x[idx] * win, axis=1))  # (frames, bins)


# ---------------------------------------------------------------------------
# Attacks -> loop or one-shot
# ---------------------------------------------------------------------------
def _band_onsets(db, hop_s, rise_db=6.0, span=3, floor=35.0, min_gap_s=0.08):
    """Frames where the level jumps by rise_db within `span` frames (an attack)."""
    top = db.max()
    rise = np.full(len(db), -np.inf)
    for i in range(1, len(db)):
        rise[i] = db[i] - db[max(0, i - span):i].min()
    out, last = [], -10 ** 9
    gap = max(1, int(min_gap_s / hop_s))
    armed, peak = True, -np.inf
    i = 0
    while i < len(db):
        peak = max(peak, db[i])
        if not armed and db[i] < peak - 3.0:
            armed = True  # the level has dropped since the last attack: ready for a new one
        if armed and rise[i] >= rise_db and db[i] > top - floor:
            j = i  # move to the end of the rise
            while j + 1 < len(db) and db[j + 1] >= db[j]:
                j += 1
            if j - last >= gap:
                out.append(j)
                last = j
                armed, peak = False, db[j]
            i = j + 1
        else:
            i += 1
    return out


def count_onsets(x, sr):
    """Number of attacks, from the level of the full sound and of its highs (hats on top of a bass)."""
    y = resample(x, sr, 22050)
    hop = 256
    hop_s = hop / 22050
    mag = _stft_mag(y, 1024, hop)
    if mag.shape[0] < 2:
        return 1
    freqs = np.fft.rfftfreq(1024, 1 / 22050)
    attacks = []
    full_top = None
    for sel in (freqs >= 0, freqs >= 3000):
        e = (mag[:, sel] ** 2).sum(axis=1)
        db = 10 * np.log10(e + 1e-12)
        if full_top is None:
            full_top = db.max()
        elif db.max() < full_top - 30:
            continue  # almost no highs: only leakage, ignore
        if db.max() < -80:
            continue
        # a sound that starts at the very beginning counts as one attack
        db = np.concatenate([[db.max() - 60], db])
        attacks += [a * hop_s for a in _band_onsets(db, hop_s)]
    attacks.sort()
    merged = []
    for a in attacks:
        if not merged or a - merged[-1] > 0.05:
            merged.append(a)
    return max(1, len(merged))


def is_loop(duration, onsets):
    if duration >= 1.0 and onsets >= 4:
        return True
    if duration >= 3.0 and onsets >= 3:
        return True
    return False


def decay_time(x, sr, floor_db=-40.0):
    """Seconds from the peak until the level stays below peak + floor_db."""
    env = np.abs(x)
    if env.max() <= 0:
        return 0.0
    hop = max(1, sr // 200)
    frames = env[: len(env) // hop * hop].reshape(-1, hop).max(axis=1)
    if len(frames) == 0:
        return 0.0
    db = 20 * np.log10(frames / frames.max() + 1e-12)
    p = int(np.argmax(db))
    above = np.where(db[p:] > floor_db)[0]
    return (above[-1] + 1) * hop / sr if len(above) else 0.0


# ---------------------------------------------------------------------------
# Single note (one-shots)
# ---------------------------------------------------------------------------
NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def detect_note(x, sr, fmin=25.0, fmax=1500.0):
    """YIN on a stable part of the sound. Returns note name or None."""
    y = resample(x, sr, 16000)
    sr = 16000
    peak = int(np.argmax(np.abs(y))) if len(y) else 0
    start = peak + int(0.03 * sr)
    seg = y[start:start + int(0.35 * sr)]
    tau_max = int(sr / fmin)
    if len(seg) < 2 * tau_max:
        seg = y[peak:peak + max(2 * tau_max, int(0.35 * sr))]
    if len(seg) < 2 * tau_max or np.sqrt(np.mean(seg ** 2)) < 1e-4:
        return None
    W = len(seg) - tau_max
    # difference function d(tau) = e0 + e_tau - 2 r(tau)
    x2 = seg.astype(np.float64)[: W + tau_max]
    r = np.correlate(x2, x2[:W], mode="valid")[: tau_max + 1]
    cum = np.concatenate([[0.0], np.cumsum(x2 ** 2)])
    e0 = cum[W]
    taus = np.arange(tau_max + 1)
    e_tau = cum[taus + W] - cum[taus]
    d = e0 + e_tau - 2 * r
    d[0] = 0
    cmnd = np.ones_like(d)
    running = np.cumsum(d[1:])
    cmnd[1:] = d[1:] * np.arange(1, len(d)) / np.maximum(running, 1e-12)
    tau_min = int(sr / fmax)
    cand = np.where(cmnd[tau_min:] < 0.15)[0]
    if len(cand) == 0:
        return None
    t = cand[0] + tau_min
    while t + 1 < len(cmnd) and cmnd[t + 1] < cmnd[t]:
        t += 1
    if cmnd[t] > 0.2:
        return None
    # parabolic refinement
    if 1 <= t < len(cmnd) - 1:
        a, b, c = cmnd[t - 1], cmnd[t], cmnd[t + 1]
        den = a - 2 * b + c
        t = t + (0.5 * (a - c) / den if den != 0 else 0)
    f0 = sr / t
    midi = int(round(69 + 12 * np.log2(f0 / 440.0)))
    return NOTES[midi % 12]


# ---------------------------------------------------------------------------
# Key (loops, pads, chords) - Krumhansl-Schmuckler
# ---------------------------------------------------------------------------
_MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def chroma(x, sr):
    y = resample(x, sr, 11025)
    sr = 11025
    n_fft = 4096
    mag = _stft_mag(y, n_fft, 1024)
    freqs = np.fft.rfftfreq(n_fft, 1 / sr)
    sel = (freqs >= 40) & (freqs <= 4000)
    pcs = (np.round(12 * np.log2(freqs[sel] / 440.0)) + 9) % 12
    spec = np.log1p(mag[:, sel]).sum(axis=0)
    c = np.zeros(12)
    np.add.at(c, pcs.astype(int), spec)
    return c


def detect_key(x, sr, min_corr=0.6):
    c = chroma(x, sr)
    if c.sum() <= 0:
        return None
    scores = []
    for i in range(12):
        scores.append((np.corrcoef(c, np.roll(_MAJ, i))[0, 1], NOTES[i]))
        scores.append((np.corrcoef(c, np.roll(_MIN, i))[0, 1], NOTES[i] + "m"))
    scores.sort(reverse=True)
    best, second = scores[0], scores[1]
    if best[0] < min_corr or best[0] - second[0] < 0.02:
        return None
    return best[1]


# ---------------------------------------------------------------------------
# CLAP input features (same as transformers ClapFeatureExtractor, rand_trunc + repeatpad)
# ---------------------------------------------------------------------------
CLAP_SR = 48000
CLAP_LEN = 480000
CLAP_NFFT = 1024
CLAP_HOP = 480
CLAP_MELS = 64


def _hz_to_mel(f):
    f = np.asanyarray(f, dtype=np.float64)
    f_sp = 200.0 / 3
    mels = f / f_sp
    min_log_hz = 1000.0
    min_log_mel = min_log_hz / f_sp
    logstep = np.log(6.4) / 27.0
    return np.where(f >= min_log_hz, min_log_mel + np.log(np.maximum(f, 1e-10) / min_log_hz) / logstep, mels)


def _mel_to_hz(m):
    m = np.asanyarray(m, dtype=np.float64)
    f_sp = 200.0 / 3
    freqs = f_sp * m
    min_log_hz = 1000.0
    min_log_mel = min_log_hz / f_sp
    logstep = np.log(6.4) / 27.0
    return np.where(m >= min_log_mel, min_log_hz * np.exp(logstep * (m - min_log_mel)), freqs)


def _slaney_mel_filters(sr=CLAP_SR, n_fft=CLAP_NFFT, n_mels=CLAP_MELS, fmin=50.0, fmax=14000.0):
    fftfreqs = np.linspace(0, sr / 2, n_fft // 2 + 1)
    mel_f = _mel_to_hz(np.linspace(_hz_to_mel(fmin), _hz_to_mel(fmax), n_mels + 2))
    fdiff = np.diff(mel_f)
    ramps = mel_f[:, None] - fftfreqs[None, :]
    w = np.zeros((n_mels, len(fftfreqs)))
    for i in range(n_mels):
        lower = -ramps[i] / fdiff[i]
        upper = ramps[i + 2] / fdiff[i + 1]
        w[i] = np.maximum(0, np.minimum(lower, upper))
    enorm = 2.0 / (mel_f[2:n_mels + 2] - mel_f[:n_mels])
    w *= enorm[:, None]
    return w  # (n_mels, bins)


_MEL = None


def clap_features(x, sr):
    """Return array (1, 1001, 64) float32."""
    global _MEL
    if _MEL is None:
        _MEL = _slaney_mel_filters()
    y = resample(x, sr, CLAP_SR).astype(np.float64)
    if len(y) == 0:
        y = np.zeros(1)
    if len(y) > CLAP_LEN:
        y = y[:CLAP_LEN]
    elif len(y) < CLAP_LEN:
        n_rep = int(CLAP_LEN / len(y))
        if n_rep > 1:
            y = np.tile(y, n_rep)
        y = np.pad(y, (0, CLAP_LEN - len(y)))
    pad = CLAP_NFFT // 2
    y = np.pad(y, (pad, pad), mode="reflect")
    win = np.hanning(CLAP_NFFT + 1)[:-1]
    n_frames = 1 + (len(y) - CLAP_NFFT) // CLAP_HOP
    idx = np.arange(CLAP_NFFT)[None, :] + CLAP_HOP * np.arange(n_frames)[:, None]
    spec = np.abs(np.fft.rfft(y[idx] * win, axis=1)) ** 2  # (frames, bins)
    mel = np.maximum(1e-10, spec @ _MEL.T)
    logmel = 10.0 * np.log10(np.maximum(mel, 1e-10))
    return logmel[None, :, :].astype(np.float32)
