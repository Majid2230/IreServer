using System;
using System.Text;
using UnityEngine;
namespace Ire
{
    public sealed partial class Crossroads
    {
        FrontierRound bout;
        FrontierArt venue;
        StringBuilder log=new StringBuilder(1500);
        Vector2 hero,enemy,aim;
        int tint,health,held,queued,direction;
        bool paused,ready,finishing;
        float tick,lastFrame,stride,swing,attack,hurt,counter;
        string pending;
        void Done(){
            if(venue!=null)venue.Close();venue=null;
            bout=null;pending=null;finishing=false;
        }
        void Exit(){
            showing=false;Done();
        }
        void OnDisable(){Exit();}
        void OnApplicationPause(bool pause){if(pause)paused=true;}
        void Begin(){
            Done();
            var args=board.Split(',');
            health=int.Parse(args[4]);tint=int.Parse(args[5]);
            bout=new FrontierRound(int.Parse(args[0]),int.Parse(args[1]),int.Parse(args[2]),int.Parse(args[3]),health);
            venue=new FrontierArt();
            hero=new Vector2(-3.7f,0);enemy=new Vector2(3.55f,0);
            tick=stride=swing=attack=hurt=counter=0;
            direction=held=queued=0;aim=Vector2.zero;
            paused=false;ready=false;
            log.Length=0;
            lastFrame=Time.realtimeSinceStartup;
            venue.Draw(bout,tint,hero,enemy,0,0,0,false);
        }
        void Point(Vector2 point,bool down){
            float scale=Mathf.Min(Screen.width/960f,Screen.height/570f);
            float x=(point.x-Screen.width*.5f)/scale+480,y=(Screen.height*.5f-point.y)/scale+285;
            if(y>=423 && x>=493){
                if(x<652)held=16;
                if(down)queued=x<652?16:x<806?32:48;
            }else if(x<480&&y>100){
                Vector2 delta=new Vector2(x-123,440-y);
                if(delta.sqrMagnitude>230){
                    aim=delta.normalized;
                    direction=(Mathf.RoundToInt(Mathf.Atan2(aim.y,aim.x)*4/Mathf.PI)+8)%8+1;
                }
            }
        }
        void Drive(){
            float now=Time.realtimeSinceStartup,dt=Mathf.Clamp(now-lastFrame,0,.16f);
            lastFrame=now;
            if(waiting||error||paused||finishing||!ready||bout==null)return;
            held=direction=0;aim=Vector2.zero;
            if(Input.touchCount>0){
                for(int i=0;i<Input.touchCount;i++){
                    var f=Input.GetTouch(i);
                    if(f.phase!=TouchPhase.Ended&&f.phase!=TouchPhase.Canceled)Point(f.position,f.phase==TouchPhase.Began);
                }
            }else if(Input.GetMouseButton(0))Point(Input.mousePosition,Input.GetMouseButtonDown(0));
            int a=(Input.GetKey(KeyCode.D)?1:0)-(Input.GetKey(KeyCode.A)?1:0);
            int b=(Input.GetKey(KeyCode.W)?1:0)-(Input.GetKey(KeyCode.S)?1:0);
            if(a!=0||b!=0)for(int i=1;i<=8;i++)if(FrontierRound.DX[i]==a&&FrontierRound.DY[i]==b)direction=i;
            if(Input.GetKey(KeyCode.J))held=16;
            if(Input.GetKeyDown(KeyCode.K))queued=32;
            if(Input.GetKeyDown(KeyCode.L))queued=48;
            tick+=dt;
            var s=bout;
            while(tick>=.1f&&s.Result()==0){
                int input=direction+(queued!=0?queued:held);
                log.Append(FrontierRound.Codes[input]);
                int hp=s.hp,wind=s.wind,counts=s.counters;
                s.Tick(input);
                if(s.cd==FrontierRound.CD[s.cls])swing=1;
                if(s.hp<hp)hurt=.36f;
                if(wind==1)attack=1;
                if(s.counters>counts)counter=.65f;
                tick-=.1f;queued=0;
            }
            stride=direction==0?0:Mathf.Sin(now*15);
            swing=Mathf.Max(0,swing-dt*3);attack=Mathf.Max(0,attack-dt*3);hurt=Mathf.Max(0,hurt-dt);counter=Mathf.Max(0,counter-dt);
            hero=Vector2.Lerp(hero,new Vector2(s.x*.01f,s.y*.01f),dt*16);
            enemy=Vector2.Lerp(enemy,new Vector2(s.u*.01f,s.v*.01f),dt*16);
            venue.Draw(s,tint,hero,enemy,stride,swing,attack,hurt>0);
            if(s.Result()!=0){finishing=true;pending=log.ToString();Send(220);}
        }
        void Pad(float x,string word,int cooldown,int c){
            Rectangle(x,432,144,108,Ink(cooldown>0?0x45353c:c));
            Rectangle(x+3,435,138,102,Ink(0x211e29));
            if(cooldown>0)Rectangle(x+3,528,138*Mathf.Min(1,cooldown/17f),8,Ink(c));
            Text(x,437,144,96,cooldown>0?word+"\n"+(cooldown*.1f).ToString("0.0"):word,24,cooldown>0?blue:paper);
        }
        void Live(){
            var s=bout;
            if(s==null)return;
            Rectangle(0,0,960,68,Ink(0x15121c));
            Meter(16,12,245,Mathf.Max(0,s.hp),health,blue,red=="1"?"DRILL":"YOU");
            Meter(581,12,238,Mathf.Max(0,s.foe),s.full,Ink(0xf45440),"FOE");
            Text(269,1,307,36,title,24,gold);
            string room=s.op<8?"Arena":"Hall "+(s.room+1)+"/3";
            Text(262,35,319,30,room+"   /   "+(150-s.t/10)+"s",20,paper);
            if(Button(834,5,120,58,"Pause",-1))paused=true;
            if(!ready||paused||finishing){
                Rectangle(124,113,712,333,Ink(0x9a7354));Rectangle(127,116,706,327,Ink(0x1b1823));
                if(finishing){
                    Text(145,196,670,138,s.Result()>0?"Victory\nChecking the battle...":"Defeat\nReturning to camp...",31,gold);
                }else{
                    Text(145,126,670,57,paused?"Paused":s.op>=8?"Light both seals and defeat the keeper":"Defeat your rival",29,gold);
                    string advice=s.op==8?"Leave the center lane when it floods.":s.op==9?"Step clear of the furnace vents.":s.op==10?"Return to the middle when the edges flare.":s.op==0?"Plant the Lantern. Recall it with your foe inside.":"When blocked, move a step or recall your light.";
                    Text(155,180,650,145,"Move on the left. Hold Strike in reach.\nDodge on impact to counter.\n"+advice,24,paper);
                    if(Button(160,337,302,76,paused?"Resume":"Fight",-1)){ready=true;paused=false;queued=0;lastFrame=Time.realtimeSinceStartup;}
                    if(Button(498,337,302,76,"Retreat",-1))Send(1);
                }
                return;
            }
            string warn=s.wind>0?(s.shape==1?"Line":s.shape==3?"Ring":s.shape==0?"Sweep":"Blast")+"   "+(s.wind*.1f).ToString("0.0")+"s":
                s.marks!=3?"Stand on both gold seals":"";
            if(s.guard==3){
                Rectangle(242,388,476,37,Ink(0x241926));
                Text(243,388,474,37,"Guard! Move a step or recall your light.",22,blue);
            }
            if(hurt>0)warn="Hit!";
            if(counter>0)warn="Counter!";
            if(warn!=""){
                Rectangle(320,72,320,36,Ink(0x1c1821));
                Text(321,72,318,36,warn,22,counter>0?blue:gold);
            }
            Rectangle(31,351,184,184,new Color(.08f,.06f,.13f,.7f));
            Rectangle(115,365,16,155,Ink(0x544448));Rectangle(45,434,156,16,Ink(0x544448));
            Rectangle(96+aim.x*57,414-aim.y*57,54,54,Ink(0xa2886c));
            Pad(495,"Strike",s.cd,0xec714a);Pad(650,"Dodge",s.dodge,0x61bccc);Pad(805,s.lamp>0?"Recall":"Lantern",s.gate,0xf1c175);
        }
    }
}
