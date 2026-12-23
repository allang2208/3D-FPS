// Endpoint-only progressive quadric reduction for registered, skinned armour.
// Inputs and thresholds in centimetres. Each face retains its original material,
// and each output wedge is indexed into the original UV/normal loop buffers.
#include <array>
#include <cmath>
#include <cstdint>
#include <algorithm>
#include <vector>
#include <queue>
#include <limits>

namespace pg {
using namespace std;
struct Vec{
    double x,y,z;
    Vec operator-(Vec v) const{return {x-v.x,y-v.y,z-v.z};}
    Vec operator+(Vec v) const{return {x+v.x,y+v.y,z+v.z};}
    Vec operator*(double v) const{return {x*v,y*v,z*v};}
    double dot(Vec v) const{return x*v.x+y*v.y+z*v.z;}
    Vec cross(Vec v)const{return {y*v.z-z*v.y,z*v.x-x*v.z,x*v.y-y*v.x};}
    double length()const{return sqrt(dot(*this));}
    Vec unit()const{return *this*(1./max(1.e-18,length()));}
};
struct Quad {
    double a[10]={};
    void plane(Vec p, Vec n, double wt){
        double v[4]={n.x,n.y,n.z,-n.dot(p)};
        int q=0;
        for(int i=0;i<4;i++)for(int j=i;j<4;j++)a[q++]+=v[i]*v[j]*wt;
    }
    void add(const Quad& other){for(int i=0;i<10;i++)a[i]+=other.a[i];}
    double eval(Vec p)const{
        double x=p.x,y=p.y,z=p.z;
        return max(0.,a[0]*x*x+a[4]*y*y+a[7]*z*z+a[9]+
            2.*(x*(a[1]*y+a[2]*z+a[3])+y*(a[5]*z+a[6])+z*a[8]));
    }
};
struct Vertex{
    Vec p;
    Quad q;
    vector<int> faces;
    int version=0;
    bool locked=false, alive=true;
};
struct UV {double u,v;};
struct Face {
    int v[3],w[3],mat=0;
    Vec normal,source;
    bool alive=true;
    int find(int i)const{return i==v[0]?0:i==v[1]?1:i==v[2]?2:-1;}
};
struct Edge{int v; int face=-1,other=-1,count=0;};
struct Op{
    double cost;
    int a,b,stamp,stampB;
    bool operator<(const Op& q)const{
        if(cost!=q.cost)return cost>q.cost;
        return a!=q.a?a>q.a:b>q.b;
    }
};
struct Move{int face,k,incoming;};
struct Mesh {
    vector<Vertex> verts;
    vector<Face> faces;
    const UV* uv;
    const Vec* nrm;
    const int* ids;
    const double* wg;
    const int* textured;
    int nfaces=0;
    vector<int> flag,loop;
    double limit=0,skinLimit=0,normalLimit=0;
    priority_queue<Op> queue;

