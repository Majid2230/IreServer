// Exercise the exact managed helper shipped in IreExpansion.dll.
using System;
using System.Collections.Generic;
using BMNet;
using Ire;

public static class TestForge72 {
    static void Require(bool flag) {
        if (!flag) throw new Exception("Unexpected Forge EXP or feed filter");
    }
    static void CheckMemories() {
        int cases=0;
        for (int i=97750;i<=97756;i++) {
            var a = new InventoryData {inven_sn=1,item_index=i,item_count=40,item_type=300};
            var b = new InventoryData {inven_sn=2,item_index=i,item_count=60};
            var locked = new InventoryData {inven_sn=3,item_index=i,item_count=80,is_lock=true};
            var bag = new List<InventoryData> { a,b,locked,
                new InventoryData {inven_sn=4,item_index=i+1,item_count=5},
                new InventoryData {inven_sn=5,item_index=i,item_count=9,item_state=1} };
            var pooled = SalvagePreview.Pool(a,bag);
            Require(pooled.item_count==100 && pooled.inven_sn==1 && pooled.item_type==300);
            Require(!Object.ReferenceEquals(a,pooled) && a.item_count==40 && b.item_count==60);
            Require(Object.ReferenceEquals(locked,SalvagePreview.Pool(locked,bag)));
            b.item_count=999;
            Require(SalvagePreview.Pool(a,bag).item_count==999);
            cases+=4;
        }
        foreach(int i in new[]{97250,97251}) {
            var a=new InventoryData{item_index=i,inven_sn=1,item_count=500};
            var b=new InventoryData{item_index=i,inven_sn=2,item_count=500};
            var bag=new List<InventoryData>{a,b};
            Require(SalvagePreview.Pool(a,bag).item_count==999);
            Require(SalvagePreview.Pool(b,bag).inven_sn==2);
            var pooled=SalvagePreview.Pool(b,bag);
            var shown=SalvagePreview.RecipeList(bag,pooled);
            Require(shown.Count==2 && shown[0].inven_sn==2 && shown[1].item_count==1);
            Require(a.item_count==500 && b.item_count==500);
            b.item_count=1;
            a.item_count=999;
            Require(SalvagePreview.Pool(b,bag).item_count==999);
            a.is_lock=true;
            Require(SalvagePreview.Pool(b,bag).item_count==1);
            Require(SalvagePreview.RecipeList(bag,b).Count==1);
            Require(a.item_count==999 && b.item_count==1);
            cases+=8;
        }
        var amber=new InventoryData {item_index=97203,item_count=5};
        Require(Object.ReferenceEquals(amber,SalvagePreview.Pool(amber,null)));
        Require(!SalvagePreview.RelicError(0) && !SalvagePreview.RelicError(306));
        foreach (int category in new[]{0,1}) {
            foreach (var row in new[]{new[]{6,97751,3},new[]{11,97751,5},new[]{6,96200,4},new[]{15,96200,10},
                new[]{16,97753,2},new[]{21,97753,8},new[]{25,97753,8,9},new[]{16,97754,10},
                new[]{20,97754,10,50},new[]{21,97754,20},new[]{26,97754,20},new[]{30,97755,20,100},
                new[]{16,97756,20},new[]{30,97756,20,200}}) {
                var totals=new Dictionary<int,int>();
                SalvagePreview.Add(totals,new SDataItem {Grade=row[0],Category=(ItemCategory)category,
                        DisassembleRewardIndex=row[1],DisassembleRewardAmount=row[2]});
                Require(totals[row[1]]==row[2] && totals.Count==row.Length-2);
                if(row.Length==4)Require(totals[97017+100*category+row[0]-20]==row[3]);
                cases++;
            }
        }
        Console.WriteLine("PASS "+cases+" Memory, Feronia and salvage preview cases.");
    }
    public static void Main() {
        CheckMemories();
        for (int level=1;level<=6;level++) {
            var q=new SDataQuest {Index=20054, QuestType=QuestType.Normal,QuestLevel=level};
            int rate=new int[]{0,2,2,2,2,3,4}[level];
            Require(ForgePreview.ClearGold(113,q)==226*rate && ForgePreview.ClearXP(101,q)==101*rate);
            q.QuestType=QuestType.WorldBoss;
            Require(ForgePreview.ClearGold(113,q)==452 && ForgePreview.ClearXP(101,q)==202);
            q.QuestType=QuestType.Dungeon;
            Require(ForgePreview.CombatRate(q)==2);
        }
        int[][] cards={new[]{175000,2},new[]{175150,2},new[]{175206,3},new[]{175250,3},
            new[]{175300,4},new[]{175313,4},new[]{175412,4},new[]{175508,4},new[]{175600,2}};
        foreach(int[] card in cards){
            var r=new SDataQuest {Index=card[0], QuestType=QuestType.TimeSpaceCrack, QuestLevel=1};
            Require(ForgePreview.ClearXP(265,r)==265*card[1] && ForgePreview.ClearGold(311,r)==622*card[1]);
        }
        for(int n=1;n<=50;n++){
            var f=new SDataDespair {QuestIndex=270000+n,RewardEXP=101,RewardGold=103};
            Require(ForgePreview.BridgeXP(f)==202 && ForgePreview.BridgeGold(f)==(n%5==0||n==38?412:206));
        }
        Console.WriteLine("Combat XP and gold preview helpers passed, including separate Bridge boss rewards.");
        int cases=0;
        int[] bases={2560,5120,5760,10240,12800,15360};
        int[] caps={40,50,55,60,65,70};
        for(int k=0;k<caps.Length;k++) {
            int unit=bases[k];
            for(int lv=0;lv<=caps[k];lv++) {
                int done=unit*lv*(lv+1)/2;
                foreach(int part in new int[]{0,lv==caps[k]?0:unit*(lv+1)-1})
                for(int count=1;count<=10;count++) {
                    long amount=0;
                    for(int i=0;i<count;i++)
                        amount+=ForgePreview.FeedTenths(128*unit,done,part);
                    Require(amount/10 == 128L*unit*count + ((long)(done+part)*count*90 / 100));
                    Require(amount/10 <= Int32.MaxValue);
                    cases++;
                }
            }
        }
        Require(ForgePreview.FeedTenths(1966080,38169600,0)==363187200L);
        Require(ForgePreview.FeedTenths(10240,2560,1000)/10==13444);
        Require(ForgePreview.InvalidFeed(null));
        Require(ForgePreview.InvalidFeed(new InventoryData {is_lock=true}));
        Console.WriteLine("Forge preview passed "+cases+" cases plus overflow, partial EXP and locked item checks.");
    }
}
