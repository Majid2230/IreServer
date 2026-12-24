// Exercise the exact managed helper shipped in IreExpansion.dll.
using System;
using BMNet;
using Ire;

public static class TestForge72 {
    static void Require(bool flag) {
        if (!flag) throw new Exception("Unexpected Forge EXP or feed filter");
    }
    public static void Main() {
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
