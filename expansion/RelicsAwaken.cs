using System;
using System.Collections.Generic;
using BMNet;
using UnityEngine;

namespace Ire
{
    public static partial class Relics
    {
        // The UI describes the cost. Compose checks the current inventory,
        // campaign gate and exact serials again in the server transaction.
        static int Origin(int id){
            if(id>=3200001&&id<=3200030)return 0;
            if(id>=3200201&&id<=3200230)return 1;
            if(id>=3200401&&id<=3200430)return 2;
            return -1;
        }
        static int Awakened(int n){return n==0?3002016:n==1?3004216:3201016;}
        static string Gift(SDataItem data){
            if(data==null)return "";
            int n=Origin(data.Index);
            if(n==0||data.Group=="Abyss4_0")return "Heal 2% of damage dealt, up to 1% of max HP per hit.";
            if(n==1||data.Group=="Abyss4_5")return "Every third hit on one enemy deals 30% more stagger.";
            if(n==2||data.Index>=3201016&&data.Index<=3201030)
                return "A perfect guard restores 10% of maximum stamina.";
            if(data.Index==3200315)return "Deal 8% more damage to staggered enemies.";
            if(data.Index==3200110)return "3% Wind resistance and 5% faster stamina recovery.";
            return "";
        }
        static float submittingUntil,gateTime;
        static long gateProfile;
        static bool gateOpen;
        internal static void Dismiss(){
            confirm=0;confirmItem=null;gateTime=0;cache=null;
        }
        static bool Unlocked(){
            long id=WebController.Instance.character_sn;
            if(gateProfile!=id||Time.realtimeSinceStartup>=gateTime){
                gateOpen=Util.IsClearedQuest(20063,5);
                gateProfile=id;gateTime=Time.realtimeSinceStartup+1;
            }
            return gateOpen;
        }
        static int Ingredient(List<InventoryData> bag,int id,int need,List<ItemData> used){
            int count=0;
            foreach(var stack in bag){
                if(stack==null||stack.item_index!=id||stack.is_lock||stack.item_count<1)continue;
                if(count<need){
                    var piece=Util.ToItemData(stack);
                    piece.item_count=Math.Min(need-count,stack.item_count);
                    used.Add(piece);
                }
                count+=stack.item_count;
            }
            return count;
        }
        static void Awaken(InventoryData item,SDataItem data,int n){
            if(n<0)return;
            var target=Data(Awakened(n));
            var part=Data(3160000+n);
            if(target==null||part==null){Text(300,161,580,"Restart to refresh the item catalog.",gold);return;}
            var used=new List<ItemData>();
            var bag=Inventory.GetOwnItemsByCategory((ItemCategory)3);
            int have=Ingredient(bag,part.Index,10,used);
            int shards=Ingredient(bag,96200,50,used);
            Text(300,142,580,Name(target)+"    /    "+(n==0?"Heroic":"Legendary")+" A1",mint,20);
            Text(300,176,580,Name(part)+"    "+have+" / 10",have>=10?mist:gold);
            Text(300,205,580,"Rift Shards    "+shards+" / 50",shards>=50?mist:gold);
            Text(300,235,580,"Replaces this S+ weapon with A1. Power can fall. Keeps +XP, sockets and skills. Plus level recalculates. Polish resets.",mist,16,55);
            string reason=Time.realtimeSinceStartup<submittingUntil?"Waiting for the forge...":
                !Unlocked()?"Unlock Depth IV first. Clear the campaign on cycle 5.":
                data.Grade!=30?"Upgrade this weapon to S+ MAX first.":
                item.is_lock?"Unlock this weapon in Inventory first.":
                item.item_state!=0?"Unequip this weapon first.":
                have<10||shards<50?"Collect or unlock the missing materials.":"";
            if(reason!=""){confirm=0;Text(300,320,575,reason,gold,18,60);return;}
            bool armed=confirm==item.inven_sn&&confirmItem==item&&confirmIndex==item.item_index&&
                confirmSource==-part.Index&&Time.realtimeSinceStartup<expires;
            Text(300,294,580,armed?"This trade cannot be undone.":"Claim Codex rewards first. Tap twice to trade.",gold,16);
            if(!Button(300,333,575,57,(armed?"Confirm    /    ":"Awaken    /    ")+Name(target),true,19))return;
            if(!armed){
                confirm=item.inven_sn;confirmItem=item;confirmIndex=item.item_index;
                confirmSource=-part.Index;expires=Time.realtimeSinceStartup+4;
                return;
            }
            Dismiss();
            long profile=WebController.Instance.character_sn;
            if(Inventory.FindEquipmentItem(item.inven_sn)!=item||data.Index!=item.item_index||
                chosen!=item.inven_sn||profile!=cachedProfile||slot!=0||page!=4)return;
            var main=Util.ToItemData(item);
            main.item_count=1;
            submittingUntil=Time.realtimeSinceStartup+12;
            WebController.Instance.ComposeItem(main,used,new List<ItemData>(),delegate(object msg){
                submittingUntil=0;
                var response=msg as Res_ComposeItem;
                if(WebController.Instance==null||profile!=WebController.Instance.character_sn||
                    response==null||response.compose_result==null||response.compose_result.item_index!=target.Index)return;
                cache=null;worn=null;
                if(chosen==main.inven_sn&&page==4){chosen=response.compose_result.inven_sn;page=0;confirm=0;}
                var current=CampMgr.Instance;
                if(current!=null){
                    current.SetPlayerData();
                    current.AddToast("Awakened "+Name(target));
                }
            });
        }
    }
}
