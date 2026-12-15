using UnityEngine;
namespace Ire
{
    public sealed partial class BossArt
    {
        // The last two rows in each hide are chipped enamel and bright foil.
        // Keep the scarred half in the same order, including ornament details.
        const int Enamel=14, Foil=15;
        // Rows follow the design IDs, columns follow the fourteen base inks
        // of BossArt. The same lookup is used for the portrait mesh.
        static readonly byte[,] livery={
            // Tide. Verdigris lamps, a brass diver, wreckage, deep fins and a bronze bell.
            {0,14,15,3,4,5,6,7,8,14,10,15,12,4},
            {0,1,4,3,10,6,5,12,8,13,4,11,12,13},
            {0,1,2,3,13,6,6,7,8,9,3,2,12,2},
            {0,7,14,15,3,5,5,1,14,1,3,15,7,2},
            {0,4,14,10,4,5,6,1,8,12,4,15,12,13},
            // Forge. Lacquered iron, blued steel, slag, crimson cloth and ash.
            {0,1,2,4,3,5,6,7,8,13,10,11,12,14},
            {0,14,15,3,4,6,6,1,8,14,2,15,12,4},
            {0,1,2,3,4,5,6,12,8,13,4,1,12,2},
            {0,7,13,10,3,5,6,7,8,7,10,7,7,1},
            {0,1,14,3,13,5,5,12,8,1,2,14,12,1},
            // Eclipse. Royal purple, frost, a gilt court, a planetarium and a black sun.
            {0,14,2,3,4,5,6,14,7,11,3,14,1,4},
            {0,1,3,10,2,5,5,1,2,1,3,2,12,2},
            {0,1,2,3,4,5,6,14,8,7,10,11,12,4},
            {0,1,2,3,15,5,5,14,15,14,3,2,1,15},
            {0,1,4,10,4,6,6,7,8,1,4,2,0,13},
            // Statues.
            {0,1,3,10,4,5,5,7,8,2,10,3,12,15},
            {0,1,13,3,4,5,6,7,8,12,4,11,12,4},
            {0,1,2,3,4,6,6,1,7,1,3,2,1,4},
            // Bounties. Each return of a family has a new dominant material.
            {0,7,14,3,4,5,5,7,8,11,10,11,12,14},
            {0,1,2,3,4,5,6,7,8,11,10,2,1,3},
            {0,14,2,3,4,6,5,1,13,11,2,1,12,14},
            {0,1,3,10,4,5,6,12,8,11,10,4,1,3},
            {0,14,15,10,4,6,5,7,11,11,15,11,12,4},
            {0,12,13,10,4,6,6,8,8,9,13,9,7,4},
            {0,1,14,2,15,5,5,14,7,11,2,1,0,14},
            {0,4,13,3,4,6,6,1,7,4,3,12,2,4},
            {0,7,1,3,4,5,6,8,8,7,13,7,7,13},
            {0,1,4,3,4,5,6,14,14,2,3,4,14,15},
            {0,2,3,3,2,5,5,1,14,1,3,2,1,2},
            {0,12,2,10,4,6,5,12,8,11,10,13,12,13}
        };
        int Palette(int ink)
        {
            int mapped=ink>=Enamel?ink:livery[design,ink];
            // Keep the family accent on small inlays, lights and borders.
            // The larger unlit plates are iron, worn bronze and leather.
            if(ink==Shell && (mapped==Enamel||mapped==Trim))return Shell;
            if(ink==Steel && mapped==Foil)return Steel;
            if(ink==Flesh && (mapped==Enamel||mapped==Trim))return Leather;
            if(ink==Bone && mapped==Foil)return Bone;
            if(ink==Rim && mapped==Foil)return Rim;
            return mapped;
        }
        // Faces and fittings share the joint and UVs of the underlying head.
        // Nothing is attached to the projectile sockets or collision volumes.
        void Cowl(float size,float depth,float length,int baseInk,int seam)
        {
            // Irregularly torn strips lie against each other over the mouth.
            // The turned edge of the cloth catches light above a dark seam.
            for(int i=-3;i<=3;i++){
                float t=i*.253f;
                float z=depth-.52f*t*t;
                Vector3 a=V(t,.078f*t-.076f,z)*size;
                Vector3 b=V(t*1.36f,-length*(.93f+.17f*Mathf.Cos(i*2.12f)-.25f*t*t),z-.21f*t)*size;
                Rag(i==-1?seam:i==2?Shell:baseInk,a,b,.39f*size);
                Wire(i==3?Blood:Leather,a-Z*.037f*size,a+V(.25f,.008f,-.24f*t)*size,.037f*size);
                if(i==-2||i==1)Sinew(Blood,a,a+V(.06f,-.27f,.08f)*size,b,.032f*size);
            }
        }
        void Visor(float size,float depth,float chin,int shell,int trim)
        {
            // A raised centre ridge, recessed eye slots, cheek plates and
            // uneven rivets. Each plane tapers towards the lower vent.
            for(int s=-1;s<=1;s+=2){
                var ridge=Z*(depth*size);
                var temple=V(s*.95f,.22f,depth-.62f)*size;
                var cheek=V(s*.85f,-.57f,depth-.34f)*size;
                var jaw=V(.13f*s,-chin,depth-.045f)*size;
                var notch=ridge+V(.093f*s,-.20f,.12f)*size;
                var seam=V(.64f*s,.029f,depth-.205f)*size;
                Quad(Dark,ridge,temple,cheek,notch,Z);
                Quad(shell,notch,seam,cheek,jaw,Z);
                Face(trim,notch,jaw,ridge-Y*.74f*size,Z);
                Face(shell,seam,temple,cheek,Z);
                Cast(trim,ridge+Y*.123f*size,temple+Y*.158f*size,.088f*size,.155f*size);
                Sinew(Shell,notch,cheek,temple,.099f*size);
                for(int i=0;i<3;i++){
                    var rivet=Vector3.Lerp(cheek,jaw,.25f*i)+Z*.059f*size;
                    Knot(i==2?Rust:Steel,rivet,V(.047f,.045f,.063f)*size);
                }
                Vector3 vent=notch+V(.13f*s,-.17f,.05f)*size;
                for(int i=0;i<3;i++){
                    var a=vent-Y*i*.133f*size;
                    Wire(Dark,a,a+V(s*(.26f-.048f*i),.066f,-.19f)*size,.03f*size);
                }
            }
            Leaf(trim,V(0,.58f,depth-.34f)*size,V(.018f,-chin,depth+.137f)*size,
                X*(.135f*size),Z*(.205f*size),.41f);
        }
        void Muzzle(float size,float z,float height,int ink)
        {
            for(int s=-1;s<=1;s+=2){
                for(int i=0;i<3;i++){
                    float t=.29f*i;
                    var bridge=V(.08f*s,height-.26f*t,z+t)*size;
                    var side=V((.73f-.16f*t)*s,height-.52f,z+t-.09f)*size;
                    var end=side+V(.048f*s,-.28f-.09f*s,.16f)*size;
                    Sinew(i==1?Leather:ink,bridge,side,end,size*(i==1?.13f:.08f));
                    Cast(i==0?Rust:Blood,side,end,.062f*size,.021f*size);
                }
                var horn=V(.88f*s,.27f,.54f)*size;
                for(int i=0;i<4;i++){
                    Vector3 a=horn+V(-.045f*s*i,.148f*i,-.12f*i)*size;
                    Sinew(i==2?Leather:Shell,a,a+V(.43f*s,.12f,-.23f)*size,
                        a+V((.53f+.16f*s)*s,.15f-.071f*i,-1.38f)*size,size*(.213f-.023f*i));
                }
            }
        }
        void Weathered(int node)
        {
            switch(design){
            case 0: // Neris. A net cinched over the lower face, one long torn end.
                if(node!=1)return;
                Cowl(.172f,1.17f,1.42f,Cloth,Rot);
                for(int i=-1;i<=1;i+=2){
                    Sinew(Shell,V(0,.048f,.198f),V(.089f*i,.107f,.151f),V(.177f*i,.124f,-.076f),.037f);
                    Rag(Leather,V(.133f*i,.021f,.082f),V(.221f*i,-.38f+.096f*i,-.082f),.061f);
                }
                break;
            case 1: // Dented brow and a cracked iron eye guard.
                if(node!=1)return;
                for(int s=-1;s<=1;s+=2){
                    Sinew(Shell,V(0,.19f,.41f),V(.18f*s,.122f,.39f),V(.296f*s,.027f,.149f),.058f);
                    Wire(Leather,V(.044f*s,-.131f,.423f),V(.233f*s,-.116f,.352f),.028f);
                }
                Sinew(Blood,V(.07f,.21f,.406f),V(.154f,.054f,.426f),V(.126f,-.27f,.459f),.023f);
                break;
            case 2: // The underside of the carapace closes in crossed mandibles.
                if(node!=1)return;
                for(int s=-1;s<=1;s+=2){
                    Sinew(Shell,V(.28f*s,.066f,.227f),V(.18f*s,-.162f,.381f),V(-.061f*s,-.23f,.47f+.041f*s),.096f);
                    Sinew(Rust,V(.28f*s,-.016f,.251f),V(.216f*s,-.118f,.388f),V(.131f*s,-.148f,.443f),.029f);
                }
                break;
            case 3: // Fine gill filaments shelter the underside of the ray.
                if(node!=1)return;
                for(int i=-3;i<=3;i++){
                    var a=V(i*.061f,.031f,.218f-.009f*i*i);
                    Sinew(i%2==0?Shell:Leather,a,a+V(i*.006f,-.14f,.102f),
                        a+V(i*.045f,-.19f-.042f*Mathf.Sin(i*2.8f),-.16f),.033f);
                }
                break;
            case 4: // Crooked rows of copper stitching in the broken bell.
                if(node!=0)return;
                for(int i=0;i<6;i++){
                    Vector3 a=V(-.13f+.027f*i,.31f-.081f*i,.474f+.016f*i);
                    Wire(Steel,a,a+V(.118f,.019f,.018f),.014f);
                    Cast(Rust,a-Z*.14f,a,.038f,.016f);
                }
                break;
            case 5: // One red wax seal on a sealed iron bevor.
                if(node!=2)return;
                Visor(1f,1.37f,1.31f,Shell,Rust);
                Knot(Blood,V(-.58f,-.43f,1.19f),V(.184f,.171f,.094f));
                Rag(Leather,V(-.57f,-.52f,1.21f),V(-.77f,-1.92f,.77f),.232f);
                break;
            case 6: // Heavy hinged welding shield, split to show a slit of heat.
                if(node!=2)return;
                for(int s=-1;s<=1;s+=2){
                    Vector3 a=V(.044f*s,.136f,1.362f),b=V(1.09f*s,.31f,.58f);
                    Quad(Shell,a,b,b+Y*.652f,a+V(.067f*s,.94f,-.35f),Z);
                    Cast(Steel,a,b,.085f,.137f);
                    Cast(Hot,a-Y*.13f,a+V(.472f*s,-.031f,-.26f),.041f,.012f);
                    Cast(Rust,V(.59f*s,.67f,.714f),V(1.23f*s,.67f,.714f),.233f,.176f);
                }
                break;
            case 7: // Charred cloth around the furnace spirit.
                if(node==22)Cowl(.143f,1.31f,1.53f,Shell,Blood);
                break;
            case 8: // The veil extends past the chin to the chest.
                if(node!=1)return;
                Cowl(1f,1.374f,2.44f,Cloth,Blood);
                for(int s=-1;s<=1;s+=2)
                    Rag(Blood,V(.77f*s,.73f,.86f),V(1.44f*s,-2.87f+s*.55f,.151f),.56f);
                break;
            case 9: // Ripped cheek and swept neck spines on the long upper jaw.
                if(node!=3)return;
                for(int s=-1;s<=1;s+=2){
                    for(int i=0;i<5;i++){
                        var a=V(s*(.325f-.037f*i),.039f,.11f+i*.114f);
                        Sinew(i==1?Blood:Shell,a,a+V(.032f*s,-.123f,.039f),a+V(-.021f*s,-.125f-.017f*i,.169f),.067f);
                    }
                    Sinew(Rust,V(0,.21f,.33f),V(.24f*s,.27f,.13f),V(.414f*s,.39f,-.45f),.069f);
                }
                break;
            case 10: // Gilt funeral mask, without a face under the crown.
                if(node==2)Visor(.166f,1.49f,1.57f,Leather,Trim);
                break;
            case 11: // The leading edge of the comet's snout.
                if(node==2)Muzzle(.169f,1.01f,1.09f,Steel);
                break;
            case 12:
                if(node==1)Visor(.182f,1.452f,1.29f,Shell,Steel);
                if(node==17)Cowl(.163f,1.34f,1.94f,Cloth,Shell);
                break;
            case 13: // Mismatched bronze arcs instead of eyes.
                if(node!=2)return;
                Arc(Rust,Z*.223f,X,Y,-26,187,.090f,.017f);
                Arc(Steel,Z*.231f,X,Y,173,88,.129f,.016f);
                break;
            case 14: // A partial corona with uneven radial fractures.
                if(node!=2)return;
                for(int i=0;i<19;i++){
                    float a=i*.331f;
                    Vector3 axis=V(Mathf.Cos(a),Mathf.Sin(a),0);
                    if(i==5||i==13)continue;
                    Sinew(i%3==0?Rust:Shell,.287f*axis+Z*.081f,
                        .359f*axis+Z*.053f,(.396f+.091f*Mathf.Sin(2*i))*axis-Z*.019f,.033f);
                }
                break;
            case 15:
                if(node==2)Muzzle(.223f,1.18f,.964f,Leather);
                break;
            case 16: // Blackened mourning wrap beneath the votive crown.
                if(node==2)Cowl(.94f,1.41f,1.86f,Leather,Blood);
                break;
            case 17:
                if(node!=1)return;
                for(int i=-2;i<=2;i++){
                    var a=V(.08f*i,.411f,.42f-.01f*i*i);
                    Rag(i==-1?Blood:Shell,a,a+V(.11f*i,-.53f+.092f*Mathf.Abs(i),-.09f),.089f);
                }
                break;
            default:
                if(node!=1)return;
                switch(design){
                case 18: Muzzle(1,1.13f,.66f,Leather);break;
                case 19: Cowl(1,1.54f,2.11f,Shell,Cloth);break;
                case 20: Visor(1,1.54f,1.49f,Steel,Shell);break;
                case 21: Cowl(1,1.67f,1.71f,Leather,Bone);break;
                case 22: // Living thorns grow across the mouth.
                    for(int s=-1;s<=1;s+=2)for(int i=0;i<4;i++){
                        Vector3 a=V(s*.85f,.37f-.23f*i,.76f);
                        Sinew(i==2?Rust:Rot,a,V(.39f*s,-.044f-.24f*i,1.51f),
                            V(-.47f*s,-.36f-.34f*i,1.68f+.13f*s),.162f);
                    }
                    break;
                case 23: Muzzle(1,1.31f,.72f,Rust);break;
                case 24: // Stitching traces the curved beak.
                    for(int s=-1;s<=1;s+=2)for(int i=0;i<5;i++){
                        var a=V((.47f-.07f*i)*s,.193f-.241f*i,1.43f+.184f*i);
                        Wire(Leather,a,a+V(.13f*s,-.072f,-.028f),.031f);
                    }
                    break;
                case 25: Visor(1,1.55f,1.77f,Leather,Rust);break;
                case 26: Cowl(1,1.71f,2.42f,Blood,Leather);break;
                case 27: Cowl(1,1.54f,1.24f,Cloth,Steel);break;
                case 28: Muzzle(1,1.22f,.63f,Shell);break;
                case 29:
                    Visor(1,1.52f,1.398f,Leather,Steel);
                    for(int s=-1;s<=1;s+=2)
                        Rag(Leather,V(1.101f*s,.51f,.476f),V(1.276f*s,-1.78f,-.37f),.432f);
                    break;
                }
                break;
            }
        }

