// Offline appearance baker. No dependence on scene lighting or camera.
#include <cmath>
#include <cstdio>
#include <vector>
#include <algorithm>
#include <stdint.h>
#include <omp.h>
using namespace std;
struct V{
 float x,y,z;
 float operator[](int k)const{return (&x)[k];}
 V operator+(V b)const{return {x+b.x,y+b.y,z+b.z};}
 V operator-(V b)const{return {x-b.x,y-b.y,z-b.z};}
 V operator*(float f)const{return {x*f,y*f,z*f};}
};
V cross(V a,V b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
float len(V v){return sqrtf(dot(v,v));}
V norm(V a){return a*(1.f/max(1.e-9f,len(a)));}
V vmax(V a,V b){return {max(a.x,b.x),max(a.y,b.y),max(a.z,b.z)};}
V vmin(V a,V b){return {min(a.x,b.x),min(a.y,b.y),min(a.z,b.z)};}
float sat(float t){return max(0.f,min(1.f,t));}
float mix(float a,float b,float t){return a+(b-a)*t;}
float ease(float t){t=sat(t);return t*t*(3-2*t);}
unsigned hash1(unsigned a){a^=a>>16;a*=0x7feb352d;a^=a>>15;a*=0x846ca68b;a^=a>>16;return a;}
float rnd(unsigned a){return (hash1(a)&0xffffff)*(1.f/16777216.f);}
float noise(float x,float y){
 int i=int(floorf(x)),j=int(floorf(y));
 unsigned m=uint32_t(i)*33757u+uint32_t(j)*5731u;
 float a=ease(x-i),b=ease(y-j);
 return mix(mix(rnd(m),rnd(m+33757u),a),mix(rnd(m+5731u),rnd(m+39488u),a),b)-.5f;
}
struct Corner{V p,n,t;float sign,u,v,paint,atlas;};
struct Tri{Corner a,b,c;};
vector<Tri> F;
struct Prim{V p,e1,e2,c;};
struct Node{V lo,hi;int l,r,i,j;};
vector<Prim> P;
vector<Node> T;
int build(int a,int b){
 int k=int(T.size());
 T.push_back({});
 Node nd={{1e9,1e9,1e9},{-1e9,-1e9,-1e9},0,0,a,b};
 for(int i=a;i<b;i++){
 auto &t=P[i];
 nd.lo=vmin(nd.lo,vmin(t.p,vmin(t.p+t.e1,t.p+t.e2)));
 nd.hi=vmax(nd.hi,vmax(t.p,vmax(t.p+t.e1,t.p+t.e2)));
 }
 if(b-a>5){
 V d=nd.hi-nd.lo;int axis=d.x>=d.y&&d.x>=d.z?0:d.y>=d.z?1:2;
 int m=(a+b)/2;
 nth_element(P.begin()+a,P.begin()+m,P.begin()+b,[axis](const Prim&t,const Prim&u){return t.c[axis]<u.c[axis];});
 nd.l=build(a,m);nd.r=build(m,b);
 }
 T[k]=nd;return k;
}
bool hit(int node,V o,V d,V inv,float far){
 const Node&n=T[node];
 float near=.005f;
 for(int i=0;i<3;i++){
 float a=(n.lo[i]-o[i])*inv[i],b=(n.hi[i]-o[i])*inv[i];
 near=max(near,min(a,b));far=min(far,max(a,b));
 if(far<near)return false;
 }
 if(n.l)return hit(n.l,o,d,inv,far+.001f)||hit(n.r,o,d,inv,far+.001f);
 for(int i=n.i;i<n.j;i++){
 const Prim&t=P[i];V h=cross(d,t.e2);float det=dot(t.e1,h);
 if(abs(det)<1.e-9f)continue;
 V s=o-t.p;float u=dot(s,h)/det;if(u<0||u>1)continue;
 V q=cross(s,t.e1);float v=dot(q,d)/det;if(v<0||u+v>1)continue;
 float dep=dot(q,t.e2)/det;
 if(dep>.008f&&dep<=far+.002f)return true;
 }
 return false;
}
float ao(V p,V n,V t,V b,unsigned key){
 int count=12;float rot=rnd(key)*6.283185f;
 int c=0;
 for(int i=0;i<count;i++){
 float z=(i+.5f)/count,angle=rot+i*2.39996323f;
 V d=n*sqrtf(1-z)+(t*cosf(angle)+b*sinf(angle))*sqrtf(z);
 float radius=5+46*rnd(key+i+4242);
 c+=hit(0,p+n*.115f,d,{1/d.x,1/d.y,1/d.z},radius);
 }
 return 1-.89f*c/count;
}
struct Pixel{uint8_t r,g,b,rough,metal,nx,ny,nz,occ,mask;uint16_t height;};
struct Mat{V base;float rough,metal;};
const Mat colors[]={
 {{108,109,113},.428f,.96f},{{68,69,73},.495f,.85f},{{48,49,51},.43f,.86f},{{42,43,45},.543f,.09f},{{36,36,38},.482f,.05f},
 {{160,158,155},.376f,1},{{95,95,99},.425f,.97f},{{3,3,3},.96f,0},{{27,27,29},.507f,.65f},{{144,28,27},.355f,.24f},{{33,32,34},.51f,0}
};
unsigned char glyph[256*2048],hairline[2700*4332];
float emboss(float x,float y){
 float u=(x*.932f+y*.361f)/7.38f,v=(y*.932f-x*.361f)/7.38f;
 float b=max(abs(u-roundf(u)),abs(v-roundf(v)))*2;
 return ease(1.11f-b*1.18f);
}
float pebbles(float x,float y){
 // Irregular pressed-grain cells
 x+=.25f*noise(x*1.6f+20,y*1.6f);y+=.24f*noise(x*1.68f,y*1.68f);
 int i=int(floorf(x)),j=int(floorf(y));
 float best=0;
 for(int a=i-1;a<=i+1;a++)for(int b=j-1;b<=j+1;b++){
 unsigned key=uint32_t(a)*19393u+uint32_t(b)*83431u;
 float dx=x-a-.09f-.82f*rnd(key),dy=y-b-.1f-.8f*rnd(key+1);
 float di=(dx*dx+dy*dy)*(2.45f+rnd(key+2)*2);
 best=max(best,sqrtf(sat(1-di))*(.68f+.32f*rnd(key+3)));
 }
 return best;
}
float heightAt(float x,float y,int m){
 float fine=noise(x*2.72f,y*2.72f);
 if(m==4)return .63f*emboss(x,y)+.031f*noise(x*1.3f,y*1.3f)+.032f*fine;
 if(m==10)return .194f*pebbles(x*.36f,y*.37f)+.033f*fine;
 if(m==3)return .024f*noise(x*.73f,y*.73f)+.026f*fine;
 if(m==7)return .002f*fine;
 float brush=noise(x*.057f,y*2.28f)+noise(x*.034f,y*.77f)*.55f;
 return (m==1?.009f:.012f)*brush+.009f*fine;
}
uint8_t byte8(float x){return uint8_t(sat(x)*255+.5f);}
struct Sample{int tri;float s,t;};
const int N=4096;
void bake(int setid){
 vector<Sample> sample(N*N);
 vector<Pixel> output(N*N);
 for(int f=0;f<F.size();f++){
 auto&k=F[f];if(k.a.atlas!=setid)continue;
 float ax=k.a.u*N-.5f,ay=k.a.v*N-.5f;
 float ux=k.b.u*N-.5f-ax,uy=k.b.v*N-.5f-ay,vx=k.c.u*N-.5f-ax,vy=k.c.v*N-.5f-ay;
 float area=ux*vy-uy*vx;if(area<=0)continue;
 int l=int(ceilf(min({ax,ax+ux,ax+vx}))),r=int(floorf(max({ax,ax+ux,ax+vx})));
 int bot=int(ceilf(min({ay,ay+uy,ay+vy}))),top=int(floorf(max({ay,ay+uy,ay+vy})));
 for(int y=bot;y<=top;y++)for(int x=l;x<=r;x++){
 float a=(x-ax)*vy-(y-ay)*vx,b=(y-ay)*ux-(x-ax)*uy;
 if(a>=-.000001f&&b>=-.000001f&&a+b<=area+.000001f)
 sample[y*N+x]={f+1,a/area,b/area};
 }
 }
 printf("Atlas %d rasterized\n",setid);fflush(stdout);
 #pragma omp parallel for schedule(dynamic,8)
 for(int j=0;j<N;j++)for(int i=0;i<N;i++){
 int index=j*N+i;
 const Sample &s=sample[index];if(!s.tri)continue;
 auto&k=F[s.tri-1];
 auto&a=k.a;auto&b=k.b;auto&c=k.c;
 float u=s.s,v=s.t,w=1-u-v;
 V p=a.p*w+b.p*u+c.p*v;
 V n=norm(a.n*w+b.n*u+c.n*v);
 V T=norm(a.t*w+b.t*u+c.t*v);V B=norm(cross(n,T))*a.sign;T=norm(cross(B,n))*a.sign;
 V gn=norm(cross(b.p-a.p,c.p-a.p));
 int m=int(a.paint);
 Mat mat=colors[m];
 float x=p.x+.277f*p.y+.06f*p.z,y=p.z+.526f*p.y+.002f*p.x;
 float g=noise(x*2.65f,y*2.65f),coarse=noise(x*.022f,y*.022f)+.44f*noise(x*.084f,y*.084f);
 float streak=noise(x*.022f,y*1.96f)+noise(x*.018f+3,y*.51f)*.6f;
 float h=heightAt(x,y,m);
 float X=p.x/1.71f+422.5f, Y=424-p.z/1.71f;
 float typography=0;
 if(m==0&&p.y<-76&&X>=150&&X<442&&Y>=290&&Y<326)
   typography=glyph[int((Y-290)*7)*2048+int((X-150)*7)]/255.f;
 int Xw=int((X-62)*6),Yw=int((Y-200)*6);
 if(p.y>0)Xw=4331-Xw;
 float scuff=(Xw>=0&&Xw<4332&&Yw>=0&&Yw<2700)?hairline[Yw*4332+Xw]/255.f:0;
 scuff*=ease(abs(n.y)*1.3f);
 const float e=.136f;
 float dx=(heightAt(x+e,y,m)-heightAt(x-e,y,m))/(2*e);
 float dy=(heightAt(x,y+e,m)-heightAt(x,y-e,m))/(2*e);
 V grad={dx,.277f*dx+.526f*dy,.06f*dx+dy};
 V tn=norm(V{-dot(T,grad),-dot(B,grad),1});
 float grain=.112f*g+.079f*coarse+.044f*streak+.071f*noise(x*.17f,y*.17f);
 float rough=mat.rough+.041f*coarse+.064f*g+.032f*streak;
 if(m==4||m==3||m==10){
    grain=.19f*g+.11f*coarse+(m==4?(h-.22f)*.97f:.06f*streak);
    rough=mat.rough-.165f*h+.06f*g+.048f*coarse;
 }
 // wear is restricted to curved bevels. The broad faces retain a fine directional finish.
 float curvature=(len(a.n-b.n)+len(b.n-c.n)+len(c.n-a.n))/(len(a.p-b.p)+len(b.p-c.p)+len(c.p-a.p)+.002f);
 float edge=ease(curvature*6)+ease((1-abs(dot(n,gn)))*34);
 float patina=ease(.25f+.64f*noise(x*.54f,y*.61f)+.87f*noise(x*.095f,y*.095f)+.4f*g);
 float scratch=sat((noise(x*.012f,y*3.6f+x*.72f)-.391f)*14)*sat(2*noise(x*.059f,y*.056f));
 float rub=mat.metal*min(1.f,.91f*edge*(patina+.135f)+.20f*scratch);
 float pockets=ease((noise(x*.029f,y*.029f)+.32f)*1.8f);
 rub=sat(rub+.44f*scuff*(.32f+pockets)+.29f*edge*scuff);
 rough=rough-.10f*rub;
 V color=mat.base*(1+grain)*(1-rub)+V{215,211,205}*rub;
 color=color*(1-.81f*typography);
 if(X<104 && gn.x<-.51f && m!=7){
    color=color*(.65f+.13f*ease((294-Y)*.055f));
    rough+=.09f;
 }
 rough=mix(rough,.64f,typography);
 h-=.106f*typography+.075f*scuff;
 float occ=0;
 if((i%2)==0&&(j%2)==0){
    V tangent=norm(cross(abs(gn.z)>.94f?V{1,0,0}:V{0,0,1},gn));
    occ=ao(p,gn,tangent,cross(gn,tangent),index);
 }
 output[index]={byte8(color.x/255),byte8(color.y/255),byte8(color.z/255),byte8(rough),byte8(mat.metal),byte8(tn.x*.5f+.5f),byte8(tn.y*.5f+.5f),byte8(tn.z*.5f+.5f),byte8(occ),255,uint16_t(sat(.38f+h*1.3f-.026f*rub)*65535+.5f)};
 }
 FILE*fp=fopen(setid?"B.raw":"A.raw","wb");
 fwrite(output.data(),sizeof(Pixel),output.size(),fp);fclose(fp);
 printf("Atlas %d complete\n",setid);fflush(stdout);
}
int main(){
 omp_set_num_threads(11);
 FILE*s=fopen("lettering.raw","rb");if(!s)return 2;
 fread(glyph,1,sizeof(glyph),s);fclose(s);
 s=fopen("wear.raw","rb");if(!s)return 3;
 fread(hairline,1,sizeof(hairline),s);fclose(s);
 FILE*fp=fopen("bake.bin","rb");if(!fp)return 1;
 Tri t;
 while(fread(&t,sizeof(t),1,fp)){
 F.push_back(t);P.push_back({t.a.p,t.b.p-t.a.p,t.c.p-t.a.p,(t.a.p+t.b.p+t.c.p)*(1.f/3)});
 }
 fclose(fp);build(0,(int)P.size());bake(0);bake(1);
}
