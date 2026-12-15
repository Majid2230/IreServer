// Crossroads character and map tokens. Each drawing uses a 64-square pixel grid.
// Row 1: player, Nera, Gall, Ishar, Veska, Kor, Mara, Oris.
// Row 2: ferryman, conductor, ghost, toll keeper, bell, survivor, gate, mirror.
// Row 3: exit, lantern, broken seal, sentinel, chest, coins, spikes, campfire.
#import <Foundation/Foundation.h>
#import <ImageIO/ImageIO.h>
#import <CoreGraphics/CoreGraphics.h>
#include <algorithm>
#include <array>
#include <cmath>
using namespace std;
using Ink=unsigned int;
using Points=initializer_list<int>;
constexpr Ink k=0x0b090e, so=0x211826,deep=0x302738, iron=0x4a4350,steel=0x77717b,bright=0xbdb4a3,
    snow=0xfff3cd,oak=0x562d25,bronze=0x915535,gold=0xd99b55,shine=0xffdc85,ivory=0xe7d6b4,
    dry=0x58182a,blood=0xa42330,ash=0xf94a38,flame=0xff8e37, pool=0x14334b,
    aqua=0x227484,sky=0x58bec3,ice=0xacfff1,night=0x321d50,violet=0x6e439d,lilac=0xcc9de9;
struct Palette{Ink shadow,base,high,hot;};
constexpr Palette colors[]={{dry,blood,ash,snow},{pool,aqua,sky,ice},{oak,bronze,flame,shine},
    {night,violet,lilac,0xffe3ff},{0x18362f,0x41643b,0x9dba52,0xdff57f},
    {dry,0x922535,0xe24925,shine},{0x382d54,0x684c83,0xe38aa8,0xffe7df},
    {0x21324b,0x2b5280,0x7198c8,ice}};
