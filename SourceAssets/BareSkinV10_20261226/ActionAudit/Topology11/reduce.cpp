// Offline reduction of rigid skeletal islands. All retained corners reference the input MeshDescription.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>
#include <iostream>
#include <fstream>
#include <unordered_map>
#include <set>
#include <string>
using namespace std;
struct V {
 float x,y,z;
 V operator-(V b)const{return {x-b.x,y-b.y,z-b.z};}
 V operator+(V b)const{return {x+b.x,y+b.y,z+b.z};}
 V operator*(float t)const{return {x*t,y*t,z*t};}
 float dot(V b)const{return x*b.x+y*b.y+z*b.z;}
 V cross(V b)const{return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x};}
 float sq()const{return dot(*this);}
 V norm()const{return *this*(1.f/sqrtf(max(sq(),1e-30f)));}
};
struct UV{float x,y;
 UV operator-(UV b)const{return {x-b.x,y-b.y};}
 UV operator+(UV b)const{return {x+b.x,y+b.y};}
 UV operator*(float t)const{return {x*t,y*t};}
 float sq()const{return x*x+y*y;}
 float cross(UV b)const{return x*b.y-y*b.x;}
};
struct C{int i,source,b;V p,n;UV uv;unsigned int other;};
struct Raw{int t,slot;C c[3];};
static_assert(sizeof(Raw)==152);
struct Key{float x,y,z;int group,bone;bool operator==(const Key&k)const{return x==k.x&&y==k.y&&z==k.z&&group==k.group&&bone==k.bone;}};
struct Hash{size_t operator()(const Key&k)const{hash<float> h;return (k.group*3181ull+k.bone*9923ull)^h(k.x)^(h(k.y)*16777619ull)^(h(k.z)*2654435761ull);}};
struct Face{int id[3];int ci[3]; V normal;float area,uvArea;bool alive=true;};
struct Vertex{V p;int bone;int lock=0;vector<int> ring;};
vector<Raw> raw;
vector<Vertex> verts;
vector<Face> faces;
vector<vector<int>> samples;
vector<float> limits;
int nv=0,nf=0;
const C& corner(int i){return raw[i/3].c[i%3];}
int getpos(const Face& f,int u){return f.id[0]==u?0:f.id[1]==u?1:2;}
int faceSlot(int i){return raw[i].slot;}
V normal(const Face& f){V a=verts[f.id[0]].p;return (verts[f.id[1]].p-a).cross(verts[f.id[2]].p-a);}
float uvArea(const Face& f){UV a=corner(f.ci[0]).uv;return (corner(f.ci[1]).uv-a).cross(corner(f.ci[2]).uv-a);}
void prepare(){
 unordered_map<Key,int,Hash> ids;ids.reserve(nf);verts.reserve(nf);faces.resize(nf);samples.resize(nf);
 for(int i=0;i<nf;i++){
  Face& f=faces[i];
  for(int k=0;k<3;k++){
   auto& c=raw[i].c[k];Key key{c.p.x,c.p.y,c.p.z,raw[i].slot,c.b};
   auto r=ids.emplace(key,(int)verts.size());
   if(r.second)verts.push_back(Vertex{c.p,c.b});
   int v=r.first->second;
   if(c.b!=verts[v].bone||c.b<0)verts[v].lock=1;
   f.id[k]=v;f.ci[k]=3*i+k;
  }
  V n=normal(f);f.area=sqrtf(n.sq());f.normal=n.norm();f.uvArea=uvArea(f);
  if(f.area<1.e-10f||!isfinite(f.area)||limits[faceSlot(i)]<=0)for(int v:f.id)verts[v].lock=1;
 }
 nv=(int)verts.size();
}
// A candidate retains both mesh boundaries and the UV/tangent chart of each side.
struct Edge{int v;int count;int orientation;};
struct Candidate {float cost;int a,b;};
struct Patch {int tri;Face f;vector<int> history;};
float tolerance=.005f,uvTol=.00016f;
bool sameChart(const C& a,const C& b){
 return (a.uv-b.uv).sq()<1e-13f && a.other==b.other && (a.n-b.n).sq()<.00025f;
}
float quality(V a,V b,V c){auto ab=b-a;auto bc=c-b;auto ca=a-c;
 return ab.cross(bc).sq()/max(1e-29f,powf(ab.sq()+bc.sq()+ca.sq(),2.f));}
