"""Shared bind-space hand model. Distances inside the optimizer use normalized mm."""

import argparse, json, os
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np
from scipy.spatial.transform import Rotation as Ro


def unit(v):
    n = np.linalg.norm(v)
    if n < 1e-9:
        raise ValueError("Degenerate finger axis. Check bind pose and mapping")
    return v / n


def cli(mode):
    p = argparse.ArgumentParser(description=mode)
    p.add_argument("skeleton", type=Path)
    p.add_argument("skin", type=Path)
    p.add_argument("side", choices=["Left", "Right"])
    p.add_argument("output", type=Path)
    p.add_argument(
        "--map", type=Path, help="JSON mapping conventional names to actual rig names"
    )
    p.add_argument("--flip-palm", action="store_true")
    p.add_argument("--starts", type=int, default=4 if mode == "gesture" else 6)
    if mode == "gesture":
        p.add_argument("--pose", choices=["yumruk", "isaret", "capraz"], required=True)
    else:
        p.add_argument(
            "--radius", type=float, required=True, help="Handle radius in mm"
        )
        p.add_argument("--angle", type=float, default=15)
        if mode == "oval":
            p.add_argument(
                "--depth", type=float, required=True, help="Second radius in mm"
            )
            p.add_argument("--roll", type=float, default=0)
    a = p.parse_args()
    if a.output.suffix != ".npz" or a.output.exists():
        p.error("Choose a new .npz output")
    if not 1 <= a.starts <= (4 if mode == "gesture" else 6):
        p.error("Invalid start count")
    for key in ("radius", "depth", "angle", "roll"):
        v = getattr(a, key, 1)
        if not np.isfinite(v) or (key in ("radius", "depth") and v <= 0):
            p.error("Invalid " + key)
    return a


FN = ["Thumb", "Index", "Middle", "Ring", "Pinky"]


def load(a):
    with np.load(a.skeleton) as s:
        names = s["names"].astype(str)
        PT = s["P"].astype(float)
    with np.load(a.skin) as d:
        v, I, G, F = d["v"], d["I"], d["G"], d.get("F")
    if PT.shape != (len(names), 3) or len(set(names)) != len(names):
        raise ValueError("Invalid skeleton")
    if (
        I.shape != G.shape
        or len(v) != len(I)
        or I.min() < 0
        or I.max() >= len(names)
        or G.min() < 0
        or not all(np.isfinite(z).all() for z in (PT, v, G))
    ):
        raise ValueError("Invalid skin or bind data")
    if hasattr(a, "pose") and (F is None or not F.size):
        raise ValueError("Gestures require mesh triangles F")
    if F is not None and F.size and (F.min() < 0 or F.max() >= len(v)):
        raise ValueError("Invalid triangle indices")
    mapping = json.loads(a.map.read_text(encoding="utf-8-sig")) if a.map else {}

    def index(key, optional=False):
        key = a.side + "Hand" + key
        found = (
            np.flatnonzero(names == mapping[key])
            if key in mapping
            else [i for i, n in enumerate(names) if n.split(":")[-1] == key]
        )
        if optional and not len(found) and key not in mapping:
            return -1
        if len(found) != 1:
            raise ValueError("Map missing or ambiguous bone " + key)
        return found[0]

    h = index("")
    ids = np.array([h] + [index(f + str(i), i == 4) for f in FN for i in range(1, 5)])
    real = ids[ids >= 0]
    if len(set(real)) != len(real):
        raise ValueError("Duplicate hand mapping")
    joints = PT[ids].copy()
    for i in np.flatnonzero(ids < 0):
        joints[i] = 2 * joints[i - 1] - joints[i - 2]
    x = unit(joints[9] - PT[h])
    y = joints[5] - joints[17]
    y = unit(y - (y @ x) * x)
    z = np.cross(x, y) * (-1 if a.side == "Right" else 1) * (-1 if a.flip_palm else 1)
    B = np.stack([x, y, z])
    scale = np.linalg.norm(joints[9] - PT[h]) / 0.09
    W = np.stack([(G * (I == b)).sum(1) for b in ids], axis=1)
    sel = np.flatnonzero(W.sum(1) > 0.3)
    W = W[sel]
    W /= W.sum(1, keepdims=True)
    main = W.argmax(1)
    for i in range(21):
        if i % 4 == 0 and i:
            continue
        if not np.any((main == i) | ((i % 4 == 3) & (main == i + 1))):
            raise ValueError("Missing weighted hand surface for " + names[ids[i]])
    P = (v[sel] - PT[h]) @ B.T * 1000 / scale
    Jn = (joints - PT[h]) @ B.T * 1000 / scale
    return names, ids, B, scale, P, Jn, W, main, F, sel, len(v)


def save(a, names, ids, B, A, x, **extra):
    rel = np.tile(np.eye(3), (len(names), 1, 1))
    valid = ids >= 0
    rel[ids[valid]] = A[valid]
    if extra["min_gap_mm"] < 0:
        print("Review possible penetration before baking.")
    with a.output.open("xb") as out:
        np.savez(
            out, names=names, ids=ids[valid], rel=rel, B=B, x=x, side=a.side, **extra
        )


def hand_model(Jn, W, P, normals=None):
    """Build the flexion axes and a linear blend skinning evaluator."""
    par = np.array([0] + [0 if i % 4 == 1 else i - 1 for i in range(1, 21)])
    ax = np.zeros((21, 3))
    for q in range(1, 5):
        d = unit(Jn[q * 4 + 4] - Jn[q * 4 + 1])
        s = unit(np.cross(d, [0, 0, 1.0]))
        s = s if np.cross(s, d)[2] > 0 else -s
        ax[q * 4 + 1 : q * 4 + 5] = s
    td = unit(Jn[4] - Jn[1])

    def pose(x):
        q = x[:16].reshape(4, 4)
        rot = np.tile(np.eye(3), (21, 1, 1))
        for f in range(4):
            a, b, k, s = q[f]
            o = 5 + 4 * f
            rot[o] = (
                Ro.from_rotvec(np.radians(s) * np.array([0, 0, 1.0])).as_matrix()
                @ Ro.from_rotvec(np.radians(a) * ax[o]).as_matrix()
            )
            rot[o + 1] = Ro.from_rotvec(np.radians(b) * ax[o]).as_matrix()
            rot[o + 2] = Ro.from_rotvec(np.radians(b * k) * ax[o]).as_matrix()
        T1 = Ro.from_rotvec(np.radians(x[16:19])).as_matrix()
        rot[1] = T1
        t = unit(np.cross(td, T1.T @ np.array([0, -1.0, 0])))
        rot[2] = Ro.from_rotvec(np.radians(x[19]) * t).as_matrix()
        rot[3] = Ro.from_rotvec(np.radians(x[20]) * t).as_matrix()
        A = rot.copy()
        j = Jn.copy()
        for i in range(1, 21):
            A[i] = A[par[i]] @ rot[i]
            j[i] = j[par[i]] + A[par[i]] @ (Jn[i] - Jn[par[i]])
        R = np.einsum("vb,bij->vij", W, A)
        X = np.einsum("vij,vj->vi", R, P) + W @ (j - np.einsum("bij,bj->bi", A, Jn))
        if normals is None:
            return X, j, A
        return X, np.einsum("vij,vj->vi", R, normals), A

    return pose, ax, td
