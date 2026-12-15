using System;
using System.Collections.Generic;
using UnityEngine;

namespace Ire
{
    public sealed partial class Journey
    {
        static Color Ink(int c){return new Color32((byte)(c>>16),(byte)(c>>8),(byte)c,255);}
        static Color gold=Ink(0xf9c478),paper=Ink(0xf0e5d3),shell=Ink(0x191821),teal=Ink(0x95ddd5),
            rust=Ink(0x9b583f),bronze=Ink(0x665046),muted=Ink(0xb7a99f);
        static string[] tabs={"Boss Codex","Equipment","After battle","Challenges"};
        static string[] metrics={"Damage dealt","Damage per second","Strongest hit","Hits  /  critical hits",
            "Damage over time","Damage taken","Prevented damage","Hits taken","Potions  /  revives","Breaks  /  parts earned"};
        GUIStyle face,touch;
        static void Box(float x,float y,float w,float h,Color c){
            GUI.color=c;GUI.DrawTexture(new Rect(x,y,w,h),Texture2D.whiteTexture);GUI.color=Color.white;
        }
        void Text(float x,float y,float w,float h,string text,int size,Color color,bool center=false){
            face.fontSize=size;face.normal.textColor=color;
            face.alignment=center?TextAnchor.MiddleCenter:TextAnchor.MiddleLeft;
            GUI.Label(new Rect(x,y,w,h),text,face);
        }
        bool Button(float x,float y,float w,float h,string label,bool chosen=false,int size=22){
            var area=new Rect(x,y,w,h);
            bool hover=area.Contains(Event.current.mousePosition);
            Box(x,y,w,h,chosen?gold:hover?rust:bronze);
            Box(x+2,y+2,w-4,h-4,chosen?Ink(0x523128):hover?Ink(0x423032):Ink(0x29242c));
            Text(x+3,y+1,w-6,h-2,label,size,chosen?gold:paper,true);
            return GUI.Button(area,"",touch);
        }
        void Developer(){
            Text(56,30,640,64,"Developer controls",34,gold);
            if(Button(767,31,141,55,waiting?"Syncing":syncing?"Retry":"Done")&&!waiting){if(syncing)Refresh(0);else Close();}
            Box(55,109,850,2,rust);
            Text(60,124,590,48,"Unlimited HP",28,paper);
            Text(60,170,600,49,"This device only. Your maximum HP stays the same.",20,muted);
            if(Button(704,136,197,72,PracticeHP.Enabled?"On":"Off",PracticeHP.Enabled,26))
                PracticeHP.Set(!PracticeHP.Enabled);
            Box(55,237,850,1,bronze);
            Text(60,250,595,48,"Unlimited resources",28,paper);
            Text(60,302,605,68,"Refill currency, owned materials and shards. Remove unused refills and borrowed sockets when switched off.",19,muted);
            if(Button(704,269,197,72,waiting?"Syncing":!known?"Retry":loan?"On":"Off",loan&&known,26)&&!waiting)
                Refresh(!known?0:loan?2:1);
            Box(55,388,850,1,bronze);
            Text(60,398,604,48,"Virtual shop    /    "+(known?shop:"Checking balance"),23,teal);
            if(known&&!loan&&shop=="Unlimited"&&Button(634,399,268,52,"Restore $100 daily",false,19)&&!waiting)Refresh(2);
            string note=waiting?"Syncing your settings with the local server...":message!=""?message:
                loan?"Refilling "+slots+" stacks. Switching off also restores the $100 daily shop limit.":
                "Supplies follow your character on both devices. Changes take effect immediately.";
            Text(60,460,840,70,note,20,message!=""?gold:paper);
        }
        int Mark(int card,Dictionary<int,int> map){return map.ContainsKey(card)?map[card]:0;}
        void Turn(int step,bool chapter){
            int n=FieldNotes.Rows.Length;
            string start=FieldNotes.Rows[page][1];
            do{page=(page+step+n)%n;}while(chapter&&FieldNotes.Rows[page][1]==start);
            if(chapter&&step<0)while(page>0&&FieldNotes.Rows[page-1][1]==FieldNotes.Rows[page][1])page--;
            drop=0;
        }
        void Codex(){
            var row=FieldNotes.Rows[page];
            int card=int.Parse(row[0]),count=Math.Max(Mark(card,wins),PlayerPrefs.GetInt(Key("clear."+card),0));
            bool found=count>0||PlayerPrefs.GetInt(Key("seen."+card),0)>0;
            if(Button(39,110,64,55,"<<"))Turn(-1,true);
            Text(107,110,177,55,row[1],24,gold,true);
            if(Button(287,110,64,55,">>"))Turn(1,true);
            if(Button(372,110,65,55,"<"))Turn(-1,false);
            Text(441,109,402,56,row[2],row[2].Length>23?20:25,paper,true);
            if(Button(850,110,68,55,">"))Turn(1,false);
            Box(39,180,316,285,Ink(0x25222c));
            var pic=BossPortrait.Portrait(int.Parse(row[9]));
            float offset=pic==null?213:274;
            if(pic!=null)GUI.DrawTexture(new Rect(152,182,89,89),pic);
            Text(52,offset,294,34,"Attacks",18,gold);
            Text(52,offset+32,290,48,row[3]+"  /  "+row[4],19,paper);
            Text(52,offset+86,290,32,"Weaknesses",18,gold);
            Text(52,offset+119,290,61,found?row[5]+"  /  "+row[6]:"Encounter this boss to reveal.",20,teal);
            Box(373,180,545,285,Ink(0x211e27));
            string[] lines=row[10].Split('\n');
            int pages=(lines.Length+5)/6;
            Text(391,188,350,43,"Drops     "+(drop+1)+" / "+pages,21,gold);
            if(pages>1){
                if(Button(760,186,66,45,"<"))drop=(drop+pages-1)%pages;
                if(Button(837,186,65,45,">"))drop=(drop+1)%pages;
            }
            for(int i=0;i<6&&i+drop*6<lines.Length;i++){
                string l=lines[i+drop*6];
                Text(391,234+36*i,510,35,l,l.Length>40?17:20,paper);
            }
            Text(42,465,318,46,"Wins   "+count+"      Parts   "+Parts(card),20,gold);
            int bits=Mark(card,badges);
            {
                string[] titles={"First clear","No potion","Five wins"};
                for(int i=0;i<3;i++){
                    bool set=(bits&(1<<i))!=0;
                    Text(380+179*i,466,178,44,(set?"+ ":"- ")+titles[i],19,set?teal:muted,true);
                }
            }
            Text(42,508,875,34,waiting?"Syncing...":message!=""?message:row[1]=="World"?
                "G = grade. Regular and Bonus are day-specific. Cycle lists the possible rotating drops.":"Mastery awards a Rift Shard, a part or Amber, then Greater Amber. Each reward pays once.",17,muted);
        }
        void Report(){
            string[] report=PlayerPrefs.GetString(Key("last"),"").Split('|');
            if(report.Length!=11){Text(50,210,860,104,"Finish a battle to see its report here.",24,paper,true);return;}
            Text(45,109,865,66,report[0],26,gold,true);
            for(int i=0;i<10;i++){
                int x=i<5?42:487,y=190+66*(i%5);
                Box(x,y,430,61,i%2==0?Ink(0x28242c):Ink(0x221e27));
                Text(x+14,y,248,60,metrics[i],20,muted);
                Text(x+259,y,162,60,report[i+1],21,teal,true);
            }
        }
        void Panel(){
            Box(-1500,-1500,3960,3570,new Color(0,0,0,.83f));
            Box(12,9,936,552,bronze);Box(14,11,932,548,shell);
            if(title!=null){Developer();return;}
            if(game!=null)Text(47,30,580,57,"Battle report",30,gold);
            else for(int i=0;i<tabs.Length;i++){
                if(Button(38+191*i,30,182,58,tabs[i],tab==i,21)){
                    if(i==3){Close();Gauntlet.Open();return;}
                    Relics.Dismiss();tab=i;
                }
            }
            if(Button(816,30,104,58,"Close",false,20)){Close();return;}
            Box(40,99,878,2,bronze);
            if(game!=null||tab==2)Report();
            else if(tab==0)Codex();
            else Relics.Draw(new Rect(30,113,900,432));
        }
        void OnGUI(){
            if(current!=this)return;
            if(!open&&!(Ready()||game!=null&&finished&&results!=null&&results.gameObject.activeInHierarchy))return;
            if(face==null){
                face=new GUIStyle(GUI.skin.label);face.wordWrap=true;face.clipping=TextClipping.Clip;
                touch=new GUIStyle(GUIStyle.none);
            }
            var mat=GUI.matrix;var tint=GUI.color;int depth=GUI.depth;
            try{
                float s=Mathf.Min(Screen.width/960f,Screen.height/570f);
                GUI.depth=-5400;
                GUI.matrix=Matrix4x4.TRS(new Vector3((Screen.width-960*s)/2,(Screen.height-570*s)/2,0),
                    Quaternion.identity,new Vector3(s,s,1));
                if(open)Panel();
                else if(title!=null){
                    if(Button(739,18,206,62,"Developer"))open=true;
                }else if(Button(788,15,157,51,"Report",false,20))open=true;
            }finally{GUI.matrix=mat;GUI.color=tint;GUI.depth=depth;}
        }
    }
}
