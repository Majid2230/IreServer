"""Check cadence, escapes and summon effects against the supplied Unity math."""
import os
from pathlib import Path
import subprocess
import unittest


SRC = Path(__file__).resolve().parents[1] / 'expansion'
AUDIT = os.environ.get('IRE_BOSS_AUDIT_DIR')
IMAGE = os.environ.get('IRE_BOSS_MONO_IMAGE')

PROBE = r"""
using System;
using System.Collections.Generic;
using UnityEngine;
using Ire;
using Move=Ire.StrikePlan.Move;
using Spell=Ire.StrikePlan.Spell;

class Timing {
    StrikePlan plan=new StrikePlan();
    float timer,age;
    const float Tau=6.2831853f;
    static Vector3 X=Vector3.right,Y=Vector3.up,Z=Vector3.forward,O=Vector3.zero;
    Vector3 lookFX=Z,acrossFX=X,upFX=Y;
    static Color RGB(int c){return Color.white;}
    static float Ease(float u){u=Mathf.Clamp01(u);return u*u*(3-2*u);}
    static void Ensure(bool b,string why){if(!b)throw new Exception(why);}
    int drawn,peak;
// BUDGET
    Vector3[] flight=new Vector3[trailFacets*4];
    Color32[] inkFlight=new Color32[trailFacets*4];
// SOCKETS
// VISUALS
    int checks,geometry,actorCount,cards,beats,react,telegraphs,contacts,threats,choices,chapterMoves;
    float minCast=10,minContact=10,maxCast=0,maxContact=0,minRest=10;
    HashSet<Spell> types=new HashSet<Spell>();
    HashSet<Move> sequences=new HashSet<Move>();
    HashSet<string> first=new HashSet<string>();
    void Effects(Stroke stroke){
        types.Add(plan.spell);
        foreach(float fraction in new[]{.19f,.48f,.78f,.94f,1f,1.1f,1.4f}){
            float dt=plan.warning*(fraction-1);timer=plan.warning+dt;age=2+timer;drawn=0;
            for(int i=0;i<plan.count;i++){
                var z=plan.zones[i];
                SummonFX(z,stroke,i,dt);
                if(dt>=0&&dt<.35f){
                    Discharge(z,stroke,dt);
                    Eruption(z,z.center-plan.origin,stroke,dt,i,plan.count>=3?5:5+stroke.rays);
                }
            }
            if(dt<-.68f)Ensure(drawn==0,"premature spell "+plan.kind);
            if(dt>=-.35f&&dt<=0)Ensure(drawn>0,"static "+plan.kind+" "+fraction);
            // Two glints and a full frame history of ranged trails can coexist.
            int hands=2*(4+2*(history-1));
            Ensure(drawn+4*hands<=flight.Length,"over budget "+plan.kind);
            peak=Math.Max(peak,drawn/4);
            for(int i=0;i<drawn;i++)Ensure(flight[i].sqrMagnitude<1600,"erroneous vertex");
            geometry+=drawn;checks++;
        }
    }
    // Search mirrored ground sectors for an exit without crossing the
    // boss capsule. This isolates the attack itself from the room and
    // simultaneous attacks. It does not model player invulnerability.
    bool Escape(Vector3 start){
        if(!plan.Hits(start))return true;
        threats++;
        for(int k=0;k<48;k++){
            float angle=Tau*k/48;
            Vector3 ray=X*Mathf.Cos(angle)+Z*Mathf.Sin(angle);
            for(float t=.38f;t<3.61f;t+=.146f){
                var end=start+ray*t;
                if(end.magnitude<1.07f)break;
                if(!plan.Hits(end)&&!plan.Hits(end+ray*.14f)&&!plan.Hits(end-ray*.14f))return true;
            }
        }
        return false;
    }
    void Run(int id,int grade){
        actorCount++;
        for(int ch=0;ch<=StrikePlan.FinalStage(id);ch++){
            int slots=StrikePlan.Deck(id,ch,grade);
            for(int j=0;j<slots;j++){
                bool veil=id==12&&j%2==1;
                Move m=StrikePlan.Select(id,ch,j,grade);
                cards++;
                for(int sign=-1;sign<=1;sign+=2){
                    int bmax=1;
                    string cue="";
                    for(int b=0;b<bmax;b++){
                        for(int radius=0;radius<24;radius++){
                            Vector3 target=Z*(1.15f+.38f*radius);
                            plan.SetFor(id,veil,m,b,ch,O,target,3.42f,sign);
                            plan.Tune(grade,ch,false);
                            bmax=plan.beats;
                            Ensure(Escape(target),id+" unsafe "+m+" beat "+b+" radius "+radius);
                            if(radius!=5)continue;
                            if(plan.spell!=Spell.None){
                                Effects(sockets[veil?30:id]);
                                var recycled=new StrikePlan();
                                recycled.spell=plan.spell;
                                recycled.Timing(plan.motion,1,2000,.63f);
                                Ensure(recycled.spell==Spell.None,"stale summon");
                            }
                            if(m>=Move.PearlDive&&m<=Move.WinterVigil){
                                sequences.Add(m);beats++;
                                if(plan.ReaimNext())react++;
                                if(plan.melee){
                                    minContact=Math.Min(minContact,plan.warning);maxContact=Math.Max(maxContact,plan.warning);contacts++;
                                }else{
                                    minCast=Math.Min(minCast,plan.warning);maxCast=Math.Max(maxCast,plan.warning);telegraphs++;
                                }
                                if(b==bmax-1)minRest=Math.Min(minRest,plan.recovery);
                            }
                            cue+="/"+plan.motion;
                            for(int k=0;k<plan.count;k++){
                                var z=plan.zones[k];
                                cue+=z.center.ToString()+z.axis.ToString()+z.radius+"/"+z.halfAngle+"/"+z.inner+"/"+z.width;
                            }
                        }
                    }
                    // World grades reuse the same rig, so test distinct
                    // openers on the highest grade only.
                    if(sign==1 && (j==0||id==12&&j==1) && (id<15||id>17||grade==14)){
                        Ensure(first.Add(cue),"repeated stage opener "+m);chapterMoves++;
                    }
                }
            }
            for(int track=0;track<5;track++){
                var tactics=new Tactics();
                for(int turn=0;turn<slots*3;turn++){
                    bool veil=id==12&&turn%2==1;
                    var target=track==0?Z*1.3f:track==1?Z*8.2f:track==2?Z*2.4f:
                        Z*2.6f+X*(track==3?1:-1)*(turn%2==0?1.54f:-1.54f);
                    var m=tactics.Choose(id,ch,turn,veil,target,track==2?4:0,grade);
                    if((StrikePlan.CloseMove(m)&&target.magnitude>StrikePlan.ContactRange(id))||
                       (turn>=2&&target.magnitude>5.65f&&!tactics.CanReach(m))){
                        m=tactics.AtRange(id,veil,turn);
                        Ensure(!StrikePlan.CloseMove(m),"melee too far "+m);
                    }
                    tactics.Complete();choices++;
                }
            }
        }
    }
    static void Main(){
        var t=new Timing();
        for(int i=0;i<30;i++)if(i>=15&&i<=17){
            for(int j=0;j<=14;j++)t.Run(i,j);
        }else t.Run(i,StrikePlan.Difficulty(i,181101));
        Console.WriteLine("actors {0} cards {1} chapterOpeners {2} threats {3} decisions {4}",t.actorCount,t.cards,t.chapterMoves,t.threats,t.choices);
        Console.WriteLine("signatureMoves {0} beats {1} melee {2} ranged {3} refocus {4}",t.sequences.Count,t.beats,t.contacts,t.telegraphs,t.react);
        Console.WriteLine("melee {0}-{1} ranged {2}-{3} openingMin {4}",t.minContact,t.maxContact,t.minCast,t.maxCast,t.minRest);
        Console.WriteLine("spellFamilies {0} frames {1} vertices {2} peakFXFacets {3}/{4}",t.types.Count,t.checks,t.geometry,t.peak,trailFacets);
        Ensure(t.chapterMoves>=82,"missing phase openings");
        Ensure(t.sequences.Count>=62&&t.contacts>0&&t.react>0,"missing signatures");
        Ensure(t.minCast>=.7f&&t.minContact>=.61f&&t.minRest>=.73f,"lost reaction window");
        Ensure(t.maxCast-t.minCast>.57f&&t.maxContact-t.minContact>.73f,"unvarying cadence");
        Ensure(t.types.Count>=8&&t.checks>0&&t.threats>0,"empty spell coverage");
        Console.WriteLine("Timing and summoning passed");
    }
}
"""


