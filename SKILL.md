---
name: baked-retarget
description: Transfer animations from any source rig (FBX, Sketchfab, Mixamo, Paragon) onto ONE specific target character with no visible error, by baking per-skeleton poses offline instead of runtime Humanoid retargeting. Use when a retargeted clip looks "almost right" (hands miss the weapon, feet slide, wrists twist, posture changes), when adding new moves to a character that must match the source exactly, or when the user says retarget, animasyon aktar, Kettle method, baked transfer.
---

# Baked per-skeleton animation transfer

Humanoid retargeting maps muscles through an average body, so a clip never looks exactly like its source on a
different skeleton. This method skips that: every source pose is sampled densely, solved for the target's real
skeleton and mesh offline, and stored as plain local bone rotations that Unity only interpolates.
Proven on a samurai character: draw, sheathe, run, walk, jumps and idles matched the source side by side
(`proof/source_vs_target.jpg`), with 0 hand/sword/scabbard surface intersections after fitting.

## Pipeline

1. **Sample the source on its own skeleton** (`scripts/sample_source.py`, Blender, background).
   - 4 samples per source frame (24 fps source -> 96 Hz). Keep the source's own timeline for other rates.
   - Store per sample, per joint: world position + world rotation (quaternion). Also store the source REST pose.
   - Skip helper bones (IK poles, controls, shields).
   - Output: `original.json` = names, fps, rest, clips.
2. **Record the target's real bind pose** from its skinned mesh (not the T-pose of an avatar asset): `rest.tsv`
   (bone, position xyz, rotation xyzw, parent). Use the same Unity basis for both (FBX via Blender:
   `basis = [[-1,0,0],[0,0,1],[0,-1,0]]`).
3. **Map joints one by one** (anatomical, not by name): pelvis, spine chain, neck/head, upper arm, forearm,
   hand, thigh, shin, foot, toe, each finger chain, accessories (weapon, scabbard). Evaluate upper arm,
   forearm, leg and palm DIRECTIONS together, not single bones.
4. **Solve each sample** (`reference/solve_kettle_example.py` is the full worked solver):
   - Bone delta = source world rotation x inverse(source rest), applied on the target rest, then converted to the
     target's LOCAL rotation. Keep the target's bone lengths and scale.
   - Pelvis trajectory converted to target units (scale by leg length ratio). Compare positions only with a common
     pelvis height.
   - Loops: wrap the ends (cyclic smoothing); one-shots: clamp.
   - Light Gaussian smoothing on noisy channels only; never on contact frames.
5. **Fix contacts against the real posed mesh**, not bones:
   - Hands/fingers on the weapon grip: solve each finger chain separately; the target may have more fingers than
     the source (source 3 chains -> target 5: drive the extra fingers from the nearest chain, then check each).
   - Scabbard: measure the visible mouth relative to the torso; offset if the target's waist is wider.
   - Check BOTH hands against BOTH weapon and scabbard: intersections must be 0, gaps logged.
   - Feet: measure sole height and horizontal slide in every planted phase.
6. **Export** one binary per character (`<Name>.bytes`), little-endian:
   ```
   float scale
   int boneCount; then boneCount x (int len, utf8 name)
   int trackCount; per track:
     int len, utf8 name; int sampleCount
     sampleCount x [ hips xyz, mount xyz, grip xyz, (boneCount+2) x quaternion xyzw ]   (float32)
   ```
   Extra two quaternions = accessory mounts (weapon, scabbard). `reference/select_tracks_example.py` shows
   how to slice tracks out of the file.
7. **Play in Unity** with `scripts/BakedPose.cs`: reads the file, finds bones by name under the model, and each
   frame sets `localRotation = Quaternion.Slerp(sample[k], sample[k+1], u)` at 96 Hz phase, blended by weight.
   Hips/mount/grip positions lerp the same way. Speed-match locomotion: playback rate = move speed / the clip's
   measured distance per cycle (never stretch strides by hand).

## Verify every clip (do not skip)

- Render source and target side by side at the same normalized time, full body + two hand close-ups.
- Numbers to log per clip: hand-weapon intersections, scabbard mouth offset, foot slide in contact (cm),
  sole height, wrist twist per frame (deg). A twist spike means a quaternion sign flip: build orientations
  from two axes (LookRotation) instead of shortest-arc FromToRotation.
- A method that passed once is not an automatic pass for a new clip: check each new clip again.
- In batchmode set Animator `cullingMode = AlwaysAnimate`, evaluate a new PlayableGraph twice before measuring.

## Pitfalls seen in practice

- Runtime Humanoid retarget of the same clip looked "close" but hands missed the grip by up to 10 cm.
- Source files without a root bone lose root motion: derive turning/travel from planted feet instead.
- Do not rotate a carried weapon by the shortest arc from the animated hand: near-opposite directions flip 180 deg.
- Keep the user-approved clip set and the previous version when replacing tracks.

Credit the animation source's licence (e.g. CC BY 4.0) wherever the baked tracks ship.
