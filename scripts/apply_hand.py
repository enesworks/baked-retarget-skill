"""Apply a solved pose to baked world rotations in the export coordinate system."""

import numpy as np
from scipy.spatial.transform import Rotation


def apply_hand(W, skeleton, solution, start=0, stop=None, fade=0):
    """Return a copy. Sample interval [start, stop); fade extends outside it."""
    names = skeleton["names"]
    rest = skeleton["R"].astype(float)
    if not np.array_equal(names, solution["names"]) or W.shape[1:] != (
        len(names),
        3,
        3,
    ):
        raise ValueError("Skeleton mismatch")
    stop = len(W) if stop is None else stop
    if not 0 <= start < stop <= len(W) or fade < 0:
        raise ValueError("Invalid sample range")
    h, *fingers = solution["ids"]
    B = solution["B"]
    local = rest[h].T @ B.T @ solution["rel"][fingers] @ B @ rest[fingers]
    out = W.astype(float, copy=True)
    t = np.arange(len(W))
    weights = np.clip(1 - np.maximum(start - t, t - stop + 1) / max(fade, 1), 0, 1)
    weights = weights**2 * (3 - 2 * weights)
    mask = weights > 0
    for bone, r in zip(fingers, local):
        target = out[mask, h] @ r
        original = out[mask, bone]
        delta = Rotation.from_matrix(target @ original.transpose(0, 2, 1)).as_rotvec()
        out[mask, bone] = (
            Rotation.from_rotvec(delta * weights[mask, None]).as_matrix() @ original
        )
    return out
