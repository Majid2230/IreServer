using UnityEngine;

namespace Ire
{
    public sealed partial class BossArt
    {
        // Cache the local transforms before applying a stroke. Restore them
        // before sampling the locomotion, break or chapter pose next frame.
        readonly CombatStrokes strokes=new CombatStrokes();
        readonly Transform[] posed=new Transform[32];
        readonly Quaternion[] beforePose=new Quaternion[32];
        readonly Vector3[] beforeShift=new Vector3[32];
        // Pooling can replace a body without replacing the controller.
        // Bind the two visible contact points once per new hierarchy.
        Transform fittedBody;
        readonly int[] parentOf=new int[32];
        void BindContacts(){
            if(fittedBody==body)return;
            for(int j=0;j<joints.Length;j++){
                var child=joints[j];
                parentOf[j]=child==null||child.parent==body?-1:System.Array.IndexOf(joints,child.parent);
            }
            for(int side=-1;side<=1;side+=2)
                strokes.Bind(side,StrokeJoint(side),LocalStrokeTip(side),anchors,parentOf);
            fittedBody=body;
        }
        void RestorePose(){
            for(int j=0;j<posed.Length;j++){
                Transform node=posed[j];
                if(node==null)continue;
                node.localRotation=beforePose[j];
                node.localPosition=beforeShift[j];
                posed[j]=null;
            }
        }
        void SaveJoint(int slot,Transform node){
            if(posed[slot]!=null)return;
            posed[slot]=node;beforePose[slot]=node.localRotation;
            beforeShift[slot]=node.localPosition;
        }
        void AdjustJoint(int j,Vector3 angles){
            Transform node=joints[j];
            if(node==null)return;
            SaveJoint(j,node);
            node.localRotation*=Quaternion.Euler(angles);
        }
        void ApplyPose(){
            if(death>0 || (openTime>0&&!broken.Active&&groggyWeight<=0))return;
            int root=design==12&&queen?16:0;
            var pivot=joints[root];
            if(pivot==null)return;
            bool act=casting && !broken.Active && groggyWeight<=0 && transition<=0;
            var pose=CombatPose.Sample(design,chapter,queen,stepPose,plan.motion,casting,hand,
                casting?Mathf.Clamp01(timer/plan.warning):0,wind,strike,follow,0);
            ChapterPose(ref pose);
            AdjustJoint(root,pose.angles);
            pivot.localPosition+=pose.shift;
            AdjustJoint(pose.mask,pose.head);
            AdjustJoint(pose.port,pose.left);
            AdjustJoint(pose.starboard,pose.right);
            if(!act)return;
            BindContacts();
            strokes.Sample(design,queen,chapter,plan,hand,timer,Mathf.Max(.05f,body.lossyScale.z));
            if(passage.active)passage.Pose(strokes,plan,timer,body.lossyScale.z);
            for(int j=0;j<strokes.keys.Length;j++){
                var key=strokes.keys[j];
                if(key.weight<=0)continue;
                Transform node=joints[j];
                if(node==null)continue;
                SaveJoint(j,node);
                node.localRotation=Quaternion.Slerp(node.localRotation,Quaternion.Euler(key.angles),key.weight);
                if(j==root || key.offset.sqrMagnitude>0 || (plan.melee&&key.weight>0))
                    node.localPosition=Vector3.Lerp(node.localPosition,anchors[j]+key.offset,key.weight);
            }
            if(strokes.rotation!=0)pivot.localRotation=Quaternion.Euler(0,strokes.rotation,0)*pivot.localRotation;
        }
    }
}