    Vec normal(const Face& f)const{
        auto a=verts[f.v[0]].p;
        return (verts[f.v[1]].p-a).cross(verts[f.v[2]].p-a);
    }
    void neighbors(int a,vector<Edge>& list){
        list.clear();
        for(int id:verts[a].faces){
            auto &f=faces[id];
            for(int v:f.v)if(v!=a){
                auto it=find_if(list.begin(),list.end(),[v](const Edge&e){return e.v==v;});
                if(it==list.end())list.push_back(Edge{v,id,-1,1});
                else {it->other=id;it->count++;}
            }
        }
    }
    double weights(int a,int b)const{
        double shared=0.;
        for(int i=8*a;i<8*a+8&&wg[i]>0;i++){
            for(int j=8*b;j<8*b+8&&wg[j]>0;j++)
                if(ids[i]==ids[j]){shared+=min(wg[i],wg[j]);break;}
        }
        return max(0.,1.-shared);
    }
    double areaUV(int a,int b,int c)const{
        return (uv[b].u-uv[a].u)*(uv[c].v-uv[a].v)-(uv[c].u-uv[a].u)*(uv[b].v-uv[a].v);
    }
    bool joinable(const Edge& e,int a,int b)const{
        if(e.count!=2)return false;
        auto& f=faces[e.face];auto& g=faces[e.other];
        if(f.mat!=g.mat||f.normal.dot(g.normal)<.54)return false;
        for(int v:{a,b}){
            int i=f.w[f.find(v)],j=g.w[g.find(v)];
            if(nrm[i].dot(nrm[j])<.925)return false;
            if(textured[f.mat]&&(abs(uv[i].u-uv[j].u)>1.e-5||abs(uv[i].v-uv[j].v)>1.e-5))return false;
        }
        return true;
    }
    void initialize(int a){
        auto& v=verts[a];
        vector<Edge> edges;
        neighbors(a,edges);
        int features=0;
        for(auto e:edges){
            if(e.count>2){v.locked=true;continue;}
            if(joinable(e,a,e.v))continue;
            features++;
            auto d=(verts[e.v].p-v.p).unit();
            for(int id:{e.face,e.other})if(id>=0){
                v.q.plane(v.p,d.cross(faces[id].normal).unit(),e.count==1?5.:2.);
            }
        }
        if(features>2||features==1)v.locked=true;
    }
    // Link condition protects holes, disconnected caps, border loops and rivet islands.
    bool legal(int a,int b,vector<Move>& changes,double& penalty){
        changes.clear();
        int common[2]={-1,-1},remove[2]={-1,-1},nr=0;
        for(int id:verts[a].faces){
            auto& f=faces[id];int k=f.find(b);if(k<0)continue;
            if(nr>=2)return false;
            remove[nr]=id;
            common[nr++]=f.v[3-k-f.find(a)];
        }
        if(!nr||(nr==2&&common[0]==common[1]))return false;
        for(int id:verts[b].faces)for(int v:faces[id].v)flag[v]=a+1;
        bool ok=true;
        for(int id:verts[a].faces)for(int v:faces[id].v)
            if(v!=a&&v!=b&&v!=common[0]&&v!=common[1]&&flag[v]==a+1)ok=false;
        for(int id:verts[b].faces)for(int v:faces[id].v)flag[v]=0;
        if(!ok)return false;
        if(nr==2&&verts[a].faces.size()<=3&&verts[b].faces.size()<=3)return false;
        for(int id:verts[a].faces){
            auto& f=faces[id];int k=f.find(a);
            if(f.find(b)>=0){changes.push_back({id,k,-1});continue;}
            int j=(k+1)%3,l=(k+2)%3;
            Vec u=verts[f.v[j]].p-verts[b].p,v=verts[f.v[l]].p-verts[b].p;
            Vec raw=u.cross(v);
            double size=raw.length();
            if(size<1.e-9||size<.004*max(u.dot(u),v.dot(v)))return false;
            Vec nf=raw*(1./size);
            if(nf.dot(f.normal)<normalLimit||nf.dot(f.source)<normalLimit-.06)return false;
            if(nr==2&&((f.v[j]==common[0]&&f.v[l]==common[1])||(f.v[l]==common[0]&&f.v[j]==common[1]))){
                for(int q:verts[b].faces)if(faces[q].find(f.v[j])>=0&&faces[q].find(f.v[l])>=0)return false;
            }
            // Only inherit a corner from the same material chart/side of the crease.
            double best=-10.;int wedge=-1;
            int old=f.w[k];bool atlas=textured[f.mat]!=0;
            for(int s:remove)if(s>=0){
                auto& t=faces[s];if(t.mat!=f.mat)continue;
                int wa=t.w[t.find(a)],wb=t.w[t.find(b)];
                if(atlas&&(abs(uv[wa].u-uv[old].u)>1.e-5||abs(uv[wa].v-uv[old].v)>1.e-5))continue;
                double match=nrm[old].dot(nrm[wa]);
                if(match<.75)continue;
                if(match>best){best=match;wedge=wb;}
            }
            if(wedge<0)return false;
            if(atlas){
                double o=areaUV(old,f.w[j],f.w[l]);
                double e=areaUV(wedge,f.w[j],f.w[l]);
                if(abs(o)>1.e-12){
                    if(e*o<=0.)return false;
                    double stretch=(e/o)*(normal(f).length()/size);
                    if(stretch<.38||stretch>2.62)return false;
                    penalty+=.00026*abs(log(stretch));
                }
            }
            penalty=max(penalty,.0035*(1.-nf.dot(f.normal)));
            changes.push_back({id,k,wedge});
        }
        return int(changes.size())>nr;
    }

