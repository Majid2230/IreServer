using System;
namespace Ire
{
    // Integer combat replay. Coordinates are hundredths of a world unit.
    public sealed class FrontierRound
    {
        public const string Codes="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
        public static readonly int[] DX={0,1,1,0,-1,-1,-1,0,1},DY={0,0,1,1,1,0,-1,-1,-1};
        public static readonly int[] Reach={175,133,245,154,181,205,159},CD={6,4,8,5,10,7,7},Power={14,10,17,12,25,16,14};
        public int op,room,cls,boost,hp,style,full,foe,x=-370,y,u=355,v,t,cd,dodge,safe,lamp,lx,ly,gate;
        public int guard,gx=-370,gy,wind,tx,ty,shape,moves,hit,counters,rest=15,marks;
        public FrontierRound(int who,int stage,int weapon,int bonus,int health){
            op=who;room=stage;cls=weapon;boost=bonus;hp=health;
            style=op<7?op:(room*3+op)%7;
            full=foe=op<7?180+op*38:op==7?560:195+45*(op-8)+50*room;
            marks=op>=8?0:3;
        }
        static bool Near(int a,int b,int c,int d,int r){
            return (a-c)*(a-c)+(b-d)*(b-d)<=r*r;
        }
        static int Chase(int a,int b,int speed){return Math.Max(-speed,Math.Min(speed,b-a));}
        public bool Danger(){
            if(shape==0)return Near(x,y,u,v,195);
            if(shape==1)return Math.Abs(y-ty)<=75;
            if(shape==2)return Near(x,y,tx,ty,135);
            return !Near(x,y,u,v,153)&&Near(x,y,u,v,345);
        }
        void Hurt(int power){
            if(safe>0){
                if(safe>=3){guard=0;counters++;foe-=16;}
                return;
            }
            hit++;hp-=power;
        }
        public void Tick(int b){
            t++;
            cd=Math.Max(0,cd-1);dodge=Math.Max(0,dodge-1);safe=Math.Max(0,safe-1);gate=Math.Max(0,gate-1);
            int dir=b%16, dx=DX[dir],dy=DY[dir],speed=dx*dy!=0?22:31;
            if(b/16==2&&dodge==0){
                if(dir==0)dx=u>=x?-1:1;
                safe=4;dodge=17;speed=dx*dy!=0?93:130;
            }
            x=Math.Max(-565,Math.Min(565,x+dx*speed));y=Math.Max(-245,Math.Min(245,y+dy*speed));
            if(op>=8){
                for(int i=0;i<2;i++)if(Near(x,y,i==0?-260:245,(i+room)%2==0?182:-182,82))marks|=1<<i;
                if(t%50==0){
                    if(op==8&&Math.Abs(y)<88)Hurt(9);
                    if(op==9&&Math.Abs(x-(t/50%3-1)*300)<95)Hurt(11);
                    if(op==10&&Math.Abs(y)>135)Hurt(12);
                }
            }
            if(guard!=0&&!Near(x,y,gx,gy,105))guard=0;
            if(b/16==3&&gate==0){
                if(lamp>0){
                    if(Near(lx,ly,u,v,235)){foe-=31+boost;guard=0;}
                    lamp=0;gate=35;
                }else{lamp=55;gate=6;lx=x;ly=y;}
            }
            if(lamp>0){lamp--;if(lamp%10==0&&Near(lx,ly,u,v,235))foe-=6;}
            if(b/16==1&&cd==0){
                cd=CD[cls];
                if(Near(x,y,u,v,Reach[cls])&&guard<3){
                    foe-=Power[cls]+boost;
                    if(op>=1&&op<=7){
                        if(guard==0){gx=x;gy=y;}
                        guard++;
                    }
                }
            }
            if(foe<=0)return;
            if(rest>0)rest--;
            bool phase=foe*2<=full;
            if(wind>0){
                wind--;
                if(wind==0){
                    if(Danger())Hurt(17+style+(phase?4:0)+room*2);
                    if(shape==1){u=tx;v=ty;}
                    rest=phase?9:14;
                }
            }else if(rest==0){
                shape=(style+moves+(phase?2:0))%4;
                if(shape==0&&!Near(x,y,u,v,185)){u+=Chase(u,x,24);v+=Chase(v,y,24);}
                else{tx=x;ty=y;wind=12-style%4-(phase?2:0);moves++;}
            }else{u+=Chase(u,x,12);v+=Chase(v,y,12);}
        }
        public int Result(){return hp<=0||t>=1500?-1:foe<=0&&marks==3?1:0;}
    }
}
