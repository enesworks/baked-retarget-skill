"""Retarget Zluh's kettle_samurai 24 Hz FBX onto this project's bind skeleton.
Called from the directory containing original.json and rest.tsv. Only bone
rotations and the pelvis trajectory change. Coordinates are Unity metres.
"""
import numpy as np, json, struct, os
from scipy.spatial.transform import Rotation as Rot
from scipy.ndimage import gaussian_filter1d as smooth
src=json.load(open('original.json'))
joints=src['names']
# Unity right/up/forward in FBX imported via Blender
basis=np.array([[-1.,0,0],[0,0,1],[0,-1,0]])
rest={l[0]:np.array(l[1:8],float) for l in map(str.split,open("rest.tsv")) if len(l)==9}
def pos(b):return rest[b][:3]
def rot(b):return Rot.from_quat(rest[b][3:])
def norm(x):return np.linalg.norm(x,axis=-1)
def unit(x):return x/np.maximum(norm(x)[...,None],1e-9)
def dot(x,y):return np.sum(x*y,axis=-1)
def tri(x,y):
 x=unit(x);z=unit(np.cross(x,y))
 return Rot.from_matrix(np.stack([x,np.cross(z,x),z],axis=-1))
def arc(a,b):
 a,b=unit(a),unit(b)
 return Rot.from_rotvec(unit(np.cross(a,b))*np.arccos(dot(a,b).clip(-1,1))[...,None])
def mix(a,b,t):return a*Rot.from_rotvec((a.inv()*b).as_rotvec()*np.asarray(t)[...,None])
def vdeg(a,b):return np.rad2deg(np.arccos(dot(unit(a),unit(b)).clip(-1,1)))
def trans(data):return data[:,:,:3]@basis.T
def orient(a,b):
 q=a[:,joints.index(b),3:]
 return Rot.from_matrix(basis@Rot.from_quat(q[:,[1,2,3,0]]).as_matrix()@basis.T)
br=np.array(src["rest"])[None]
restpts=trans(br)[0]
def op(b):return restpts[joints.index(b)]
def eased(u):
 z=np.clip(u,0,1);return z*z*(3-2*z)
hand=rot("Right_Hand")
socket=Rot.from_quat([-.34792235,-.6372036,-.56985164,.38495564])
axis=(hand*socket).apply([0,1,0])
offset=hand.apply([-.012597867,.067993277,-.031913954])+.034*axis
saya=rot("Hips")*Rot.from_quat([.6815531,.32689732,.5391568,-.3713939])
sp=rot('Hips').apply([-.12919471,.03289484,-.17552126])
tip=np.array([.00117885,-.077,-.0135])
dns=['5Idle','6Idle_sword','7Jump','8Jump_sword','9Rurring','10Rurring_sword','12Walking','13Walking_Sword','11Sword_On','11Sword_Off']
g=np.load('geometry.npz')
def ring(v,j):
 v=v[np.argsort(v[:,1])]
 return np.split(v,np.where(np.diff(v[:,1])>.048)[0]+1)[j].mean(0)