        // The bounty heads use a common local scale. Fit the adornments to the
        // animated skull rather than the torso, retaining the existing muzzle.
        void ContractMask()
        {
            for(int s=-1;s<=1;s+=2){
                var x=X*s;
                switch(design){
                    case 18: // Mirefang. A blunt tusk sweeps down from each cheek.
                        Sinew(Bone,V(.59f*s,.03f,1.34f),V(.88f*s,-.47f,1.46f),V(.92f*s,-1.23f,1.89f),.236f);
                        for(int j=0;j<3;j++)
                            Leaf(j==1?Rot:Foil,x*.87f,V(s*(2.04f-.16f*j),.27f-j*.43f,-.22f),Y*.315f,Z*.1f,.48f);
                        break;
                    case 19: // The Widow's Escort. A funeral train hangs from the broken arch.
                        Arc(Steel,-Z*.73f,x,Y,2,99,1.54f,.096f);
                        for(int j=0;j<3;j++)
                            Rag(j==2?Enamel:Cloth,V((1.54f-.09f*j)*s,.44f+.3f*j,-.34f),
                                V((1.72f+.25f*j)*s,-1.42f-.48f*j,-.61f),.38f);
                        Jewel(Hot,V(1.52f*s,.31f,-.12f),.094f);
                        break;
                    case 20: // The Quarryman. Layered slate running across his brow.
                        for(int j=0;j<3;j++){
                            Vector3 a=V((.36f+j*.24f)*s,.31f,.73f-.16f*j);
                            Prism(j==1?Foil:Enamel,a,a+V((.92f+j*.28f)*s,1.65f-j*.54f,-.43f),.46f,.33f);
                        }
                        Cast(Steel,x*.95f+Z*.62f,V(.24f*s,.39f,1.26f),.253f,.183f);
                        break;
                    case 21: // Candlekeeper. Two uneven tiers of melting votives.
                        for(int j=0;j<2;j++){
                            float h=1.42f-.62f*j+.13f*s;
                            Vector3 b=x*(.59f+.52f*j);
                            Band(Bone,b,.49f,h,.244f,.20f,1);
                            Cast(Hot,b+Y*h,b+V(.07f*s,h+.437f,.012f),.112f,0);
                            Cast(Bone,b+Z*.17f+Y*(h-.087f),b+Z*.24f+Y*.21f,.075f,.014f);
                        }
                        break;
                    case 22: // The Thorn Reader. A spray of poison leaves.
                        for(int j=0;j<5;j++){
                            var stem=V((.41f+j*.29f)*s,.78f+.15f*j,-.12f);
                            Prism(j%2==0?Rot:Foil,stem,stem+V(.65f*s,.93f-.30f*j,.24f),.31f,.14f);
                            Jewel(Blood,stem+Z*.27f,.129f);
                        }
                        break;
                    case 23: // Briar. Thorns grow through the iron muzzle.
                        for(int j=0;j<4;j++){
                            Vector3 bud=V(.56f*s,.28f,1.65f-.33f*j);
                            Cast(Rust,bud,bud+V((.51f+.14f*j)*s,.45f+.105f*j,-.22f),.204f,.008f);
                        }
                        Arc(Rust,1.42f*Z,x,Y,-32,120,.714f,.094f);
                        break;
                    case 24: // The Sable Watch. Folded cowl and a long plague mask.
                        Sinew(Enamel,V(0,1.42f,-.26f),V(1.33f*s,.77f,.55f),V(1.24f*s,-1.47f,.09f),.479f);
                        Prism(Enamel,V(.57f*s,.49f,.94f),V(0,-.89f,2.13f),.445f,.322f);
                        Rag(Enamel,V(.84f*s,.61f,.796f),V(1.59f*s,-2.01f,.38f),.82f);
                        Jewel(Light,V(.526f*s,.206f,1.494f),.075f);
                        break;
                    case 25: // The Bronze Judge. Blindfolded, with hanging balance pans.
                        Cast(Trim,V(0,.254f,1.242f),V(1.27f*s,.254f,.775f),.204f,.17f);
                        Wire(Trim,V(0,1.33f,0),V(2.13f*s,1.26f,0),.094f);
                        Wire(Trim,V(2.13f*s,1.25f,0),V(2.13f*s,-.18f,0),.032f);
                        Band(Trim,x*2.13f,-.29f,-.081f,.089f,.47f,1);
                        break;
                    case 26: // The Red Veil. A split miter abuts the hanging cloth.
                        Prism(Blood,V(.22f*s,.44f,.43f),V(.243f*s,2.49f,-.224f),.689f,.361f);
                        Prism(Trim,V(.139f*s,.536f,.824f),V(.203f*s,2.31f,.12f),.085f,.054f);
                        break;
                    case 27: // The Bell Thief. A bronze lip and stolen chimes.
                        Bell(V(1.344f*s,-.126f,.176f),.483f,true);
                        if(s<0){
                            Band(Trim,O,.28f,.456f,1.49f,1.38f,1);
                            Band(Enamel,O,.456f,1.39f,1.32f,.52f,1);
                            Band(Trim,O,1.39f,1.52f,.56f,.47f,1);
                            Ring(Trim,Y*1.768f,.271f,.085f);
                        }
                        break;
                    case 28: // Morrow. A broken moon, open towards the snout.
                        Arc(Rim,-Z*.39f+Y*.57f,x,Y,8,94,1.76f,.16f);
                        Prism(Rim,V(1.72f*s,.86f,-.39f),V(1.35f*s,-.56f,.46f),.19f,.136f);
                        Prism(Enamel,V(.47f*s,.236f,1.53f),V(.74f*s,.94f,.28f),.307f,.143f);
                        break;
                    case 29: // The First Hunter. Forked ivory antlers on a leather cap.
                        Sinew(Bone,V(.59f*s,.53f,0),V(1.6f*s,1.32f,-.34f),V(2.1f*s,2.54f,-.92f),.261f);
                        for(int j=0;j<3;j++){
                            Vector3 tip=V((.83f+.394f*j)*s,.764f+.39f*j,-.126f-.21f*j);
                            Cast(Bone,tip,tip+V(-.099f*s,.82f+.18f*j,.33f),.166f,0);
                        }
                        break;
                }
            }
        }