def harness():
    # Run the deployed geometry methods in memory, with no renderer or scene.
    fx = (SRC / 'StrikeEffects.cs').read_text()
    sockets = fx[fx.index('        enum Trace'):fx.index('        // The mesh')]
    budget = fx[fx.index('        const int trailFacets'):fx.index('        Mesh sweepMesh')]
    ink = fx[fx.index('        void StrokeStrip'):fx.index('        void BladeFX')]
    spells = fx[fx.index('        Vector3 ReleasePoint'):fx.index('        void DrawAttackFX')]
    return (PROBE.replace('// SOCKETS', sockets)
            .replace('// BUDGET', budget)
            .replace('// VISUALS', ink + spells))


@unittest.skipUnless(AUDIT and IMAGE, 'Requires supplied Unity assemblies and local Mono')
class SummonMotion(unittest.TestCase):
    def test_phase_openers_escapes_and_spell_meshes(self):
        refs = Path(AUDIT).resolve() / 'ire-audit'
        proc = subprocess.run([
            'docker', 'run', '--rm', '--pull=never', '-i', '--network', 'none',
            '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
            '--tmpfs', '/tmp:rw,size=48m', '-v', f'{refs}:/refs:ro', '-v', f'{SRC}:/src:ro',
            IMAGE, 'sh', '-ec',
            'cat >/tmp/test.cs; ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll; '
            'mcs -out:/tmp/test.exe -r:/refs/UnityEngine.dll /tmp/test.cs /src/Tactics.cs '
            '/src/StrikePlan.cs /src/Combinations.cs; mono /tmp/test.exe',
        ], input=harness(), capture_output=True, text=True, timeout=90)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn('Timing and summoning passed', proc.stdout)
