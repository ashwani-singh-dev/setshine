"""Small numeric helpers for audio buffers."""

from __future__ import annotations

import numpy as np
import numpy.typing as npt


def resample(
    samples: npt.NDArray[np.float32], src_rate: int, dst_rate: int
) -> npt.NDArray[np.float32]:
    """Linear-interpolation resampler; adequate for speech between 16 and 48 kHz."""
    if src_rate == dst_rate or len(samples) == 0:
        return samples.astype(np.float32, copy=False)
    n_out = max(1, round(len(samples) * dst_rate / src_rate))
    positions = np.linspace(0.0, len(samples) - 1, n_out)
    return np.interp(positions, np.arange(len(samples)), samples).astype(np.float32)


def rms(samples: npt.NDArray[np.float32]) -> float:
    if len(samples) == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))


def level_from_rms(value: float) -> float:
    """Map RMS to a 0–1 display level on a perceptual (dB) scale."""
    if value <= 1e-5:
        return 0.0
    db = 20.0 * np.log10(value)
    return float(np.clip((db + 55.0) / 45.0, 0.0, 1.0))
