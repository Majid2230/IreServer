"""Exercise client combat rules against the same Unity math as the game."""
import os
from pathlib import Path
import subprocess
import unittest

SRC = Path(__file__).resolve().parents[1] / 'expansion'
AUDIT = os.environ.get('IRE_BOSS_AUDIT_DIR')
IMAGE = os.environ.get('IRE_BOSS_MONO_IMAGE')

PROBE = r"""
using System;
using UnityEngine;
using Ire;
using Move=Ire.StrikePlan.Move;
class Test {
    static Vector3 p=Vector3.zero,t=Vector3.forward*2.8f;
    static void TestThat(bool pass,string msg){if(!pass)throw new Exception(msg);}
    static void Dodge(int hz){
        var v=new Evasion();
        float dt=1f/hz;
        TestThat(!v.Contact()&&!v.Consume(),"idle");
        v.Advance(true,dt);
        for(int i=0;i<hz*.1f;i++)v.Advance(true,dt);
        TestThat(v.Contact()&&!v.Contact()&&v.Rolls==1,"double reward");
        for(int i=0;i<hz;i++)v.Advance(false,dt);
        TestThat(v.Consume()&&!v.Consume(),"bonus not single-use");
        v.Advance(true,dt);
        for(int i=0;i<hz*.22f;i++)v.Advance(true,dt);
        TestThat(!v.Contact(),"late roll");
        v.Advance(false,dt);v.Advance(true,dt);
        TestThat(v.Contact(),"no new roll");
        for(int i=0;i<hz*2;i++)v.Advance(false,dt);
        TestThat(!v.Consume(),"stale counter");
        var view=new Framing();
        for(int i=0;i<hz;i++){view.Wide(.29f);view.Step(dt,true);}
        TestThat(Math.Abs(view.Step(0,true)-1.29f)<.001,"wide camera");
        for(int i=0;i<hz*2;i++)view.Step(dt,true);
        TestThat(view.Step(0,true)==1,"camera did not restore");
    }
    static void Adapt(){
        foreach(Exchange.Answer a in new[]{Exchange.Answer.Delay,Exchange.Answer.Reach,Exchange.Answer.Repel}){
            var x=new Exchange();
            float distance=a==Exchange.Answer.Reach?8:2;
            for(int j=1;j<=40;j++){
                x.Advance(.1f,distance,a==Exchange.Answer.Delay?j/10:0);
                if(a==Exchange.Answer.Repel&&j%6==0)x.Strike();
            }
            TestThat(x.Pick(distance)==a&&x.Pick(distance)==Exchange.Answer.None,"wrong answer "+a);
            var plan=new StrikePlan();
            plan.SetFor(1,false,Move.Crush,0,2,p,Vector3.forward*distance,3.4f,1);
            Exchange.Shape(plan,a);
            TestThat(plan.Hits(Vector3.forward*distance)&&!plan.Hits(Vector3.right*4)&&
                plan.warning>=1&&!plan.melee&&plan.beats==1,"unclear response "+a);
            for(int id=0;id<31;id++)for(int phase=0;phase<3;phase++)foreach(int side in new int[]{-1,1}){
                int rig=id==30?12:id; Vector3 target=Vector3.forward*distance;
                plan.SetFor(rig,id==30,Move.Crush,0,phase,p,target,3.4f,side);
                Exchange.Shape(plan,a,rig,id==30,phase);
                TestThat(plan.Hits(target)&&plan.warning>=1&&plan.beats==1&&!plan.melee&&plan.travel==0,"bad lock "+id);
                int exits=0;
                for(int j=0;j<32;j++){
                    float angle=j*Mathf.PI/16;
                    Vector3 dir=Vector3.right*Mathf.Cos(angle)+Vector3.forward*Mathf.Sin(angle);
                    if(!plan.Hits(target+dir*1.85f)&&!plan.Hits(target+dir*1.65f))exits++;
                }
                TestThat(exits>=4,"no escape "+id+" "+a+" "+exits);
            }
        }
    }
    static void Parts(){
        foreach(int side in new[]{-1,1}){
            var parts=new Fracture();
            int first=side<0?0:1;
            TestThat(parts.Strike(2,side,0)<0&&parts.Strike(2,side,.1f)<0,"first hit");
            TestThat(parts.Strike(2,side,.1f)==first&&parts.Strike(2,side,.1f)<0,"duplicate part");
            TestThat(parts.Available(2,Move.Shears,1)==(side<0?Move.Reverse:Move.Rake),"wrong claw");
            TestThat(parts.Strike(2,-side,.1f)<0&&parts.Strike(2,-side,.1f)==1-first,"second claw");
            TestThat(parts.lost==3&&!StrikePlan.CloseMove(parts.Available(2,Move.Crush,0)),"phantom clasp");
        }
        foreach(int d in new[]{1,2,8,14})foreach(int mask in d==2?new[]{1,2,3}:new[]{d==1?2:4}){
            var parts=new Fracture{lost=mask};
            Move last=d==1?Move.SoundingDepth:d==2?Move.BrokenJetty:d==8?Move.Unpicked:Move.SixSuns;
            TestThat(parts.Available(d,last,3)==last,"lost phase finisher");
            var broken=new StrikePlan();
            broken.SetFor(d,false,last,0,StrikePlan.FinalStage(d),p,t,3.5f,1);
            parts.Adapt(d,broken);
            TestThat(broken.beats==(d==14?6:d==8?5:4),"shortened after break");
            if(d<3)TestThat(!broken.melee&&broken.Hits(t)&&broken.warning>1.3f&&broken.power<3000,"phantom limb");
            var plan=new StrikePlan();
            for(int stage=0;stage<=StrikePlan.FinalStage(d);stage++)
            for(int turn=0;turn<StrikePlan.Deck(d,stage);turn++){
                Move m=parts.Available(d,StrikePlan.Select(d,stage,turn),turn);
                for(int b=0;b==0||b<plan.beats;b++){
                    plan.SetFor(d,false,m,b,stage,p,t,3.5f,1);
                    parts.Adapt(d,plan);
                    TestThat(plan.count>0&&plan.power>0,"empty replacement");
                    if(!plan.melee||d!=1&&d!=2)continue;
                    TestThat(plan.count==1&&plan.motion!=StrikePlan.Motion.Clasp,"clasp remained");
                    var axis=plan.zones[0].axis;
                    TestThat(mask==1&&axis.x>.18f||mask==2&&axis.x<-.18f,"lost limb "+d+" "+m+" "+mask);
                }
            }
        }
    }
    static void Field(int hz){
        float dt=1f/hz;
        foreach(bool visible in new[]{false,true}){
            var h=new Hazard();
            h.Start(1,p,Vector3.forward);
            int pulses=0;
            for(int i=0;i<hz*4;i++){
                var point=h.beat==0?t:t*2;
                if(h.Advance(dt,visible,point)>0){
                    TestThat(i*dt>1,"instant shock");
                    pulses++;
                }
            }
            TestThat(pulses==(visible?2:0)&&!h.Active,"pulse count");
            h.Start(8,p,Vector3.right);int burn=0;
            for(int i=0;i<hz*8;i++){
                TestThat(!h.zone.Contains(t),"thread outside");
                if(h.Advance(dt,visible,Vector3.right*6)>0){TestThat(i*dt>=1.2,"instant burn");burn++;}
            }
            TestThat((visible?burn>=3&&burn<=5:burn==0)&&!h.Active,"thread duration");
            h.Start(14,p,Vector3.forward);burn=0;
            for(int i=0;i<hz*30;i++){
                if(h.Advance(dt,visible,Vector3.forward*7)>0){TestThat(i*dt>9,"sun too fast");burn++;}
                TestThat(!h.zone.Contains(t),"lost safe center");
            }
            TestThat(h.zone.inner>=4.23f&&h.zone.inner<=4.25f&&(visible?burn>5:burn==0),"sun edge");
            h.Start(14,p,Vector3.forward,h.SunAge);
            TestThat(h.zone.inner<=4.25f&&h.Advance(dt,true,t*3)==0,"missing restart warning");
        }
    }
    static void Ground(int hz){
        float dt=1f/hz;
        var h=new Hazard();
        int fields=0;
        for(int id=0;id<31;id++)if(Hazard.LeavesScar(id)){
            fields++;
            foreach(int sign in new[]{-1,1})
            for(int mode=0;mode<5;mode++){
                h.Mark(id,p,t,Vector3.forward,sign);
                int hits=0,steps=0;
                for(int i=0;i<hz*10&&h.Active;i++){
                    var z=h.zone;
                    int was=h.beat;
                    Vector3 danger=z.Point(.5f,.5f);
                    TestThat(z.Contains(danger),"no live center "+id);
                    // A sidestep or roll can always reach safety from the middle.
                    Vector3 exit=z.Lane?danger+z.Right*(z.width+.22f):
                        danger+z.axis*((z.radius-z.inner)*.5f+.22f);
                    TestThat(!z.Contains(exit)&&(exit-danger).magnitude<1.75f,"unreachable exit "+id);
                    bool visible=mode!=1&&(mode!=3||h.time>=h.Warmup);
                    int rate=h.Advance(dt,visible,mode==2?exit:mode==4?danger+Vector3.up*3:danger);
                    if(rate>0){
                        TestThat(rate<=2550&&h.Burning&&h.time>=1,"field rate or timing "+id);
                        hits++;
                    }
                    if(was!=h.beat){
                        TestThat(!h.Burning&&(!h.Active||h.time==0),"warning not reset");
                        steps++;
                    }
                }
                TestThat(!h.Active&&hits==(mode==0?1:0),"unexpected terrain hit "+id+" "+hz+" "+mode+" "+hits);
                TestThat(steps==(id==5?1:id==6||id==9||id==13?3:2),"wrong field beats "+id);
            }
        }
        TestThat(fields==11,"new terrain coverage");
        h.Mark(5,p,t,Vector3.forward,1);
        for(int n=0;n<10;n++)TestThat(h.Advance(0,true,t)==0&&h.time==0,"paused");
        TestThat(h.Advance(1.7f,true,t)==0,"stall damage");
        for(int n=0;n<5*hz;n++)TestThat(h.Advance(dt,true,t)==0,"skipped warning");
        h.Mark(5,p,t,Vector3.forward,1);
        for(int n=0;n<hz*2;n++)TestThat(h.Advance(dt,true,t+Vector3.right*2)==0,"off line");
        TestThat(h.Burning&&h.Advance(.10f,true,t)==0,"no crossing grace");
        TestThat(h.Advance(.05f,true,t+Vector3.right*2)==0,"late fire");
        h.Start(1,p,Vector3.forward);
        TestThat(!h.Scar&&h.Warmup>1.2f,"stale field");
    }
    static void Team(){
        var ward=new KnightWard();
        ward.Advance(1,true,true);
        TestThat(!ward.Shielded&&ward.Linked,"early shield");
        ward.Advance(.45f,true,true);TestThat(ward.Shielded,"missing ward");
        ward.Interrupt();ward.Advance(6,true,true);TestThat(!ward.Linked,"lost silence");
        for(int i=0;i<40;i++)ward.Advance(.1f,true,true);
        TestThat(ward.Shielded,"ward never restored");
        ward.Advance(.2f,true,false);TestThat(!ward.Shielded,"lone knight");
        var a=new StrikePlan();var b=new StrikePlan();
        Concert.Together(a,false,p,Vector3.forward);
        Concert.Together(b,true,p,Vector3.right);
        TestThat(a.Hits(p)&&b.Hits(p)&&!a.Hits(t+Vector3.right*2)&&!b.Hits(t+Vector3.right*2)&&
          b.warning-a.warning>.55f,"unsafe dual cast");
        for(int i=0;i<3;i++){
            Concert.Echo(a,Concert.Form(i),p,t,1);
            TestThat(!a.melee&&a.beats==1&&a.power<3000&&a.warning>1.5f&&a.count>0,"unsafe echo");
            TestThat(!a.Hits(Vector3.right*17),"unbounded echo");
        }
    }
    static void Main(){
        TestThat(BridgeRules.Damage(0,0,-1)==10000,"standard altered");
        TestThat(BridgeRules.Damage(1,25,0)==11500&&BridgeRules.Damage(1,25.1f,0)==8500,"ember timeout");
        TestThat(BridgeRules.Damage(2,0,.46f)==7200&&BridgeRules.Damage(2,1,-1)==12000,"flank arcs");
        Adapt();Parts();Team();
        foreach(int hz in new[]{12,30,60,120}){Dodge(hz);Field(hz);Ground(hz);}
        Console.WriteLine("Exchanges passed");
    }
}
"""


@unittest.skipUnless(AUDIT and IMAGE, 'Requires supplied Unity assemblies and local Mono')
class CombatExchange(unittest.TestCase):
    def test_exchange_windows(self):
        refs = Path(AUDIT).resolve() / 'ire-audit'
        proc = subprocess.run([
            'docker', 'run', '--rm', '--pull=never', '-i', '--network', 'none',
            '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
            '--tmpfs', '/tmp:rw,size=48m', '-v', f'{refs}:/refs:ro', '-v', f'{SRC}:/src:ro',
            IMAGE, 'sh', '-ec',
            'cat >/tmp/test.cs; ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll; '
            'mcs -out:/tmp/test.exe -r:/refs/UnityEngine.dll /tmp/test.cs /src/CombatRules.cs /src/BridgeRules.cs '
            '/src/StrikePlan.cs /src/Combinations.cs; mono /tmp/test.exe',
        ], input=PROBE, capture_output=True, text=True, timeout=90)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn('Exchanges passed', proc.stdout)
