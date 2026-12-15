using System;
using System.Collections.Generic;
using System.Reflection;
using BMNet;

namespace Ire
{
    // 750000 owns a GuildRaidMgr and its own HUD. Keep the original two-stage
    // arena and route only the solo Mot rematch through the Rift protocol.
    public static class MotRift
    {
        static bool Active() { return GameMgr.game_data != null && GameMgr.game_data.Index == 175508; }

        public static Res_GuildRaidBossCreate Stage(object raw)
        {
            var crack = raw as Res_CreateCrack;
            if (crack == null || !Active()) return raw as Res_GuildRaidBossCreate;

            // The guild raid layout has no subquest toast, but the solo Rift
            // can complete subquests such as Carve while the boss is alive.
            var hud = PlayerHUD.Instance as GuildRaidHUD;
            if (hud != null && hud.subAchievementPanel == null && hud.achievementPanel != null &&
                hud.achievementPanel.GetComponentInChildren<dfLabel>() != null)
                hud.subAchievementPanel = hud.achievementPanel;
            return new Res_GuildRaidBossCreate {boss_data=crack.boss_data, comrade_data=crack.comrade_data};
        }

        public static void Victory(WebController web, QuestRecorder recorder, List<Achievement> goals, Action<object> receiver)
        {
            if (!Active()) { web.FinishRaid(recorder,goals,receiver); return; }
            var arena=(GuildRaidMgr)receiver.Target;
            web.SuccessCrack(recorder,goals,delegate(object data) { Complete(arena,data,true); });
        }

        public static void Defeat(WebController web, QuestRecorder recorder, List<Achievement> goals, Action<object> receiver)
        {
            if (!Active()) { web.FinishRaid(recorder,goals,receiver); return; }
            var arena=(GuildRaidMgr)receiver.Target;
            web.FailCrack(goals,delegate(object data) { Complete(arena,data,false); });
        }

        static void Notify(GameMgr arena,string method,object value)
        {
            typeof(GameMgr).GetMethod(method,BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public)
                .Invoke(arena,new object[]{value});
        }

        static void Complete(GuildRaidMgr arena,object data,bool won)
        {
            if (arena == null) return;
            PlayerHUD.Instance.ClearToast();
            if (won)
            {
                Notify(arena,"OnSuccess",((Res_SuccessCrack)data).achieve_update_datas);
                PopupMgr.CancelRevive();
                var popup=PopupMgr.AddPopup(PopupType.CRACKSUCCESS,new Action<bool>(arena.ExitQuest));
                if (popup != null) popup.SetData<object>(data);
            }
            else
            {
                Notify(arena,"OnFail",((Res_FailCrack)data).achieve_update_datas);
                PopupMgr.AddPopup(PopupType.CRACKFAIL,new Action<bool>(arena.ExitQuest));
            }
            Notify(arena,"OnEndQuest",won);
        }
    }
}
