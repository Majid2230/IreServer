namespace Ire
{
    public static class BridgeRules
    {
        public static int Damage(int route,float seconds,float facing){
            if(route==1)return seconds<=25?11500:8500;
            if(route==2)return facing>.45f?7200:12000;
            return 10000;
        }
    }
}
