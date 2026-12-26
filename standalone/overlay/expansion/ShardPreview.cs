using System;
using System.Collections.Generic;
using System.Globalization;
using BMNet;

namespace Ire {
    // Immutable projection. No inventory writes or requests are made by previewing a shard.
    internal struct ShardGain {
        internal readonly int Before, Value, Limit, Gain, Lost;
        internal ShardGain(int current, int value, int limit) {
            Limit=Math.Max(0,limit);
            Before=Math.Min(Limit,Math.Max(current,0));
            Value=Math.Max(0,value);
            Gain=Math.Min(Value,Limit-Before);
            Lost=Value-Gain;
        }
        internal static string Format(int type,int amount) {
            if(type==24) return amount+" ms";
            return (amount/100m).ToString("0.##",CultureInfo.InvariantCulture)+(type==36?" m":"%");
        }
        internal string Message(int type,string name) {
            string first=name+"   "+Format(type,Before)+" → "+Format(type,Before+Gain);
            string shard="Shard +"+Format(type,Value)+"     Max "+Format(type,Limit);
            string result=Gain==0?"[color #FF877B]At cap. No gain from this shard.[/color]":
                "[color #92E7AB]Gain +"+Format(type,Gain)+"[/color]"+
                (Lost>0?"     [color #FF877B]Wasted "+Format(type,Lost)+"[/color]":"");
            return first+"\n"+shard+"\n"+result;
        }
    }

    public static class ShardPreview {
        // Replace the selected item's slot in a temporary outfit. This also
        // handles inspecting a different weapon type or a previously empty slot.
        static List<InventoryData> Outfit(InventoryData target) {
            var mgr=SystemDataMgr.Instance.ItemMgr;
            var selected=mgr.Find(target.item_index,true);
            var worn=Player.Instance.InvenMgr.GetEquippedItems();
            var list=new List<InventoryData>(worn.Count+1);
            bool inserted=false;
            foreach(var it in worn) {
                if(it==null)continue;
                var existing=mgr.Find(it.item_index,true);
                if(existing==null)continue;
                if(existing.Category==selected.Category &&
                   (selected.Category==ItemCategory.Weapon || existing.Type==selected.Type)) {
                    if(!inserted)list.Add(target);
                    inserted=true;
                }else list.Add(it);
            }
            if(!inserted)list.Add(target);
            return list;
        }
        static Dictionary<SkillType,int> Collect(List<InventoryData> list) {
            var points=new Dictionary<SkillType,int>();
            foreach(var it in list)AbilityCalculator.GetSkillPoint(it,ref points);
            Attire.Adapt(list,points);
            return points;
        }
        public static Dictionary<SkillType,int> Active(InventoryData target) {
            return Collect(Outfit(target));
        }
        static int WeaponCrit(List<InventoryData> list) {
            foreach(var it in list) {
                var w=SystemDataMgr.Instance.ItemMgr.Find(it.item_index,true);
                if(w==null || w.Category!=ItemCategory.Weapon || w.Ability==null)continue;
                // Match the runtime's single-precision rounding of transcendence bonuses.
                Ability weapon=AbilityCalculator.GetItemAbility(it,true);
                if(weapon==null)return 0;
                try {return weapon.CriticalRate;}
                finally {AbilityCalculator.RefundAbilityVariable(weapon);}
            }
            return 0;
        }
        static int Effective(SDataSkill skill, int points) {
            var ability=AbilityCalculator.GetSkillAbility(skill,points);
            if(ability==null)return 0;
            try {return (int)ability.GetSkillValue(skill.Type);}
            finally {AbilityCalculator.RefundAbilityVariable(ability);}
        }
        public static string Prompt(string original,InventoryData target,SDataItem shard) {
            if(target==null || shard==null || shard.Lookup==null || shard.Lookup.SkillPoints==null ||
               shard.Lookup.SkillPoints.Length==0)return original;
            var line=shard.Lookup.SkillPoints[0];
            if(line==null||line.Value<=0||(int)line.Type<0)return original;
            var skill=SystemDataMgr.Instance.PlayerSkillMgr.FindSkill(line.Type);
            if(skill==null)return original;
            var list=Outfit(target);
            var totals=Collect(list);
            int points;
            totals.TryGetValue(line.Type,out points);
            int type=(int)line.Type;
            int current=Effective(skill,points), limit=Effective(skill,skill.MaxValue);
            int value=Effective(skill,line.Value);
            if(limit<=0 || value<=0)return original;
            string name=Util.LocalizedNameString(line.Type.ToString()).Trim();
            if(type==4)name="Physical Attack";
            if(type==6) {
                int weapon=WeaponCrit(list);
                if(weapon+limit>10000) {
                    // Only the fraction below guaranteed crit can improve the chance.
                    current+=weapon;
                    limit=10000;
                    name="Total Critical";
                }
            }
            return new ShardGain(current,value,limit).Message(type,name);
        }
        // Refresh the whole text on each binding, including recycled and inactive rows.
        public static void Row(dfLabel label,string text,SDataSkill skill,int points,bool title) {
            if(skill!=null) {
                if((int)skill.Type==34)text=text.Replace("max 50%","max 100%");
                if((int)skill.Type==36)text=text.Replace("max 10m","max 7m");
                if(points>0 && points>=skill.MaxValue) {
                    label.ProcessMarkup=true;
                    text="[color #92E7AB]"+text+(title && text.Length<=12?"  MAX":"")+"[/color]";
                }
            }
            label.Text=text;
        }
    }
}