constexpr int S=64,W=S*8,H=S*3;
Ink A[S][S], atlas[W*H*4];
void px(int x,int y,Ink c){if((unsigned)x<S&&(unsigned)y<S)A[y][x]=c;}
void box(int l,int t,int r,int b,Ink c){for(int y=t;y<=b;y++)for(int x=l;x<=r;x++)px(x,y,c);}
void ln(int x,int y,int u,int v,Ink c,int n=1){
    int count=max(abs(x-u),abs(y-v));
    for(int i=0;i<=count;i++){
        float f=i/(float)max(count,1);
        int a=lround(x+f*(u-x))-n/2,b=lround(y+f*(v-y))-n/2;
        box(a,b,a+n-1,b+n-1,c);
    }
}
void line(Ink c,Points p,int n=1){
    for(auto i=p.begin();i+3<p.end();i+=2)ln(i[0],i[1],i[2],i[3],c,n);
}
void poly(Ink c,Points p){
    int l=S,t=S,r=0,b=0;
    for(auto i=p.begin();i<p.end();i+=2){l=min(l,i[0]);t=min(t,i[1]);r=max(r,i[0]);b=max(b,i[1]);}
    for(int y=t;y<=b;y++)for(int x=l;x<=r;x++){
        bool inside=false;
        auto j=p.end()-2;
        for(auto i=p.begin();i<p.end();j=i,i+=2)
            if((i[1]>y)!=(j[1]>y)&&x<(float)(j[0]-i[0])*(y-i[1])/(j[1]-i[1])+i[0])inside=!inside;
        if(inside)px(x,y,c);
    }
    line(c,p);
    ln(p.end()[-2],p.end()[-1],p.begin()[0],p.begin()[1],c);
}
void oval(int x,int y,int rx,int ry,Ink c){
    for(int i=-ry;i<=ry;i++)for(int j=-rx;j<=rx;j++)
        if(float(i*i)/(ry*ry)+float(j*j)/(rx*rx)<1.015)px(x+j,y+i,c);
}
void gem(int x,int y,int s,Ink c,Ink h){
    poly(k,{x,y-s-1,x+s+1,y,x,y+s+1,x-s-1,y});
    poly(c,{x,y-s,x+s,y,x,y+s,x-s,y});
    line(h,{x-s+1,y,x,y-s+1,x+1,y-1});
    px(x,y,snow);
}
void sparkle(int x,int y,int size,Ink c){
    ln(x,y-size-1,x,y+size+1,c);ln(x-size,y,x+size,y,c);px(x,y,snow);
}
void chain(int x,int y,int n){
    for(int i=0;i<n;i++,y+=4){
        box(x-1,y,x+1,y+3,bronze);box(x,y+1,x,y+2,k);
        px(x-1,y+1,gold);px(x,y,shine);
    }
}
void flameAt(int x,int y,int s,Ink c, Ink h, Ink l){
    poly(c,{x-s,y-4,x-s+2,y-2*s,x-2,y-s,x+1,y-3*s,x+s,y-2,x+s-2,y,x-s+2,y});
    poly(h,{x-s+1,y-3,x-1,y-2*s+3,x,y-s,x+2,y-2*s,x+s-2,y-2,x,y+1});
    ln(x,y,x+1,y-s,l,2);
    px(x-3,y-2*s-3,h);px(x+3,y-2*s-1,c);
}
void blade(int x,int y,int u,int v,int width,Ink edge=ivory,Ink core=steel){
    float len=hypot(u-x,v-y);int a=lround((v-y)*width/len),b=lround((x-u)*width/len);
    int q=x+(u-x)*4/5,r=y+(v-y)*4/5;
    poly(k,{x-a,y-b,q-a,r-b,u,v,q+a,r+b,x+a,y+b});
    poly(core,{x-a,y-b,q-a,r-b,u,v,x,y});
    poly(edge,{x+a,y+b,q+a,r+b,u,v,x,y});
    ln(x,y,u,v,bright);
    ln(x-2*a,y-2*b,x+2*a,y+2*b,k,3);
    ln(x-2*a,y-2*b,x+2*a,y+2*b,gold);
    gem(x,y,2,bronze,shine);
}
void hood(int x,int y,Palette p){
    poly(p.shadow,{x-10,y+11,x-7,y-5,x+1,y-12,x+7,y-6,x+10,y+10,x+2,y+7});
    poly(p.base,{x-10,y+10,x-6,y-6,x+1,y-12,x+8,y-4,x,y-6,x-6,y+7});
    poly(k,{x-6,y+4,x-2,y-5,x+3,y-7,x+6,y-3,x+7,y+6,x+2,y+8});
    line(p.high,{x-8,y+4,x-5,y-6,x+1,y-12,x+5,y-8});
    line(gold,{x-5,y+3,x-2,y-5,x+3,y-7,x+7,y-2});
    ln(x-2,y-1,x,y,p.hot);ln(x+3,y,x+5,y-1,p.hot);
}
void knight(int id){
    Palette c=colors[id%8]; int heavy=id==2||id==5||id==7;
    int x=29;
    // Frayed mantle, receding leg and boot.
    poly(c.shadow,{23,21,13,28,4,47,13,43,4,56,20,49,15,55,32,47,38,28});
    poly(c.base,{24,22,14,27,5,44,18,34,10,48,21,41,19,51,29,40});
    line(c.high,{5,44,14,27,25,21});line(c.high,{12,45,21,34,20,40});
    line(c.high,{16,51,22,47,23,45});
    line(k,{24,36,22,45,15,55,21,56},8);
    line(iron,{25,39,21,46,16,54,20,55},5);
    line(bright,{17,49,15,54,16,54});ln(16,50,22,51,steel);
    poly(steel,{31,38,38,39,42,45,42,54,47,57,36,57,33,47,28,44});
    box(34,49,42,51,deep);ln(34,49,42,48,gold);ln(41,50,41,54,bright);
    poly(deep,{36,55,41,54,48,57,37,58});ln(40,54,46,56,ivory);
    gem(39,45,3,iron,bright);
    // Layered plate armor and tabard.
    poly(deep,{16,25,26,19,37,21,42,27,37,34,38,39,19,40,23,33});
    poly(steel,{21,24,33,20,39,24,37,31,30,34,21,31});
    poly(iron,{23,24,34,23,31,32,24,29});
    line(bright,{30,34,37,30,38,26});
    for(int j=0;j<3;j++){
        line(k,{21,31+2*j,30,34+2*j,37,31+2*j});
        line(j==2?gold:steel,{21,32+2*j,30,35+2*j,37,32+2*j});
    }
    poly(c.shadow,{23,39,34,39,32,48,29,45,24,53,26,45,21,48});
    poly(c.base,{28,39,32,39,29,45,24,51});
    line(gold,{21,38,30,40,37,38});gem(30,39,2,c.base,c.hot);
    // Visor, crest and helmet.
    if(id==0||id==1||id==3||id==6){
        poly(c.shadow,{31,11,25,6,18,5,9,11,3,11,10,16,21,10,27,13});
        poly(c.base,{30,10,23,4,16,5,9,10,4,11,11,13,22,8});
        line(c.high,{8,11,17,5,22,5,28,9});
    }
    if(id==4)hood(29,16,c);
    else{
        poly(k,{21,17,22,11,28,6,35,9,39,17,37,23,33,27,25,24});
        poly(iron,{21,17,22,11,28,7,35,10,37,15,26,20,23,21});
        poly(steel,{26,13,30,8,34,10,37,14,33,16});
        line(shine,{29,8,34,10,37,14});line(bright,{22,14,23,11,27,8});
        line(gold,{23,14,31,17,38,15});
        line(c.hot,{29,17,32,18,37,17});line(c.high,{28,18,31,19,35,18});
        poly(iron,{26,19,32,21,37,19,36,23,33,26,28,23});
        for(int j=0;j<3;j++)ln(29+3*j,21,29+3*j,j==1?24:22,k);
        ln(36,19,36,22,ivory);
        if(id==0||id==3||id==7){line(gold,{30,7,32,12,32,16});gem(32,14,1,c.high,snow);}
        if(id==5||id==2||id==6){
            poly(bronze,{26,15,18,12,15,3,20,8,26,10});
            line(shine,{15,3,19,9,25,11});
            poly(bright,{35,11,41,4,39,13,36,15});
            ln(36,11,40,6,shine);
        }
    }
    // Shoulder guards.
    poly(k,{26,31,12,30,12,22,17,18,24,20,28,27});
    poly(iron,{13,29,13,23,17,19,24,21,27,28,24,30});
    poly(steel,{13,24,18,19,24,21,25,24,19,23});
    line(bright,{13,23,18,19,24,21});
    line(gold,{13,27,22,29,26,27});
    gem(19,25,2,c.high,c.hot);
    if(heavy){poly(bright,{11,24,8,14,16,21});poly(gold,{14,21,15,12,19,19});}
    line(k,{18,31,21,36,33,32},7);line(steel,{18,30,21,36,33,32},5);
    line(bright,{20,35,25,32,31,31});ln(25,33,26,37,gold);
    line(deep,{37,28,41,32,47,29},6);line(steel,{37,27,41,31,46,28},4);
    switch(id){
        case 0:case 1:
            ln(27,38,39,30,k,3);ln(27,38,39,30,bronze);
            blade(37,30,id==0?60:53,id==0?8:3,3);
            line(c.high,{34,32,39,34,40,39});
            break;
        case 2:
            for(int t=0;t<2;t++){
                int a=31+t*16,b=34-t*8;
                oval(a,b,8,7,k);oval(a,b,7,6,bronze);oval(a,b,5,5,iron);
                for(int j=-1;j<2;j++){box(a+1,b+3*j-1,a+7,b+3*j,steel);ln(a+3,b+3*j-1,a+7,b+3*j-1,gold);px(a+7,b+3*j,shine);}
                gem(a-2,b,3,c.high,c.hot);
            } break;
        case 3:
            ln(6,47,54,24,k,4);ln(6,47,54,24,bronze,2);ln(6,46,54,23,gold);
            blade(47,27,62,19,3);
            poly(c.base,{45,26,44,39,39,34,35,41,38,29});ln(42,28,44,36,c.high);
            break;
        case 4:
            blade(46,27,54,6,2);blade(29,38,53,51,2);
            break;
        case 5:
            ln(25,45,48,19,k,6);ln(25,45,48,19,bronze,3);ln(24,45,47,18,gold);
            poly(k,{32,12,41,3,60,20,51,31,48,30,34,17});
            poly(iron,{33,12,41,4,59,20,51,29,35,16});
            poly(steel,{33,12,41,4,58,19,53,24});
            line(bright,{33,12,41,4,58,19});line(gold,{53,15,45,24,50,28,59,20},2);
            line(gold,{44,7,37,15});gem(45,15,3,c.base,c.hot);break;
        case 6:
            ln(28,37,40,31,k,4);ln(28,37,40,31,gold);
            line(steel,{39,31,51,21,59,8,60,5,58,15,53,23,40,34},2);
            line(snow,{41,34,53,23,58,15,60,6});ln(37,29,42,36,gold,2);
            break;
        case 7:
            poly(k,{29,26,43,19,55,25,52,44,42,53,31,44});
            poly(bronze,{30,26,43,20,54,25,51,43,42,52,32,43});
            poly(c.shadow,{32,27,43,22,52,26,49,42,42,49,34,42});
            poly(c.base,{43,22,52,26,49,42,42,49});line(shine,{30,26,43,20,54,25});
            ln(42,24,42,47,gold,2);ln(35,32,50,32,gold,2);
            gem(42,32,5,bronze,shine);gem(42,32,2,c.high,c.hot);break;
    }
    // Each rival wears a distinct crest. Keep eyes and silhouettes readable
    // even at half-size on the route board.
    switch(id){
        case 1:
            poly(pool,{18,4,29,8,31,13,22,13});
            line(sky,{16,4,26,10,24,5,31,11});ln(20,10,25,14,ice);
            ln(27,21,31,25,aqua);
            break;
        case 2:
            poly(iron,{17,5,25,11,32,16,22,16});
            line(gold,{15,2,17,9,25,15},2);
            line(shine,{15,2,21,9,24,12});
            poly(steel,{23,9,27,2,30,10});ln(27,2,29,9,gold);
            chain(12,27,3);
            break;
        case 3:
            poly(bronze,{16,5,28,12,31,16,20,14});line(shine,{14,3,18,9,27,14});
            ln(16,11,25,16,bright);poly(gold,{33,18,41,18,35,23});ln(36,19,40,18,shine);
            break;
        case 4:
            line(steel,{26,20,30,23,35,20});ln(27,21,31,20,c.base);ln(30,20,34,21,c.high);
            ln(18,21,24,23,c.high);
            break;
        case 5:
            box(24,11,36,15,iron);box(26,12,37,14,bronze);
            for(int i=0;i<3;i++)ln(28+3*i,10,28+3*i,14,gold);
            ln(26,16,36,16,ash);ln(29,17,34,17,shine);ln(35,21,35,24,ash);chain(13,24,4);
            break;
        case 6:
            poly(night,{13,13,26,3,43,13,36,15,21,15});
            poly(bronze,{14,12,26,4,42,12});
            line(shine,{14,12,26,4,42,12});
            for(int x=18;x<=38;x+=4)ln((x+26)/2,8,x,12,oak);
            ln(14,13,42,13,gold);line(c.high,{32,13,33,17,38,22});
            line(ash,{16,13,11,14,8,19,3,20});ln(27,22,33,25,lilac);
            break;
        case 7:
            poly(bronze,{23,11,24,4,28,8,30,2,33,8,36,4,36,13});
            line(shine,{24,4,28,8,30,2,33,8,36,4});ln(23,11,36,13,gold);
            box(29,20,35,22,steel);ln(32,20,32,25,gold);
            break;
    }
}
void lantern(int x,int y,int w,Ink c,Ink h,Ink l){
    oval(x,y-w-2,w/2,w/2+1,bronze);oval(x,y-w-2,w/2-1,w/2,k);
    box(x-w,y-w,x+w,y+w,k);
    box(x-w+2,y-w+1,x+w-2,y+w-1,c);
    oval(x,y,w-2,w,h);
    poly(l,{x,y-w+1,x+w-3,y,x,y+w-1,x-w+3,y});
    ln(x,y-w/2,x,y+w/2,snow);
    for(int t:{1,-1}){
        int yy=y+t*w;
        poly(bronze,{x-w-1,yy,x+w+1,yy,x+w/2,yy+t*w/2,x-w/2,yy+t*w/2});
        ln(x-w-1,yy,x+w+1,yy,gold);
        ln(x+w-1,yy,x+w-1,y,bronze);
        ln(x-w,yy,x-w,y,shine);
    }
}
void monk(int id){
    Palette p=id==8?colors[1]:id==9?colors[3]:id==10?Palette{pool,aqua,sky,ice}:colors[0];
    poly(p.shadow,{25,19,13,28,6,51,15,45,11,58,24,52,32,59,41,54,48,56,40,30,34,20});
    poly(p.base,{23,21,16,32,13,49,23,37,21,53,29,46,33,26});
    poly(deep,{30,21,30,45,26,54,39,49,44,54,38,28});
    line(p.high,{7,47,13,28,22,21});line(p.high,{16,47,19,34,24,28});
    line(gold,{16,26,28,34,40,25});gem(28,33,3,p.high,p.hot);
    line(bronze,{25,36,18,50,17,52});ln(33,36,36,52,bronze);
    hood(28,16,p);
    line(iron,{16,30,20,37,28,36},5);
    ln(17,36,27,34,bright);line(steel,{39,26,44,32,48,31},4);
    if(id==8){
        ln(6,54,52,14,k,5);ln(6,54,52,14,bronze,3);ln(5,53,51,13,gold);
        poly(oak,{6,60,2,53,16,42,20,47});line(bronze,{4,52,15,44,18,45});
        chain(52,15,3);lantern(52,33,5,pool,aqua,ice);
    }
    if(id==9){
        line(bronze,{49,56,49,21},4);line(shine,{48,56,48,19});
        oval(49,15,10,10,gold);oval(49,15,8,8,night);oval(49,15,6,6,k);
        gem(49,15,4,violet,lilac);chain(58,15,3);chain(40,15,2);
        ln(23,36,10,19,ivory,2);sparkle(10,19,2,lilac);
        poly(gold,{18,15,17,5,22,10,25,2,29,10,35,4,34,14,27,11});
        line(shine,{17,5,22,10,25,2,29,10,35,4});
    }
    if(id==10){
        line(sky,{7,47,13,30,20,30},2);line(ice,{7,47,14,31});
        poly(pool,{20,36,24,49,16,58,31,55,43,48,37,33});
        line(sky,{8,58,24,55,35,46,35,39},2);line(ice,{9,58,19,57,29,51});
        line(ice,{20,22,24,11,30,7});line(sky,{35,25,41,31,51,28,55,16},3);
        for(int j=0;j<3;j++)ln(53,24,56+j*3,18+j,ice);
        sparkle(13,17,2,ice);sparkle(50,46,2,sky);
    }
    if(id==13){
        box(17,29,37,38,oak);ln(17,29,37,31,gold);ln(17,38,37,38,bronze);box(25,29,28,38,gold);
        line(iron,{13,27,20,36,30,33},6);line(steel,{13,26,20,35,30,32},3);
        ln(17,21,25,24,ash,2);line(blood,{20,21,6,28,4,39,9,31,21,28},3);
        box(27,33,33,36,bronze);ln(41,32,46,29,bright,3);
        lantern(48,37,6,bronze,flame,shine);
    }
}
void coin(int x,int y,int s){
    oval(x,y,s,s,oak);oval(x,y-1,s,s,gold);oval(x,y-1,s-2,s-2,bronze);
    line(shine,{x-s,y-1,x-3,y-s+1,x+1,y-s-1,x+3,y-s+1});
    gem(x,y-1,s/2,bronze,shine);
}
void prop(int id){
    if(id==8||id==9||id==10||id==13){monk(id);return;}
    if(id==11||id==19){
        if(id==11){
            oval(29,22,19,19,gold);oval(29,22,17,17,k);
            for(int i=0;i<9;i++){
                int x=29+round(cos(i*M_PI/8)*18),y=22-round(sin(i*M_PI/8)*18);
                gem(x,y,2,blood,shine);
            }
            chain(11,23,6);chain(47,23,7);
            knight(7);
            poly(bronze,{20,15,17,4,25,10,29,1,33,10,39,4,37,15});
            line(shine,{17,4,25,10,29,1,33,10,39,4});gem(29,11,3,blood,ash);
            poly(dry,{32,27,43,22,52,26,49,42,42,49,34,42});
            poly(blood,{43,22,52,26,49,42,42,49});
            oval(42,30,5,5,k);box(40,32,44,39,k);box(41,39,47,42,k);
            line(gold,{38,28,40,25,44,25,46,28});ln(40,34,40,40,gold);
            ln(56,57,56,12,gold,3);
            poly(steel,{41,10,58,9,60,14,54,19,49,19,41,13});
            line(shine,{41,10,60,10,59,14});gem(55,14,3,blood,shine);
        }else{
            knight(3);
            box(24,14,37,18,k);ln(32,16,36,15,ice);ln(22,14,31,15,gold);
            poly(steel,{17,9,20,1,32,9,37,12,30,13});line(shine,{20,1,32,9,37,12});
            gem(30,13,2,sky,ice);
        }
        return;
    }
    switch(id){
    case 12:
        oval(31,48,6,7,bronze);oval(31,49,4,5,gold);
        oval(31,14,7,9,gold);oval(31,13,4,6,k);
        poly(bronze,{8,46,15,37,17,24,22,17,31,13,41,18,46,24,48,37,55,46});
        poly(gold,{11,44,18,37,19,24,25,17,31,16,29,38,26,45});
        poly(oak,{32,17,39,22,42,37,46,41,38,39});
        line(shine,{14,43,20,35,21,24,26,19,30,18},2);
        line(gold,{47,37,53,43},2);
        box(9,43,54,48,bronze);box(9,44,54,45,shine);
        line(k,{17,31,32,33,45,31});gem(32,33,5,blood,ash);
        line(gold,{4,21,2,29,4,34});line(shine,{10,22,8,30});line(shine,{54,21,56,30});line(gold,{59,21,61,29,59,34});
        break;
    case 14:
        poly(deep,{9,56,9,20,31,3,54,20,54,56});poly(k,{17,53,17,25,32,10,46,25,46,53});
        for(int j=0;j<6;j++){
            box(9,20+6*j,16,24+6*j,iron);box(47,20+6*j,54,24+6*j,iron);
            box(9,20+6*j,16,20+6*j,bright);box(47,20+6*j,54,20+6*j,bright);
        }
        line(steel,{6,22,31,3,57,22},5);line(bright,{6,20,31,1,57,20});
        for(int x=20;x<=44;x+=6){
            int h=13+abs(x-32);
            ln(x,h,x,42,bronze,3);ln(x-1,h,x-1,42,gold);
            poly(iron,{x-2,40,x+2,40,x,49});ln(x-1,41,x,47,bright);
        }
        ln(17,30,47,30,iron,4);ln(17,29,47,29,bright);
        box(6,54,57,57,iron);ln(6,54,57,54,bright);
        gem(31,10,5,blood,ash);break;
    case 15:
        oval(32,31,21,26,bronze);oval(32,31,19,24,gold);oval(32,31,17,22,night);
        oval(32,31,15,20,violet);
        poly(lilac,{18,26,24,16,32,12,37,14,18,35});ln(18,33,35,14,ivory,2);
        ln(22,42,44,20,lilac,3);ln(24,46,45,25,ivory);
        line(night,{40,13,34,25,39,29,32,33,30,49},2);
        for(int i:{-1,1}){gem(32,31+24*i,5,violet,lilac);gem(32+19*i,31,4,violet,lilac);}
        sparkle(23,22,3,snow);break;
    case 16:
        poly(iron,{8,55,8,14,27,5,43,14,43,55});
        poly(pool,{13,51,13,16,27,9,38,16,38,51});
        poly(aqua,{16,51,16,18,27,11,35,18,35,51});
        line(ice,{16,50,16,18,27,11,35,18},2);
        poly(k,{21,27,41,27,41,17,61,32,41,47,41,37,21,37});
        poly(shine,{23,29,43,29,43,21,58,32,43,43,43,35,23,35});
        ln(23,29,43,29,snow);box(5,52,45,56,steel);ln(5,52,45,52,bright);
        break;
    case 17:
        lantern(32,32,16,oak,flame,shine);sparkle(8,24,3,gold);sparkle(55,38,2,shine);
        line(shine,{24,13,25,7,32,4,38,9});gem(32,54,4,blood,ash);break;
    case 18:
        poly(dry,{16,39,12,59,22,54,28,61,31,42});poly(blood,{37,42,42,61,48,54,54,56,47,37});
        oval(32,28,23,22,bronze);oval(32,28,22,21,blood);oval(32,28,18,17,ash);oval(32,28,16,15,dry);
        gem(32,28,13,blood,gold);gem(32,28,8,dry,shine);
        line(k,{39,4,28,18,36,24,25,32,31,38,22,53},4);
        line(shine,{36,5,26,18,33,24,22,32,28,38,20,49});
        line(gold,{43,42,49,36,50,32});gem(50,10,3,blood,ash);gem(11,48,3,blood,ash);break;
    case 20:
        box(8,24,55,53,oak);box(8,26,55,36,bronze);box(10,39,53,51,bronze);
        poly(oak,{7,31,7,19,14,12,48,12,56,19,56,31});
        box(10,19,53,27,bronze);box(12,15,51,17,gold);
        for(int y:{20,25,40,45})ln(11,y,52,y,oak);
        for(int x:{12,46}){box(x,14,x+4,52,gold);ln(x,15,x,51,shine);for(int y:{22,38,47})px(x+2,y,k);}
        box(7,29,56,32,shine);box(25,28,38,41,gold);box(26,30,37,40,bronze);oval(31,34,3,3,k);ln(31,35,31,39,k,3);
        sparkle(11,14,3,snow);break;
    case 21:
        for(int j=0;j<5;j++){
            oval(24,43-5*j,16,7,bronze);oval(24,41-5*j,16,6,gold);ln(17,47-5*j,24,47-5*j,shine);
        }
        oval(24,20,13,4,bronze);coin(42,38,13);sparkle(40,11,4,shine);sparkle(10,25,2,snow);break;
    case 22:
        box(4,46,59,54,iron);ln(5,47,57,47,bright);ln(5,54,57,54,so);
        for(int x=12;x<=52;x+=10){
            int h=8+abs(32-x)/2;
            poly(iron,{x-5,45,x,h,x+5,45});poly(bright,{x-5,45,x,h,x,44});
            ln(x-4,43,x,h,ivory);ln(x,h,x+1,h+12,blood,2);
            ln(x+2,h+11,x+2,h+15,dry);px(x+2,h+18,ash);
            gem(x,50,2,steel,bright);
        }break;
    case 23:
        for(int x=12;x<=52;x+=10)oval(x,50-abs(x-32)/5,6,4,iron);
        ln(14,54,49,43,oak,8);ln(14,51,49,40,bronze);ln(14,43,49,54,oak,8);ln(14,40,49,51,bronze);
        for(int x:{14,49}){oval(x,54,5,4,bronze);oval(x,54,3,2,gold);}
        flameAt(21,43,8,blood,ash,flame);flameAt(43,43,9,blood,ash,flame);flameAt(31,43,12,ash,flame,shine);
        flameAt(31,44,6,flame,shine,snow);sparkle(16,14,1,flame);sparkle(43,12,1,shine);break;
    }
}
int main(){@autoreleasepool{
for(int i=0;i<24;i++){
    memset(A,0,sizeof A);
    if(i<8)knight(i);else prop(i);
    // Add a one-pixel silhouette, face the adversaries left and double the pixels.
    for(int y=0;y<S;y++)for(int x=0;x<S;x++){
        Ink c=A[y][x];
        if(!c)for(int u=max(0,x-1);u<=min(S-1,x+1);u++)for(int v=max(0,y-1);v<=min(S-1,y+1);v++)if(A[v][u])c=k;
        int xx=(i%8)*S+(((i>0&&i<=11)||i==19)?63-x:x),yy=i/8*S+y;
        for(int dx=0;dx<2;dx++)for(int dy=0;dy<2;dy++)
            atlas[(yy*2+dy)*2*W+xx*2+dx]=c?c|0xff000000:0;
    }
}
auto cs=CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
auto ctx=CGBitmapContextCreate(atlas,2*W,2*H,8,W*8,cs,kCGBitmapByteOrder32Little|kCGImageAlphaPremultipliedFirst);
auto img=CGBitmapContextCreateImage(ctx);
auto url=[NSURL fileURLWithPath:@"Tokens.png"];
auto dst=CGImageDestinationCreateWithURL((__bridge CFURLRef)url,CFSTR("public.png"),1,nullptr);
CGImageDestinationAddImage(dst,img,nullptr);if(!CGImageDestinationFinalize(dst))abort();
CFRelease(dst);CGImageRelease(img);CGContextRelease(ctx);CGColorSpaceRelease(cs);
}}
