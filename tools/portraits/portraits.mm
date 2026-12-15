// Offline atlas renderer. See render.sh for inputs and reproducible commands.
#import <Foundation/Foundation.h>
#import <CoreGraphics/CoreGraphics.h>
#import <ImageIO/ImageIO.h>
#include <simd/simd.h>
#include <vector>
#include <algorithm>
#include <cmath>
#include <cstdio>
using namespace std;
using V=simd_float3;
using M=simd_float3x3;
#ifndef CELL
#define CELL 256
#endif
constexpr int W=CELL*6,H=CELL*5,SS=3,X=CELL*SS,Y=X;
constexpr float kPi=M_PI;
V v(float x,float y,float z){return V{x,y,z};}
V C(int x){return v(x>>16&255,x>>8&255,x&255);}
float sat(float x){return fminf(1.f,fmaxf(0.f,x));}
float sq(float x){return x*x;}
V norm(V x){return simd_normalize(x);}
float dot(V x,V y){return simd_dot(x,y);}
V cross(V x,V y){return simd_cross(x,y);}
uint32_t rgb(V c){return (255u<<24)|((uint32_t)fminf(c.x,255)<<16)|((uint32_t)fminf(c.y,255)<<8)|(uint32_t)fminf(c.z,255);}
float rnd(int x,int y=0){uint32_t h=(((uint32_t)x*374761393u+(uint32_t)y*668265263u)^723764u);h=(h^(h>>13))*1274126177u;return ((h^(h>>16))&65535u)/65536.f;}
M Rx(float t){float c=cosf(t),s=sinf(t);return simd_matrix(v(1,0,0),v(0,c,s),v(0,-s,c));}
M Ry(float t){float c=cosf(t),s=sinf(t);return simd_matrix(v(c,0,-s),v(0,1,0),v(s,0,c));}
M Rz(float t){float c=cosf(t),s=sinf(t);return simd_matrix(v(c,s,0),v(-s,c,0),v(0,0,1));}
struct Vertex {float x,y,z,u,t;V p(){return v(x,y,z);}};
struct Node {int id,parent;V origin;float size;vector<Vertex> points;};
struct Skin {
    static constexpr int N=1024;
    uint32_t px[N*N];
    void load(int id) {
        auto file=[NSString stringWithFormat:@"Hide%d.png",id];
        auto url=[NSURL fileURLWithPath:file];
        auto src=CGImageSourceCreateWithURL((__bridge CFURLRef)url,nullptr);
        if(!src) abort();
        CGImageRef image=CGImageSourceCreateImageAtIndex(src,0,nullptr);
        if(!image||CGImageGetWidth(image)!=N||CGImageGetHeight(image)!=N)abort();
        auto cs=CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
        auto ctx=CGBitmapContextCreate(px,N,N,8,N*4,cs,kCGBitmapByteOrder32Little|kCGImageAlphaPremultipliedFirst);
        CGContextDrawImage(ctx,CGRectMake(0,0,N,N),image);
        CGContextRelease(ctx);CGColorSpaceRelease(cs);CGImageRelease(image);CFRelease(src);
    }
    V sample(float u,float t)const {
        float fx=N*u-.5f,fy=N*(1.f-t)-.5f;
        int x=clamp(int(fx),0,N-2),y=clamp(int(fy),0,N-2);
        const auto*p=px+y*N+x;
        float a=fx-x,b=fy-y;
        return (C(p[0])*(1.f-a)+C(p[1])*a)*(1.f-b)+(C(p[N])*(1.f-a)+C(p[N+1])*a)*b;
    }
};
Skin skins[3];
struct Model {int house;vector<Node> nodes;float poses[300][32][6];};
Model scene[31];
void readData(){
    FILE*f=fopen("triangles.bin","rb");
    if(!f)abort();
    auto i=[&](){int x;if(fread(&x,4,1,f)!=1)abort();return x;};
    auto fl=[&](){float x;if(fread(&x,4,1,f)!=1)abort();return x;};
    for(auto &m:scene){
        m.house=i(); if(m.house<0||m.house>2)abort();
        while(1){
            int id=i();if(id<0)break;
            if(id>=32)abort();
            m.nodes.emplace_back();Node&n=m.nodes.back();n.id=id;n.parent=i();
            float x=fl(),y=fl(),z=fl();n.origin=v(x,y,z);n.size=fl();
            int count=i();
            if(count<0 || count>65535 || count%3!=0)abort();
            n.points.resize(count);
            if(count && fread(n.points.data(),sizeof(Vertex),count,f)!=count)abort();
        }
        if(fread(m.poses,sizeof(m.poses),1,f)!=1)abort();
    }
    if(fgetc(f)!=EOF)abort();fclose(f);
    // Keep the court a single selection while the two opponents are separate
    // models. Their disjoint skeletons occupy nodes 0..15 and 16..31.
    auto& court=scene[12]; auto& veil=scene[30];
    for(auto& n:court.nodes)if(n.id==0)n.origin.x-=.63f;
    for(auto& n:veil.nodes){
        if(n.id==16)n.origin.x+=.63f;
        court.nodes.emplace_back(std::move(n));
    }
    for(int f=0;f<300;f++)for(int j=16;j<32;j++)
        memcpy(court.poses[f][j],veil.poses[f][j],sizeof(court.poses[f][j]));
    for(int j=0;j<3;j++)skins[j].load(j);
}
V ivory=C(0xead9bb);
struct Img {vector<uint32_t> px;Img():px(W*H){}};
Img bg;
CGContextRef context(Img&img){
    auto cs=CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    auto ctx=CGBitmapContextCreate(img.px.data(),W,H,8,W*4,cs,kCGBitmapByteOrder32Little|kCGImageAlphaPremultipliedFirst);
    CGColorSpaceRelease(cs);return ctx;
}
void still(Img&img,int f){
    auto ctx=context(img);auto im=CGBitmapContextCreateImage(ctx);
    NSURL* loc=[NSURL fileURLWithPath:[NSString stringWithFormat:@"pose-%d.png",f]];
    auto dst=CGImageDestinationCreateWithURL((__bridge CFURLRef)loc,CFSTR("public.png"),1,NULL);
    CGImageDestinationAddImage(dst,im,NULL);if(!CGImageDestinationFinalize(dst))abort();
    CFRelease(dst);CGImageRelease(im);CGContextRelease(ctx);
}
// Reproduce Pose() with Unity’s local Y-X-Z Euler order and joint scales.
struct FrameState {
    M R[32];
    V p[32];
    FrameState(int j,int frame,float yaw,float tilt){
        auto&m=scene[j];
        M camera=simd_mul(Rx(tilt),Ry(yaw));
        for(auto&n:m.nodes){
            float* k=m.poses[frame][n.id];
            auto par=n.parent<0?camera:R[n.parent];
            auto center=n.parent<0?v(0,0,0):p[n.parent];
            M rot=simd_mul(Ry(k[1]*kPi/180),simd_mul(Rx(k[0]*kPi/180),Rz(k[2]*kPi/180)));
            R[n.id]=simd_mul(par,rot);for(auto& col:R[n.id].columns) col*=n.size;
            p[n.id]=center+simd_mul(par,n.origin+v(k[3],k[4],k[5]));
        }
    }
};
struct Pix {float z=-1e4f;uint32_t c=0; bool glow=false;};
struct Buff {vector<Pix> buf; Buff():buf(X*Y){}};
// Rasterize the actual UV-mapped Hide skins with metal, blood and frost highlights.
void drawtri(Buff&surf,V a,V b,V c,const Vertex*tri,const Skin&skin,float scale,V orig,V accent,bool frost){
    V U=b-a,L=c-a;V normal=cross(U,L);float len=simd_length(normal);if(len<.00001f)return;
    V n=normal/len;if(n.z<0)n=-n;
    int ink=(int)(tri[0].t*16.f);
    bool glow=ink==5||ink==6;
    bool metal=ink==2||ink==3||ink==4||ink==13;
    bool wet=ink==8||ink==9;
    V key=norm(v(-.5f,1.6f,.7f)),rim=norm(v(.88f,.5f,-.49f));
    float lit=sat(dot(n,key)),back=sat(dot(n,rim));
    float shine=powf(sat(dot(n,norm(key+v(0,0,1)))),metal?20:wet?27:9);
    float gloss=sq(sq(1-sat(n.z)));
    V highlight=ivory*((metal?.42f:wet?.42f:.075f)*shine)+accent*(.35f*sq(back)+gloss*.16f);
    float bright= .49f + 1.06f*lit+.16f*back;
    if(glow){highlight=ivory*.11f;bright=1.36f;}
    V litScale=bright*v(1,.98f,.95f);
    if(frost){
        litScale = bright*v(.34f,.84f,1.12f);
        highlight=highlight*v(.28f,.71f,1.44f)+v(5,55,102);
    }
    float uu=tri[0].u,tt=tri[0].t;
    float tu=tri[1].u-tri[0].u,tv=tri[2].u-tri[0].u;
    float yu=tri[1].t-tt,yv=tri[2].t-tt;
    V adjust=v(-scale,-scale,scale);
    a=orig+a*adjust;b=orig+b*adjust;c=orig+c*adjust;U=b-a;L=c-a;
    float det=U.x*L.y-U.y*L.x;if(fabsf(det)<.18f)return;
    int x0=max(0,(int)ceilf(min(a.x,min(b.x,c.x)))),x1=min(X-1,(int)floorf(max(a.x,max(b.x,c.x))));
    int y0=max(0,(int)ceilf(min(a.y,min(b.y,c.y)))),y1=min(Y-1,(int)floorf(max(a.y,max(b.y,c.y))));
    float du=L.y/det,dv=-U.y/det,vu=-L.x/det,vv=U.x/det;
    for(int y=y0;y<=y1;y++){
        float u=(x0-a.x)*du+(y-a.y)*vu,w=(x0-a.x)*dv+(y-a.y)*vv;
        for(int x=x0;x<=x1;x++,u+=du,w+=dv){
            if(u<-.0001f||w<-.0001f||u+w>1.0001f)continue;
            float depth=a.z+u*U.z+w*L.z;
            auto&px=surf.buf[y*X+x];
            if(depth<px.z)continue;
            V texel=skin.sample(uu+u*tu+w*tv,tt+u*yu+w*yv);
            px.z=depth;
            px.c=rgb(texel*litScale+highlight); px.glow=glow;
        }
    }
}
struct Shot { float yaw=16, pitch=7, zoom=1.f,dx=0,dy=0; int f=1; };
// Per-design portrait camera, pose frame and backlight.
Shot shots[30]={
 {8,3,1.77,.043,.196,1},{-21,8,1.6,-.049,.214,1},{0,21,1.23,0,-.128,1},
 {-29,-4,1.54,-.097,.075,1},{9,-4,1.37,-.054,.205,1},
 {18,4,1.68,.04,.211,1},{-15,8,1.47,-.059,.126,1},{-12,2,1.22,.018,.103,1},
 {20,3,1.79,.087,.28,1},{32,10,1.41,.239,.027,1},
 {-6,-4,1.9,0,.277,1},{-32,9,1.48,-.184,-.037,1},{0,2,1.36,-.041,.091,1},
 {-25,3,1.23,-.005,.043,1},{0,0,1.47,0,.165,96},
 {25,15,1.51,.181,.107,1},{-13,-2,1.56,-.048,.24,1},{-22,16,1.46,0,.009,1},
 {38,12,1.62,.281,.042,1},{-29,7,2.04,-.10,.257,1},{-20,6,2.0,-.04,.32,1},
 {10,-3,1.83,.023,.236,1},{-19,5,1.91,-.16,.121,96},{-28,9,1.58,-.177,.036,1},
 {16,1,1.94,.027,.27,1},{29,-6,1.67,.013,.30,1},{13,6,1.83,-.044,.114,96},
 {-26,-7,1.74,-.028,.256,1},{-18,8,1.61,-.223,-.116,96},{22,-9,2.04,.058,.259,1}};
