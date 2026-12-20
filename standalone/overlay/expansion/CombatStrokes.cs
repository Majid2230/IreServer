using UnityEngine;
using Motion=Ire.StrikePlan.Motion;

namespace Ire
{
    // Local-space animation sampled from the actual damage clock. The neck,
    // shoulders and tips have different release times. A locked contact never
    // retargets a hand between the end of the windup and the impact frame.
    public sealed class CombatStrokes
    {
        public struct Key {
            public float weight;
            public Vector3 angles,offset;
        }
        public readonly Key[] keys=new Key[32];
        // Both strikes use the same clock as the socket collision tests.
        float load,hit,settle,coil,rebound,throwArm,body,lead,across,spring,drop,fan,clutch,spin,advance,phase;
        float u,post,bias,reach,ring,roll;
        int beat;
        public int Lead {get{return (int)lead;}}
        static Vector3 V(float x,float y,float z){return new Vector3(x,y,z);}
        static float S(float v){v=Mathf.Clamp01(v);return v*v*(3-2*v);}
        // Absolute local rotations replace the ordinary gait only while each
        // key has weight. Blending a second set of opposed Euler rotations
        // into the walking bones can otherwise cancel a strike completely.
        void KeyAt(int j,float x,float y,float z){
            keys[j].weight=body;
            keys[j].angles=V(x,y,z);
        }
        void Shift(int j,float x,float y,float z){ keys[j].offset=V(x,y,z); }
        float Side(int s){return lead==s||fan>0||clutch>0||spin!=0?1f:.34f;}
        // Fit the target only on the contact keyframe. Solving against the
        // shoulder of every intermediate pose can flip the joint pole when
        // a long weapon is drawn back past the elbow. Approach and recover
        // from fixed keys on either side instead, preserving wrist roll.
        readonly Key[] contactKeys=new Key[32];
        static Vector3 Blend(Vector3 from,Vector3 to,float t){
            Quaternion a=Euler(from),b=Euler(to);
            if(Quaternion.Dot(a,b)<0)b=new Quaternion(-b.x,-b.y,-b.z,-b.w);
            return Directions(Unit(new Quaternion(a.x+(b.x-a.x)*t,a.y+(b.y-a.y)*t,a.z+(b.z-a.z)*t,a.w+(b.w-a.w)*t)));
        }
        // Normalised times at which the weight starts to leave the rear foot,
        // and the body has caught up after impact. Massive bodies hang on a
        // raised limb, hunters break their stance earlier and recover faster.
        static readonly float[] gather={
            .46f,.61f,.53f,.39f,.57f, .48f,.62f,.55f,.47f,.42f,
            .58f,.43f,.64f,.49f,.56f, .44f,.59f,.63f,
            .42f,.48f,.61f,.54f,.47f,.45f,.52f,.64f,.48f,.51f,.39f,.58f,.46f
        };
        static readonly float[] catchStep={
            .55f,.77f,.69f,.53f,.74f, .57f,.79f,.65f,.65f,.54f,
            .64f,.52f,.72f,.63f,.71f, .51f,.73f,.59f,
            .55f,.52f,.72f,.62f,.59f,.53f,.61f,.79f,.64f,.68f,.49f,.57f,.62f
        };
        public void Sample(int id,bool queen,int chapter,StrikePlan p,int hand,float time,float scale){
            int rig=id==12&&queen?30:id;
            float a=Mathf.Clamp01(time/Mathf.Max(.01f,p.warning));
            float b=Mathf.Clamp01((time-p.warning)/Mathf.Max(.01f,p.recovery));
            float release=Mathf.Clamp(gather[rig]+p.windup-.026f*Mathf.Min(p.beat,2),.34f,.72f);
            // The contact solver uses the actual bone lengths. Choose the
            // held poses independently of the frame rate or the last sample.
            Calibrated(id,queen,chapter,p,hand,time,scale,release,catchStep[rig]);
            if(time<=0 || b>=1){
                if(p.Twin)Rebound(rig,p,hand,a,b);
                return;
            }
            // The turn lives above the pelvis. Never freeze it on one of the
            // intermediate IK keys or let it turn a solved hit away from aim.
            if(spin!=0)rotation=spin*360*S((a-.24f)/.76f);
            if(time==p.warning && p.melee)return;
            Choreograph(rig,p,a,b,release);
            if(p.Twin)Rebound(rig,p,hand,a,b);
        }
        // One continuous change of stance between the two strikes. The
        // shoulder carries past the first contact and leads the return.
        // At either contact, the calibrated weapon pose has full control.
        void Between(int j,float mix,float x,float y,float z){
            if(mix<=0f)return;
            float old=keys[j].weight*(1f-mix);
            float weight=old+mix;
            var pose=V(x,y,z);
            keys[j].angles=old<=0f?pose:Blend(keys[j].angles,pose,mix/weight);
            keys[j].offset*=old/weight;
            keys[j].weight=weight;
        }
        void Rebound(int rig,StrikePlan p,int hand,float a,float b){
            // The endpoints coincide even if a slow frame skips the last
            // recovery sample. The return coasts into the next draw.
            float mix=p.Link?S(b):1-S(a/.77f);
            if(mix<=0f)return;
            float s=hand<0?-1:1;
            int root=rig==30?16:0;
            switch(rig){
            case 10: // Ophir catches the hilt across his chest.
                Between(root,mix,13,-29*s,8*s);Between(1,mix,-6,21*s,0);
                Between(6,mix,-31,16,-9);Between(14,mix,-24,-21,9);break;
            case 11: // The Comet lands on its forefeet, chin low.
                Between(root,mix,22,8*s,-7*s);Between(1,mix,-19,-12*s,0);
                Between(2,mix,12,0,6*s);Between(5,mix,26,0,0);Between(8,mix,26,0,0);break;
            case 12: // Crown checks the shield and coils for a backhand.
                Between(root,mix,12,26*s,-11*s);Between(1,mix,-8,-16*s,0);
                Between(2,mix,-29,23,-11);Between(4,mix,-21,-19,9);break;
            case 30: // Veil twists both hands inward on the return.
                Between(root,mix,-7,-31*s,12*s);Between(17,mix,16,0,0);
                Between(18,mix,-32,23,-18);Between(20,mix,-32,-23,18);break;
            case 13: // The outer orbits trail the pivot.
                Between(root,mix,11,19*s,-10*s);Between(1,mix,-17,15*s,0);
                for(int i=0;i<3;i++)Between(17+i*2,mix,9*i,(-42+14*i)*s,7*i);break;
            case 14: // Opposing upper and lower arms pass the halo.
                Between(root,mix,6,-26*s,9*s);Between(3,mix,12,0,34);Between(4,mix,-14,0,-34);
                for(int i=0;i<6;i++)Between(5+3*i,mix,-27+(i/2)*15,18*(i%2==0?1:-1),s*(14-10*(i/2)));break;
            }
        }
        // A shoulder leads a wrist on the way in. On the way out a shoulder
        // brakes first, with the distal links following through. All links
        // converge at the same two keys with zero end velocity.
        static float Curve(float t,float bias){
            return S(t+t*(1-t)*bias);
        }
        void Calibrated(int id,bool queen,int chapter,StrikePlan p,int hand,float time,float scale,float release,float recover){
            if(!p.melee||bind==null||p.count==0){
                Stroke(id,queen,chapter,p,hand,time,scale);
                return;
            }
            float from=p.warning*release;
            float to=p.warning+p.recovery*recover;
            if(time<=from||time>=to){
                Stroke(id,queen,chapter,p,hand,time,scale);
                return;
            }
            Stroke(id,queen,chapter,p,hand,p.warning,scale);
            if(time==p.warning)return;
            System.Array.Copy(keys,contactKeys,keys.Length);
            bool approach=time<p.warning;
            float t=approach?(time-from)/(p.warning-from):(to-time)/(to-p.warning);
            Stroke(id,queen,chapter,p,hand,approach?from:to,scale);
            Limb l=limbs[0],r=limbs[1];
            int root=queen?16:0;
            for(int i=0;i<keys.Length;i++){
                if(keys[i].weight==0)continue;
                float order=i==root?.48f:i==l.end||i==r.end?-.43f:
                    i==l.elbow||i==r.elbow?-.13f:i==l.shoulder||i==r.shoulder?.23f:.04f;
                float weight=Curve(t,approach?order:-order);
                keys[i].weight+=weight*(contactKeys[i].weight-keys[i].weight);
                keys[i].angles=Blend(keys[i].angles,contactKeys[i].angles,weight);
                keys[i].offset=Vector3.Lerp(keys[i].offset,contactKeys[i].offset,weight);
            }
        }
        // Rotate in the local frame, including through a vertical arm. Adding
        // raw Euler values after the contact blend can flip an elbow there.
        void Bend(int joint,float x,float y,float z){
            if(keys[joint].weight<=0)return;
            keys[joint].angles=Directions(Euler(keys[joint].angles)*Euler(V(x,y,z)));
        }
        static float ArcKey(float t,float apex,float end){
            return t<apex?S(t/apex):1-S((t-apex)/(end-apex));
        }
        // Four overlapping keys: gather, transfer, lash, settle. Secondary
        // chains keep moving during the held tell. A physical strike has no
        // additive offset at impact. A cast holds its release pose instead.
        void Choreograph(int id,StrikePlan p,float a,float b,float release){
            int root=id==30?16:0;
            float d=lead, side=beat%2==0?d:-d;
            float pull=ArcKey(a,release,.95f);
            float step=ArcKey(a,release+(1-release)*.43f,1);
            float whip=ArcKey(a,release+(1-release)*.69f,1);
            float carry=ArcKey(b,.32f,.95f);
            float offer=p.melee?0:S((a-release)/(1-release))*(1-S(b/.78f));
            float open=step+.72f*offer, snap=whip+.85f*offer;
            float curl=pull-.76f*carry;
            float cross=d*(pull-.64f*open-.94f*carry);
            float wave=(a+b*.60f)*6.2831853f;
            float echo=pull+.52f*offer+carry;
            float bank=d*(open-.72f*carry);
            float recoil=carry-.53f*snap;
            float x=0,y=0,z=0,pitch=0,yaw=0,lean=0;
            // Mirror the windup with the leading side and make each kind of
            // attack readable from above, before its effect is visible.
            switch(p.motion){
            case Motion.Snap: pitch=-17*pull+19*snap;z=.15f*snap;break;
            case Motion.Ram: pitch=21*curl;y=-.15f*pull;z=.14f*open;break;
            case Motion.Rush: pitch=13*open;lean=9*cross;z=-.17f*pull;break;
            case Motion.Thrust: yaw=26*cross;z=.12f*open;x=-.09f*bank;break;
            case Motion.Lunge: y=-.13f*curl;pitch=16*snap;z=.13f*open;break;
            case Motion.Hammer: pitch=-30*pull+19*carry;y=.10f*pull;break;
            case Motion.Stomp: lean=-18*cross;y=.25f*pull-.11f*carry;break;
            case Motion.Pound: pitch=-13*pull+23*carry;y=.16f*step-.13f*carry;break;
            case Motion.Overarm: yaw=24*cross;pitch=-23*pull;lean=13*bank;break;
            case Motion.Hook: x=-.13f*bank;lean=-18*bank;y=-.11f*pull;break;
            case Motion.Reap: yaw=37*cross;pitch=15*curl;break;
            case Motion.Backhand: yaw=-34*cross;lean=-17*bank;break;
            case Motion.Swing: yaw=34*cross;lean=-13*cross;break;
            case Motion.Sweep: yaw=28*cross;y=-.14f*pull;lean=14*bank;break;
            case Motion.Left:case Motion.Right: yaw=17*cross;x=.08f*bank;break;
            case Motion.Roll: lean=52*bank;y=-.12f*pull;break;
            case Motion.Vault: pitch=-23*pull+26*open;y=.47f*step;break;
            case Motion.Pounce: pitch=18*pull-12*open;y=-.16f*pull+.29f*step;break;
            case Motion.Dive: pitch=28*open;y=.39f*pull-.14f*carry;break;
            case Motion.Skim: lean=31*cross;x=.23f*bank;break;
            case Motion.Scuttle: x=-.21f*cross;y=-.11f*pull;break;
            case Motion.Sink: y=-.37f*pull;pitch=21*curl;break;
            case Motion.Fold: y=-.20f*pull;pitch=32*curl;break;
            case Motion.Brace: y=-.11f*pull;pitch=12*pull;z=-.12f*pull;break;
            case Motion.Coil: yaw=39*cross;y=-.13f*pull;break;
            case Motion.Shiver: lean=11*echo*Mathf.Sin(4*wave);break;
            case Motion.Reel: pitch=-21*open;z=.13f*pull-.14f*offer;break;
            case Motion.Drawback: yaw=-31*cross;z=-.21f*pull;break;
            case Motion.Lift: y=.21f*open;pitch=-21*open;break;
            case Motion.Scoop: pitch=24*curl-22*open;y=-.14f*pull;break;
            case Motion.Rise: pitch=-16*open;y=-.19f*pull+.32f*step+.19f*offer;break;
            case Motion.Spin: lean=-21*bank;break;
            case Motion.Spiral: y=.27f*step;pitch=17*curl;break;
            case Motion.Cry: pitch=21*pull-31*open;break;
            case Motion.Flare: y=.13f*open;pitch=-22*snap;break;
            case Motion.Unfurl: yaw=-17*cross;pitch=25*pull;break;
            case Motion.Wing: lean=23*bank;break;
            case Motion.Preen: lean=-17*cross;pitch=17*pull;break;
            case Motion.Cast: yaw=17*cross;pitch=-12*pull+13*open;break;
            case Motion.Pluck: lean=18*cross;pitch=12*snap;break;
            case Motion.Grasp: pitch=14*open;z=.11f*open;break;
            case Motion.Clasp: pitch=-11*pull;y=-.12f*open;break;
            }
            int j;
            switch(id){
            case 0: // Neris. The fluke starts the cut, the second wrist trails it.
                for(j=0;j<3;j++)Bend(2+j,14*curl,23*echo*Mathf.Sin(wave-j*.88f),-8*bank);
                Bend(5,-24*open,16*cross,-29*curl);Bend(9,18*open,-23*cross,32*pull);
                Bend(8,-29*recoil,0,0);Bend(12,21*recoil,0,0);x+=.15f*cross;break;
            case 1: // Torv. Opposite knee takes the weight before the bell drops.
                Bend(2,-22*pull,0,13*curl);Bend(3,32*pull,0,0);
                Bend(11,-31*curl,11*open,23*pull);Bend(12,23*pull-18*snap,0,0);
                Bend(14,0,0,43*recoil);Bend(19,-23*recoil,13*cross,0);lean-=12*curl;break;
            case 2: // Breakwater. Inside legs brake, outer legs push; trap opens.
                for(j=0;j<3;j++){
                    float kick=echo*Mathf.Sin(2*wave-1.5f*j);
                    Bend(3+2*j,15*kick,19*cross,8*pull);Bend(12+2*j,-15*kick,19*cross,-8*pull);
                }
                Bend(9,-21*open,-33*pull,17*recoil);Bend(18,-21*open,33*pull,-17*recoil);
                Bend(21,0,-37*curl,0);Bend(22,0,37*curl,0);x+=.14f*cross;break;
            case 3: // Vey. Fold the inside wing on the bank. Tips unfurl in sequence.
                for(int s=-1;s<=1;s+=2){
                    j=s<0?2:7;
                    Bend(j,14*curl,-23*bank,(s==d?38:-26)*cross);
                    Bend(j+1,-13*open,11*cross,-31*bank);
                    for(int k=0;k<3;k++)Bend(j+2+k,19*echo*Mathf.Sin(wave-.81f*k),0,-16*bank);
                }
                Bend(12,-18*open,23*cross,0);lean+=21*cross;y+=.19f*pull;break;
            case 4: // The clapper swings while a wave passes round eight cords.
                Bend(1,31*curl,-19*cross,22*bank);Bend(18,-23*recoil,0,0);
                for(j=0;j<8;j++){
                    float ripple=echo*Mathf.Cos(wave*d-j*.785398f);
                    Bend(2+2*j,31*ripple,0,24*cross);Bend(3+2*j,-17*recoil,-34*ripple,0);
                }
                pitch-=14*curl;break;
            case 5: // Serit braces one forearm and turns under the other.
                Bend(1,-13*curl,26*cross,-13*bank);Bend(2,0,-21*cross,0);
                Bend(5,24*pull,18*open,-21*pull);Bend(12,-25*open,-17*pull,26*curl);
                Bend(9,0,-27*bank,21*recoil);Bend(16,0,21*bank,-34*recoil);break;
            case 6: // Orren locks both pistons, then pitches the torso through.
                Bend(1,-19*pull+19*snap,0,0);Bend(2,14*pull,0,0);
                Bend(5,-29*curl,16*open,0);Bend(11,-29*curl,-16*open,0);
                Bend(7,39*recoil,0,0);Bend(13,39*recoil,0,0);
                Bend(4,22*pull,0,0);Bend(10,22*pull,0,0);y-=.12f*pull;break;
            case 7: // Crucible. Vent pressure, ratchet the upper and lower jaws.
                Bend(23,-26*open,-27*pull,0);Bend(24,-26*open,27*pull,0);
                Bend(10,0,-34*curl,0);Bend(11,0,29*open,0);
                Bend(20,0,-19*open,0);Bend(21,0,39*curl,0);pitch+=12*snap;break;
            case 8: // Bride. The train lags a turn and unfurls from hem to hem.
                for(j=0;j<8;j++)Bend(2+j*2,22*echo*Mathf.Sin(wave-j*.79f),-26*cross,0);
                for(j=0;j<3;j++){
                    float lace=echo*Mathf.Cos(wave-j*.95f);
                    Bend(20+j,13*recoil,26*lace,13*bank);Bend(26+j,-12*recoil,26*lace,-13*bank);
                }
                Bend(1,-17*pull,-31*cross,0);yaw+=21*cross;break;
            case 9: // Ashmouth. Buckle the neck in an S before the jaws flare.
                Bend(1,23*pull,-29*cross,0);Bend(2,-32*pull,17*cross,0);
                Bend(3,19*open,16*cross,18*bank);Bend(4,22*pull,-17*open,0);
                Bend(5,22*pull,17*open,0);Bend(26,-29*recoil,0,0);y-=.12f*pull;break;
            case 10: // Ophir. Rear guard opens as the two front elbows cross.
                Bend(1,9*open,28*cross,0);Bend(2,0,-23*cross,0);
                Bend(6,-27*open,25*curl,0);Bend(14,-11*open,-26*curl,0);
                Bend(9,20*pull,0,-41*open);Bend(17,20*pull,0,41*open);
                Bend(11,0,-29*bank,0);Bend(19,0,-29*bank,0);break;
            case 11: // Comet. Paw tuck and tail counterbalance a low head pass.
                Bend(1,16*curl,0,0);Bend(2,-17*pull,0,14*bank);
                Bend(4,-18*pull,0,-26*open);Bend(7,-18*pull,0,26*open);
                Bend(5,32*pull,0,0);Bend(8,32*pull,0,0);
                for(j=0;j<4;j++)Bend(j+16,-12*open,22*echo*Mathf.Sin(wave-j*.79f),0);
                lean-=14*bank;break;
            case 12: // Crown. Shield shoulder first, short answering fist.
                Bend(1,17*pull,-16*cross,0);Bend(2,-38*curl,23*pull,-13*open);
                Bend(3,31*open,0,0);Bend(4,-26*open,-31*pull,0);
                Bend(5,0,23*bank,17*recoil);pitch+=13*open;break;
            case 30: // Veil. Palms lift the seal, then turn to face the hero.
                Bend(17,18*curl,0,0);Bend(18,-26*open,31*pull,-16*curl);
                Bend(20,-26*open,-31*pull,16*curl);Bend(19,-17*pull,-42*snap,0);
                Bend(21,-17*pull,42*snap,0);Bend(22,21*recoil,0,-19*open);
                Bend(23,21*recoil,0,19*open);y+=.21f*open;break;
            case 13: // Astronomer. The three orbits align one after another.
                for(j=0;j<3;j++){
                    float axis=echo*Mathf.Sin(wave-1.2f*j);
                    Bend(17+j*2,21*axis,49*cross,18*curl);Bend(18+j*2,-28*axis,-49*cross,0);
                }
                Bend(11,-31*open,18*pull,0);Bend(14,-21*pull,-32*open,0);
                Bend(1,-16*pull,21*bank,0);break;
            case 14: // Sun. Top hands close over the halo, lower pairs follow.
                Bend(3,16*open,0,48*curl);Bend(4,-12*open,0,-51*curl);
                for(j=0;j<6;j++){
                    float ray=echo*Mathf.Sin(wave-1.47f*(j/2));
                    int s=j%2==0?-1:1;
                    Bend(5+3*j,-18*ray,24*s*curl,31*s*ray);
                    Bend(6+3*j,19*recoil,0,-19*s*ray);
                    Bend(7+3*j,-16*curl,s*32*snap,0);
                }
                pitch-=13*open;break;
            case 15: // Collector. Track low, then heave the head to one side.
                Bend(1,23*pull,18*cross,0);Bend(2,-32*open,-14*cross,24*bank);
                Bend(3,21*curl,0,0);Bend(4,-13*pull,29*bank,0);
                Bend(9,-16*open,0,-19*curl);Bend(15,18*open,0,19*curl);
                for(j=0;j<4;j++)Bend(5+j,19*echo*Mathf.Sin(wave-.69f*j),11*cross,0);
                x-=.14f*bank;break;
            case 16: // Matron. Draw one brazier up while the other pays out.
                Bend(1,-19*pull,14*cross,0);Bend(3,0,-31*cross,0);Bend(12,0,31*cross,0);
                Bend(4,-36*cross,0,-23*open);Bend(13,36*cross,0,23*open);
                Bend(7,29*bank,-26*recoil,0);Bend(16,-29*bank,26*recoil,0);break;
            case 17: // Noon. Counter-rotating hands, then the pendulum swings.
                Bend(4,0,0,-36*curl);Bend(5,0,0,68*curl);Bend(6,0,0,31*open);
                Bend(7,-27*pull,-24*open,0);Bend(10,21*pull,24*open,0);
                Bend(13,-21*pull,0,48*bank);lean+=11*cross;break;
            case 18: // Mirefang compresses the hind legs and springs nose-first.
                Bend(6,31*pull,0,0);Bend(11,31*pull,0,0);Bend(7,-44*pull,0,0);
                Bend(12,-44*pull,0,0);Bend(1,-23*open,0,0);Bend(13,27*pull,0,0);
                y+=.21f*step-.12f*pull;break;
            case 19: // Widow's Escort. Scissor guard then an outward turn.
                Bend(3,-16*open,38*curl,0);Bend(8,-16*open,-38*curl,0);
                Bend(5,14*pull,0,46*recoil);Bend(10,14*pull,0,-46*recoil);yaw+=23*cross;break;
            case 20: // Quarryman levers the weight over the braced knee.
                Bend(6,-21*pull,0,0);Bend(7,31*pull,0,0);Bend(3,-32*curl,0,-23*pull);
                Bend(8,-32*curl,0,23*pull);Bend(1,17*pull,0,0);pitch-=21*curl;break;
            case 21: // Candle. Flames pull the wrists up and fold the vanes.
                Bend(3,-16*pull,0,-28*open);Bend(8,-16*pull,0,28*open);
                Bend(5,-35*curl,0,0);Bend(10,-35*curl,0,0);
                Bend(7,34*recoil,0,21*open);Bend(12,34*recoil,0,-21*open);y+=.21f*open;break;
            case 22: // Briar. Thorn fan opens from the tip inward.
                for(j=0;j<5;j++){
                    float barb=echo*Mathf.Cos(wave+j*.78f);
                    Bend(j+3,15*barb,-18*open,-26*barb);Bend(j+8,15*barb,18*open,26*barb);
                }
                Bend(1,18*pull,0,0);pitch+=14*open;break;
            case 23: // A single foreleg scrapes twice before a twisting rake.
                j=d<0?3:8;
                Bend(j,-29*pull+16*pull*Mathf.Cos(wave*3),23*cross,0);
                Bend(j+1,29*curl,0,0);Bend(1,-12*open,-27*cross,0);lean+=19*bank;break;
            case 24: // Sable Watch keeps the offhand in front of the mask.
                j=d<0?8:3;
                Bend(j,-37*pull,-17*cross,0);Bend(j+1,19*pull,0,29*bank);
                Bend(1,11*pull,-21*cross,0);x-=.11f*cross;y-=.13f*pull;break;
            case 25: // The scales rise on alternate sides of the bench.
                Bend(3,-37*side*curl,0,-23*open);Bend(8,37*side*curl,0,23*open);
                Bend(5,29*recoil,-21*cross,0);Bend(10,29*recoil,21*cross,0);lean-=17*side*curl;break;
            case 26: // Scarlet veil shelters the head before the cloth trails.
                Bend(3,-16*pull,33*curl,0);Bend(8,-16*pull,-33*curl,0);
                Bend(6,-23*open,-21*bank,0);Bend(11,-23*open,-21*bank,0);
                Bend(7,32*recoil,0,-24*bank);Bend(12,32*recoil,0,-24*bank);yaw-=23*cross;break;
            case 27: // Chime. Unbalanced, with only one vane fully extended.
                j=side<0?3:8;
                Bend(j,-31*pull,0,36*side*open);Bend(j+1,13*curl,-24*cross,0);
                Bend(j+4,22*pull,-29*bank,0);Bend(14,-31*recoil,0,0);lean+=24*cross;break;
            case 28: // Morrow skims the ground with its jaws, then banks out.
                Bend(1,25*pull,31*cross,0);Bend(13,18*pull,0,0);Bend(14,19*open,-41*bank,0);
                Bend(3,-25*open,0,0);Bend(8,-25*open,0,0);y-=.16f*pull;x+=.14f*cross;break;
            case 29: // Hunter. Draw under the guard, set the point, turn the hip.
                j=d<0?3:8;
                Bend(j,24*pull,-29*cross,0);Bend(j+1,-31*curl,0,-19*bank);
                Bend(j+2,13*pull,31*bank,-36*cross);Bend(1,7*pull,-29*cross,0);
                yaw+=26*cross;y-=.11f*pull;break;
            }
            Bend(root,pitch,yaw,lean);
            keys[root].offset+=V(x,y,z);
        }
        void Stroke(int id,bool queen,int chapter,StrikePlan p,int hand,float time,float scale){
            System.Array.Clear(keys,0,keys.Length);
            u=Mathf.Clamp01(time/Mathf.Max(.01f,p.warning));
            post=Mathf.Clamp01((time-p.warning)/Mathf.Max(.01f,p.recovery));
            beat=p.beat;
            phase=chapter*.5f;
            lead=hand<0?-1:1;
            // Attack lobes on the left and right are in the boss's local frame.
            // A second sweep may keep its predecessor's aim and reverse sides.
            float aim=0;
            if(p.count==1){
                var z=p.zones[0];
                if(z.Lane || z.halfAngle<172){
                    aim=Vector3.Dot(z.axis,V(p.forward.z,0,-p.forward.x));
                    if(Mathf.Abs(aim)>.18f)lead=aim<0?-1:1;
                }
            }
            if(Mathf.Abs(aim)<.18f){
                if(p.motion==Motion.Left)lead=-1;
                if(p.motion==Motion.Right)lead=1;
            }
            across=spring=drop=fan=clutch=spin=advance=ring=roll=0;
            switch(p.motion){
              case Motion.Left:case Motion.Right:case Motion.Hook:across=1;break;
              case Motion.Backhand:case Motion.Swing:case Motion.Sweep:case Motion.Reap:across=1.21f;break;
              case Motion.Snap:case Motion.Lunge:case Motion.Thrust:advance=1;break;
              case Motion.Ram:case Motion.Rush:case Motion.Brace:advance=1;clutch=.68f;break;
              case Motion.Dive:case Motion.Vault:case Motion.Pounce:spring=1;drop=.62f;advance=.83f;break;
              case Motion.Skim:case Motion.Scuttle:roll=1;across=.93f;advance=.55f;break;
              case Motion.Stomp:case Motion.Pound:case Motion.Overarm:case Motion.Hammer:drop=1;break;
              case Motion.Fold:case Motion.Sink:drop=.88f;clutch=.7f;break;
              case Motion.Spin:case Motion.Spiral:spin=lead;fan=.77f;break;
              case Motion.Wing:case Motion.Unfurl:case Motion.Flare:case Motion.Cry:fan=1;ring=1;break;
              case Motion.Coil:case Motion.Shiver:case Motion.Preen:ring=1;roll=.42f;break;
              case Motion.Roll:roll=1;spring=.55f;break;
              case Motion.Scoop:case Motion.Rise:case Motion.Lift:fan=.66f;spring=.79f;break;
              case Motion.Clasp:case Motion.Grasp:clutch=1;break;
              case Motion.Cast:case Motion.Pluck:advance=.62f;fan=.38f;break;
              case Motion.Drawback:case Motion.Reel:clutch=.77f;across=-.9f;break;
            }
            if(p.melee && Mathf.Abs(aim)>.38f)across=Mathf.Max(across,.87f);
            if(p.melee && p.motion==Motion.Wing){fan=.30f;ring=0;advance=.47f;}
            // The hips lead by a fraction of the draw. The last 24% carries
            // the hand, with a small overshoot before returning to guard.
            float release=.62f-.085f*spring+.025f*phase+p.windup;
            body=S(u/.34f)*(1-S((post-.36f)/.64f));
            hit=S((u-release)/(1-release));
            load=1-hit;
            throwArm=S((u-release-.104f)/(1-release-.104f));
            settle=S(post/.31f);
            coil=Mathf.Sin(Mathf.PI*S(u/.84f))*(1-post);
            rebound=Mathf.Sin(Mathf.PI*S(post/.6f));
            float shoulder=load-settle*hit*.3f;
            float hitTurn=across*(2+34*settle)+5;
            bias=(lead*(37*shoulder+38*across*load-hitTurn*hit)+aim*38*hit);
            reach=hit*(1-.23f*settle);
            float grounded=drop>.8f?.74f:1;
            float thrust=.29f+.14f*phase+.25f*advance+(p.melee?.22f:0);
            if(p.travel>0)thrust=Mathf.Min(1.28f,p.travel/Mathf.Max(.5f,scale));
            float dy=-.10f*coil+.49f*spring*Mathf.Sin(u*Mathf.PI)+.19f*load*drop-.13f*hit*drop+.11f*fan*hit+.086f*rebound;
            float dx=lead*(.16f*across*(load-hit)+roll*(.32f*coil-.21f*hit));
            float dz=grounded*(thrust*reach-(.16f+.11f*advance)*load);
            // High and long rigs need less travel to bring the point to hero
            // height. Tune reach in the rig frame, leaving navigation untouched.
            if(p.melee){
                if(id==19||id==24||id==29||id==5){
                    float length=id==19?.29f:id==24?.47f:id==29?.57f:.35f;
                    dz-=length*reach;
                }
                if(id==3||id==4||id==13||id==17||id==21||id==22||id==26||id==27)dz+=.18f*reach;
                if(id==10||id==19||id==24||id==29)dy+=.13f*drop*hit;
                if(id==6||id==11)dy+=.11f*hit;
                if(id==8||id==14||id==21||id==26||id==27||queen)dy-=.24f*hit;
            }
            float pitch=-(7+16*drop)*load+(9+16*drop+7*advance)*hit-12*ring*hit;
            if(p.melee && (queen||id==14||id==21||id==26||id==27))pitch+=17*hit;
            float bank=lead*((-11+29*roll)*load+(12-33*roll)*hit);
            float turn=spin*360*S((u-.42f+.13f*post)/.71f);
            int root=id==12&&queen?16:0;
            float factor=id==12?.63f:id==1||id==2||id==6||id==7?.78f:1;
            // Spins are applied outside the pose blend, so 360 degrees always
            // returns to the starting orientation without reversing on recoil.
            rotation=turn;
            KeyAt(root,pitch*factor,bias*factor,bank*factor);
            Shift(root,dx*factor,dy*factor,dz*factor);
            if(id==12){Court(queen);Land(p,scale,root,id==12&&queen?30:id);return;}
            if(id>=18){Bounty(id);Land(p,scale,root,id==12&&queen?30:id);return;}
            switch(id){
                case 0: Neris();break;
                case 1: Torv();break;
                case 2: Breakwater();break;
                case 3: Vey();break;
                case 4: DrownedBell();break;
                case 5: Serit();break;
                case 6: Orren();break;
                case 7: Crucible();break;
                case 8: Bride();break;
                case 9: Ashmouth();break;
                case 10: Ophir();break;
                case 11: PaleComet();break;
                case 13: Astronomer();break;
                case 14: UnsettingSun();break;
                case 15: Collector();break;
                case 16: Matron();break;
                case 17: Noon();break;
            }
            Land(p,scale,root,id==12&&queen?30:id);
        }
        // Build the socket chain once on each model. All lengths come from the
        // actual sculpt. No scaling of limbs or changes to navigation are used.
        sealed class Limb {
            public int end,shoulder,elbow;
            public Vector3 tip;
            public int[] chain=new int[8];
            public int count;
        }
        readonly Limb[] limbs={new Limb(),new Limb()};
        Vector3[] bind;
        int[] parents;
        public void Bind(int side,int end,Vector3 tip,Vector3[] anchors,int[] parentOf){
            bind=anchors;parents=parentOf;
            Limb l=limbs[side<0?0:1];
            l.count=0;l.end=end;l.tip=tip;
            for(int j=end;j>=0;j=parents[j])l.chain[l.count++]=j;
            l.shoulder=l.chain[l.count-2];
            l.elbow=l.chain[l.count-3];
            // A separate rotating upper chest sits above the root on
            // the armoured, winged and multi-limbed bodies. Its two arms
            // must never consume one another's shoulder correction.
            if(limbs[0].count>0&&limbs[1].count>0){
                var a=limbs[0];var b=limbs[1];
                int k=1;
                while(k<a.count-2 && k<b.count-2 && a.chain[a.count-k-1]==b.chain[b.count-k-1])k++;
                a.shoulder=a.chain[a.count-k-1];a.elbow=a.chain[a.count-k-2];
                b.shoulder=b.chain[b.count-k-1];b.elbow=b.chain[b.count-k-2];
            }
        }
        // The lock is immutable. For a lane or fan keep the original point
        // when it lies inside, otherwise touch the nearest legal boundary.
        public static Vector3 Intent(StrikePlan p,int side){
            var z=p.zones[0];
            var right=V(p.forward.z,0,-p.forward.x);
            bool split=p.count==2&&z.Lane&&p.zones[1].Lane;
            if(split&&Vector3.Dot(z.center-p.origin,right)*side<0)z=p.zones[1];
            Vector3 dest=p.prey-z.center;dest.y=0;
            if(z.Lane){
                float along=Mathf.Clamp(Vector3.Dot(dest,z.axis),.73f,z.radius-.085f);
                float offset=split?0:Mathf.Clamp(Vector3.Dot(dest,z.Right),.09f-z.width,z.width-.09f);
                dest=z.axis*along+z.Right*offset;
            }else{
                float a=Mathf.Atan2(Vector3.Dot(dest,z.Right),Vector3.Dot(dest,z.axis));
                float max=Mathf.Max(0,z.halfAngle-1.8f)*Mathf.Deg2Rad;
                a=Mathf.Clamp(a,-max,max);
                dest=(z.axis*Mathf.Cos(a)+z.Right*Mathf.Sin(a))*Mathf.Clamp(dest.magnitude,Mathf.Max(z.inner+.08f,.73f),z.radius-.085f);
            }
            float y=p.motion==Motion.Overarm||p.motion==Motion.Pound||p.motion==Motion.Hammer?.92f:p.motion==Motion.Snap?1.01f:1.15f;
            if(!split&&(p.motion==Motion.Clasp||p.kind==StrikePlan.Move.Shears))dest+=right*(side*.18f);
            dest.y=y;
            return z.center+dest;
        }
        static Quaternion Inverse(Quaternion q){return new Quaternion(-q.x,-q.y,-q.z,q.w);}
        static Quaternion Unit(Quaternion q){
            float n=1/Mathf.Sqrt(Mathf.Max(1e-12f,Quaternion.Dot(q,q)));
            return new Quaternion(q.x*n,q.y*n,q.z*n,q.w*n);
        }
        static Quaternion Euler(Vector3 e){
            var a=e*(Mathf.Deg2Rad*.5f);
            return new Quaternion(0,Mathf.Sin(a.y),0,Mathf.Cos(a.y))*
                   new Quaternion(Mathf.Sin(a.x),0,0,Mathf.Cos(a.x))*
                   new Quaternion(0,0,Mathf.Sin(a.z),Mathf.Cos(a.z));
        }
        static Vector3 Directions(Quaternion q){
            // Unity's Z, X, Y order. Near a vertical axis, fold roll into
            // yaw instead of allowing the two axes to cancel numerically.
            var f=q*Vector3.forward;
            float m=Mathf.Sqrt(f.x*f.x+f.z*f.z);
            var r=q*Vector3.right;
            if(m<.0001f)return V(f.y>0?-90:90,Mathf.Atan2(-r.z,r.x)*Mathf.Rad2Deg,0);
            return V(Mathf.Atan2(-f.y,m),Mathf.Atan2(f.x,f.z),Mathf.Atan2(r.y,(q*Vector3.up).y))*Mathf.Rad2Deg;
        }
        static Quaternion Align(Vector3 a,Vector3 b){
            var n=Vector3.Cross(a,b);float w=a.magnitude*b.magnitude+Vector3.Dot(a,b);
            if(w<.000001f)return Quaternion.identity;
            return Unit(new Quaternion(n.x,n.y,n.z,w));
        }
        readonly Vector3[] points=new Vector3[32];
        readonly Quaternion[] axes=new Quaternion[32];
        Vector3 Evaluate(Limb l){
            Quaternion q=Quaternion.identity;
            Vector3 p=Vector3.zero;
            for(int k=l.count-1;k>=0;k--){
                int j=l.chain[k];
                p+=q*(bind[j]+keys[j].offset);
                q*=Euler(keys[j].angles);
                points[j]=p;
                axes[j]=q;
            }
            return p+q*l.tip;
        }
        static Quaternion Partial(Quaternion q,float amount){
            if(q.w<0)q=new Quaternion(-q.x,-q.y,-q.z,-q.w);
            return Unit(new Quaternion(q.x*amount,q.y*amount,q.z*amount,1+(q.w-1)*amount));
        }
        void Turn(int j,Quaternion delta,float weight){
            var align=Inverse(axes[parents[j]])*delta*axes[parents[j]];
            var v=Directions(Partial(align,weight)*Euler(keys[j].angles));
            KeyAt(j,v.x,v.y,v.z);
        }
        Vector3 Goal(StrikePlan p,int side,float scale){
            var delta=Intent(p,side)-p.origin;
            return V(delta.x*p.forward.z-delta.z*p.forward.x,delta.y,Vector3.Dot(delta,p.forward))/scale;
        }
        Vector3 Step(Limb l,Vector3 goal,int root,int id){
            var tip=Evaluate(l);
            var arm=points[l.shoulder];var joint=points[l.elbow];
            float a=(joint-arm).magnitude,b=(tip-joint).magnitude;
            var line=goal-arm;
            float range=line.magnitude;
            float miss=range-Mathf.Clamp(range,Mathf.Abs(a-b)+.025f,a+b-.018f);
            Vector3 step=line*(miss/Mathf.Max(.001f,range));
            // A grounded rig closes the missing distance with a stride.
            // Keep its feet under the hips. Hovering rigs dive freely.
            if(miss>0&&(id==1||id==2||id==6||id==7||id==9||id==10||id==11||id==12||id==15||id==18||id==19||id==20||id==23||id==24||id==25||id==28||id==29)){
                float dip=id==12?.064f:id==1||id==6?.108f:.145f;
                float y=keys[root].offset.y;
                float allowed=Mathf.Clamp(y+step.y,-dip,.085f)-y;
                if(Mathf.Abs(allowed-step.y)>.001f){
                    float dy=line.y-allowed;
                    float flat=Mathf.Sqrt(line.x*line.x+line.z*line.z);
                    float radius=a+b-.012f;
                    float horizontal=Mathf.Sqrt(Mathf.Max(.01f,radius*radius-dy*dy));
                    float excess=Mathf.Clamp01(1-horizontal/Mathf.Max(.001f,flat));
                    step=V(line.x*excess,allowed,line.z*excess);
                }
            }
            return step;
        }
        void Contact(Limb l,Vector3 goal,float amount){
            var tip=Evaluate(l);
            var arm=points[l.shoulder];var joint=points[l.elbow];
            Vector3 near=joint-arm,far=tip-joint,axis=goal-arm;
            float a=near.magnitude,b=far.magnitude;
            float r=Mathf.Clamp(axis.magnitude,Mathf.Abs(a-b)+.001f,a+b-.001f);
            axis=axis.normalized;
            var elbow=near-axis*Vector3.Dot(near,axis);
            if(elbow.sqrMagnitude<.0001f)elbow=Vector3.Cross(axis,Vector3.right);
            float x=(a*a-b*b+r*r)/(2*r);
            var upper=axis*x+elbow.normalized*Mathf.Sqrt(Mathf.Max(0,a*a-x*x));
            var lower=axis*r-upper;
            var turn=Align(near,upper);
            Turn(l.shoulder,turn,amount);
            Turn(l.elbow,Align(far,Inverse(turn)*lower),amount);
        }
        void Land(StrikePlan p,float scale,int root,int id){
            if(bind!=null)Telegraph(id,p);
            if(!p.melee||bind==null||p.count==0||u<1||post>0)return;
            float amount=1;
            bool both=p.kind==StrikePlan.Move.Shears||p.motion==Motion.Clasp;
            if(!both){
                float press=id==12?.79f:id==1||id==6?.66f:id==0||id==8||id==11||id==9?.10f:.43f;
                var r=keys[root].angles;
                var drive=V(22+7*drop,-lead*(39+13*across),-lead*(17+8*drop));
                keys[root].angles=Vector3.Lerp(r,drive,press*amount);
            }
            var arm=limbs[lead<0?0:1];
            var other=limbs[lead<0?1:0];
            Vector3 a=Goal(p,Lead,scale);
            Vector3 b=both?Goal(p,-Lead,scale):a;
            Vector3 step=Step(arm,a,root,id);
            if(both)step=(step+Step(other,b,root,id))*.5f;
            keys[root].offset+=step*amount;
            Contact(arm,a,amount);
            if(both)Contact(other,b,amount);
        }
        // Deliveries are tied to specific armatures, not just an angle on
        // the floor. Windups read from the mass and side of the moving joint.
        void Telegraph(int id,StrikePlan p){
            if(id==1){
                if(p.motion==Motion.Backhand||p.motion==Motion.Swing){
                    // Draw the heavy bell across the far shoulder, then
                    // uncoil the back heel as the rim changes sides.
                    KeyAt(0,-10*load+17*hit,57*load-39*hit-18*settle,-16*load+10*reach);
                    KeyAt(11,-46*load-56*hit,41*load-22*hit,95*load+19*hit);
                    KeyAt(12,-74*load-12*hit,-40*load+17*settle,-12*coil);
                    KeyAt(5,-13*load-57*hit,-11*coil,-15-29*coil);
                    KeyAt(8,-18*load+7*hit,17*load-13*hit,10*load);
                }else if(p.motion==Motion.Hammer){
                    KeyAt(11,-139*load-61*hit,16*load-10*hit,29*load+19*hit);
                    KeyAt(12,-28*load-6*hit,-15*coil,-11*settle);
                    KeyAt(1,17*load-22*hit,-15*coil,-5*settle);
                }
            }else if(id==6){
                if(p.motion==Motion.Overarm||p.motion==Motion.Hammer){
                    // Raise just one hammer. The second is a counterweight.
                    int a=lead<0?5:11,b=lead<0?11:5;
                    KeyAt(a,-119*load-61*hit,lead*(18*load-19*reach),lead*(51*load+9*reach));
                    KeyAt(a+1,-47*load-13*hit,-lead*21*load,0);
                    KeyAt(b,-22*load+16*hit,-lead*11*coil,-lead*(19+41*hit));
                    KeyAt(b+1,-54*load-24*hit,0,0);
                    KeyAt(1,-19*load+31*hit,lead*(24*load-28*hit),lead*(11*load-8*hit));
                }else if(p.motion==Motion.Sink){
                    // Brace on both feet. The hammers descend in parallel.
                    KeyAt(1,-3*load+25*hit,0,0);
                    for(int j=5;j<=11;j+=6)KeyAt(j,-97*load-63*hit,0,(j==5?-1:1)*(66*load+13*hit));
                }
            }else if(id==12){
                int n=lead<0?2:4,m=lead<0?4:2;
                if(p.motion==Motion.Thrust){
                    // Short jab from guard. Keep the opposite elbow tucked.
                    KeyAt(0,3+9*hit,lead*(23*load-38*hit),-lead*(7*load+13*hit));
                    KeyAt(n,-33*load-91*hit,lead*(27*load-31*hit),lead*(19*load+5*hit));
                    KeyAt(n+1,-127*load-4*hit,-lead*(36*load-3*hit),0);
                    KeyAt(m,-41+11*coil,lead*13,-20*lead);
                    KeyAt(m+1,-105+19*hit,lead*26,0);
                }else if(p.motion==Motion.Ram||p.motion==Motion.Brace){
                    // Drive behind one shoulder and swing the free arm back.
                    KeyAt(0,17*load+34*hit,lead*(9*load-56*hit),lead*(21*load-13*hit));
                    KeyAt(1,-15*load-22*hit,lead*33*hit,-lead*8*load);
                    KeyAt(n,-31*load-56*hit,-lead*36*load,lead*(81*load+37*hit));
                    KeyAt(n+1,-75+43*hit,-lead*43*coil,lead*23*hit);
                    KeyAt(m,20*load+41*hit,lead*19,-lead*(48*load+24*hit));
                }else if(p.motion==Motion.Vault){
                    KeyAt(0,-12*load+31*hit,0,0);
                    for(int j=2;j<=4;j+=2)KeyAt(j,-143*load-66*hit,0,(j==2?-1:1)*(31*load+8*hit));
                }
            }else if(id==30){
                float close=p.motion==Motion.Fold?hit:load;
                if(p.motion==Motion.Fold||p.motion==Motion.Unfurl)
                    for(int j=18;j<=20;j+=2)KeyAt(j,-42-36*close,(j==18?-1:1)*(42-96*close),(j==18?-1:1)*(142-116*close));
            }
        }
        public float rotation;
        void Face(int j,float tilt){KeyAt(j,tilt,-.69f*bias,-lead*(6*load+12*rebound));}
        // Articulated arm chains point down at rest. Negative shoulder pitch
        // drives a hand forward. Fold the elbow before the shoulder turns and
        // release it later, keeping the opposite hand in a guard.
        void Draw(int j,int s,float power,float height,float tip){
            float active=power;
            float h=throwArm;
            float aim=-(65+8*advance-19*drop+10*ring);
            float high=Mathf.Clamp(height+51*drop+21*fan-32*advance,13,122);
            float spread=(13+35*across+48*clutch+39*fan)*load+(7+64*fan-14*clutch)*hit;
            float acrossBody=s*(14*load-(13+11*across)*hit-24*settle);
            float arm=(1-h)*(-high)+h*aim+settle*12;
            float elbow=-66*(1-h)-9*h+13*rebound;
            KeyAt(j,-21+(arm+21)*active,active*acrossBody,s*(12+active*spread));
            KeyAt(j+1,-53+(elbow+53)*active,-s*(18*load+11*hit)*active,-s*10*settle);
            if(tip>=0)KeyAt(j+2,tip+27*load+14*rebound+10*drop*hit,s*(21*load-13*settle),-s*(8+13*coil));
        }
        void Brace(int j,int s,float squat){
            float stepping=s==lead?1:-1;
            float brace=16*load+(22+12*drop)*hit+14*coil;
            float stride=stepping*(21*reach-13*load);
            KeyAt(j,-.55f*brace*squat-stride,7*s,s*(7+5*hit));
            KeyAt(j+1,brace*squat+10*rebound,0,0);
        }
        // Two coral blades move in a scissor. Tail segments counter-turn
        // successively, and the free hand comes through after the cut.
        void Neris(){
            Face(1,12*hit-9*load);
            for(int s=-1;s<=1;s+=2){
                int j=s<0?5:9;
                Draw(j,s,Mathf.Min(1,Side(s)+.46f*settle),54,68);
                KeyAt(j+3,36*load-22*hit,lead*19*rebound,26*s*coil);
            }
            for(int k=0;k<3;k++)KeyAt(2+k,9+7*load-12*reach,-bias*(.37f-.07f*k),lead*(14*Mathf.Sin(4*u-.84f*k)+12*rebound));
        }
        // Torv swings a bell with his right hand. The left hooks a target
        // back towards the bell. The rear boot braces against its weight.
        void Torv(){
            Face(1,11*load-16*hit);
            for(int s=-1;s<=1;s+=2){
                int j=s<0?2:8;
                Brace(j,s,1.22f);KeyAt(j+2,-11*load+19*hit,9*s,0);
                Draw(j+3,s,s>0?1:Side(s)*.77f,s>0?99:39,s>0?84:45);
            }
            KeyAt(14,0,0,128*coil-75*reach);
            KeyAt(19,32*reach-27*coil,-bias*.26f,21*lead*rebound);
        }
        void Breakwater(){
            Face(1,13*hit-16*load);
            KeyAt(2,14*coil-17*reach,-.33f*bias,12*lead*rebound);
            for(int s=-1;s<=1;s+=2){
                int j=s<0?9:18;
                float k=.55f+.45f*Side(s);
                KeyAt(j,-k*(45+21*drop)*load+12*hit,s*k*(58*load-21*hit-13*settle),s*22*coil);
                KeyAt(j+1,27*load-12*hit,-s*24*load,s*25*rebound);
                KeyAt(j+2,47*load-11*throwArm,-s*(51*load-9*hit),0);
                KeyAt(s<0?21:22,0,s*(62*load-19*hit),0);
                for(int i=0;i<3;i++)KeyAt(j-6+2*i,4*coil,s*(12-12*i)*reach,s*(-12*load+15*hit-8*rebound));
            }
        }
        void Vey(){
            Face(1,-8*hit+13*load);
            for(int s=-1;s<=1;s+=2){
                int j=s<0?2:7;
                float k=Side(s);
                KeyAt(j,-11*hit,s*k*(21*load-62*hit),s*(13+52*load-43*hit+19*rebound));
                KeyAt(j+1,14*coil,s*(35*load-37*throwArm),s*(-40*load-17*hit+35*settle));
                for(int i=0;i<3;i++)KeyAt(j+2+i,22*load-27*hit,s*14*rebound,19*s*Mathf.Sin(4*u-.62f*i));
            }
            KeyAt(15,45*load-4*hit,0,0);
            for(int k=0;k<3;k++)KeyAt(12+k,12+12*load-20*reach,-bias*.32f,8*lead*coil);
        }
        void DrownedBell(){
            KeyAt(1,58*load-67*hit+23*settle,0,31*lead*coil);
            KeyAt(18,17*load-12*hit,-.4f*bias,0);
            for(int i=0;i<8;i++){
                float a=(i+.5f)*Mathf.PI*.25f,x=Mathf.Sin(a),z=Mathf.Cos(a);
                float pull=38*load+16*phase+39*ring*hit;
                float lash=hit*(51+21*x*lead)+17*rebound;
                KeyAt(2+2*i,-z*pull-lash,19*lead*load,x*pull);
                KeyAt(3+2*i,25*load-26*hit+22*settle,-lead*29*throwArm,x*(19*coil-25*hit));
            }
        }
        void Serit(){
            Face(2,12*load-9*hit);
            KeyAt(1,-9*load+10*reach,.22f*bias,-lead*9*coil);
            for(int s=-1;s<=1;s+=2){
                int j=s<0?3:10;
                Brace(j,s,1);Draw(j+2,s,s>0?1:.49f+.35f*fan,s>0?35:59,s>0?74:26);
                KeyAt(j+5,17*load-21*reach,s*(51*load-19*hit),s*(29*load-34*hit));
                KeyAt(j+6,-17*rebound,s*(24-29*throwArm),s*(-34*load+31*settle));
            }
        }
        void Orren(){
            Face(2,7*load-12*reach);KeyAt(1,-8*load+13*hit,.34f*bias,lead*(8*load-9*hit));
            for(int s=-1;s<=1;s+=2){
                int j=s<0?3:9;
                float k=Side(s);
                Brace(j,s,1.4f);Draw(j+2,s,k,88,-1);
                KeyAt(j+4,-7*load+16*hit,0,s*8*rebound);
                Shift(j+4,0,.19f*load*k-(.34f-.12f*drop)*throwArm*k+.09f*rebound,0);
                KeyAt(s<0?16:17,27*load-18*hit,s*(119+31*coil),s*17*settle);
            }
        }
        void Crucible(){
            Face(1,-24*load+8*hit);
            for(int s=-1;s<=1;s+=2){
                int j=s<0?9:19;
                KeyAt(j-1,0,0,-s*(56*load+35*fan*hit+23*coil));
                KeyAt(j,-48*load+17*hit,s*(31*load-13*hit),s*19*coil);
                Shift(j,0,0,.18f*throwArm-.19f*load);
                KeyAt(j+1,3*reach,-41*load+10*hit,0);
                KeyAt(j+2,3*reach,41*load-10*hit,0);
                KeyAt(s<0?23:24,-16*load+21*reach,s*39*load,s*(44*hit-38*load));
            }
        }
        void Bride(){
            Face(1,-9*load+12*hit);
            for(int s=-1;s<=1;s+=2){
                int j=s<0?18:24;Draw(j,s,Side(s),67,33);
                for(int k=0;k<3;k++)KeyAt(j+2+k,11*load-12*reach,s*(19*load-31*hit+16*settle),s*13*Mathf.Sin(u*5-.76f*k));
            }
            for(int k=0;k<8;k++){
                float a=k*Mathf.PI*.25f;
                float r=8+44*hit+18*coil+15*fan;
                KeyAt(2+2*k,-Mathf.Cos(a)*r,-24*lead*load,Mathf.Sin(a)*r);
                KeyAt(3+2*k,9*coil,34*lead*rebound,-13*load);
            }
        }
        void Ashmouth(){
            KeyAt(1,-22*load+13*hit,-.41f*bias,0);
            KeyAt(2,10*load-14*hit,.29f*bias,9*lead*coil);
            Face(3,-17*load+14*hit);
            KeyAt(4,68*(1-throwArm)+15*settle,-24*load,-19*load);
            KeyAt(5,68*(1-throwArm)+15*settle,24*load,19*load);
            KeyAt(26,26*load-33*hit,0,0);
            KeyAt(27,18*load+13*hit,19*lead*settle,17*rebound);
            for(int k=0;k<3;k++)KeyAt(7+k,19*load-7*reach,-.38f*bias+11*Mathf.Sin(5*u-k*.6f),0);
            for(int s=-1;s<=1;s+=2)Brace(s<0?10:16,s,1.26f);
        }
        void Ophir(){
            Face(2,9*load-8*hit);KeyAt(1,-8*coil+12*hit,.27f*bias,-9*lead*reach);
            for(int s=-1;s<=1;s+=2){
                int j=s<0?4:12;
                Brace(j,s,1.12f);
                Draw(j+2,s,Side(s),49,-1);
                KeyAt(j+4,113*load+159*hit-13*settle,-s*(23*load+36*settle),s*17*coil);
                // The rear pair answers after the front pair passes the eye.
                float answer=S((u-.81f+.28f*post)/.26f);
                KeyAt(j+5,17-88*answer,s*(31-58*answer),s*(84-64*answer));
                KeyAt(j+6,-56+32*answer,s*16,0);
                KeyAt(j+7,96+65*answer,-s*17,0);
            }
        }
        void PaleComet(){
            KeyAt(1,-13*load+15*hit,-.39f*bias,7*lead*coil);
            Face(2,-14*load+9*hit);KeyAt(3,61*(1-throwArm)+19*rebound,0,0);
            for(int s=-1;s<=1;s+=2){
                int j=s<0?4:7;
                KeyAt(j,24*load-72*reach,0,s*(23*load+13*hit));
                KeyAt(j+1,-49*load+26*reach,0,-s*17*throwArm);
                KeyAt(j+2,31*load-11*hit,0,0);
                KeyAt(s<0?20:21,-23*load+16*settle,s*(31*load-43*hit),s*(38*load-37*hit));
            }
            for(int k=0;k<4;k++)KeyAt(16+k,12*coil-8*hit,-.31f*bias+21*Mathf.Sin(5*u-k*.66f),0);
        }
        void Court(bool veil){
            int n=veil?16:0;
            Face(n+1,veil?-11*load+9*hit:9*load-15*reach);
            for(int s=-1;s<=1;s+=2){
                int j=n+(s<0?2:4);
                float k=Side(s);
                // The Crown plants his feet and punches down. The Veil
                // floats, opens her hands and casts with both wrists.
                if(veil){
                    KeyAt(j,-44-28*hit+21*load,s*(27*load-24*hit),s*(99*load+24*hit+19*phase));
                    KeyAt(j+1,-47*load-12*hit,s*(21-36*throwArm),s*16*rebound);
                    KeyAt(n+(s<0?6:7),13+33*hit+13*rebound,15*s,s*(11+25*coil));
                }else{
                    KeyAt(j,-19-k*(87*load+49*hit),s*k*(14*load-14*hit),s*(16+k*21*load));
                    KeyAt(j+1,-26-29*k*load+19*k*throwArm,0,-s*9*rebound);
                    KeyAt(n+(s<0?6:7),16+18*coil+24*reach,13*s,s*8*load);
                }
            }
        }
        void Astronomer(){
            KeyAt(1,-8*load+11*hit,.24f*bias,7*lead*coil);
            Face(2,-12*load+7*reach);
            for(int s=-1;s<=1;s+=2)Draw(s<0?11:14,s,Side(s),62,39);
            for(int k=0;k<3;k++){
                // Each orbit pitches in turn. The active satellite dips
                // towards the hand, then is thrown ahead of the other two.
                float leadTime=(beat+3-k)%3;
                float launch=S((u-.58f-.06f*leadTime)/.27f);
                float arc=120*k+lead*104*load-63*lead*hit;
                KeyAt(17+2*k,36*load-32*launch,arc,14*coil);
                KeyAt(18+2*k,-14+26*launch,-arc,29*rebound);
                Shift(18+2*k,.56f*launch-.31f*coil,0,0);
            }
            for(int i=0;i<8;i++)KeyAt(i+3,14*coil,22*lead*reach,(13+22*phase)*Mathf.Sin(i*.78f+4*u));
        }
        void UnsettingSun(){
            Face(2,-17*load+19*hit);
            KeyAt(1,-6*coil+8*hit,.18f*bias,6*lead*rebound);
            // Counter-rotating halo and three successive pairs of arms.
            // The upper row frames the head while the lower hands close.
            KeyAt(3,3*load,0,96*load-68*reach);
            KeyAt(4,-6*hit,0,-73*load+113*reach);
            KeyAt(23,29*load,0,0);KeyAt(24,-15*load,0,0);
            for(int i=0;i<6;i++){
                int j=5+3*i,s=i%2*2-1,row=i/2;
                float stagger=(row+3-beat%3)%3;
                float push=S((u-.53f-.086f*stagger+.17f*post)/.33f);
                float k=.26f+.74f*Side(s);
                float angle=132-47*row;
                KeyAt(j,12*load-69*push*k-9*settle,s*(15*load-34*push*k),s*(angle*(1-.81f*push*k)+14*coil));
                KeyAt(j+1,-54+41*push*k,s*11,s*(21*load-24*hit));
                KeyAt(j+2,15*reach-29*load,s*(63-39*push),s*25*settle);
            }
        }
        void Collector(){
            KeyAt(1,-19*load+14*hit,-bias*.47f,13*lead*coil);
            Face(2,-24*load+19*hit);
            KeyAt(3,56*(1-throwArm)+12*settle,0,0);
            KeyAt(4,19*coil-12*reach,-bias*.66f,-7*lead*rebound);
            for(int i=0;i<4;i++)KeyAt(5+i,9+7*coil,21*Mathf.Sin(4*u-.8f*i)-.15f*bias,0);
            for(int s=-1;s<=1;s+=2){
                int j=s<0?9:15;
                KeyAt(j,19*load-(47+21*Side(s))*hit,0,s*(16*load+8*hit));
                KeyAt(j+1,-31*load+27*reach,0,0);KeyAt(j+2,16*load+21*reach,0,0);
                KeyAt(j+3,18*load+34*reach,0,s*8);
                KeyAt(j+4,-23*load-42*hit,0,0);
            }
        }
        void Matron(){
            Face(2,14*load-21*hit);KeyAt(1,-18*load+31*hit,-.31f*bias,9*coil);
            for(int s=-1;s<=1;s+=2){
                int j=s<0?3:12;
                KeyAt(j,0,s*(83*load+18*hit),0);
                KeyAt(j+1,-119*load-62*hit,s*(34*load-27*reach),s*(18+29*coil));
                KeyAt(j+2,48*load+63*hit,-s*23*hit,0);
                KeyAt(j+3,17+38*load,0,-s*21*rebound);
                KeyAt(j+4,24*coil,lead*85*reach,0);
                Shift(j+4,0,.21f*coil,.68f*throwArm*Side(s));
                KeyAt(j+8,11*reach,s*(29*load+17*hit),s*(16*load+31*rebound));
            }
        }
        void Noon(){
            // Accelerate the minute hand while the hour hand recoils.
            KeyAt(4,0,0,-19*load+33*hit);
            KeyAt(5,0,0,83*load-119*hit-38*settle);
            KeyAt(6,0,0,55-31*load+42*hit);
            for(int s=-1;s<=1;s+=2){
                int j=s<0?7:10;
                KeyAt(j,9*coil,s*(37*load-58*reach),s*(54*load-31*hit));
                KeyAt(j+1,14*load,s*(23*load-37*throwArm),s*(24*coil-28*hit));
                KeyAt(j+2,11*hit,s*(9*load-18*reach),s*(31*load-28*settle));
            }
            KeyAt(13,28*load-23*hit,0,36*lead*rebound);
        }
        void Bounty(int id){
            Face(1,-12*load+13*hit);KeyAt(14,17*load+34*reach,-.28f*bias,13*rebound);
            for(int s=-1;s<=1;s+=2){
                int j=s<0?3:8;
                switch(id){
                    case 18: // Mirefang springs from both rear legs.
                    case 23: // Briar rakes sideways with one lifted paw.
                    case 28: // Morrow bites low, then whips the tail around.
                        float k=id==18?1:id==23?Side(s):.55f;
                        KeyAt(13,(id==28?73:56)*(1-throwArm)+11*rebound,0,0);
                        KeyAt(j,(id==23?-34:21)*load-69*hit*k,s*(id==23?34*load-33*hit:11*load),s*(9+17*k*coil));
                        KeyAt(j+1,24*load-23*reach,0,0);
                        KeyAt(j+2,27*load-21*hit,-bias*(id==28?1.26f:.63f),s*(9+19*coil));
                        KeyAt(j+3,-8*load+46*reach,0,s*7);KeyAt(j+4,29*load-31*hit,0,0);
                        break;
                    case 19: // Widow's Escort draws two sabres together.
                        Draw(j,s,.63f+.37f*Side(s),56,82);Brace(j+3,s,1);break;
                    case 20: // Quarryman throws both hammer heads downward.
                        Draw(j,s,1,95,76);Brace(j+3,s,1.45f);break;
                    case 24: // Sable Watch keeps the other point on guard.
                        Draw(j,s,Side(s),38,77);Brace(j+3,s,1.2f);break;
                    case 25: // The Judge alternates the weighing arms.
                        Draw(j,s,Side(s),105,83);Brace(j+3,s,1.6f);break;
                    case 29: // First Hunter, a held thrust and late draw cut.
                        Draw(j,s,Side(s),21,89);Brace(j+3,s,1.35f);
                        KeyAt(j+2,62+18*hit,s*(14*coil-46*settle),s*(21*load-13*hit));break;
                    default:
                        bool candle=id==21,thorn=id==22,veil=id==26;
                        float swing=candle?41:thorn?63:veil?84:27;
                        float raise=candle?118:thorn?48:veil?76:89;
                        Draw(j,s,candle||veil?1:Side(s),raise,-1);
                        KeyAt(j+2,23*load-14*reach,s*(19+38*hit),s*(swing*load-39*hit+23*settle));
                        KeyAt(j+3,22*load+8*hit,13*s,-s*(18*coil+17*settle));
                        KeyAt(j+4,14*coil,s*(swing*load-33*reach),s*(22*coil-27*reach));
                        break;
                }
            }
        }
    }
}