rings=[ring(g['Cube.038'],j) for j in (0,1,2,3,4,5,6,7)]
guard0=ring(g['Cube.037'],0)
point0=ring(g['Cube.037'],-1)
tail=g['Saya'][g['Saya'][:,1]>.769]
sayaEnd=(tail.min(0)+tail.max(0))*.5
print('Target saya end',sayaEnd)
out=open('Kettle.bytes','wb')
def number(i):out.write(struct.pack('<i',i))
def string(s):number(len(s));out.write(s.encode())
fit=np.load("grip.npz")
frames={};report={}
sides=[("Left_","L_",-1),("Right_","R_",1)]
for key in dns:
 a=np.array(src['clips'][key]);N=len(a);phase=np.linspace(0,1,N);duration=(N-1)/96
 jump='Jump' in key;run='Rurr' in key;walk='Walk' in key; idle='Idle' in key; draw=key.startswith('11')
 equipped='sword' in key.lower() and not draw
 loop=not(jump or draw)
 mode='wrap' if loop else 'nearest'
 raw=trans(a)
 def p(b):return raw[:,joints.index(b)]
 def d(b):return orient(a,b)*orient(br,b).inv()
 def cyc(v):
  if not loop:return v
  q=v.copy()
  diff=v[-1]-v[0]
  q-=np.reshape((eased((phase-.84)/.16)-eased((.16-phase)/.16))*.5,(N,)+(1,)*(v.ndim-1))*diff
  return q
 def loc(t,par=None):return (rot(par).inv() if par else Rot.identity())*t
 M={};P={};parents={}
 def put(b,par,r):
  M[b]=r;parents[b]=par
  if par:P[b]=P[par]+M[par].apply(pos(b)-pos(par))
 h=p('Core')-op('Core')
 P['Hips']=pos("Hips")+h*.297
 # Align pelvis with the moving thigh line, preserve the model's torso twist.
 put('Hips',None,d("Core"))
 put('Spine','Hips',d("Belly"))
 put('Chest','Spine',mix(d("Belly"),d('Cheast'),.58))
 put('UpperChest','Chest',d("Cheast"))
 put('Neck','UpperChest',d('Nesk'))
 put('Neck_Twist_A','Neck',mix(d('Nesk'),d('Head'),.5))
 put('Head','Neck',d('Head'))
 blade=unit(p("Sword_end")-p("Sword"))
 for side,pre,sign in sides:
  b=lambda s:side+s
  def f(s):return p(pre+s)
  def rb(s):return pos(b(s))
  arm,elb,wri=[b(s) for s in ('UpperArm','LowerArm','Hand')]
  put(b('Shoulder'),'UpperChest',d(pre+"Arm_A"))
  u=f("Arm_C")-f("Arm_B");v=f("Arm_D")-f("Arm_C")
  # Local hinge plane from motion, not the source's A-pose roll.
  k=b("MiddleProximal");index=b("IndexProximal")
  palm=f("Fingers_A")-f("Arm_D");across=f("Sign_Finger_A")-f("Fingers_A")
  ht=pos(k)-pos(wri);kt=pos(index)-pos(b('PinkyProximal'))
  twist=tri(palm,across)*tri(ht,kt).inv()
  if sign==1:
   # Match the actual blade axis. Avoid adding radial wrist bend.
   twist=tri(blade,palm)*tri(axis,ht).inv()
  ua=pos(elb)-pos(arm);va=pos(wri)-pos(elb)
  hinge=unit(np.cross(u,v))
  if sign>0:hinge=-hinge
  # in a T pose, bending a forearm forward turns about -Y on the right
  upper=tri(u,hinge)*tri(ua,[0,1,0]).inv()
  rel=arc(twist.apply(va),v)*twist
  lower=mix(arc(upper.apply(va),v)*upper,rel,.70)
  put(arm,b('Shoulder'),upper);put(elb,arm,lower);put(wri,elb,twist)
  # Hero has separate middle/ring/little fingers. Fan out the grouped source curl.
  for digit in ['Index','Middle','Ring','Pinky','Thumb']:
   last=wri
   for j,seg in enumerate(['Proximal','Intermediate','Distal']):
    bn=b(digit+seg)
    flex=([24,28,16] if digit!='Thumb' else [9,16,12])[j]
    if digit=='Thumb':
     bend=[0,0,-sign*flex*.017453]
    else:
     bend=[0,0,-sign*(flex+['Index','Middle','Ring','Pinky'].index(digit)*2)*.017453]
    put(bn,last,M[last]*Rot.from_rotvec(bend))
    last=bn
  thigh,calf,ankle,toes=[b(s) for s in ('UpperLeg','LowerLeg','Foot','Toes')]
  hip=f("Leg_B");knee=.5*(f("Leg_C")+f("Leg_D"));foot=f("Leg_E")
  # The source has two joints at each knee. Aim the human knee between them.
  footRot=d(pre+'Leg_E')
  for name,parent,direction,child,ref in [(thigh,'Hips',knee-hip,calf,M['Hips']),(calf,thigh,foot-knee,ankle,footRot)]:
   put(name,parent,tri(direction,ref.apply([sign,0,0]))*tri(pos(child)-pos(name),[sign,0,0]).inv())
  put(ankle,calf,footRot)
  put(toes,ankle,d(pre+"Leg_Fingers"))
 # Measure both end rings in the source mesh. The attachment joint is
 # several centimetres behind the visible mouth, not at its centre.
 factor=pos('Hips')[1]/op('Core')[1]
 def world(b,v):
  return P['Hips']+(p(b)-p('Core')+orient(a,b).apply(basis@v))*factor
 mouth=world('Nozny',rings[0])
 ferrule=world('Nozny',rings[-1])
 scDir=unit(ferrule-mouth)
 scQ=tri(scDir,world('Nozny',rings[4])-(mouth+ferrule)/2)*tri(sayaEnd,[0,0,1]).inv()
 originalMouth=mouth-P['Hips']
 # Nozny is a child of Belly, not Core. Use the hero's own belt line and
 # transfer the joint motion in Belly space. No bone lengths or scales change.
 restOffset=op('Nozny')-op('Belly')
 belt=np.array([-.244,.008,.134])
 delta=P['Spine']-P['Hips']-(p('Belly')-p('Core'))*factor+M['Spine'].apply(belt-restOffset*factor)
 if draw:
  # Blend out the belt fitting only as the source moves away from the waist.
  deviation=norm(p('Nozny')-p('Belly')-M['Spine'].apply(restOffset))*factor
  delta*=1-.85*eased((deviation-.070)/.159)[:,None]
 mouth+=delta;ferrule+=delta
 uniform=1.
 gripIn=tip*uniform
 # Align the end of the actual source mesh, rather than its control bone.
 guard=world('Sword',guard0); blade=unit(world('Sword',point0)-guard)
 handDir=p('R_Fingers_A')-p('R_Arm_D')
 freeQ=tri(blade,handDir)*tri([0,1,0],(hand*socket).inv().apply(pos('Right_MiddleProximal')-pos('Right_Hand'))).inv()
 freeGrip=guard-blade*.077
 if draw:
  on=key.endswith('_On')
  depth=dot(mouth-delta-guard,scDir)
  t=(np.arange(N)-88 if on else 199-np.arange(N))
  rail=eased((14-t)/14)
  # Honour the curved target blade's original seated offset.
  slide=np.clip(depth/(.722 if on else .652),0,1)
  slide=np.maximum(slide,eased((t+8)/8))
  slide=np.where(t<-58,0,slide) if on else slide
  slide=slide*eased((N-1-np.arange(N))/6) if not on else slide
  # Extra reach only at the point of contact, translating both objects together.
  travel=(.042 if on else .075)*smooth(slide,2)*eased((30-t)/24)
  mouth+=scDir*travel[:,None];ferrule+=scDir*travel[:,None]
  railPos=mouth+scQ.apply(gripIn)-scDir*(slide*.69286)[:,None]
  # Keep the guide aligned while the blade is inside. Match roll to the
  # moving wrist continuously after clearance.
  bladeQ=mix(freeQ,scQ,rail)
  want=railPos*rail[:,None]+freeGrip*(1-rail[:,None])
 elif equipped:
  rail=np.zeros(N);bladeQ=freeQ;want=freeGrip
 else:
  rail=np.ones(N);bladeQ=scQ;want=mouth+scQ.apply(gripIn)
 anchorOffset=mouth-P['Hips']
 for side,pre,sign in sides:
  b=lambda s:side+s
  arm,elb,wri=[b(s) for s in ('UpperArm','LowerArm','Hand')]
  A=P[arm];B=P[elb];C=P[wri]
  def ik(goal,direction):
   span=goal-A; z=unit(span)
   u=norm(B-A);v=norm(C-B)
   length=np.clip(norm(span),abs(u-v)+.001,u+v-.001)
   t=(u*u+length**2-v*v)/(2*length)
   pole=unit(direction-z*dot(direction,z)[:,None])
   mid=A+z*t[:,None]+pole*np.sqrt(np.maximum(0,u*u-t*t))[:,None]
   end=A+z*length[:,None]
   return mid,end
  local=pos(b('MiddleProximal'))-pos(wri)
  first=pos(b('IndexProximal'))-pos(b('PinkyProximal'))
  if sign==1:
   goalAxis=bladeQ.apply([0,1,.071])
   pivot=fit[side+'pivot']
   offsetLocal=np.array([0,-.017,-.0012])
   target=want+bladeQ.apply(offsetLocal)
   guide=tri(goalAxis,handDir)*tri(fit[side+'axis'],local).inv()
   shift=pivot
  else:
   target=mouth+scQ.apply([.007,.076,-.009])
   goalAxis=-scQ.apply([-.06,1,.105])
   guide=tri(goalAxis,p('L_Fingers_A')-p('L_Arm_D'))*tri(fit[side+'axis'],local).inv()
   shift=fit[side+'pivot']
  def solve(guide):
   goal=target-guide.apply(shift)
   if draw and sign>0:goal=goal*rail[:,None]+C*(1-rail[:,None])
   pole=B-A
   mid,end=ik(goal,pole)
   return mid,end
  if sign>0 and equipped:
   mid,end=B,C
   if run:
    # Leave space for the extra height of the hero's hair.
    mid,end=ik(C+np.array([.056,.033,.008]),B-A)
  else:mid,end=solve(guide)
  for repeat in range(3):
   tdir=guide.apply(local)
   bend=vdeg(tdir,end-mid)
   better=tri(goalAxis,end-mid)*tri(fit[side+"axis"],local).inv()
   guide=mix(guide,better,.36)
   if not equipped or sign<0:
    goal=target-guide.apply(shift)
    if draw and sign>0:goal=goal*rail[:,None]+C*(1-rail[:,None])
    clav=P[b('Shoulder')]
    # Only rotate a clavicle when the source reaches beyond the human arm.
    cap=norm(B-A)+norm(C-B)-.002
    for _ in range(8):
     err=np.maximum(0,norm(goal-A)-cap)
     delta=arc(A-clav,A-clav+unit(goal-A)*err[:,None])
     moved=clav+delta.apply(A-clav)
     M[b('Shoulder')]=delta*M[b('Shoulder')]
     B=B+moved-A;C=C+moved-A;A=moved
    P[arm]=A
   if not (sign>0 and equipped):mid,end=solve(guide)
  # Where the wrist must meet a moving prop, use the elbow's remaining
  # freedom to keep the palm in the plane of the forearm.
  if draw or sign<0:
   z=unit(end-A); centre=A+z*dot(mid-A,z)[:,None]
   r=mid-centre; sideDir=np.cross(z,r)
   scores=[];candidates=[]
   for angle in np.linspace(-.99,.99,41):
    candidate=centre+r*np.cos(angle)+sideDir*np.sin(angle)
    diff=vdeg(guide.apply(local),end-candidate)
    scores.append(np.maximum(0,diff-26.)**2+angle**2*104)
    candidates.append(angle)
   a1=smooth(np.array(candidates)[np.argmin(scores,axis=0)],2.6,mode=mode)
   mid=centre+r*np.cos(a1[:,None])+sideDir*np.sin(a1[:,None])
   if draw and sign>0:
    a0=guide.apply(local)
    excess=np.clip(1-32/np.maximum(.1,vdeg(end-mid,a0)),0,.75)*eased(t/7)
    end=mid+mix(Rot.identity(),arc(end-mid,a0),excess).apply(end-mid)
  if key=='11Sword_Off' and sign==1:
   # The human left palm projects further than the source. Keep the sweep
   # clear of its outer surface before the guided portion takes over.
   pull=eased((phase-.604)/.072)*eased((.796-phase)/.073)
   mid,end=ik(end+pull[:,None]*np.array([.108,0,0]),mid-A)
  M[arm]=arc(B-A,mid-A)*M[arm]
  M[elb]=arc(C-B,end-mid)*M[elb]
  P[elb]=mid;P[wri]=end
  change=guide*M[wri].inv()
  M[wri]=guide
  for n in M:
   if n.startswith(side) and n.endswith(('Proximal','Intermediate','Distal')):M[n]=guide*Rot.from_matrix(fit[n])
  if sign==1:
   actual=end+guide.apply(shift)-bladeQ.apply(offsetLocal)
   held=actual
   print('  reach mm',np.round((norm(actual-held)*1000).max(),1),'hand angle',round(vdeg(guide.apply(local),end-mid).max(),1),'arm max',np.round(norm(end-C).max(),3))
 # Skinning floor fit. Calibrate the horizontal stride against the projected support foot.
 def sole(side):
  f=side+'Foot';t=side+'Toes'
  heel=P[f]+M[f].apply([0,-.108,-.05])
  toe=P[t]+M[t].apply([0,-.018,.051])
  return np.minimum(heel[:,1],toe[:,1]),toe
 plant=np.stack([sole(s)[0] for s,_,_ in sides])
 air=np.minimum(*[np.minimum(p(s+'Leg_E')[:,1]-.34,p(s+'Leg_Fingers')[:,1]-.03) for _,s,_ in sides])*.297
 if run:air=smooth(np.clip(air,0,.155),1.6,mode='wrap')
 else:air=np.zeros(N)
 h0=P['Hips'][:,1]
 if not jump:
  ground=smooth(h0-plant.min(axis=0)+air,1.5,mode=mode)
 else:
  ground=h0-np.linspace(plant.min(axis=0)[0],plant.min(axis=0)[-1],N)
 P['Hips'][:,1]=ground
 # Match loaded foot travel to game speed. k2_sample is a Unity skin pass
 # before contact correction. Use two-support intervals on walking clips.
 if os.path.isfile('k2_sample.csv'):
  samples=np.loadtxt('k2_sample.csv',delimiter=',')
  rows=samples[samples[:,0]==dns.index(key)]
  prev=rows[:,4:].reshape(N,-1,3)
  floor=rows[:,2:4]
  if walk or run:
   speed=3.54 if run else .805
   targets=[];ca=np.arange(N)
   for j,(side,pre,sign) in enumerate(sides):
    F,K,H=[prev[:,q+2*j] for q in (8,13,12)]
    toe=prev[:,9+2*j]
    centre=([20,61] if run else [45,125])[j]
    dt=((ca-centre+(N-1)//2)%(N-1)-(N-1)//2)
    taper=eased((18-abs(dt))/10 if run else (52-abs(dt))/14)
    if run:taper*=eased((.13-floor[:,j])/.085)
    dst=F.copy()
    delta=toe[centre]-toe;delta[:,2]-=speed*dt/96
    dst[:,[0,2]]+=delta[:,[0,2]]*taper[:,None]
    desired=smooth(np.maximum(0,floor[:,j]),2,mode='wrap')
    desired*=1-eased((.034-desired)/.025)
    if walk:desired*=1-taper
    else:desired*=1-eased((10-abs(dt))/4)
    dst[:,1]+=desired-floor[:,j]
    targets.append((dst,H,K,F))
   drop=np.zeros(N)
   for dst,H,K,F in targets:
    reach=norm(H-K)+norm(K-F)-.001
    xz=norm((dst-H)[:,[0,2]])
    margin=np.sqrt(np.maximum(0,reach**2-xz**2))
    drop=np.maximum(drop,H[:,1]-dst[:,1]-margin)
   # avoid a hard snap at leg extension
   from scipy.ndimage import maximum_filter1d
   drop=smooth(maximum_filter1d(drop,5,mode='wrap'),2,mode='wrap')
   P['Hips'][:,1]-=drop
   for j,(dst,H,K,F) in enumerate(targets):
    side=sides[j][0];up=side+'UpperLeg';low=side+'LowerLeg'
    u=K-H;v=F-K
    hip=H.copy();hip[:,1]-=drop
    vec=dst-hip
    ll=np.minimum(norm(vec),norm(u)+norm(v)-.0001)
    z=unit(vec)
    along=(norm(u)**2-norm(v)**2+ll**2)/(2*ll)
    pole=unit(u-z*dot(u,z)[:,None])
    swing=z*along[:,None]+pole*np.sqrt(np.maximum(0,norm(u)**2-along**2))[:,None]
    M[up]=arc(u,swing)*M[up]
    M[low]=arc(v,z*ll[:,None]-swing)*M[low]
  elif not jump:P['Hips'][:,1]-=floor.min(axis=1)
  else:P['Hips'][:,1]-=np.minimum(floor.min(axis=1),0)
 if os.path.isfile('post.csv') and not jump:
  sample=np.loadtxt('post.csv',delimiter=',')
  bottom=sample[sample[:,0]==dns.index(key),2:4].min(axis=1)
  P['Hips'][:,1]-=np.where(bottom<.008,bottom,0)
 # Export parent-local quaternions. The root stores its rotation in character space.
 quats=[]
 for bn in M:
  par=parents[bn]
  q=M[bn]*rot(bn)
  if par:q=(M[par]*rot(par)).inv()*q
  if loop:q=q*Rot.from_rotvec((q[-1].inv()*q[0]).as_rotvec()[None]*(eased((phase-.85)/.15))[:,None])
  quats.append(q.as_quat())
 # Preserve the actual authored sword heading when the palm has to ease off.
 rel=(M['Hips']*rot('Hips')).inv()
 sayaPos=rel.apply(anchorOffset)
 sayaRot=(rel*scQ).as_quat()
 wristWorld=M['Right_Hand']*hand
 bladeRel=(wristWorld.inv()*bladeQ).as_quat()
 gripRel=wristWorld.inv().apply(held-P['Right_Hand'])
 frameData=np.column_stack([cyc(P['Hips']),sayaPos,gripRel,sayaRot,bladeRel]+quats)
 if loop:frameData[-1]=frameData[0]
 frames[key]=frameData.astype('<f4')
 report[key]=dict(original=originalMouth,mouth=anchorOffset,ferrule=anchorOffset+ferrule-mouth,sword=blade,hips=p('Core'),chest=p('Cheast'),head=p('Head'),leftHand=p('L_Arm_D'),rightHand=p('R_Arm_D'),leftFoot=p('L_Leg_E'),rightFoot=p('R_Leg_E'),air=air)
print('SCALE',uniform,'L',norm(sayaEnd)*uniform)
out.write(struct.pack('<f',uniform))
number(len(M))
for bn in M:string(bn)
number(len(frames))
for key,arr in frames.items():
 string(key);number(len(arr));out.write(arr.tobytes())
out.close()
np.savez('raw.npz',**{k+'_'+n:v for k,row in report.items() for n,v in row.items()})