int hues[]={
 0x8ddac8,0x90bfd1,0x84b2c5,0xb4dac6,0x9de8ec,
 0xe58a49,0xf48746,0xfece71,0xec725c,0xf48642,
 0xb0a3d8,0xa0c4df,0xe98a5a,0xc3b2da,0xffbb62,
 0xc5d6d1,0xff8c40,0xedca7b,
 0x9ecca5,0xaab2bf,0xd99c69,0xfcc579,0xb0be8c,0xba4541,
 0xb3a8ca,0xeab368,0xf67848,0x80dddb,0xb0acdf,0xffb874};
float noise(float x,float y){
    int ix=floor(x),iy=floor(y);
    x-=ix;y-=iy;x=x*x*(3-2*x);y=y*y*(3-2*y);
    return (rnd(ix,iy)*(1-x)+rnd(ix+1,iy)*x)*(1-y)+(rnd(ix,iy+1)*(1-x)+rnd(ix+1,iy+1)*x)*y;
}

void panel(Img&img, int j, int id, int view) {
    Shot shot=shots[id];
    if(view>0){shot.zoom=.93f;shot.dx=shot.dy=0;shot.pitch=6;}
    if(view==1){shot.yaw=-70;shot.f=40;}
    if(view==2){shot.yaw=-10;shot.f=96;}
    if(view==3){shot.yaw=0;shot.f=1;}
    auto&m=scene[id]; FrameState pose(id,shot.f,shot.yaw*kPi/180,shot.pitch*kPi/180);
    Buff surf;
    V low=v(100,100,100), high=-low;
    for(auto&n:m.nodes)for(auto&pt:n.points){
        V a=pose.p[n.id]+simd_mul(pose.R[n.id],pt.p());
        low=simd_min(a,low);high=simd_max(a,high);
    }
    V span=high-low,mid=(high+low)*.5f;
    float scale=shot.zoom*X/max(span.x,span.y);
    V orig=v(X*.5f,Y*.5f,0)+v(mid.x+shot.dx*max(span.x,span.y),mid.y+shot.dy*max(span.x,span.y),0)*scale;
    auto accent=C(hues[id]); int iSeed=7+id*73;
    for(auto&n:m.nodes){
        if(id==12&&(n.id==15||n.id==31))continue;
        auto pos=[&](Vertex&pt){return pose.p[n.id]+simd_mul(pose.R[n.id],pt.p());};
        for(int i=0;i<n.points.size();i+=3){
            auto*tri=&n.points[i];
            drawtri(surf,pos(tri[0]),pos(tri[1]),pos(tri[2]),tri,skins[m.house],scale,orig,accent,id==12&&n.id>=16);
        }
    }
    // Gather occlusion and light spill in a small spiral around each sample.
    constexpr int N=26;
    int us[N],vs[N];
    for(int t=0;t<N;t++){
        float a=t*2.39996f;
        float rad=1.78f+.108f*X*sq((t+1.f)/N);
        us[t]=lround(cosf(a)*rad);vs[t]=lround(sinf(a)*rad);
    }
    for(int y=0;y<CELL;y++)for(int x=0;x<CELL;x++){
        V sum=v(0,0,0);
        float u=(x+.5f)/CELL,vv=(y+.5f)/CELL;
        float r=sq(u-.5f)+sq(vv-.415f);
        float grain=noise(u*6+iSeed,vv*5)+.61f*noise(12*u+iSeed,15*vv)
              +.39f*noise(u*33,iSeed+29*vv)+.2f*noise(u*72,vv*83+iSeed)+.14f*noise(u*170,vv*182);
        float f=.1f+.59f*expf(-r*4)*(.1f+grain*.69f);
        V air=id==12?C(0x62c4ff)*(1-u)+accent*u:accent;
        V bg=air*f+ivory*.028f;
        for(int dy=0;dy<SS;dy++)for(int dx=0;dx<SS;dx++){
            int xx=x*SS+dx,yy=y*SS+dy;
            auto&px=surf.buf[yy*X+xx];
            V color=px.c?C(px.c):bg;
            int occl=0;V glow=v(0,0,0);
            for(int t=0;t<N;t++){
                int ix=xx+us[t],iy=yy+vs[t];
                if(ix<0||iy<0||ix>=X||iy>=X)continue;
                auto&other=surf.buf[iy*X+ix];
                float dz=other.z-px.z;
                occl+=dz>max(abs(us[t]),abs(vs[t]))*1.24f;
                if(other.glow)glow+=C(other.c);
            }
            color*=1.f-(px.c?.92f:.56f)*(occl/float(N));
            color+=glow*(.32f/N);
            sum+=color;
        }
        V color=sum/(SS*SS);
        float luma=dot(color,v(.3f,.55f,.15f));
        color=color*.69f+luma*v(.333f,.305f,.28f);
        color=(color-10)*1.07f;
        color*=1.f-.82f*sat((r-.086f)*2.53f);
        color+=v(10,7,6)+(rnd(x+iSeed,y)-.5f)*11.f;
        if(x<2||x>CELL-3||y<2||y>CELL-3)color*=.38f;
        img.px[(j/6*CELL+y)*W+j%6*CELL+x]=rgb(simd_max(v(0,0,0),color));
    }
    // Windblown salt, rising sparks and glints of ash trace the silhouettes.
    for(int k=0;k<88;k++){
        float x=rnd(k,iSeed+11)*CELL, y=rnd(k,iSeed+12)*CELL;
        float rr=sq(x/CELL-.5f)+sq(y/CELL-.50f);
        if(rr<.11f)continue;
        float f=rnd(k,iSeed+13);
        float a=(.27f+.67f*sat((rr-.128f)*11.f))*(.15f+.85f*rnd(k,iSeed+15));
        float slope=m.house==1?.33f:m.house==0?-.68f:.85f;
        float streak=1.05f+f*4.6f;
        float radius=CELL*(.0014f+.0022f*sq(f));
        V glitter=(m.house==1?C(0xff6d25):accent)*.74f+ivory*.36f;
        for(int iy=max(0,int(y-10));iy<=min(int(y+10),CELL-1);iy++)
          for(int ix=max(0,int(x-10));ix<=min(int(x+10),CELL-1);ix++){
              float h=iy-y;
              float d=(sq(h/streak)+sq(ix-x+h*slope))/sq(radius);
              auto&dst=img.px[(j/6*CELL+iy)*W+j%6*CELL+ix];
              dst=rgb(C(dst)+glitter*(a*(expf(-d)+.17f*expf(-.075f*d))));
          }
    }
}
int main(int argc,char**argv){@autoreleasepool{
    readData();
    // Preserve the original 18 cells and append the bounty board.
    int order[]={0,1,2,3,4,15,5,6,7,8,9,16,10,11,12,13,14,17,18,19,20,21,22,23,24,25,26,27,28,29};
    for(int f=0;f<(argc>1?atoi(argv[1]):1);f++){
        int*ids=order;Img*im=&bg;
        dispatch_apply(30,dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^(size_t j){panel(*im,j,ids[j],f);});
        still(bg,f);
    }
}return 0;}
