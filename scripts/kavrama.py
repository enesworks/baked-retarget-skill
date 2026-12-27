from hand import cli, load, save, unit, hand_model, np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree


def run(args):
    names, ids, B, EL, P, Jn, W, main, F, sel, nverts = load(args)

    r = args.radius / EL
    depth = getattr(args, "depth", args.radius) / EL
    ca = args.angle
    roll = np.radians(getattr(args, "roll", 0))
    # flexion axis of every finger: bends the straight finger towards the palm side (+z)
    pose, _, _ = hand_model(Jn, W, P)

    def shaft(x):
        t, e = np.radians(x[23:25])
        a = np.array([np.sin(t) * np.cos(e), np.cos(t) * np.cos(e), np.sin(e)])
        return np.array([x[21], 0, x[22]]), a

    def gap(X, x):
        c, a = shaft(x)
        u = unit(np.cross(a, [0.0, 0.0, 1.0]))
        b = np.cross(u, a)
        U = u * np.cos(roll) + b * np.sin(roll)
        V = np.cross(U, a)
        d = X - c
        px = d @ U
        py = d @ V
        rho = np.hypot(px, py)
        return np.where(
            rho > 1e-10,
            rho - rho / np.maximum(np.hypot(px / r, py / depth), 1e-12),
            -min(r, depth),
        )

    grp = [np.where(main == 0)[0]] + [
        np.where((main == i) | ((main == i + 1) if i % 4 == 3 else False))[0]
        for i in range(1, 21)
        if i % 4
    ]
    # Initial joint angles for a relaxed grip
    pri = np.array([[35, 56, 0.72], [53, 61, 0.72], [62, 56, 0.66], [66, 48, 0.7]])
    pri = pri * ([1, 1.12, 1] if r < 14 else [1, 0.88, 1])
    x0 = np.r_[
        np.c_[pri, [0, 0, 0, 0]].ravel(), [20, -20, 35, 25, 18], 68, r + 14, ca, 0
    ]
    lo = np.r_[np.tile([25, 32, 0.55, -9], 4), [-80] * 3, 0, 0, 54, r + 2, ca - 22, -20]
    hi = np.r_[np.tile([92, 95, 0.85, 9], 4), [80] * 3, 55, 60, 84, r + 45, ca + 9, 20]
    adj = [
        (
            np.where((main >= i) & (main < i + 4))[0],
            np.where((main >= i + 4) & (main < i + 8))[0],
        )
        for i in (5, 9, 13)
    ]

    def fit(x, w, full=False):
        X, j, A = pose(x)
        g = gap(X, x)
        gs = np.array([g[i].min() if len(i) else 0 for i in grp])
        q = x[:16].reshape(4, 4)
        c, a = shaft(x)
        T = j[4] - c
        T = T - (T @ a) * a
        E = [
            np.minimum(0, g - 0.6) * w,
            (gs - 0.75) * np.r_[4, 0.05, 0.8, 1.6, np.tile([0.6, 1.0, 1.3], 4)],
            (q[:, :2] - pri[:, :2]).ravel() * 0.05,
            np.diff(q[:, :2], axis=0).ravel() * 0.05,
            q[:, 3] * 0.3,
            (q[:, 2] - 0.7) * 3,
            x[16:21] * 0.015,
            (x[23:25] - [ca, 0]) * [0.08, 0.15],
            [
                2.5 * min(0, T[2] / np.linalg.norm(T) - 0.72) * 14,
                0.12 * (x[21] - 68),
                30 * max(0, abs(unit(j[4] - j[2]) @ a) - 0.34),
            ],
            np.concatenate(
                [np.minimum(0, cKDTree(X[m]).query(X[l])[0] - 3) * 0.8 for l, m in adj]
            ),
            np.minimum(
                0, cKDTree(X[main >= 5]).query(X[(main >= 2) & (main <= 4)])[0] - 3
            )
            * 0.8,
        ]
        if full:
            return X, g, gs, A
        return np.concatenate([np.ravel(e) for e in E])

    best = None
    BAS = [
        np.r_[x0[:16], t, x0[21:]]
        for t in (
            [20, -20, 35, 25, 18],
            [70, -20, 10, 35, 30],
            [60, -30, 40, 20, 20],
            [51, -14, 25, 41, 23],
            [40, -50, -20, 40, 35],
            [10, 25, 50, 30, 20],
        )
    ]
    for x in BAS[: args.starts]:
        for w in (1, 4, 14):
            x = least_squares(
                fit,
                np.clip(x, lo + 1e-3, hi - 1e-3),
                bounds=(lo, hi),
                args=(w,),
                max_nfev=26,
                ftol=1e-4,
            ).x
        c = (fit(x, 14) ** 2).sum()
        if best is None or c < best[0]:
            best = (c, x)
    c, x = best
    X, g, gs, A = fit(x, 14, True)
    q = x[:16].reshape(4, 4)
    C, a = shaft(x)

    print(
        "Minimum clearance (mm)", round(g.min() * EL, 3), "palm", round(gs[0] * EL, 3)
    )
    save(
        args,
        names,
        ids,
        B,
        A,
        x,
        axis=a,
        centre=C * EL / 1000,
        r=args.radius,
        depth=depth * EL,
        roll_deg=np.degrees(roll),
        gaps_mm=gs * EL,
        min_gap_mm=g.min() * EL,
    )


if __name__ == "__main__":
    run(cli("round"))
