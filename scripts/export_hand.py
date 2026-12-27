"""Blender background exporter for a rest mesh and its armature."""

import bpy
import numpy as np
import sys
from pathlib import Path

mesh_name, folder = sys.argv[sys.argv.index("--") + 1 :]
mesh = bpy.data.objects[mesh_name]
arm = mesh.find_armature()
if arm is None:
    raise ValueError("Select a skinned mesh with an armature")
bones = list(arm.data.bones)
names = [b.name for b in bones]
idx = {n: i for i, n in enumerate(names)}
scale = bpy.context.scene.unit_settings.scale_length
P = np.array([tuple(arm.matrix_world @ b.head_local) for b in bones]) * scale
R = np.array(
    [
        np.array((arm.matrix_world @ b.matrix_local).to_quaternion().to_matrix())
        for b in bones
    ]
)
u, _, vt = np.linalg.svd(R.astype(float))
R = u @ vt
par = np.array([idx[b.parent.name] if b.parent else -1 for b in bones])
v = np.array([tuple(mesh.matrix_world @ p.co) for p in mesh.data.vertices]) * scale
groups = {g.index: idx[g.name] for g in mesh.vertex_groups if g.name in idx}
weights = [
    [
        (groups[g.group], g.weight)
        for g in p.groups
        if g.group in groups and g.weight > 0
    ]
    for p in mesh.data.vertices
]
width = max(map(len, weights))
if not width:
    raise ValueError("No matching skin weights")
I = np.zeros((len(v), width), int)
G = np.zeros_like(I, float)
for i, row in enumerate(weights):
    for j, (bone, weight) in enumerate(row):
        I[i, j], G[i, j] = bone, weight
G /= np.maximum(G.sum(1, keepdims=True), 1e-12)
mesh.data.calc_loop_triangles()
F = np.array([t.vertices[:] for t in mesh.data.loop_triangles])
out = Path(folder)
out.mkdir(parents=True, exist_ok=False)
np.savez(out / "skeleton.npz", names=names, P=P, R=R, par=par)
np.savez(out / "skin.npz", v=v, I=I, G=G, F=F)
