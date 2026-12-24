namespace Ire {
    // Each digit names one native skill. Draw a whole sequence, never
    // reshuffle a committed attack or choose the same string back-to-back.
    public static class RiftPatterns {
        static readonly int[] dainn={342,45,134}, bloodwed={451,26,543},
            snow={21,324,43}, frost={142,31,234},
            western={31,632,361}, mot={423};
        static readonly int[] actions={0,1232903609,-797586429,-1485636459,957770038,1309759904,-686290918};
        static readonly int[] shadow={0,-1953170594,-1982708473,-2012205264,0,0,-1898189349};
        public const int Wake=853199030;
        public static bool Match(int actor,int card){
            switch(actor){
            case 183510:return card==175310;
            case 183511:return card==175311;
            case 183512:return card==175312;
            case 183531:return card==175411;
            case 183547:return card==175507;
            case 183548:return card==175508;
            default:return false;
            }
        }
        public static bool HasPhase(int id){
            return id==183510||id==183511||id==183512||id==183531;
        }
        static int[] Pool(int id){
            switch(id){
            case 183510:return snow;
            case 183511:return dainn;
            case 183512:return bloodwed;
            case 183531:return frost;
            case 183547:return western;
            case 183548:return mot;
            default:return null;
            }
        }
        public static int Choose(int id,int last,int draw){
            int[] pool=Pool(id);
            if(pool==null || draw<0)return 0;
            if(pool.Length==1)return pool[0];
            int prev=System.Array.IndexOf(pool,last);
            int index=draw%(prev<0?pool.Length:pool.Length-1);
            if(prev>=0 && index>=prev)index++;
            return pool[index];
        }
        public static int Next(int id,ref int sequence){
            int place=sequence>=100?100:sequence>=10?10:1;
            int digit=sequence/place; sequence%=place;
            return (id==183547?shadow:actions)[digit];
        }
        public static RematchBeat Timing(int id,int state,bool phase){
            var b=RematchScore.Plan(RematchScore.Family(id),state).ForActor(id);
            return RiftScore.Shape(id,state,b,phase);
        }
    }
}
