namespace Ire {
    public static partial class Relics {
        // The recipe manager is unloaded outside Barracks. These native
        // recipe branches do not use the ordinary adjacent result ID.
        // tests/test_relics.py compares every branch to the shipped catalog.
        static int RecipeResult(int id){
            switch(id){
            case 32140:return 32142;
            case 32150:return 32152;
            case 32160:return 32162;
            case 32186:return 32188;
            case 32196:return 32198;
            case 32141:return 32143;
            case 32166:return 32168;
            case 32176:return 32178;
            case 32187:return 32189;
            case 32197:return 32199;
            case 32254:return 32142;
            case 32259:return 32152;
            case 32264:return 32162;
            case 32269:return 32188;
            case 32274:return 32198;
            case 32304:return 32143;
            case 32309:return 32168;
            case 32314:return 32178;
            case 32319:return 32189;
            case 32324:return 32199;
            case 38990:return 38992;
            case 39000:return 39002;
            case 39012:return 39015;
            case 39024:return 39026;
            case 39034:return 39036;
            case 39013:return 39015;
            case 43990:return 43992;
            case 44000:return 44002;
            case 44012:return 44015;
            case 44024:return 44026;
            case 44034:return 44036;
            case 44013:return 44015;
            case 56128:return 56132;
            case 56148:return 56152;
            case 56107:return 56103;
            case 56113:return 56103;
            case 56119:return 56103;
            case 56129:return 56132;
            case 56130:return 56132;
            case 56149:return 56152;
            case 56150:return 56152;
            case 61128:return 61132;
            case 61148:return 61152;
            case 61107:return 61103;
            case 61113:return 61103;
            case 61119:return 61103;
            case 61129:return 61132;
            case 61130:return 61132;
            case 61149:return 61152;
            case 61150:return 61152;
            case 66128:return 66132;
            case 66148:return 66152;
            case 66107:return 66103;
            case 66113:return 66103;
            case 66119:return 66103;
            case 66129:return 66132;
            case 66130:return 66132;
            case 66149:return 66152;
            case 66150:return 66152;
            case 71128:return 71132;
            case 71148:return 71152;
            case 71107:return 71103;
            case 71113:return 71103;
            case 71119:return 71103;
            case 71129:return 71132;
            case 71130:return 71132;
            case 71149:return 71152;
            case 71150:return 71152;
            case 76128:return 76132;
            case 76148:return 76152;
            case 76107:return 76103;
            case 76113:return 76103;
            case 76119:return 76103;
            case 76129:return 76132;
            case 76130:return 76132;
            case 76149:return 76152;
            case 76150:return 76152;
            default:return id+1;
            }
        }
    }
}