    void offer(int a){
        auto& v=verts[a];
        if(!v.alive||v.locked)return;
        vector<Edge> edges;neighbors(a,edges);
        int crease[2]={-1,-1},count=0;
        for(auto e:edges)if(!joinable(e,a,e.v)){
            if(count==2||e.count>2)return;
            crease[count++]=e.v;
        }
        if(count==1)return;
        if(count==2){
            auto u=(verts[crease[0]].p-v.p).unit(),w=(verts[crease[1]].p-v.p).unit();
            if(u.dot(w)>-.645)return;
        }
        double best=numeric_limits<double>::max();int pick=-1;
        vector<Move> changes;
        for(auto e:edges){
            int b=e.v;
            if(count&&b!=crease[0]&&b!=crease[1])continue;
            double q=v.q.eval(verts[b].p);
            if(q>limit*limit)continue;
            auto delta=v.p-verts[b].p;
            double diff=weights(a,b);
            if(diff>skinLimit)continue;
            double cost=q+delta.dot(delta)*(.000017+.017*diff*diff);
            if(cost>=best)continue;
            double penalty=0;
            if(!legal(a,b,changes,penalty))continue;
            cost+=penalty;
            if(cost<best){best=cost;pick=b;}
        }
        if(pick>=0)queue.push({best,a,pick,v.version,verts[pick].version});
    }
    void reduce(int goal,double tolerance,double weightLimit,double minCos){
        queue={};limit=tolerance;skinLimit=weightLimit;normalLimit=minCos;
        for(int a=0;a<int(verts.size());++a)offer(a);
        vector<Move> changes;
        while(nfaces>goal&&!queue.empty()){
            Op op=queue.top();queue.pop();
            auto& src=verts[op.a];auto& dst=verts[op.b];
            if(!src.alive||op.stamp!=src.version)continue;
            if(!dst.alive||dst.version!=op.stampB){offer(op.a);continue;}
            double penalty=0.;
            if(!legal(op.a,op.b,changes,penalty))continue;
            loop.clear();
            for(int v:{op.a,op.b})for(int id:verts[v].faces)
                for(int x:faces[id].v)if(flag[x]==0){loop.push_back(x);flag[x]=1;}
            for(int x:loop)flag[x]=0;
            for(Move m:changes){
                auto& f=faces[m.face];
                if(m.incoming<0){
                    for(int v:f.v)if(v!=op.a){
                        auto& ref=verts[v].faces;
                        ref.erase(remove(ref.begin(),ref.end(),m.face),ref.end());
                    }
                    f.alive=false;nfaces--;
                }else{
                    f.v[m.k]=op.b;f.w[m.k]=m.incoming;f.normal=normal(f).unit();
                    dst.faces.push_back(m.face);
                }
            }
            src.alive=false;
            dst.q.add(src.q);
            for(int x:loop)verts[x].version++;
            for(int x:loop)offer(x);
        }
    }
};
} // namespace pg
// Output holds source face id and three source corner ids, never interpolated geometry.
extern "C" __declspec(dllexport) int pg_reduce(int nv,int nf,const pg::Vec* p,const int* tri,
    const int* mat,const pg::UV* uv,const pg::Vec* normal,const int* ids,const double* w,
    const int* lock,const int* textured,const double* levels,int* out,int* counts){
    using namespace pg;
    try{
        Mesh m;
        m.verts.resize(nv);m.faces.resize(nf);m.flag.resize(nv);
        m.nrm=normal;m.uv=uv;m.ids=ids;m.wg=w;m.textured=textured;
        for(int j=0;j<nv;j++){m.verts[j].p=p[j];m.verts[j].locked=lock[j]!=0;}
        for(int i=0;i<nf;i++){
            Face& f=m.faces[i];f.mat=mat[i];
            for(int j=0;j<3;j++){
                f.v[j]=tri[i*3+j];f.w[j]=i*3+j;
                if(f.v[j]<0||f.v[j]>=nv)return -2;
            }
            f.source=f.normal=m.normal(f).unit();
            for(int j:f.v){
                m.verts[j].q.plane(p[j],f.normal,1.);
                m.verts[j].faces.push_back(i);
            }
        }
        m.nfaces=nf;
        for(int j=0;j<nv;j++)m.initialize(j);
        for(int l=0;l<3;l++){
            const double* s=levels+l*4;
            if(s[0]<m.nfaces)m.reduce(int(s[0]),s[1],s[2],s[3]);
            int n=0;
            for(int j=0;j<nf;j++){
                auto& f=m.faces[j];if(!f.alive)continue;
                int* dst=out+(nf*l+n++)*4;
                dst[0]=j;for(int i=0;i<3;i++)dst[1+i]=f.w[i];
            }
            counts[l]=n;
        }
        return 0;
    }catch(...){return -1;}
}
