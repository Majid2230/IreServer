using System;
using System.Collections;
using UnityEngine;
using BMNet;

namespace Ire
{
    public sealed partial class Journey
    {
        void OnApplicationPause(bool paused){
            if(!paused && camp!=null)Festival.Resume();
        }
    }

    public static class Festival
    {
        [Serializable]
        public sealed class Details
        {
            public int ire_day,ire_theme=-1,ire_wins,ire_spent,ire_other=-1;
            public int ire_pumpkins,ire_pouches,ire_klaus,ire_klaus_unlocked;
            public int event_remind_sec,event_type,event_status;
        }
        static Details state=new Details();
        static float received;
        internal static Details Current {get{return state;}}
        internal static int Remaining {
            get{return Math.Max(0,state.event_remind_sec-(int)(Time.realtimeSinceStartup-received));}
        }
        static dfControl lastPanel;
        static float normalHeight;
        static Action<object> updateNotice;
        static CampMgr noticeOwner;
        static int ticket;
        public static void Refresh(CampMgr owner){
            if(owner!=null && WebController.Instance!=null && owner==noticeOwner && updateNotice!=null)
                WebController.Instance.GetCampData(updateNotice);
        }
        static bool resume;
        public static void Resume(){resume=true;}
        public static void Release(CampMgr owner){
            if(owner!=null && owner==noticeOwner){noticeOwner=null;updateNotice=null;ticket++;}
        }
        public static void Read(PurePacket packet){
            // Leave the native Res_Campzone decoder and its 14 tags intact.
            state=JsonHelper.Deserialize<Details>(packet.packet) ?? new Details();
            received=Time.realtimeSinceStartup;
            resume=false;
        }
        public static string Objective(int theme,int wins){
            switch(theme){
            case 0:return "Halloween  +10 Pumpkins"+(wins<10?"  Cloak "+wins+"/10":"");
            case 1:return "Chuseok  +10 Pouches  •  Compose 100";
            case 2:return "Christmas   "+wins+" wins   Klaus in "+(5-wins%5);
            case 3:return "New Year  300k + Normal S+ "+Progress(wins);
            case 4:return "Lunar New Year  Amber & Feronia "+Progress(wins);
            case 5:return "Anniversary  1,250 gems "+Progress(wins);
            default:return "";
            }
        }
        static string Progress(int wins){return wins>=5?"sent":wins+"/5";}
        public static string RaidClock(double remaining){
            return TimeLeft(Math.Max(0,(int)remaining));
        }
        public static string TimeLeft(int seconds){
            return String.Format("{0:00}:{1:00}:{2:00}",seconds/3600,seconds/60%60,seconds%60);
        }
        public static IEnumerator Notice(CampMgr camp,Action<object> refresh){
            noticeOwner=camp;
            updateNotice=refresh;
            int stamp=++ticket;
            Player player=Player.Instance;
            if(camp==null||player==null||player.StatusRunningEvent!=1||player.SecRunningEvent<=0)yield break;
            var panel=camp.manageEvent_notice;
            if(panel==null)yield break;
            dfLabel label=null;
            for(int i=0;i<panel.Controls.Count;i++){
                dfControl child=panel.Controls[i];
                if(child.name=="Contents")label=child as dfLabel;
                else if(child.name=="Reward"||child.name=="Progress Bar"||child.name=="Progress Label")
                    child.IsVisible=false;
            }
            if(label==null)yield break;
            label.WordWrap=true;label.AutoHeight=true;
            panel.IsVisible=true;
            string bonus=player.EventRunning==0 ?
                (state.ire_spent>=2000?"600 gems sent":"Rebate "+state.ire_spent+"/2000") :
                Util.LocalizedNameString(player.EventRunning.ToString());
            string goal=Objective(state.ire_theme,state.ire_wins);
            string other=Objective(state.ire_other,state.ire_wins);
            if(lastPanel!=panel){lastPanel=panel;normalHeight=panel.Height;}
            panel.Height=other.Length==0?normalHeight:normalHeight*1.45f;
            float started=Time.realtimeSinceStartup;
            int seconds=player.SecRunningEvent,last=-1;
            while(stamp==ticket && camp!=null && panel!=null && label!=null){
                int left=Math.Max(0,seconds-(int)(Time.realtimeSinceStartup-started));
                if(resume||left==0){
                    resume=false;
                    if(left==0){
                        player.StatusRunningEvent=0;
                        player.SecRunningEvent=0;
                        player.EventRunning=-1;
                    }
                    panel.IsVisible=false;
                    WebController.Instance.GetCampData(refresh);
                    yield break;
                }
                if(last!=left){
                    player.SecRunningEvent=last=left;
                    const string sources="Open Events for goals and rewards";
                    if(other.Length>0){
                        // Both goals count for the full day. Keep both visible.
                        string detail=left%12<10?bonus:"See Events for details";
                        label.Text=goal+"\n"+other+"\n"+detail+"   "+TimeLeft(left);
                    }else{
                        string line=left%10<7?goal:sources;
                        label.Text=line+"\n"+bonus+"   "+TimeLeft(left);
                    }
                }
                yield return null;
            }
        }
    }
}
