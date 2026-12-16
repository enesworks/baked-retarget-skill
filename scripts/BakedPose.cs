using System;
using System.IO;
using System.Collections.Generic;
using UnityEngine;

namespace SamuraiGame.Player
{
    // Precomputed rotations for Hero_Samurai only. Positions below the pelvis and
    // bind scales never change. Clip 0..7 = idle, jump, run, walk. 8/9 = draw/sheathe.
    public sealed class KettlePose
    {
        readonly Transform root, saya, wrist, blade;
        readonly Transform[] thigh, knee, foot;
        public readonly float Scale;
        readonly Transform[] bones;
        readonly bool[] upperBody;
        readonly Track[] tracks;
        public sealed class Track
        {
            public string name;
            public int count;
            public Vector3[] hips, mount, grip;
            public Quaternion[] rotation;
            public float Seconds => (count-1)/96f;
        }

        public Track this[int i] => tracks[i];

        public KettlePose(Transform model, Transform mount, Transform katana, byte[] bytes)
        {
            root=model;
            saya=mount;
            blade=katana;
            var lookup=new Dictionary<string,Transform>();
            foreach (var bone in root.GetComponentsInChildren<Transform>(true)) lookup[bone.name]=bone;
            using var br=new BinaryReader(new MemoryStream(bytes));
            string Name() => new string(br.ReadChars(br.ReadInt32()));
            Vector3 Point() => new Vector3(br.ReadSingle(),br.ReadSingle(),br.ReadSingle());
            Quaternion Rotation() => new Quaternion(br.ReadSingle(),br.ReadSingle(),br.ReadSingle(),br.ReadSingle());
            wrist=lookup["Right_Hand"];
            Scale=br.ReadSingle();
            bones=new Transform[br.ReadInt32()];
            for(int j=0;j<bones.Length;j++) bones[j]=lookup[Name()];
            tracks=new Track[br.ReadInt32()];
            for(int i=0;i<tracks.Length;i++)
            {
                var t=tracks[i]=new Track {name=Name(),count=br.ReadInt32()};
                t.hips=new Vector3[t.count];
                t.mount=new Vector3[t.count];
                t.grip=new Vector3[t.count];
                t.rotation=new Quaternion[t.count*(bones.Length+2)];
                int r=0;
                for(int f=0;f<t.count;f++)
                {
                    t.hips[f]=Point();
                    t.mount[f]=Point();
                    t.grip[f]=Point();
                    for(int j=0;j<bones.Length+2;j++)t.rotation[r++]=Rotation();
                }
            }
            if(br.BaseStream.Position!=br.BaseStream.Length)throw new InvalidDataException("Kettle pose data");
            thigh=new[]{lookup["Left_UpperLeg"],lookup["Right_UpperLeg"]};
            knee=new[]{lookup["Left_LowerLeg"],lookup["Right_LowerLeg"]};
            foot=new[]{lookup["Left_Foot"],lookup["Right_Foot"]};
            upperBody=Array.ConvertAll(bones, bone => bone.IsChildOf(lookup["Spine"]));
        }

        // `lift` raises the pelvis (m): the longer flight of a faster run (KettleMotion). A negative lift with
        // `planted` = 0 (left) or 1 (right) sinks the body over that foot: the knee bends, the sole stays put.
        public void Apply(int id,float phase,float weight,float ground,float lift=0f,int planted=-1,bool upperOnly=false)
        {
            if(weight<=0f)return;
            if(lift<0f&&planted>=0){Apply(id,phase,weight,ground);Sink(-lift*weight,planted);return;}
            var t=tracks[id];
            float s=Mathf.Clamp01(phase)*(t.count-1);
            int f=Mathf.Min((int)s,t.count-2);
            float u=s-f;
            var p=Vector3.Lerp(t.hips[f],t.hips[f+1],u);
            p.y+=ground+lift;
            // Keep the controller's world displacement. The previous animator's
            // vertical skin offset is already accounted for in ground.
            int k=f*(bones.Length+2),next=k+bones.Length+2;
            Quaternion Q(int i)=>Quaternion.Slerp(t.rotation[k+i],t.rotation[next+i],u);
            if(!upperOnly)
            {
                bones[0].position=Vector3.Lerp(bones[0].position,root.TransformPoint(p),weight);
                bones[0].rotation=Quaternion.Slerp(bones[0].rotation,root.rotation*Q(2),weight);
            }
            for(int j=1;j<bones.Length;j++)
                if(!upperOnly || upperBody[j])
                    bones[j].localRotation=Quaternion.Slerp(bones[j].localRotation,Q(j+2),weight);
            if(saya)
            {
                var pos=Vector3.Lerp(t.mount[f],t.mount[f+1],u);
                saya.position=Vector3.Lerp(saya.position,bones[0].position+bones[0].rotation*pos,weight);
                saya.localRotation=Quaternion.Slerp(saya.localRotation,Q(0),weight);
            }
            if(blade)
            {
                var socket=Vector3.Lerp(t.grip[f],t.grip[f+1],u);
                blade.SetPositionAndRotation(Vector3.Lerp(blade.position,wrist.position+wrist.rotation*socket,weight),
                    Quaternion.Slerp(blade.rotation,wrist.rotation*Q(1),weight));
            }
        }

        // Lower the pelvis by `depth` and bend the planted leg (two-bone IK, knee keeps its side) so the foot and its
        // rotation stay exactly where the pose put them.
        void Sink(float depth,int side)
        {
            var target=foot[side].position;var turn=foot[side].rotation;
            bones[0].position-=root.up*depth;
            Transform a=thigh[side],b=knee[side],c=foot[side];
            float la=Vector3.Distance(a.position,b.position),lb=Vector3.Distance(b.position,c.position);
            var to=target-a.position;
            float d=Mathf.Clamp(to.magnitude,1e-4f,la+lb-1e-4f);
            var dir=to.normalized;
            var bend=Vector3.ProjectOnPlane(b.position-a.position,dir);
            if(bend.sqrMagnitude<1e-8f)bend=Vector3.ProjectOnPlane(root.forward,dir);
            bend.Normalize();
            float cos=Mathf.Clamp((la*la+d*d-lb*lb)/(2f*la*d),-1f,1f);
            var kneeAt=a.position+(dir*cos+bend*Mathf.Sqrt(1f-cos*cos))*la;
            a.rotation=Quaternion.FromToRotation(b.position-a.position,kneeAt-a.position)*a.rotation;
            b.rotation=Quaternion.FromToRotation(c.position-b.position,target-b.position)*b.rotation;
            c.rotation=turn;
        }
    }
}
