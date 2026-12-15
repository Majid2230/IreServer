using System;
using UnityEngine;
namespace Ire
{
    public sealed partial class BossArt
    {
        // Gate by current actor and encounter. The same prefab may be used by
        // an original enemy immediately afterwards, even in the same room.
        public static bool Replaces(MoveController source)
        {
            var monster=source as MonsterController;
            if(monster==null||Design(monster.MonsterIndex)<0)return false;
            var art=monster.GetComponent<BossArt>();
            return art!=null&&art.actor==monster&&art.design==Design(monster.MonsterIndex)
                &&(art.pending||art.driven);
        }
        public static bool BlocksCommand(MoveController source,Command cmd)
        {
            return (cmd>=Command.Attack1||cmd==Command.BackStep||cmd==Command.RightStep
                ||cmd==Command.ForwardStep||cmd==Command.LeftStep)&&Replaces(source);
        }
        public static bool HostComponent(Component item)
        {
            if(item==null)return false;
            for(Transform t=item.transform;t!=null;t=t.parent){
                var source=t.GetComponent<MoveController>();
                if(source!=null)return Replaces(source);
            }
            return false;
        }

        Renderer[] borrowed;
        bool[] activeBefore;
        AudioSource[] previousAudio;
        bool[] mutedBefore;
        AudioSource voice;
        AudioClip[] cues;
        int spoken;
        float lastCry;
        bool ended;
        void RememberHost(){
            // Include disabled attachments. Some are toggled on by clips and
            // were invisible when the original body was first collected.
            borrowed=actor.GetComponentsInChildren<Renderer>(true);
            activeBefore=new bool[borrowed.Length];
            for(int i=0;i<borrowed.Length;i++){
                if(borrowed[i]==null||borrowed[i].gameObject.name=="Shadow"){borrowed[i]=null;continue;}
                activeBefore[i]=borrowed[i].enabled;
            }
            previousAudio=actor.GetComponentsInChildren<AudioSource>(true);
            mutedBefore=new bool[previousAudio.Length];
            for(int i=0;i<previousAudio.Length;i++)
                if(previousAudio[i]!=null)mutedBefore[i]=previousAudio[i].mute;
        }
        void RetireHost(){
            RefreshHost();
            foreach(var old in actor.GetComponentsInChildren<PlayAudio>(true))if(old!=null)old.Stop();
            if(actor.commandQueue!=null)actor.commandQueue.Clear();
            spoken=0;lastCry=-1;ended=false;
            try{
                voice=body.gameObject.AddComponent<AudioSource>();
                voice.playOnAwake=false;voice.loop=false;voice.spatialBlend=.25f;
                voice.minDistance=5f;voice.maxDistance=28f;voice.dopplerLevel=0;
                cues=new AudioClip[5];
                for(int k=0;k<cues.Length;k++){
                    float[] samples=Signal(design,k);
                    var clip=AudioClip.Create("Court"+design+"-"+k,samples.Length,1,22050,false);
                    cues[k]=clip;
                    if(clip==null||!clip.SetData(samples,0))throw new InvalidOperationException("clip unavailable");
                }
                UnityEngine.Debug.Log("[Ire] host isolated "+actor.MonsterIndex+" sounds "+cues.Length);
            }catch(Exception e){CloseVoice();UnityEngine.Debug.LogWarning("[Ire] silent cues "+e.Message);}
        }
        void RefreshHost(){
            if(borrowed!=null)for(int i=0;i<borrowed.Length;i++)
                if(borrowed[i]!=null&&borrowed[i].enabled)borrowed[i].enabled=false;
            if(previousAudio!=null)for(int i=0;i<previousAudio.Length;i++)
                if(previousAudio[i]!=null&&!previousAudio[i].mute)previousAudio[i].mute=true;
        }
        void CloseVoice(){
            if(voice!=null){voice.Stop();Destroy(voice);}
            voice=null;
            if(cues!=null)foreach(AudioClip clip in cues)if(clip!=null)Destroy(clip);
            cues=null;
        }
        void RestoreHost(){
            CloseVoice();
            if(borrowed!=null)for(int i=0;i<borrowed.Length;i++)
                if(borrowed[i]!=null)borrowed[i].enabled=activeBefore[i];
            if(previousAudio!=null)for(int i=0;i<previousAudio.Length;i++)
                if(previousAudio[i]!=null)previousAudio[i].mute=mutedBefore[i];
            borrowed=null;activeBefore=null;previousAudio=null;mutedBefore=null;
        }

        // Original pitched percussion and noisy resonances. Never use the
        // monster sound bank, the shared Unity random generator or a microphone.
        public static float[] Signal(int id,int cue){
            int count=cue==0?6400:cue==1?7150:cue==2?14100:cue==3?3400:16500;
            float[] pcm=new float[count];
            int school=house[id];
            double root=(school==0?84:school==1?109:135)+(id*31%43);
            double color=school==0?1.507:school==1?2.718:1.995;
            double f=root*(cue==0?1.72:cue==1?.81:cue==2?1.16:cue==3?1.34:.88);
            double a=0,n=0,hiss=0;
            uint seed=(uint)(119+id*79+cue*509);
            for(int i=0;i<count;i++){
                double x=(double)i/count;
                seed=unchecked(seed*1664525U+1013904223U);
                double b=(seed>>8)/8388608.0-1.0;
                n=.88*n+.12*b;hiss=.44*hiss+.56*b;
                double mod=cue==0?.7+.62*x:cue==1?.66+2.2*Math.Exp(-29*x):
                    cue==2?.86+.32*x:cue==3?.79+.81*Math.Exp(-13*x):1.26-.85*x;
                a+=2*Math.PI/22050*f*mod;
                double env=Math.Min(1,x*(cue==0?13:cue==2?24:120))*Math.Min(1,(1-x)*8);
                env*=Math.Exp(-x*(cue==1||cue==3?4.7:cue==0?1.35:2.35));
                double tone=.45*Math.Sin(a)+.21*Math.Sin(color*a+.25*Math.Sin(.25*a));
                tone+=.12*Math.Sin(a*(3.4+.1*(id%5)))*Math.Exp(-6*x);
                double grain=cue==1||cue==3?hiss*.44*Math.Exp(-12*x)+.76*n:.7*n;
                pcm[i]=(float)(env*(tone+grain)*.66);
            }
            return pcm;
        }
        void Cue(int index,float volume,float pitch){
            if(voice==null||cues==null||!voice.isActiveAndEnabled||GameCore.etcVolume<=0)return;
            voice.volume=Mathf.Clamp01(GameCore.etcVolume);
            voice.pitch=pitch;
            voice.PlayOneShot(cues[index],volume);
        }
        void VoiceStep(){
            if(actor==null||actor.HP==null||ended||gm==null||gm.IsSuspend)return;
            if(!actor.HP.IsAlive){ended=true;Cue(4,.71f,.86f);return;}
            if(actor.DetectDistance<=0)return;
            if(phase>spoken){
                spoken=phase;Cue(2,.73f,phase==1?1.08f:.87f);
                UnityEngine.Debug.Log("[Ire] phase "+actor.MonsterIndex+" "+(phase+1));
            }else if(flinch>.73f&&age-lastCry>.42f){lastCry=age;Cue(3,.36f,.96f+phase*.05f);}
        }
        void WarnCue(){if(plan.power>0)Cue(0,plan.melee?.55f:.36f,trial.active?.8f:plan.melee?1.47f:1f+.07f*phase);}
        void StrikeCue(){if(plan.power>0)Cue(1,.61f,.93f+.06f*phase+.041f*(plan.beat%3));}
    }
}
