using System;
using BMNet;
using UnityEngine;

namespace Ire {
    // The two saved rolls are pools. Combat and every UI use the same split
    // after adding the item's roll and enhancement, before percentage skills.
    public static class PowerView {
        internal static int Kind(int id,bool status,bool second){
            if(status)return second?PowerMap.SecondStatus(id):PowerMap.FirstStatus(id);
            return second?PowerMap.Secondary(id):PowerMap.Primary(id);
        }
        internal static float Share(float total,bool status,bool second){
            if(total<=0)return 0;
            float first=(float)Math.Floor(total*(status?65d:139d)/(status?100d:279d)+.5d);
            // A temporary combat buff can leave a fractional remainder.
            first=Math.Min(total,first);
            return second?total-first:first;
        }
        internal static float Power(int id,Ability a,bool status,bool second){
            int kind=Kind(id,status,second);
            if(kind<0)return 0;
            float total=status?a.AbnormalPower:a.ElementPower;
            float raw=Kind(id,status,true)<0?total:Share(total,status,second);
            return raw*(1+a.GetSkillValue((SkillType)((status?16:7)+kind))*.0001f);
        }
        static string Key(bool status,int kind){
            return status?((AbnormalType)kind).ToString():((ElementType)kind).ToString();
        }
        static string Name(bool status,int kind){
            return Util.LocalizedNameString(Key(status,kind)).Trim();
        }
        public static string Names(int id,bool status){
            int first=Kind(id,status,false),second=Kind(id,status,true);
            return first<0?"-":Name(status,first)+(second<0?"":" + "+Name(status,second));
        }
        static string Num(float v){
            return v.ToString("N0",System.Globalization.CultureInfo.InvariantCulture);
        }
        static string Percent(float v){
            return (v*.01f).ToString("0.##",System.Globalization.CultureInfo.InvariantCulture)+"%";
        }
        static string Display(float v,bool critical){return critical?Percent(v):Num(v);}
        static string Range(float min,float max){
            return min==max?Num(min):Num(min)+"~"+Num(max);
        }

        // Counterparts of the private native row builders. The host instantiates
        // its own prefabs so the slots, scroll behavior and tooltips stay native.
        public delegate void ItemRow(string icon,string key,string value,string range);
        public delegate void RewardRow(string icon,string key,string value);
        static void Row(ItemRow item,RewardRow reward,string icon,string key,
                        float origin,float max,float rolled,float full,float before,bool owned){
            if(full==0 && origin==0)return;
            bool critical=key=="CRITICALRATE";
            string text=Display(rolled,critical);
            if(full!=rolled)text+=" (+"+Display(full-rolled,critical)+")";
            if(item!=null){
                string range=Range(origin,max);
                if(!owned && key!="FORCE" && !critical)text=range;
                item(icon,key,text,range);
            }else{
                if(before>=0 && full!=before){
                    float delta=full-before;
                    text=Display(full,critical)+" ("+(delta>0?"+":"")+Display(delta,critical)+")";
                }
                reward(icon,key,text);
            }
        }
        static float Portion(float total,bool status,bool split,bool second){
            return split?Share(total,status,second):total;
        }
        static float Prior(SDataItem item,Ability a,bool status,int kind){
            if(item==null || a==null)return -1;
            float pool=status?a.AbnormalPower:a.ElementPower;
            if(!PowerMap.Active(item.Index)){
                int old=status?(int)item.Ability.AbnormalType:(int)item.Ability.ElementType;
                return old==kind?pool:0;
            }
            int second=Kind(item.Index,status,true);
            if(second!=kind && Kind(item.Index,status,false)!=kind)return 0;
            return Portion(pool,status,second>=0,kind==second);
        }
        static void Rows(SDataItem data,InventoryData bag,SDataItem prior,Ability before,
                         ItemRow item,RewardRow reward){
            var c=data.Ability;
            var raw=c.Ability;
            var lookup=data.Lookup;
            bool owned=bag!=null;
            int level=owned?bag.transcendence_level:0;
            string prefix=item==null?"Icon_Stat_":"Add";
            float p=raw.AttackPower+(owned?bag.bonusattack:0);
            Row(item,reward,prefix+"AttackPower","ATTACKPOWER",raw.AttackPower,
                raw.AttackPower+lookup.BonusAttackPower,p,p+Mathf.Floor(c.TcAttackPower*level),
                before==null?-1:before.AttackPower,owned);
            for(int i=0;i<4;i++){
                bool status=i>=2,second=(i&1)!=0;
                int kind=Kind(data.Index,status,second);
                if(kind<0)continue;
                bool split=Kind(data.Index,status,true)>=0;
                float origin=status?raw.AbnormalPower:raw.ElementPower;
                float limit=origin+(status?lookup.BonusAbnormalPower:lookup.BonusElementPower);
                float rolled=origin+(owned?(status?bag.bonusabnormal:bag.bonuselement):0);
                float full=rolled+Mathf.Floor((status?c.TcAbnormalPower:c.TcElementPower)*level);
                string key=Key(status,kind);
                Row(item,reward,prefix+key+"Power",key,
                    Portion(origin,status,split,second),Portion(limit,status,split,second),
                    Portion(rolled,status,split,second),Portion(full,status,split,second),
                    Prior(prior,before,status,kind),owned);
            }
            Row(item,reward,prefix+"CriticalRate","CRITICALRATE",raw.CriticalRate,raw.CriticalRate,
                raw.CriticalRate,raw.CriticalRate+Mathf.Floor(c.TcCriticalRate*level),
                before==null?-1:before.CriticalRate,owned);
            Row(item,reward,"AddForce","FORCE",raw.Force,raw.Force,raw.Force,
                raw.Force+Mathf.Floor(c.TcForce*level),before==null?-1:before.Force,owned);
        }
        public static void Item(SDataItem data,InventoryData bag,ItemRow add){
            Rows(data,bag,null,null,add,null);
        }
        public static void Reward(InventoryData after,InventoryData before,RewardRow add){
            var items=SystemDataMgr.Instance.ItemMgr;
            var data=items.Find(after.item_index,false);
            var prior=before!=null?items.Find(before.item_index,false):null;
            var previous=prior!=null?AbilityCalculator.GetItemAbility(before):null;
            try{Rows(data,after,prior,previous,null,add);}
            finally{if(previous!=null)AbilityCalculator.RefundAbilityVariable(previous);}
        }