// Closest point on a triangle, expressed in wedge weights. Use local coordinates for precision.
V closest(V p,V a,V b,V c){
 V x=b-a,y=c-a,r=p-a;
 float d1=x.dot(r),d2=y.dot(r);
 if(d1<=0&&d2<=0)return {1,0,0};
 V br=p-b;float d3=x.dot(br),d4=y.dot(br);
 if(d3>=0&&d4<=d3)return {0,1,0};
 float vc=d1*d4-d3*d2;
 if(vc<=0&&d1>=0&&d3<=0){float t=d1/(d1-d3);return {1-t,t,0};}
 V cr=p-c;float d5=x.dot(cr),d6=y.dot(cr);
 if(d6>=0&&d5<=d6)return {0,0,1};
 float vb=d5*d2-d1*d6;
 if(vb<=0&&d2>=0&&d6<=0){float t=d2/(d2-d6);return {1-t,0,t};}
 float va=d3*d6-d5*d4;
 if(va<=0&&(d4-d3)>=0&&(d5-d6)>=0){float t=(d4-d3)/(d4-d3+d5-d6);return {0,1-t,t};}
 float v=vb/(va+vb+vc),w=vc/(va+vb+vc);
 return {1-v-w,v,w};
}
struct More{UV u[3];};
vector<More> extra;
struct Cost{float p=0,n=0,u=0,extra=0;};
Cost worst;
float maxNorm=.086f;
float maxDist=0;
float seamTolerance=.015f;
bool compatible(int ca,int cb){
 const C& a=corner(ca);const C& b=corner(cb);
 return raw[ca/3].slot==raw[cb/3].slot && a.other==b.other && (a.uv-b.uv).sq()<1e-13f && (a.n-b.n).sq()<seamTolerance*seamTolerance;
}
bool project(int cidx,const Face& f,int slot,Cost& cost){
 const C& c=corner(cidx);
 if(raw[cidx/3].slot!=slot)return false;
 auto& a=corner(f.ci[0]);auto& b=corner(f.ci[1]);auto& d=corner(f.ci[2]);
 V w=closest(c.p,a.p,b.p,d.p);
 float residual=((b.p-a.p)*w.y+(d.p-a.p)*w.z-(c.p-a.p)).sq();
 float cap=tolerance*limits[slot];
 if(!(residual<=cap*cap))return false;
 float uv=((b.uv-a.uv)*w.y+(d.uv-a.uv)*w.z-(c.uv-a.uv)).sq();
 if(!(uv<uvTol*uvTol))return false;
 float normaldiff=((a.n*w.x+b.n*w.y+d.n*w.z).norm()-c.n).sq();
 if(normaldiff>maxNorm*maxNorm)return false;
 float maxExtra=0;
 if(!extra.empty()){
  for(int k=0;k<3;k++){
   UV origin=extra[f.ci[0]].u[k];
   UV r=(extra[f.ci[1]].u[k]-origin)*w.y+(extra[f.ci[2]].u[k]-origin)*w.z-(extra[cidx].u[k]-origin);
   if(r.sq()>uvTol*uvTol)return false;
   maxExtra=max(maxExtra,r.sq());
  }
 }
 cost={residual,normaldiff,uv,maxExtra};return true;
}
static void update(Cost& a,const Cost& b){
 a.p=max(a.p,b.p);a.n=max(a.n,b.n);a.u=max(a.u,b.u);a.extra=max(a.extra,b.extra);
}
bool collapse(int a,int b){
 auto& va=verts[a];auto& vb=verts[b];
 if(va.bone!=vb.bone || va.lock||vb.lock||va.ring.size()<3 ||vb.ring.size()<3||va.ring.size()+vb.ring.size()>44)return false;
 int adjA[2],adjB[2],opposite[2];int n=0;
 int slot=faceSlot(va.ring[0]);
 for(auto i:va.ring){
  auto& f=faces[i];int k=getpos(f,a);
  if(faceSlot(i)!=slot||!f.alive||f.id[k]!=a)return false;
  for(int j=1;j<=2;j++)if(f.id[(k+j)%3]==b){
   if(n==2)return false;
   adjA[n]=f.ci[k];adjB[n]=f.ci[(k+j)%3];opposite[n]=f.id[(k+3-j)%3];n++;
  }
 }
 if(n!=2||opposite[0]==opposite[1])return false;
 // Link condition excludes double faces and pinched or disconnected fans.
 if(va.ring.size()==3 && vb.ring.size()==3)return false;
 for(int v:opposite)if(verts[v].ring.size()<=3)return false;
 for(auto i:va.ring){
  auto& f=faces[i];
  int v=f.id[(getpos(f,a)+1)%3];
  if(v==b||v==opposite[0]||v==opposite[1])continue;
  for(int h:vb.ring){auto& g=faces[h];if(g.id[0]==v||g.id[1]==v||g.id[2]==v)return false;}
 }
 if(compatible(adjA[0],adjA[1])&&!compatible(adjB[0],adjB[1]))return false;
 vector<Patch> edits;edits.reserve(va.ring.size());
 int test[2]={0,0};
 vector<int> points;
 for(auto i:va.ring){
  auto& f=faces[i];int k=getpos(f,a);
  int side=compatible(f.ci[k],adjA[0])?0:compatible(f.ci[k],adjA[1])?1:-1;
  if(side<0)return false;
  if(f.id[(k+1)%3]==b||f.id[(k+2)%3]==b)continue;
  ++test[side];
  Face g=f;g.id[k]=b;g.ci[k]=adjB[side];
  V face=normal(g);float mag=sqrtf(face.sq());
  if(!(mag>max(1e-10f,.025f*f.area) && face.dot(f.normal)>.985f*mag))return false;
  V x=verts[f.id[(k+1)%3]].p,y=verts[f.id[(k+2)%3]].p;
  if(quality(vb.p,x,y)<min(.00032f,quality(va.p,x,y)*.37f))return false;
  float ua=uvArea(g);
  if(abs(f.uvArea)>1.e-13f){
    float ratio=(ua/f.uvArea)*(f.area/mag);
    if(!(ratio>.77f && ratio<1.31f) || abs(ua)<1e-12f)return false;
  }else if(abs(ua)>1e-12f)return false;
  edits.push_back({i,g,{}});
 }
 if(!test[0]||(!compatible(adjA[0],adjA[1])&&!test[1]))return false;
 // Keep every distinct discarded normal, including nearly flat hard splits.
 for(int i:va.ring){
    int id=faces[i].ci[getpos(faces[i],a)];
    bool dup=false;
    for(int h:points) if(compatible(h,id) && (corner(h).n-corner(id).n).sq()<1.e-11f)dup=true;
    if(!dup)points.push_back(id);
 }
 for(auto i:va.ring)points.insert(points.end(),samples[i].begin(),samples[i].end());
 Cost total;
 for(int id:points){
  Cost keep;float best=1e30f;int bi=-1;
  for(int h=0;h<(int)edits.size();h++){
   Cost q;if(!project(id,edits[h].f,slot,q))continue;
   float score=q.p+q.u*200.f+q.n*.0002f;
   if(score<best){best=score;bi=h;keep=q;}
  }
  if(bi<0)return false;
  edits[bi].history.push_back(id);
  update(total,keep);
 }
 update(worst,total);
 for(int i:va.ring){faces[i].alive=false;samples[i].clear();}
 for(auto& ep:edits){faces[ep.tri]=ep.f;samples[ep.tri]=move(ep.history);}
 return true;
}
int pass(){
 vector<Candidate> choices;choices.reserve(nv*3);vector<int> dirty(nv,0);
 for(auto& v:verts)v.ring.clear();
 for(int i=0;i<nf;i++)if(faces[i].alive)for(int v:faces[i].id)verts[v].ring.push_back(i);
 for(int a=0;a<nv;a++){
  auto& v=verts[a];
  if(v.lock||v.ring.size()<3||v.ring.size()>24)continue;
  int slot=faceSlot(v.ring[0]);
  Edge nb[48];int n=0;bool skip=false;
  for(int i:v.ring){
   if(faceSlot(i)!=slot){skip=true;break;}
   auto& f=faces[i];int k=getpos(f,a);
   for(int j=1;j<=2;j++){
    int b=f.id[(k+j)%3];int z=0;
    while(z<n && nb[z].v!=b)++z;
    if(z==n)nb[n++]={b,0,0};
    nb[z].count++;nb[z].orientation+=j==1?1:-1;
   }
  }
  if(skip||n!=(int)v.ring.size())continue;
  for(int j=0;j<n;j++)if(nb[j].count!=2||nb[j].orientation)skip=true;
  if(skip)continue;
  for(int j=0;j<n;j++){
   int b=nb[j].v;
   if(verts[b].lock||v.bone!=verts[b].bone)continue;
   V d=verts[b].p-v.p;
   if(d.sq()>1.44f)continue;
   float q=0,peak=0;
   for(int i:v.ring){float h=abs(d.dot(faces[i].normal));q+=h*h;peak=max(peak,h);}
   float limit=limits[slot]*tolerance;
   if(peak>limit*3.5f)continue;
   choices.push_back({q/n+peak*peak*.4f+d.sq()*.000003f,a,b});
  }
 }
 sort(choices.begin(),choices.end(),[](const Candidate& a,const Candidate& b){
    return a.cost!=b.cost?a.cost<b.cost:a.a!=b.a?a.a<b.a:a.b<b.b;});
 int done=0;
 for(auto& c:choices){
  if(dirty[c.a]||dirty[c.b])continue;
  if(!collapse(c.a,c.b))continue;
  dirty[c.a]=dirty[c.b]=1;
  for(int i:verts[c.a].ring)for(int v:faces[i].id)dirty[v]=1;
  done++;
 }
 return done;
}
int main(int argc,char**argv){
 if(argc<7)return 1;
 ifstream in(argv[1],ios::binary|ios::ate);
 if(!in||in.tellg()%sizeof(Raw))return 2;
 nf=(int)(in.tellg()/sizeof(Raw));raw.resize(nf);
 in.seekg(0);in.read((char*)raw.data(),nf*sizeof(Raw));if(!in)return 3;
 string name=argv[3];tolerance=stof(argv[4]);uvTol=stof(argv[5])/4096.f;maxNorm=stof(argv[6]);
 if(argc>7){
    ifstream ex(argv[7],ios::binary);extra.resize(nf*3);
    ex.read((char*)extra.data(),extra.size()*sizeof(More));if(!ex)return 4;
 }
 cout<<name<<" in "<<nf<<" pos mm "<<tolerance*10<<" uv px "<<uvTol*4096<<" n "<<maxNorm<<endl;
 limits.assign(64,1.f);
 if(name=="hk") {limits[10]=.65f;limits[7]=0;limits[11]=limits[12]=0;}
 if(name=="silent") {limits[7]=0;limits[8]=limits[9]=0;limits[10]=.65f;limits[11]=limits[12]=0;}
 if(name=="heavy"){limits[3]=limits[4]=limits[5]=limits[14]=limits[15]=0;limits[12]=0;limits[13]=.65f;}
 if(name=="eclipse"||name=="rose"){for(int j=11;j<64;j++)limits[j]=0;limits[3]=limits[4]=0;limits[5]=.75f;seamTolerance=.044f;}
 if(name=="pkm"){limits[8]=limits[11]=limits[19]=limits[20]=0;limits[0]=limits[15]=.78f;}
 prepare();
 for(int j=0;j<19;j++){
   int n=pass();cout<<n<<" "<<flush;
   if(n<max(5,nf/8000))break;
 }
 ofstream output(argv[2],ios::binary);int loss=0,changed=0,orig[64]{},drop[64]{};
 for(int i=0;i<nf;i++){
    Face& f=faces[i];int slot=faceSlot(i);orig[slot]++;
    if(f.alive&&f.ci[0]==3*i&&f.ci[1]==3*i+1&&f.ci[2]==3*i+2)continue;
    int rec[4]={raw[i].t,-1,-1,-1};
    if(!f.alive){loss++;drop[slot]++;}
    else{++changed;for(int j=0;j<3;j++)rec[j+1]=corner(f.ci[j]).i;}
    output.write((char*)rec,sizeof(rec));
 }
 cout<<"\nremoved "<<loss<<", rewired "<<changed<<" after "<<nf-loss<<" samples max mm "<<sqrt(worst.p)*10<<" uv4k "<<sqrt(worst.u)*4096<<" normal deg "<<asin(sqrt(worst.n)*.5)*114.59156<<" extra4k "<<sqrt(worst.extra)*4096<<endl;
 for(int i=0;i<64;i++)if(orig[i])cout<<i<<":"<<drop[i]<<"/"<<orig[i]<<" ";
 cout<<endl;
 return output&&loss>0?0:5;
}
