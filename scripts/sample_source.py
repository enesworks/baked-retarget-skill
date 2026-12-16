import bpy, sys, os, json, math
from mathutils import Vector
file=sys.argv[-1]
os.chdir(os.path.dirname(file))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=file)
scene=bpy.context.scene
arm=bpy.data.objects['Armature']
print('geo',[(o.name,o.parent_bone,len(o.data.vertices)) for o in scene.objects if o.type=='MESH'])
joints=[n.name for n in arm.pose.bones if 'Shield' not in n.name and '_Pole' not in n.name and '_Control' not in n.name]
def pose(rest=False):
    return [(arm.matrix_world @ (arm.data.bones[n].matrix_local if rest else arm.pose.bones[n].matrix)) for n in joints]
def frame(ms):
    return [[round(x,7) for x in list(m.translation)+list(m.to_quaternion())] for m in ms]
data=dict(names=joints,fps=scene.render.fps,rest=frame(pose(True)),clips={})
for action in bpy.data.actions:
    name=action.name.split('|')[-1]
    if name[0] in '1234' and not name.startswith(('10','11','12','13')) or name in data['clips']:continue
    anim=arm.animation_data
    anim.action=action
    anim.action_slot=action.slots[0]
    start,end=map(int,action.frame_range)
    frames=[]
    for sample in range((end-start)*4+1):
        scene.frame_set(start+sample//4,subframe=(sample%4)/4)
        frames.append(frame(pose()))
    data['clips'][name]=frames
    def pos(j,t=0):return Vector(frames[t][joints.index(j)][:3])
    print(name,len(frames),'Core',tuple(round(x,2) for x in pos('Core')),'end',tuple(round(x,2) for x in pos('Core',-1)), 'swordDist',*(round((pos('R_Arm_D',i)-pos('Sword',i)).length,2) for i in (0,len(frames)//2,-1)))
with open("original.json","w") as f:json.dump(data,f,separators=(',',':'))