        // The character and forge strips have room for one line per pool.
        // Keep both distinct icons and values in those slots. Do not attribute
        // the full combined number to the first element or compare unlike types.
        static string Icon(bool status,int kind){
            return Util.SpriteMarkup("Add"+Key(status,kind)+"Power").TrimEnd();
        }
        static string Pair(int id,bool status,float first,float second){
            return Icon(status,Kind(id,status,false))+Num(first)+"  "+
                   Icon(status,Kind(id,status,true))+Num(second);
        }
        static void Compact(dfLabel label,int id,Ability a,bool character){
            if(label==null)return;
            bool status=label.name=="AbnormalValue";
            if(!status && label.name!="ElementValue")return;
            if(Kind(id,status,true)<0)return;
            float pool=status?a.AbnormalPower:a.ElementPower;
            float x=character?Power(id,a,status,false):Share(pool,status,false);
            float y=character?Power(id,a,status,true):Share(pool,status,true);
            label.ProcessMarkup=true;
            label.Text=Pair(id,status,x,y);
            if(character)label.Color=Color.white;
        }
        public static void Summary(Ability stats,dfLabel[] labels,SDataItem picked){
            int id=picked!=null && (int)picked.Category==0?picked.Index:Equipped();
            int equipped=picked==null?id:Equipped();
            bool changed=id!=equipped && PowerMap.Active(equipped);
            if(!PowerMap.Active(id) && !changed)return;
            foreach(var label in labels){
                if(label==null)continue;
                bool status=label.name=="AbnormalValue";
                if(!status && label.name!="ElementValue")continue;
                if(Kind(id,status,true)>=0)Compact(label,id,stats,true);
                else if(changed && Kind(equipped,status,true)>=0){
                    int type=status?(int)picked.Ability.AbnormalType:(int)picked.Ability.ElementType;
                    float value=status?AbilityCalculator.GetAbnormalPower((AbnormalType)type,stats):
                                       AbilityCalculator.GetElementPower((ElementType)type,stats);
                    label.Color=Color.white;
                    label.Text=type<0?"-":Name(status,type)+" "+Num(value);
                }
            }
        }
        static int Equipped(){
            var bag=Player.Instance.InvenMgr.GetEquippedItem(EquipSlot.Weapons);
            return bag==null?0:bag.item_index;
        }
        public static void Profile(Ability stats,UserInformation panel,InventoryData bag){
            if(bag==null || !PowerMap.Active(bag.item_index))return;
            foreach(dfControl c in panel.ability.Controls)Compact(c as dfLabel,bag.item_index,stats,true);
        }
        public static void Forge(InventoryData bag,dfLabel[] labels){
            if(!PowerMap.Active(bag.item_index))return;
            Ability a=AbilityCalculator.GetItemAbility(bag);
            try{foreach(var label in labels)Compact(label,bag.item_index,a,false);}
            finally{AbilityCalculator.RefundAbilityVariable(a);}
        }
        public static void Compose(SDataItem item,dfLabel[] labels){Forecast(item,null,labels);}
        public static void Polish(InventoryData bag,dfLabel[] labels){
            if(PowerMap.Active(bag.item_index))
                Forecast(SystemDataMgr.Instance.ItemMgr.Find(bag.item_index,false),bag,labels);
        }
        static void Forecast(SDataItem item,InventoryData bag,dfLabel[] labels){
            int id=item.Index;
            if(!PowerMap.Active(id))return;
            var a=item.Ability.Ability;
            foreach(var label in labels){
                if(label==null)continue;
                bool s=label.name=="AbnormalValue";
                if(!s && label.name!="ElementValue" || Kind(id,s,true)<0)continue;
                float lo=s?a.AbnormalPower:a.ElementPower;
                float hi=lo+(s?item.Lookup.BonusAbnormalPower:item.Lookup.BonusElementPower);
                if(bag!=null)lo=Math.Min(hi,lo+(s?bag.bonusabnormal:bag.bonuselement)+1);
                // Combined roll range, with both affected icons.
                label.ProcessMarkup=true;
                label.Text=Icon(s,Kind(id,s,false))+Icon(s,Kind(id,s,true))+" "+Range(lo,hi);
            }
        }
    }
}
