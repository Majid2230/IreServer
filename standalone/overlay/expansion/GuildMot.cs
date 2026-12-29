using System;
using System.Collections;
using UnityEngine;

namespace Ire {
    // The stock BMNet result screen always looks up Step 1. Keep its collection button
    // and navigation, and bind the labels to the step earned by this raid.
    public sealed class GuildMot : MonoBehaviour {
        int generation;
        static GuildMot Bind(GuildRaidTabControl view){
            var ui=view.GetComponent<GuildMot>();
            if(ui==null)ui=view.gameObject.AddComponent<GuildMot>();
            ui.generation++;
            return ui;
        }
        void OnDisable(){generation++;}
        public static void Progress(GuildRaidTabControl view,int step){
            if(step<1 || step>3)return;
            Bind(view);
            view.progressName.Text="Mot   /   "+MotPayout.Chests[step-1]+" chests   /   x"+step+" parts";
        }
        public static void Summon(GuildRaidTabControl view){
            Bind(view);
            view.summonStory.Text="Break Mot's crown, scythe and claw. Step 1, 2 and 3 give "+
                MotPayout.Chests[0]+", "+MotPayout.Chests[1]+" and "+MotPayout.Chests[2]+
                " Black Chests. Deal half the raid HP on a step or higher to earn its rewards.";
        }
        public static void Ranks(GuildRaidTabControl view){
            for(int i=0;i<view.contributionGroup.Length && i<5;i++){
                var group=view.contributionGroup[i];
                if(group==null)continue;
                string title,detail;
                if(i<3){
                    title="Step "+(i+1)+"   /   x"+(i+1)+" parts";
                    detail=MotPayout.Chests[i]+" chests  +  "+MotPayout.Tribute[i]+" tribute";
                    if(i>0)detail+="  /  "+MotPayout.Chance[i]+"% set";
                }else if(i==3){
                    title="Mixed attempts";detail="Deal half the HP here or higher.";
                }else{
                    title="Deathly Set";detail="Bonus box sent by mail.";
                }
                for(int j=0;j<group.Controls.Count;j++){
                    dfLabel label=group.Controls[j] as dfLabel;
                    if(label==null)continue;
                    if(label.name=="Group")label.Text=title;
                    if(label.name=="Reward")label.Text=detail;
                }
            }
        }
        public static void Result(GuildRaidTabControl view){
            var ui=Bind(view);
            if(view.resultReward.Text=="-" || WebController.Instance==null)return;
            ui.StartCoroutine(ui.Read(view,ui.generation));
        }
        IEnumerator Read(GuildRaidTabControl view,int token){
            long character=WebController.Instance.character_sn;
            string packet="{\"pid\":91551,\"packet\":{\"profile\":\""+LocalServices.Profile()+
                "\",\"character\":"+character+",\"action\":0,\"step\":0}}";
            string reply="";
            float deadline=Time.realtimeSinceStartup+12f;
            using(var web=new WWW(LocalServices.Region,System.Text.Encoding.UTF8.GetBytes(packet))){
                while(!web.isDone && token==generation && Time.realtimeSinceStartup<deadline)yield return null;
                if(web.isDone && string.IsNullOrEmpty(web.error))reply=web.text;
            }
            if(token!=generation || view==null || WebController.Instance==null ||
               character!=WebController.Instance.character_sn)yield break;
            var fields=reply.Split('|');
            if(reply=="N")yield break;
            if(fields.Length!=5 || fields[0]!="R"){
                view.resultReward.Text="Reopen to check your reward";
                yield break;
            }
            view.resultName.Text="Mot   /   Step "+fields[1];
            view.resultReward.Text=fields[2]+" chests  +  "+fields[3]+" tribute";
            if(fields[4]!="0"){
                string set=fields[4]=="160020"?"A":fields[4]=="160021"?"B":"C";
                view.resultName.Text+="  +  Set "+set+" by mail";
            }
        }
    }
}