        // Fittings follow their own heads or shells through every pose. The
        // Forge masks use skull-local units, the others use actor-local units.
        void Insignia(int node)
        {
            for(int s=-1;s<=1;s+=2){
                var x=X*s;
                switch(design){
                    case 0: // Mother-of-pearl frill
                        if(node!=1) return;
                        for(int k=0;k<3;k++)
                            Prism(k==1?Rim:Steel,x*.124f+Z*.031f,
                                V((.299f+.043f*k)*s,.238f-.113f*k,-.064f),.048f,.027f);
                        Jewel(Rust,V(s*.064f,.133f,.134f),.023f);
                        break;
                    case 1: // Two rows of brass rivets and a salt-stained breathing valve
                        if(node!=1) return;
                        for(int k=0;k<4;k++){
                            float a=.23f+.493f*k;
                            Jewel(Trim,V(.249f*s*Mathf.Sin(a),.251f*Mathf.Cos(a),.36f),.04f);
                        }
                        if(s<0) Bell(V(-.286f,-.15f,.217f),.109f,false);
                        break;
                    case 2: // Broken barnacles
                        if(node!=1) return;
                        for(int k=0;k<3;k++){
                            var a=V((.168f+k*.079f)*s,.129f,.113f-.058f*k);
                            Cast(Bone,a,a+V(.073f*s,.177f-.028f*k,.002f),.057f,.023f);
                        }
                        break;
                    case 3: // Deep-sea lure
                        if(node!=1 || s>0) return;
                        Sinew(Enamel,Y*.1f,V(0,.477f,.083f),V(0,.377f,.34f),.036f);
                        Wire(Foil,V(0,.377f,.34f),V(0,.28f,.383f),.014f);
                        Jewel(Light,V(0,.25f,.383f),.069f);
                        break;
                    case 4: // Brass chains on the main bell
                        if(node!=0) return;
                        Wire(Trim,V(0,.389f,.284f),V(.424f*s,-.078f,.349f),.023f);
                        Bell(V(.421f*s,-.182f,.347f),.093f,true);
                        break;
                    case 5: // Split brand
                        if(node!=2) return;
                        Prism(Hot,V(0,.45f,1.18f),V(.595f*s,1.22f,.64f),.121f,.089f);
                        break;
                    case 6: // Nine sparks
                        if(node!=2) return;
                        for(int k=s<0?0:1;k<5;k++)
                            Jewel(Hot,V(k*.374f*s,1.71f-.066f*k*k,.52f),.135f);
                        Arc(Enamel,V(0,-.107f,.48f),x,Y,22,69,1.816f,.115f);
                        break;
                    case 7: // Furnace vents
                        if(node!=1) return;
                        for(int k=0;k<3;k++)
                            Prism(Hot,V(.148f*s,.128f-.069f*k,.372f),V(.039f*s,.109f-.069f*k,.386f),.019f,.016f);
                        break;
                    case 8: // A single spiked bridal rosette
                        if(node!=1 || s>0) return;
                        for(int k=0;k<8;k++){
                            float a=k*Tau/8;
                            var c=V(-.91f,.61f,.76f);
                            Prism(k%2==0?Bone:Blood,c,c+V(.73f*Mathf.Cos(a),.73f*Mathf.Sin(a),.084f),.197f,.141f);
                        }
                        Jewel(Blood,V(-.91f,.61f,.909f),.132f);
                        break;
                    case 9: // Vents along the jaw
                        if(node!=3) return;
                        for(int k=0;k<3;k++)
                            Prism(Hot,V(.314f*s,.068f,.179f-.098f*k),
                                V(.46f*s,.103f+.049f*k,.096f-.104f*k),.04f,.026f);
                        break;
                    case 10: // Folded silk blindfold
                        if(node!=2) return;
                        Cast(Trim,V(0,.036f,.214f),V(.184f*s,.028f,.099f),.047f,.042f);
                        Rag(Cloth,V(.188f*s,.032f,.082f),V(.249f*s,-.314f,-.059f),.101f);
                        break;
                    case 11: // Comet trails sweeping back from the cheek
                        if(node!=2) return;
                        for(int k=0;k<3;k++)
                            Prism(k==0?Rim:Enamel,V(.168f*s,.048f,.159f),
                                V((.516f+.064f*k)*s,.23f-.122f*k,-.539f),.061f,.035f);
                        break;
                    case 12: // The court's paired jewels
                        if(node!=1 && node!=17) return;
                        Jewel(node==1?Rust:Steel,V(.067f*s,.031f,.195f),.021f);
                        break;
                    case 13: // Compass star
                        if(node!=2) return;
                        Prism(Light,V(0,.11f,.204f),V(s*.116f,.11f,.184f),.017f,.013f);
                        Prism(Foil,V(0,.11f,.204f),V(0,.11f+s*.162f,.181f),.023f,.016f);
                        break;
                    case 14: // Coronal arcs
                        if(node!=2) return;
                        Arc(Hot,Z*.043f,x,Y,-57,111,.315f,.014f);
                        break;
                    case 15: // Rock salt whiskers
                        if(node!=2) return;
                        for(int k=0;k<3;k++)
                            Prism(k==1?Light:Bone,V(.219f*s,-.025f,.238f),V(.514f*s,-.062f-k*.099f,.027f),.067f,.048f);
                        break;
                    case 16: // Ember diadem
                        if(node!=2) return;
                        for(int k=0;k<3;k++)
                            Prism(k==1?Hot:Trim,V(.45f*s,.73f,.48f),
                                V((.67f+.54f*k)*s,2.19f-.46f*k,.125f),.227f,.124f);
                        break;
                    case 17: // Pendulum
                        if(node!=1) return;
                        Wire(Trim,V(.181f*s,.631f,.379f),V(0,.427f,.481f),.019f);
                        if(s<0) Jewel(Hot,V(0,.397f,.486f),.083f);
                        break;
                }
            }
        }
        // The outline has to read from well above the arena at phone scale.
        void Silhouette(int node)
        {
            Weathered(node);
            if(design>=18 && node==1) ContractMask();
            if(design<18) Insignia(node);
            if(node!=0 || design==12)return;
            Vector3 back=-Z*.23f;
            for(int i=-1;i<=1;i+=2){
                Vector3 x=i*X;
                switch(design){
                    case 0: // ribbed lionfish ruff
                        for(int j=0;j<7;j++){
                            Vector3 v=V(i*(.42f+.08f*j),.94f-.16f*j,-.29f-.04f*j);
                            Leaf(j%3==0?Rim:Steel,back,v,Y*.148f,Z*.046f,.64f);
                            Cast(Rim,back,v+Y*.102f,.036f,.005f);
                        }break;
                    case 1: // a pressure tank on one shoulder, broken exhaust on the other
                        Vector3 a=V(i*.38f,0,-.36f);
                        float h=i>0?.84f:.56f;
                        Band(Rust,a,-.46f,h,.182f,.152f,1);
                        for(int j=0;j<4;j++)Band(Trim,a,h-.28f*j-.037f,h-.28f*j,.19f,.19f,1);
                        Band(Dark,a,h,h+.012f,.144f,.144f,1);
                        break;
                    case 2: // ribs of a capsized wreck and a torn sail
                        Cast(Leather,back,V(i*.79f,1.43f,-.56f),.071f,.031f);
                        Cast(Rust,V(i*.31f,1.16f,-.51f),V(i*1.15f,.976f,-.51f),.043f,.036f);
                        for(int j=0;j<5;j++){
                            Vector3 top=V(i*(.45f+.155f*j),1.115f-j*.034f,-.51f);
                            Rag(j==1?Blood:Cloth,top,top+V(i*.16f,-.39f-.15f*(j%3),-.33f),.086f);
                        }break;
                    case 3:
                        for(int j=0;j<3;j++)Prism(j==2?Rim:Shell,back+Y*.06f*j,V(i*(.14f+.24f*j),.45f-.17f*j,-1.57f+.2f*j),.197f,.051f);
                        break;
                    case 4:
                        Arc(Trim,Y*.07f,X,Z,i*90-68,136,.88f,.042f);
                        for(int j=0;j<5;j++){
                            Vector3 tip=V(i*(.685f+.174f*Mathf.Sin(j*.8f)),0,.3f*j-.6f);
                            Wire(Rust,O,tip,.027f);
                            Wire(Trim,tip,tip-Y*(.26f+j*.081f),.016f);
                            Jewel(Hot,tip-Y*(.26f+j*.081f),.047f);
                        }break;
                    case 5:
                        for(int j=0;j<5;j++)Prism(j==0?Hot:Rust,back+Y*.26f,V(i*(.315f+j*.175f),1.55f-j*.15f,-.56f),.105f,.06f);
                        break;
                    case 6:
                        Arc(Steel,back+Y*.38f,X,Y,i*90-90,177,.745f,.088f);
                        for(int j=0;j<7;j++){
                            Vector3 r=V(i*Mathf.Sin((j+.3f)*.444f),Mathf.Cos((j+.3f)*.444f),0);
                            Cast(Trim,back+Y*.38f+r*.72f,back+Y*.38f+r*.896f,.084f,.067f);
                        }break;
                    case 7:
                        for(int j=0;j<4;j++){
                            Vector3 p=V(i*(.523f+j*.06f),.162f,-.51f+j*.285f);
                            Cast(Rust,p,p+V(i*.48f,.98f-.157f*j,0),.093f,.147f);
                            Jewel(Hot,p+V(i*.48f,.99f-.157f*j,0),.104f);
                        }break;
                    case 8:
                        for(int j=0;j<5;j++){
                            Vector3 tip=V(i*(.18f+.151f*j),1.04f-.072f*j,-.33f);
                            Wire(Rust,back+Y*.26f,tip,.019f);
                            Rag(j==3?Cloth:Blood,tip,V(i*(.52f+j*.16f),-.71f+.16f*(j%3),-.83f),.123f);
                        }break;
                    case 9:
                        for(int j=0;j<4;j++)
                            Cast(j%2==0?Rust:Shell,V(i*.19f,.09f,.23f-.24f*j),V(i*(.62f+.114f*j),.78f-.037f*j,-.23f-.27f*j),.131f,.006f);
                        break;
                    case 10:
                        Cast(Trim,back,V(i*.53f,1.45f,-.37f),.067f,.008f);
                        for(int j=0;j<3;j++)Rag(j==0?Trim:Blood,V(i*(.41f+.126f*j),1.05f-.1f*j,-.31f),V(i*(.57f+.16f*j),-.72f+.17f*j,-.61f),.088f);
                        break;
                    case 11:
                        for(int j=0;j<5;j++)Leaf(j==2?Rim:Steel,V(0,.17f,.46f-.18f*j),V(i*.34f,1.14f-.15f*j,-.38f-.28f*j),Z*.184f,x*.09f,.56f);
                        break;
                    case 13:
                        Arc(Rim,Y*.21f,X,(Z+Y*.62f*i).normalized,0,360,1.06f,.021f);
                        Jewel(Light,x*1.06f+Y*.21f,.087f);break;
                    case 14:
                        for(int j=0;j<9;j++){
                            Vector3 v=V(i*Mathf.Sin(.16f+j*.337f),Mathf.Cos(.16f+j*.337f),0);
                            Prism(j%2==0?Trim:Hot,back+v*.75f,back+v*(j%2==0?1.39f:1.13f),.102f,.067f);
                        }break;
                    case 15:
                        for(int j=0;j<3;j++)Sinew(Bone,back+x*.18f,V(.78f*i,.61f,.33f-.36f*j),V(i*.47f,1.11f-.1f*j,.23f-.46f*j),.102f);
                        break;
                    case 16:
                        for(int j=0;j<3;j++){
                            Vector3 p=back+V(i*(.26f+j*.172f),0,-.19f);
                            Band(Shell,p,0,1.44f-.21f*j,.11f,.08f,1);
                            Band(Trim,p,1.4f-.21f*j,1.47f-.21f*j,.13f,.131f,1);
                            Jewel(Hot,p+Y*(1.48f-.21f*j),.082f);
                        }break;
                    case 17:
                        Arc(Trim,back,X,Z,i*90-90,180,1.13f,.047f);
                        for(int j=-3;j<=3;j++){
                            Vector3 v=V(i*Mathf.Cos(j*.44f),0,Mathf.Sin(j*.44f));
                            Cast(Rim,v*.95f+back,v*1.29f+back,.026f,.026f);
                        }break;
                    default:
                        int level=(design-18)/5;
                        if(level==0)Prism(Rust,back,x*.784f+Y*.7f+back,.132f,.034f);
                        if(level==1)Arc(Bone,back+Y*.31f,x,Y,0,132,.613f,.046f);
                        if(level==2)for(int j=0;j<4;j++)Rag(j==0?Rim:Blood,back+Y*.42f,V(i*(.19f+j*.16f),-.53f,-.96f+.076f*j),.114f);
                        break;
                }
            }
        }
    }
}
