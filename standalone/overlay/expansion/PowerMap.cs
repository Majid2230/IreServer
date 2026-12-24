// Generated from expansion/arsenal.py. Values follow the native enums.
namespace Ire { public static class PowerMap {
    static int Line(int index){
        int key=index-index%40, grade=index-key;
        return grade>=16 && grade<=30 ? key : -1;
    }
    public static bool Active(int index){return FirstStatus(index)>=0;}
    public static int Primary(int index){switch(Line(index)){
        case 3026160: case 3046360: case 3128000: case 3048120: case 3139200: case 3230040: case 3230240: case 3230320: case 3230360: return 0;
        case 3026240: case 3026320: case 3129600: case 3132800: case 3048080: case 3133200: case 3230120: case 3230200: case 3230280: return 1;
        case 3026200: case 3126400: case 3127200: case 3048040: case 3230160: return 2;
        case 3046160: case 3046200: case 3046240: case 3132000: case 3133600: case 3134400: case 3134440: case 3134480: case 3134520: case 3048000: case 3132400: case 3134000: case 3134800: case 3134840: case 3134880: case 3134920: return 3;
        default:return -1;}}
    public static int Secondary(int index){switch(Line(index)){
        case 3048000: case 3133200: case 3134880: return 0;
        case 3048040: case 3134000: case 3134800: case 3134840: case 3139200: return 1;
        case 3048120: case 3132400: case 3134920: case 3230240: case 3230280: case 3230320: case 3230360: return 2;
        case 3048080: return 3;
        default:return -1;}}
    public static int FirstStatus(int index){switch(Line(index)){
        case 3046320: case 3126400: case 3127200: case 3132000: case 3138800: case 3048120: case 3132400: case 3139200: case 3230080: case 3230160: case 3230240: case 3230360: return 0;
        case 3026320: case 3046160: case 3046240: case 3133600: case 3134520: case 3048080: case 3134000: case 3134920: case 3230000: case 3230120: case 3230200: return 1;
        case 3026240: case 3046200: case 3128800: case 3129600: case 3132800: case 3134400: case 3134440: case 3134480: case 3048040: case 3133200: case 3134800: case 3134840: case 3134880: return 2;
        case 3026160: case 3026200: case 3046360: case 3128000: case 3048000: case 3230040: case 3230280: case 3230320: return 3;
        default:return -1;}}
    public static int SecondStatus(int index){switch(Line(index)){
        case 3026200: case 3046160: case 3046360: case 3128800: case 3132800: case 3134440: case 3048080: case 3133200: case 3134840: case 3230280: return 0;
        case 3026160: case 3046320: case 3126400: case 3129600: case 3134400: case 3048000: case 3134800: case 3230240: return 1;
        case 3046240: case 3127200: case 3128000: case 3134520: case 3134920: case 3230000: case 3230040: case 3230080: case 3230120: case 3230160: case 3230200: case 3230320: case 3230360: return 2;
        case 3026240: case 3026320: case 3046200: case 3132000: case 3133600: case 3134480: case 3138800: case 3048040: case 3048120: case 3132400: case 3134000: case 3134880: case 3139200: return 3;
        default:return -1;}}
}}
