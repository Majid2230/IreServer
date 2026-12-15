// Bake the two stages of wear used by BossArt without any runtime noise generation.
// c++ -O3 -std=c++17 tools/encounter_skins.cpp -lz -o bake && ./bake expansion
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <string>
#include <vector>
#include <zlib.h>
using namespace std;
using Byte=unsigned char;
using Buffer=vector<Byte>;
struct Color {
    double r,g,b;
    Color(int c):r((c>>16)&255),g((c>>8)&255),b(c&255){}
    Color(double r,double g,double b):r(r),g(g),b(b){}
    Color operator*(double x)const{return {r*x,g*x,b*x};}
    Color operator+(Color c)const{return {r+c.r,g+c.g,b+c.b};}
};
static double sat(double x){return clamp(x,0.,1.);}
static double ramp(double x){x=sat(x);return x*x*(3.-2.*x);}
static Color mix(Color a,Color b,double t){return a*(1.-sat(t))+b*sat(t);}
static double rand2(int x,int y){
    uint32_t h=unsigned(x)*0x9e3779b9u+unsigned(y)*0xde951f25u;
    h=(h^(h>>16))*0x7feb352dU;h=(h^(h>>15))*0x846ca68bU;
    return double(h^(h>>16))/4294967296.;
}
static double noise(double x,double y) {
    int i=floor(x),j=floor(y);
    double u=ramp(x-i),v=ramp(y-j);
    return (1-v)*((1-u)*rand2(i,j)+u*rand2(i+1,j))+v*((1-u)*rand2(i,j+1)+u*rand2(i+1,j+1));
}
static double layers(double x,double y){
    return .47*noise(x,y)+.28*noise(2.1*x+8,2.1*y)+.16*noise(4*x,4*y)+.09*noise(9*x,9*y);
}
// Blackened iron and sea salt, charred copper, tarnished reliquary silver.
// Rare bright pixels are reserved for eyes, cracks, chipped edges and wet tissue.
const int pigments[3][16]={
    {0x151b20,0x213541,0x50697a,0x9eb3bb,0xb4874e,0x51bea5,0xedce82,0x26464c,
     0x84121a,0x935046,0xc3b997,0x687b44,0x674336,0x9b5538,0x245659,0x478d82},
    {0x1c171a,0x2c2931,0x64574b,0xc6a876,0xb97136,0xe34c1f,0xffb348,0x681f26,
     0x991719,0xb66953,0xd5b88d,0x815649,0x5c3727,0x874321,0x273d46,0x66899b},
    {0x121321,0x2f2a3f,0x525376,0xb5b5ce,0xb99451,0x749adc,0xfeca62,0x50263c,
     0x8b1419,0xa46058,0xc8b696,0x766474,0x4a3332,0x87402a,0x502953,0x986190}
};
static Color pixel(int house,int row,int ix,int iy,int value,bool hurt){
    double x=ix+117*row+533*house,y=iy+231*row+23*house;
    double grit=rand2(int(x),int(y)),fine=noise(x*.64,y*.64);
    double pit=layers(x*.19,y*.19),cloud=layers(x*.071,y*.071);
    double scale=layers((x+4*pit)*.10,(y+8*cloud)*.09);
    double light=value/7.;
    Color c=pigments[house][row];
    if(row==5||row==6) return c*(.82+.30*cloud+.1*light);
    bool hard=(row>=1&&row<=4)||row>=14;
    double base=.49+.76*light;
    double reflect=0.;
    if(hard){
        double flake=ramp(12*(.39-pit+.17*(fine-.5)));
        c=mix(c,house==0?0x37362b:house==1?0x592b16:0x322d42,flake*(.12+.61*scale));
        if(row>=14){
            // Cracked lacquer, salt verdigris, blued screw fittings and violet foil.
            double wax=sin((x+1.41*y+11*pit)*.44);
            double filigree=ramp((.11-fabs(wax))*11)*ramp((cloud-.42)*5);
            c=mix(c,0xc2b485,.55*filigree);
        }
        c=mix(c,0x21160f,ramp(18*(.315-pit)));
        double line=abs(sin(x*.31+y*.113+cloud*.8));
        double nick=ramp((.18-line)*7)*ramp((fine-.46)*4);
        c=c*(.64+.30*scale+.22*cloud+.18*fine+.24*(grit-.5)-.25*nick);
        reflect=(.04+.26*pow(light,5.))*(.30+1.1*pit)+.31*nick*ramp(10*(.43-scale));
    }else if(row==9 || row==11 || row==8){
        double strand=sin((x+13*cloud+y*.23)*1.35);
        double vein=ramp(18*(.105-abs(noise((x+4*pit)*.19,y*.055)-.55)));
        c=mix(c,row==11?0x333027:0x5e0c11,.56*vein);
        c=c*(.58+.50*cloud+.34*scale+.14*strand+.21*(fine-.5));
        reflect=.27*ramp((.25-abs(strand))*4)*scale;
    }else if(row==10){
        double pore=ramp(14*(.38-pit));
        c=mix(c,0x4e2d1c,pore*.63);
        c=c*(.61+.46*cloud+.24*fine+.13*noise(x*.67,y*.08));
    }else{
        double weave=((ix+iy)%2==0?.93:1.06)*(.88+.12*noise(x*.62,y*.095));
        c=c*(weave*(.42+.75*scale+.25*grit+.27*cloud));
        if(row==13)c=mix(c,0x302623,ramp((.48-cloud)*6));
    }
    // Long rivulets under wide, ragged patches. Both halves of the map
    // share every blemish. A wound extends the same patches and streaks.
    double drips=layers((x+cloud*2)*.42,y*.048);
    double clot=layers((x+3*pit)*.098+90,(y+3*cloud)*.091);
    double run=max(0.,drips-.55)*.81;
    double density=.72*clot+.16*scale+.12*fine+run;
    double cut=(hard?.755:row==7?.725:row==9?.593:.712)-(hurt?.108:0);
    if(row==8)cut=0;
    double wet=ramp((density-cut+.031)*18);
    double stain=ramp((density-cut+.108)*12);
    Color gore=mix(0x45070b,0xb21f19,sat(.18+.83*scale+.38*(fine-.5)));
    gore=gore*(.63+.30*grit+.42*cloud);
    c=mix(c,c*.44+Color(0x3d0b07)*.68,stain*.84);
    c=mix(c,gore,wet);
    double shine=ramp((drips+.22*grit-.785)*15);
    reflect=reflect*(1.-wet)+wet*(.28*shine+.08*ramp((clot-.6)*7));
    return c*base+Color(house==1?0xffe6c6:0xe5e3f6)*(reflect*(.32+.68*light));
}
static void append32(Buffer &v,uint32_t n){
    for(int s=24;s>=0;s-=8)v.push_back(n>>s);
}
static void chunk(Buffer &v,const string &name,const Buffer &data){
    append32(v,uint32_t(data.size()));
    auto i=v.size();v.insert(v.end(),name.begin(),name.end());v.insert(v.end(),data.begin(),data.end());
    append32(v,crc32(0,v.data()+i,uint32_t(v.size()-i)));
}
int main(int argc,char **argv){
    if(argc!=2)return 2;
    constexpr int dim=1024;
    for(int house=0;house<3;house++){
        Buffer rows;rows.reserve(dim*(dim*3+1));
        for(int y=dim-1;y>=0;y--){
            rows.push_back(0);
            for(int x=0;x<dim;x++){
                auto c=pixel(house,y/64,x%64,y%64,(x/64)%8,x>=dim/2);
                for(double v:{c.r,c.g,c.b})rows.push_back(Byte(clamp(round(v),0.,255.)));
            }
        }
        uLongf size=compressBound(rows.size());Buffer idat(size);
        if(compress2(idat.data(),&size,rows.data(),rows.size(),6)!=Z_OK)return 3;
        idat.resize(size);
        Buffer png={137,80,78,71,13,10,26,10},meta;
        append32(meta,dim);append32(meta,dim);meta.insert(meta.end(),{8,2,0,0,0});
        chunk(png,"IHDR",meta);chunk(png,"IDAT",idat);chunk(png,"IEND",{});
        ofstream out(string(argv[1])+"/Hide"+to_string(house)+".png",ios::binary);
        if(!out.write((const char*)png.data(),png.size()))return 4;
    }
}
