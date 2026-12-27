"""Offline clip helpers. Inputs use one consistent coordinate system."""

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation


def normalized(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    if np.any(n < 1e-9):
        raise ValueError("Zero-length direction")
    return v / n


def elbow_axis(upper, forearm, hz=96, sign=1):
    """Carry an orthogonal frame through straight elbows. Inputs are N x 3."""
    u = normalized(np.asarray(upper, float))
    v = normalized(np.asarray(forearm, float))
    hinge = sign * np.cross(u, v)
    ref = np.eye(3)[np.argmin(abs(u[0]))]
    frame = [normalized(ref - u[0] * (u[0] @ ref))]
    for a, b in zip(u, u[1:]):
        q = normalized(np.r_[np.cross(a, b), 1 + a @ b])
        frame.append(Rotation.from_quat(q).apply(frame[-1]))
    frame = np.array(frame)
    other = np.cross(u, frame)
    angle = np.arctan2((hinge * other).sum(1), (hinge * frame).sum(1))
    weight = (hinge**2).sum(1)
    valid = np.flatnonzero(weight > 1e-9)
    if not len(valid):
        return frame
    angle = np.interp(np.arange(len(u)), valid, np.unwrap(angle[valid]))
    smooth = lambda x: gaussian_filter1d(x, 5 * hz / 96, mode="nearest")
    roll = (smooth(angle * weight) / np.maximum(smooth(weight), 1e-12))[:, None]
    weak = smooth(weight) < 1e-10
    roll[weak, 0] = angle[weak]
    return frame * np.cos(roll) + other * np.sin(roll)


def smooth_local(q, hz=96, loop=False, locked=None):
    """Sign-independent Gaussian mean for one track of xyzw quaternions."""
    q = normalized(np.asarray(q, float))
    outer = q[:, :, None] * q[:, None, :]
    mean = gaussian_filter1d(
        outer, 0.012 * hz, axis=0, mode="wrap" if loop else "nearest"
    )
    out = np.linalg.eigh(mean)[1][:, :, -1]
    if locked is not None:
        out[locked] = q[locked]
    return out * np.where((out * q).sum(1) < 0, -1.0, 1.0)[:, None]
