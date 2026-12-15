using System;
using UnityEngine;
using BMNet;

namespace Ire {
    // Eclipse alone uses a denser first page. The native inventory owns and
    // clears each prefab, so no layout changes escape to the next selection.
    public static class EclipsePanel {
        public static string BonusKey(int index){return ((SkillType)index).ToString();}
        static string Format(float v){return v.ToString("N0",System.Globalization.CultureInfo.InvariantCulture);}
        static int Plus(float coefficient,InventoryData bag){
            return (int)Math.Floor((float)(coefficient*bag.transcendence_level));
        }
        public static string Number(SDataItem item,InventoryData bag,int channel){
            var curve=item.Ability;
            var data=curve.Ability;
            if(channel==0)return Format(data.AttackPower+Plus(curve.TcAttackPower,bag)+bag.bonusattack);
            if(channel==1)return Format(data.ElementPower+Plus(curve.TcElementPower,bag)+bag.bonuselement);
            if(channel==2)return Format(data.AbnormalPower+Plus(curve.TcAbnormalPower,bag)+bag.bonusabnormal);
            return ((data.CriticalRate+Plus(curve.TcCriticalRate,bag))/100f).ToString("0.##",System.Globalization.CultureInfo.InvariantCulture)+"%";
        }
        public static string Breakdown(SDataItem item,InventoryData bag){
            float raw=item.Ability.Ability.AttackPower;
            int add=Plus(item.Ability.TcAttackPower,bag);
            return "Base "+Format(raw)+" (+"+Format(add)+") = "+Format(raw+add)+
                "\nHone +"+Format(bag.bonusattack)+" = "+Number(item,bag,0)+
                "\nStats include skills and shards";
        }
        public static void Heading(InventoryItemInformation panel,InventoryData bag){
            if(bag==null || bag.item_index!=3150000)return;
            var item=SystemDataMgr.Instance.ItemMgr.Find(bag.item_index,false);
            panel.description_label.Text=Breakdown(item,bag);
        }
        // Match the equipment preview. Exclude any equipped weapon so selecting
        // the already equipped Eclipse never adds its stats or shards twice.
        static Ability Loadout(InventoryData bag){
            var items=new System.Collections.Generic.List<InventoryData>();
            items.Add(bag);
            foreach(var own in Player.Instance.InvenMgr.GetEquippedItems()){
                if(own==null || own.inven_sn==bag.inven_sn)continue;
                var meta=SystemDataMgr.Instance.ItemMgr.Find(own.item_index,false);
                if(meta!=null && (int)meta.Category!=0)items.Add(own);
            }
            return AbilityCalculator.GetAbility(items);
        }
        public static string Total(Ability a,int index){
            if(index==0)return Format(AbilityCalculator.GetAttackPower(a));
            if(index<=4)return Format(AbilityCalculator.GetElementPower((ElementType)(index-1),a));
            if(index<=8)return Format(AbilityCalculator.GetAbnormalPower((AbnormalType)(index-5),a));
            return (AbilityCalculator.GetCriticalRate(a)/100f).ToString("0.##",System.Globalization.CultureInfo.InvariantCulture)+"%";
        }
        static void Fit(dfLabel label,float x,float w,float h,bool right){
            label.Anchor=dfAnchorStyle.Top|dfAnchorStyle.Left;
            label.AutoSize=false;
            label.AutoHeight=false;
            label.WordWrap=false;
            label.Padding=new RectOffset();
            label.TextAlignment=right?TextAlignment.Right:TextAlignment.Left;
            label.VerticalAlignment=dfVerticalAlignment.Middle;
            label.TextScale*=.93f;
            label.Size=new Vector2(w,h);
            label.RelativePosition=new Vector3(x,0,0);
        }
        static float Line(dfScrollPanel scroll,int count){
            var pad=scroll.ScrollPadding;
            var gap=scroll.FlowPadding;
            return Mathf.Floor((scroll.Height-pad.top-pad.bottom-2)/count)-gap.top-gap.bottom;
        }
        public static void Arrange(ItemInformation info,InventoryData bag){
            var stats=info.ability;
            var rolls=info.skills;
            if(stats.Controls.Count!=10)return;
            var equipped=Loadout(bag);
            var values=new string[10];
            try{for(int n=0;n<values.Length;n++)values[n]=Total(equipped,n);}
            finally{AbilityCalculator.RefundAbilityVariable(equipped);}
            float h=Line(stats,10);
            if(h>0){
                for(int n=0;n<10;n++){
                    var row=stats.Controls[n];
                    float w=row.Width;
                    row.Height=h;
                    foreach(dfControl child in row.Controls){
                        if(child.name=="Sprite"){
                            child.Anchor=dfAnchorStyle.Top|dfAnchorStyle.Left;
                            child.Size=new Vector2(h-1,h-1);
                            child.RelativePosition=new Vector3(2,0,0);
                        }
                        var label=child as dfLabel;
                        if(label==null)continue;
                        if(child.name=="Ability")Fit(label,h+5,w*.63f-h-5,h,false);
                        if(child.name=="Value"){
                            label.Text=values[n];
                            Fit(label,w*.63f-3,w*.37f-14,h,true);
                        }
                    }
                }
            }
            // Keep the game's calculated percentages. Label bonus rolls separately
            // from fixed traits and leave the socket controls interactive below.
            int count=bag.items_skill.Count;
            if(count>0 && count<=rolls.Controls.Count){
                float height=Line(rolls,count);
                for(int n=0;n<count;n++){
                    var row=rolls.Controls[n];
                    if(height>0)row.Height=height;
                    var skill=bag.items_skill[n];
                    string title=Util.LocalizedNameString(BonusKey(skill.skill_index));
                    foreach(dfControl child in row.Controls){
                        if(child.name=="Icon" && height>0){
                            child.Anchor=dfAnchorStyle.Top|dfAnchorStyle.Left;
                            child.Size=new Vector2(height*.75f,height*.75f);
                            child.RelativePosition=new Vector3(3,height*.125f,0);
                        }
                        if(child.name=="Bonus")child.IsVisible=false;
                        var label=child as dfLabel;
                        if(label==null || child.name!="Description" || height<=0)continue;
                        int end=label.Text.LastIndexOf('\n');
                        if(end<0)continue;
                        string amount=label.Text.Substring(end+1).Trim();
                        string text="[color #FFA500]"+title+" +"+SoloWorkshop.Rank(skill.skill_point)+"[/color]\n"+amount;
                        float left=height*.75f+9;
                        Fit(label,left,row.Width-left-4,height,false);
                        label.Text=text;
                    }
                }
            }
            stats.ScrollToTop();
            rolls.ScrollToTop();
        }
    }
}
