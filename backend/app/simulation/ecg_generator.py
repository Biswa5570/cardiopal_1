from __future__ import annotations

import math
from typing import Any, Dict, List

import numpy as np


WAVEFORM_PRESETS = {
    "normal_sinus": "Normal Sinus Rhythm Preset (Synthetic)",
    "sinus_tachycardia": "Sinus Tachycardia Preset (Synthetic)",
    "sinus_bradycardia": "Sinus Bradycardia Preset (Synthetic)",
    "irregular_rhythm": "Irregular Rhythm / Ectopy Preset (Synthetic)",
    "atrial_fibrillation_pattern": "Irregularly Irregular Pattern (Possible AFib Preset - Synthetic)",
    "ventricular_rhythm_alert": "Wide-Complex Ventricular Alert Preset (Synthetic)",
    "signal_artifact": "Motion / Baseline Wander Artifact Preset (Synthetic)",
    "inconclusive_signal": "Low-Amplitude / Lead-Intermittent Preset (Synthetic)",
}


def _gaussian_wave(t: np.ndarray, center: float, width: float, amp: float) -> np.ndarray:
    return amp * np.exp(-0.5 * ((t - center) / max(width, 1e-4)) ** 2)


def generate_synthetic_ecg(
    preset: str = "normal_sinus",
    heart_rate: float = 75.0,
    duration_seconds: float = 6.0,
    sampling_rate_hz: int = 250,
    seed: int = 42,
) -> Dict[str, Any]:
    """Generate a synthetic ECG-like waveform using NumPy for demonstration only."""
    rng = np.random.default_rng(seed)
    n_samples = int(duration_seconds * sampling_rate_hz)
    t = np.linspace(0.0, duration_seconds, n_samples, endpoint=False)
    signal = np.zeros_like(t)
    annotations: List[Dict[str, Any]] = []

    hr = max(32.0, min(float(heart_rate or 75.0), 190.0))
    base_rr = 60.0 / hr

    # Build beat times
    beat_times: List[float] = []
    cursor = 0.25
    while cursor < duration_seconds - 0.15:
        beat_times.append(cursor)
        if preset == "atrial_fibrillation_pattern":
            rr = base_rr * rng.uniform(0.68, 1.42)
        elif preset == "irregular_rhythm":
            rr = base_rr * (0.72 if len(beat_times) % 3 == 0 else rng.uniform(0.95, 1.15))
        elif preset == "ventricular_rhythm_alert":
            rr = base_rr * rng.uniform(0.92, 1.06)
        else:
            rr = base_rr * rng.uniform(0.97, 1.03)
        cursor += max(0.28, rr)

    for idx, bt in enumerate(beat_times):
        is_pvc = preset == "irregular_rhythm" and idx % 3 == 2
        is_vt = preset == "ventricular_rhythm_alert"
        is_afib = preset == "atrial_fibrillation_pattern"
        is_low = preset == "inconclusive_signal"

        scale = 0.28 if is_low else 1.0

        if not is_afib and not is_vt and not is_pvc:
            # P wave
            signal += _gaussian_wave(t, bt - 0.16, 0.022, 0.12 * scale)
        elif is_afib:
            # Fibrillatory baseline waves
            pass

        if is_vt or is_pvc:
            # Wide, bizarre QRS complex
            signal += _gaussian_wave(t, bt - 0.03, 0.028, -0.30 * scale)
            signal += _gaussian_wave(t, bt + 0.01, 0.036, 1.25 * scale)
            signal += _gaussian_wave(t, bt + 0.07, 0.030, -0.45 * scale)
            signal += _gaussian_wave(t, bt + 0.24, 0.055, -0.25 * scale)
            annotations.append({"time_ms": round(bt * 1000, 1), "label": "Wide Complex (Synthetic)"})
        else:
            # Standard Q-R-S-T morphology
            signal += _gaussian_wave(t, bt - 0.025, 0.008, -0.15 * scale)
            signal += _gaussian_wave(t, bt, 0.011, 1.05 * scale)
            signal += _gaussian_wave(t, bt + 0.025, 0.009, -0.24 * scale)
            signal += _gaussian_wave(t, bt + 0.21, 0.042, 0.28 * scale)
            if idx == 0 or idx == len(beat_times) - 1:
                annotations.append({"time_ms": round(bt * 1000, 1), "label": "R-peak (Synthetic)"})

    if preset == "atrial_fibrillation_pattern":
        # Fibrillatory waves + mild noise
        signal += 0.06 * np.sin(2 * math.pi * 6.3 * t) + 0.04 * np.sin(2 * math.pi * 8.1 * t)
        signal += rng.normal(0.0, 0.03, size=n_samples)
    elif preset == "signal_artifact":
        # High-frequency EMG noise + strong baseline wander + spike
        signal += 0.32 * np.sin(2 * math.pi * 0.45 * t)
        signal += rng.normal(0.0, 0.22, size=n_samples)
        spike_idx = int(n_samples * 0.48)
        signal[spike_idx : spike_idx + 8] += np.array([0.8, 1.6, -1.4, 1.1, -0.9, 0.5, -0.3, 0.1])
        annotations.append({"time_ms": round(t[spike_idx] * 1000, 1), "label": "Motion Artifact Spike"})
    elif preset == "inconclusive_signal":
        # Intermittent dropout segment
        drop_start = int(n_samples * 0.35)
        drop_end = int(n_samples * 0.72)
        signal[drop_start:drop_end] = rng.normal(0.0, 0.015, size=drop_end - drop_start)
        signal += rng.normal(0.0, 0.02, size=n_samples)
        annotations.append({"time_ms": round(t[drop_start] * 1000, 1), "label": "Signal Dropout (Synthetic)"})
    else:
        # Subtle physiologic baseline wander and sensor noise
        signal += 0.03 * np.sin(2 * math.pi * 0.25 * t)
        signal += rng.normal(0.0, 0.018, size=n_samples)

    timestamps_ms = [round(float(x) * 1000.0, 2) for x in t]
    samples_list = [round(float(v), 4) for v in signal]

    return {
        "preset": preset,
        "preset_label": WAVEFORM_PRESETS.get(preset, "Synthetic Telemetry Waveform"),
        "lead_name": "Lead II (Synthetic)",
        "sampling_rate_hz": sampling_rate_hz,
        "duration_seconds": duration_seconds,
        "samples": samples_list,
        "timestamps_ms": timestamps_ms,
        "annotations": annotations,
        "is_synthetic": True,
        "disclaimer": "SYNTHETIC WAVEFORM DATA FOR DEMONSTRATION ONLY - NOT A CLINICALLY VALIDATED ECG.",
    }
