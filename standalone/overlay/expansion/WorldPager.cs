using System;
using System.Reflection;
using System.Collections;
using UnityEngine;
using BMNet;

namespace Ire
{
    // Called at the end of WorldBossSection.Init(). The section is active in
    // camp even when its panel is closed. Keep the selector on the panel root.
    public sealed class WorldPager : MonoBehaviour
    {
        private static readonly int[] extra = {176080, 176050, 176060, 176070};
        private static readonly string[] locked = {"2-9", "NG+2", "NG+3", "NG+4"};
        private static readonly FieldInfo viewerField = typeof(WorldBossSection)
            .GetField("viewer", BindingFlags.NonPublic | BindingFlags.Instance);
        private static readonly FieldInfo questField = typeof(WorldBossSection)
            .GetField("quest", BindingFlags.NonPublic | BindingFlags.Instance);
        private WorldBossSection section;
        private WorldBossTaskViewer origin;
        private WorldPagerViewer selection;
        private int current;
        private bool changing;
        private GUIStyle style;
        private readonly string[] names = new string[4];
        private readonly WorldBossDataRow[] targets = new WorldBossDataRow[4];

        public static void Attach(WorldBossSection section)
        {
            if (section == null || section.root == null || viewerField == null || questField == null) return;
            WorldBossTaskViewer viewer = viewerField.GetValue(section) as WorldBossTaskViewer;
            if (viewer == null || viewer.Task == null || CampMgr.Instance == null) return;
            WorldPager pager = section.root.GetComponent<WorldPager>();
            if (pager == null) pager = section.root.AddComponent<WorldPager>();
            pager.section = section;
            if (!(viewer is WorldPagerViewer)) pager.origin = viewer;
            pager.current = viewer.Task.index;
            pager.changing = false;
            // The bounty has a different quarry on every grade.
            SDataQuest quest = questField.GetValue(section) as SDataQuest;
            if (quest != null && pager.current == 176080)
            {
                SDataMonster boss = SystemDataMgr.Instance.MonsterMgr.Find(quest.Boss);
                if (boss != null)
                    section.quest_name.Text = Util.LocalizedNameString(boss.Localize.ToString());
            }
            for (int i = 0; i < extra.Length; i++)
            {
                pager.targets[i] = CampMgr.Instance.tasksMgr.GetBoss(extra[i]);
                pager.names[i] = pager.targets[i] == null ? locked[i] :
                    Util.LocalizedNameString(extra[i].ToString());
            }
        }

        private void Change(int key)
        {
            if (changing || current == key || origin == null) return;
            WorldBossTaskViewer next = origin;
            if (key != origin.bossIndex)
            {
                WorldBossDataRow data = CampMgr.Instance.tasksMgr.GetBoss(key);
                if (data == null) return;
                if (selection == null) selection = section.gameObject.AddComponent<WorldPagerViewer>();
                selection.Use(data);
                next = selection;
            }
            // Defer until OnGUI returns. Section.ViewSection() requests the
            // live grade and timers from the same path as an ordinary statue.
            changing = true;
            section.StartCoroutine(SwitchTarget(next));
        }

        private IEnumerator SwitchTarget(WorldBossTaskViewer next)
        {
            yield return null;
            if (section == null || next == null || CampMgr.Instance == null ||
                CampMgr.Instance.CurSection != section || !section.panel.IsVisible)
            {
                changing = false;
                yield break;
            }
            section.HideSection();
            section.Init(next);
            section.ViewSection();
        }

        private void OnGUI()
        {
            if (EchoReplay.Modal || changing || section == null || section.panel == null || !section.panel.IsVisible ||
                origin == null || origin.Task == null || CampMgr.Instance == null ||
                CampMgr.Instance.CurSection != section || CampMgr.Instance.IsTutorial ||
                PopupMgr.curPopup != null || targets[0] == null) return;
            float width = Screen.width;
            float height = Screen.height;
            float scale = Mathf.Min(width / 800f, height / 600f);
            float cell = Mathf.Min(150f * scale, width * 0.188f);
            float x = (width - cell * 5f) * 0.5f;
            float y = height * 0.091f;
            float h = Mathf.Max(27f * scale, height * 0.055f);
            if (style == null)
            {
                style = new GUIStyle(GUI.skin.button);
                style.alignment = TextAnchor.MiddleCenter;
                style.padding = new RectOffset(0,0,0,0);
                style.fontStyle = FontStyle.Bold;
                style.wordWrap = false;
                style.clipping = TextClipping.Clip;
            }
            style.fontSize = Mathf.RoundToInt(Mathf.Max(10f, 13f * scale));
            Color before = GUI.color;
            bool wasEnabled = GUI.enabled;
            for (int i = 0; i < 5; ++i)
            {
                int key = i == 0 ? origin.bossIndex : extra[i - 1];
                string title = i == 0 ? "Statue" : names[i - 1];
                if(title != null && title.StartsWith("The ")) title = title.Substring(4);
                bool available = i == 0 || targets[i - 1] != null;
                GUI.enabled = wasEnabled && available;
                GUI.color = !available ? new Color(.8f, .82f, .85f, 1f) :
                    (key == current ? new Color(1f, .79f, .43f, 1f) : new Color(.8f, .9f, 1f, 1f));
                if (GUI.Button(new Rect(x + i * cell + scale, y, cell - 2f * scale, h), title, style))
                    Change(key);
            }
            GUI.color = before;
            GUI.enabled = wasEnabled;
        }
    }

    // An extra tab represents a server task without adding a physical statue
    // to the camp. Never mutate the currently selected original statue.
    public sealed class WorldPagerViewer : WorldBossTaskViewer
    {
        public void Use(WorldBossDataRow data)
        {
            bossIndex = data.index;
            task = data;
        }
        public override void Init() { GetTask(); }
    }
}
