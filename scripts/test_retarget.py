"""Run with python scripts/test_retarget.py. No character files required."""

import json, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from motion import elbow_axis, smooth_local
from hand import load
from apply_hand import apply_hand


class TestRetarget(unittest.TestCase):
    def test_custom_names_no_tips(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            names = ["custom_" + str(i) for i in range(17)]
            keys = ["RightHand"] + [
                "RightHand" + f + str(i)
                for f in ("Thumb", "Index", "Middle", "Ring", "Pinky")
                for i in (1, 2, 3)
            ]
            (p / "map.json").write_text(json.dumps(dict(zip(keys, names))))
            P = np.array(
                [[0, 0, 0]]
                + [
                    [0.09 + i * 0.02, 0.02 * (2 - f), 0]
                    for f in range(5)
                    for i in range(3)
                ]
                + [[0, 0, 1]]
            )
            np.savez(p / "s.npz", names=names, P=P)
            np.savez(p / "v.npz", v=P, I=np.arange(17)[:, None], G=np.ones((17, 1)))
            a = SimpleNamespace(
                skeleton=p / "s.npz",
                skin=p / "v.npz",
                side="Right",
                map=p / "map.json",
                flip_palm=False,
            )
            _, ids, B, scale, *_ = load(a)
            self.assertEqual(sum(ids == -1), 5)
            self.assertAlmostEqual(scale, 1)
            np.testing.assert_allclose(B @ B.T, np.eye(3))
            a.map = None
            with self.assertRaises(ValueError):
                load(a)

    def test_apply(self):
        rest = np.tile(np.eye(3), (3, 1, 1))
        W = np.tile(rest, (9, 1, 1, 1))
        rel = rest.copy()
        rel[1] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
        pose = dict(names=["hand", "finger", "other"], ids=[0, 1], B=np.eye(3), rel=rel)
        out = apply_hand(W, dict(names=pose["names"], R=rest), pose, 3, 6, 2)
        np.testing.assert_allclose(out[4], rel, atol=1e-7)
        np.testing.assert_allclose(out[[0, 8]], W[[0, 8]])
        np.testing.assert_allclose(out[:, 2], W[:, 2])
        self.assertAlmostEqual(out[2, 1, 0, 0], 2**-0.5)

    def test_straight_arm_and_locked_contact(self):
        u = np.tile([1.0, 0, 0], (51, 1))
        v = u.copy()
        v[:, 1] = np.linspace(-0.2, 0.2, 51)
        axes = elbow_axis(u, v)
        self.assertTrue(np.all((axes[1:] * axes[:-1]).sum(1) > 0.8))
        np.testing.assert_allclose(np.linalg.norm(axes, axis=1), 1)
        q = np.tile([0.0, 0.0, 0.0, 1.0], (51, 1))
        q[::2] *= -1
        q[22] = [0, 0, 0.6, 0.8]
        out = smooth_local(q, locked=[22])
        np.testing.assert_allclose(out[22], q[22])
        np.testing.assert_allclose(np.linalg.norm(out, axis=1), 1)


if __name__ == "__main__":
    unittest.main()
