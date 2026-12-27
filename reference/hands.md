# Hand fitting

Use an open, five-finger bind pose with a weighted palm, three articulated bones per finger and optional tip bones. Bone count, namespaces, scale and side can vary. A rigid mitten, missing finger weights or a different anatomy requires a different model. Use linear skinning, consistent triangle winding and applied object scales. Export the hand mesh without weapons or loose accessories.

## Export and solve

Run from the repository root. Replace Body with the mesh object name. Pick a new export directory and a fresh output file per solve. Blender only exports bind data. Install NumPy and SciPy in the separate Python interpreter.

~~~sh
python -m pip install numpy scipy
blender -b --disable-autoexec hero.blend --python-exit-code 1 --python scripts/export_hand.py -- Body bind
python scripts/kavrama.py bind/skeleton.npz bind/skin.npz Right staff.npz --radius 18
python scripts/solve_fist.py bind/skeleton.npz bind/skin.npz Left sword.npz --radius 17 --depth 12 --roll 0
python scripts/el_coz.py bind/skeleton.npz bind/skin.npz Left fist.npz --pose yumruk
python scripts/el_coz.py bind/skeleton.npz bind/skin.npz Right sign.npz --pose isaret
python scripts/el_coz.py bind/skeleton.npz bind/skin.npz Right crossed.npz --pose capraz
~~~

Measure radii in mm, half the full widths. The examples are illustrative. The grip model assumes a straight shaft with uniform cross section. Use --angle for the initial angle across the palm in degrees. The oval uses --radius along the projection perpendicular to the shaft in the palm plane and --depth on the other axis. Roll rotates this cross section in degrees. Both grip commands share the same optimizer. Each side solves independently. Use --starts 1 for a quick trial and defaults for final fits.

For gestures, yumruk curls fingers into the palm, isaret extends index and middle together, capraz crosses them with the thumb free. Inspect the silhouette and palm. The numerical model estimates contact from sampled vertices. Negative min_gap_mm warns of possible penetration. Positive values cannot certify triangle clearance. Inspect webbing, thumb, palm, fingertips, guard and both shaft ends on the posed mesh. A gap at a required contact or an intersection requires another fit or manual correction.

## Rig mapping

Names default to LeftHand or RightHand and the same prefix followed by Thumb, Index, Middle, Ring or Pinky and 1 through 3 from base to distal. A fourth tip is optional. Colon namespaces are ignored for automatic matching. Without a tip the last segment is extrapolated. For custom names pass --map bones.json with one entry per differing name, using exact target names. Example of a partial override:

~~~json
{"RightHand":"wrist.R","RightHandIndex1":"index_01.R","RightHandIndex2":"index_02.R","RightHandIndex3":"index_03.R"}
~~~

Use --flip-palm for reversed palm normals. The hand basis B maps rest-world directions into axes along the fingers, toward the thumb and out through the palm. The solver normalizes by wrist-to-middle-base length internally. Keep skeleton and skin in the same world frame and in metres.

- skeleton.npz holds names (Unicode), P (N x 3 rest heads), R (N x 3 x 3 world rest rotations) and par (parent indices, -1 for roots).
- skin.npz holds v (V x 3 rest vertices), I and G (V x K zero-based bone indices and weights, zero-weight padding), F (T x 3 triangle indices, required for gestures).
- The solution holds names, side, ids (wrist first), B, rel (N x 3 x 3 hand-frame rotation deltas), x (optimizer parameters), gaps_mm and min_gap_mm. Grip solutions include centre in metres from wrist, axis in hand space, radii r and depth in mm and roll_deg. Grip gaps are palm then three segments per digit in thumb-to-pinky order. Gesture gaps are the two extended-finger contacts if applicable, curled fingertips and the thumb when constrained.

## Apply before baking

With scripts on the Python path, use the same character and bind pose. W contains sampled world rotation matrices in skeleton order and Blender coordinates. Convert to Unity basis and parent-local rotations after applying. The hand tools produce intermediate NPZ data. The example Kettle solver uses its own grip format.

~~~python
import numpy as np
from apply_hand import apply_hand

with np.load("bind/skeleton.npz") as rig, np.load("staff.npz") as grip:
    W = apply_hand(W, rig, grip)
    h = grip["ids"][0]
    hand_to_world = W[:, h] @ rig["R"][h].T @ grip["B"].T
    shaft_point = wrist_positions + hand_to_world @ grip["centre"]
    shaft_axis = hand_to_world @ grip["axis"]
~~~

For a gesture use apply_hand(W, rig, gesture, start=24, stop=60, fade=12). The sample interval excludes stop. Fade extends outside it. Twelve samples span three source frames at four samples per frame. Use a separate two-arm reach solve to align both grips to one weapon. Check wrist angles against the source.

Run python scripts/test_retarget.py for the asset-free checks.
