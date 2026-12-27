from hand import cli, load, save, unit, hand_model, np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree


def run(args):
    names, ids, B, EL, P, Jn, W, main, F, sel, nverts = load(args)

    NE = args.pose

    ters = -np.ones(nverts, int)
    ters[sel] = np.arange(len(sel))
    T = ters[F]
    T = T[(T >= 0).all(1)]
    if not len(T):
        raise ValueError("No triangles on selected hand")
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    N0 = np.zeros_like(P)
    for i in range(3):
        np.add.at(N0, T[:, i], n)
    N0 /= np.linalg.norm(N0, axis=1, keepdims=True) + 1e-9
    if ((P - P[main == 6].mean(0)) * N0)[main == 6].sum() < 0:
        N0 = -N0  # outwards, also in the mirrored frame
    pose, ax, td = hand_model(Jn, W, P, N0)

    def par_(f, b=None):
        return np.where(
            (main >= 4 * f + 1) & (main <= 4 * f + 4)
            if b is None
            else (main == 4 * f + b) | ((b == 3) & (main == 4 * f + 4))
        )[
            0
        ]  # finger 0 thumb .. 4 little, joint

    avuc = np.where((main == 0) & (P[:, 0] > 0.35 * Jn[9, 0]))[0]
    if not len(avuc):
        raise ValueError("Missing palm vertices")

    def ara(X, Q, a, b):  # signed gap of the points a before the skin b
        d, i = cKDTree(X[b]).query(X[a])
        e = X[a] - X[b][i]
        g = (e * Q[b][i]).sum(1)
        opposed = (Q[a] * Q[b][i]).sum(1) < -0.15
        return np.where((d < 12) & opposed, g, d)

    cap = NE == "capraz"
    isr = NE == "isaret" or cap
    pri = np.array(
        (
            [
                [-14, 45, 0.72, 0] if cap else [2, 3, 0.6, 0],
                [4, 4, 0.6, 0],
                [78, 96, 0.66, 0],
                [80, 96, 0.66, 0],
            ]
            if isr
            else [
                [70, 98, 0.62, 0],
                [76, 98, 0.62, 0],
                [80, 98, 0.62, 0],
                [82, 96, 0.62, 0],
            ]
        ),
        float,
    )
    lo = np.r_[
        (
            pri
            - np.array(
                [[5, 5, 0.2, 16]] * 2 + [[26, 26, 0.2, 10]] * 2
                if isr
                else [[26, 24, 0.2, 10]] * 4
            )
        ).ravel(),
        [-90] * 3,
        -5,
        -5,
    ]
    hi = np.r_[
        (
            pri
            + np.array(
                [[5, 5, 0.2, 16]] * 2 + [[16, 14, 0.25, 10]] * 2
                if isr
                else [[18, 14, 0.25, 10]] * 4
            )
        ).ravel(),
        [90] * 3,
        70,
        75,
    ]
    if cap:
        lo[7], hi[7] = -8, 10
        lo[1], hi[5] = 30, 6
        lo[0], hi[0], lo[3], hi[3] = -45, -9, -19, 12
    IK = [(par_(1, 2), par_(2, 2)), (par_(1, 3), par_(2, 3))] if isr else []
    KA = [3, 4] if isr else [1, 2, 3, 4]
    UST = (
        np.concatenate([par_(3, 2), par_(3, 1)])
        if isr
        else np.concatenate([par_(1, 2), par_(2, 2)])
    )
    ORTA = lambda f: np.concatenate(
        [
            np.where(
                (main == 4 * f + 1)
                & (
                    ((P - Jn[4 * f + 1]) @ unit(Jn[4 * f + 2] - Jn[4 * f + 1]))
                    > 0.55 * np.linalg.norm(Jn[4 * f + 2] - Jn[4 * f + 1])
                )
            )[0],
            par_(f, 2),
            par_(f, 3),
        ]
    )  # without the web between the fingers, where their skins are one
    CIFT = (
        [(ORTA(a), ORTA(a + 1)) for a in (1, 2, 3)]
        + [(np.concatenate([par_(f, 3), par_(f, 2)]), avuc) for f in KA]
        + [
            (
                np.concatenate([par_(0, 2), par_(0, 3)]),
                np.concatenate([ORTA(f) for f in (1, 2, 3, 4)]),
            )
        ]
        + [(par_(0, 3), avuc)]
    )

    def yari(i):
        e = unit(Jn[i + 1] - Jn[i])
        d = P[par_(i // 4, i % 4)] - Jn[i]
        return np.median(np.linalg.norm(d - (d @ e)[:, None] * e, axis=1))

    HED = [14] if isr else [6, 10]
    KAL = np.mean([yari(i) for i in HED]) + yari(
        3
    )  # the thumb lies across the backs of the middle joints

    def fit(x, w, full=False):
        X, Q, A = pose(x)
        q = x[:16].reshape(4, 4)
        E = [
            (q[:, :2] - pri[:, :2]).ravel() * 0.06,
            (q[:, 2] - pri[:, 2]) * 2,
            q[:, 3] * 0.12,
            x[16:19] * 0.012,
            x[19:21] * 0.02,
            np.diff(q[2 if isr else 0 :, :2], axis=0).ravel() * 0.05,
        ]
        te = [ara(X, Q, a, b).min() - 0.4 for a, b in IK]
        E.append(np.array(te) * (8 if cap else 3) if te else np.zeros(0))
        if cap:
            # Index starts on the thumb side and finishes across the middle finger.
            tip_delta = X[par_(1, 3)].mean(0) - X[par_(2, 3)].mean(0)
            E.append(np.r_[max(0, tip_delta[1] + 4) * 5])
        uc = [ara(X, Q, par_(f, 3), avuc).min() - 0.3 for f in KA]
        E.append(np.array(uc) * 1.2)
        bas = ara(X, Q, par_(0, 3), UST).min() - 0.3
        E.append(np.r_[bas * (0 if cap else 2.5)])
        distances = [ara(X, Q, a, b) for a, b in CIFT]
        gir = [np.minimum(0, d - 0.1) for d in distances]
        E.append(np.concatenate(gir) * w)
        m3 = X[par_(0, 3)].mean(0)
        hd = np.mean(
            [
                X[main == i].mean(0)
                + KAL * (A[i] @ np.cross(ax[i], unit(Jn[i + 1] - Jn[i]))) * -1
                for i in HED
            ],
            0,
        )
        E.append(
            (unit(A[3] @ td) - unit(np.array([0.95, 0.02, 0.30]))) * 9
            if cap
            else (m3 - hd) * 0.22
        )
        t3 = unit(A[3] @ td)
        E.append(np.r_[6 * (1 + t3[1]) * (0 if isr else 1), x[3] * 0.1 * isr])
        if full:
            return X, A, te, uc, bas, [g.min() if len(g) else 0 for g in distances]
        return np.concatenate([np.ravel(e) for e in E])

    en = None
    for t in (
        [20, -20, 35, 25, 18],
        [55, -20, 20, 35, 35],
        [70, -30, 40, 20, 20],
        [45, 10, 45, 30, 40],
    )[: args.starts]:
        x = np.r_[pri.ravel(), t]
        if cap:
            x[:8] = [-32, 43, 0.58, -10, 8, 2, 0.55, 4]
            x[8:16] = [68, 92, 0.58, 3, 85, 92, 0.68, 2]
            x[16:] = [t[0] - 25, 8, -16, 7, 6]
        for w in (0.3, 1.2, 3, 10):
            x = least_squares(
                fit,
                np.clip(x, lo + 1e-3, hi - 1e-3),
                bounds=(lo, hi),
                args=(w,),
                max_nfev=22,
                ftol=1e-3,
                diff_step=1e-3,
                x_scale=np.r_[np.tile([10, 10, 0.1, 5], 4), [20] * 3, 15, 15],
            ).x

        # Nearest vertices can change discontinuously. Refine the worst
        # remaining contacts with bounded coordinate steps.
        def score(y):
            residual = fit(y, 10)
            return residual @ residual + 4 * np.max(np.abs(residual)) ** 2

        c = score(x)
        for step in (3.0, 2.0, 1.0, 0.5, 0.2, 0.1):
            for i in range(len(x)):
                for direction in (-1, 1):
                    y = x.copy()
                    y[i] += direction * step * (0.01 if i in (2, 6, 10, 14) else 1)
                    if lo[i] <= y[i] <= hi[i]:
                        cost = score(y)
                        if cost < c:
                            x, c = y, cost
        if en is None or c < en[0]:
            en = (c, x)
    c, x = en
    X, A, te, uc, bas, gir = fit(x, 10, True)
    q = x[:16].reshape(4, 4)
    gaps = np.r_[te, uc, bas] + np.r_[np.full(len(te), 0.4), np.full(len(uc) + 1, 0.3)]
    if cap:
        gaps = gaps[:-1]  # Thumb is intentionally free.
    minimum = min(min(gir), min(gaps)) * EL
    print(
        "Contact gaps (mm)",
        (gaps * EL).round(2),
        "min signed gap",
        round(minimum, 2),
    )
    save(
        args,
        names,
        ids,
        B,
        A,
        x,
        pose=NE,
        gaps_mm=gaps * EL,
        min_gap_mm=minimum,
    )


if __name__ == "__main__":
    run(cli("gesture"))
