// Attribute-aware, endpoint-only quadric collapse for the Ferro game mesh.
// Every output corner references its source loop (original UV, split normal and bone).
#include <vector>
#include <array>
#include <algorithm>
#include <cmath>
#include <cstdint>
using namespace std;
struct V {
    double x,y,z;
    V operator+(V b)const{return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b)const{return {x-b.x,y-b.y,z-b.z};}
    V operator*(double t)const{return {x*t,y*t,z*t};}
    double dot(V b)const{return x*b.x+y*b.y+z*b.z;}
    V cross(V b)const{return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x};}
    double len()const{return sqrt(dot(*this));}
    V unit()const{return *this*(1./max(len(),1.e-20));}
};
struct Quad {
    double q[10]={};
    void add(V n,V p,double w=1.){
        double a[4]={n.x,n.y,n.z,-n.dot(p)};
        int k=0;
        for(int i=0;i<4;i++)for(int j=0;j<=i;j++)q[k++]+=w*a[i]*a[j];
    }
    double cost(V p)const{
        double x=p.x,y=p.y,z=p.z;
        return max(0.,q[0]*x*x+q[2]*y*y+q[5]*z*z+q[9]+2*(q[1]*x*y+q[3]*x*z+q[4]*y*z+q[6]*x+q[7]*y+q[8]*z));
    }
};
struct Corner {int v; V uv,n;};
struct Face {int l[3];V n;double density;bool alive=true;};
struct Move {double cost; int a,b;int from[2],to[2];};
struct Node {Quad q;vector<int> star;vector<int> adj;int stamp=0;bool frozen=false;};
void insert_once(vector<int>& l,int x){if(find(l.begin(),l.end(),x)==l.end())l.push_back(x);}
extern "C" __declspec(dllexport) int simplify(int nv,int nt,int nl,const V* p,const int* vi,const V* uv,const V* norm,const int* tris,
    int* result,double limit,int floor,double mincos,double uvlim,const unsigned char* fixed,int protect) {
    vector<Node> nodes(nv);
    vector<Face> faces(nt);
    vector<Corner> c(nl);
    for(int i=0;i<nl;i++) c[i]={vi[i],uv[i],norm[i]};
    auto same=[&](int i,int j){
        return (c[i].uv-c[j].uv).len()<.0002 && c[i].n.dot(c[j].n)>.99995;
    };
    auto world=[&](int l){return p[c[l].v];};
    auto uvarea=[&](int x,int y,int z){return (c[y].uv-c[x].uv).cross(c[z].uv-c[x].uv).z;};
    for(int i=0;i<nt;i++){
        Face& f=faces[i];for(int j=0;j<3;j++)f.l[j]=tris[3*i+j];
        V a=world(f.l[0]),b=world(f.l[1]),d=world(f.l[2]);
        V cross=(b-a).cross(d-a);
        f.n=cross.unit();f.density=uvarea(f.l[0],f.l[1],f.l[2])/max(cross.len(),1e-18);
        for(int l:f.l){
            Node& v=nodes[c[l].v];v.q.add(f.n,a);
            if(cross.len()<1.e-10 || abs(f.density)<1e-6)v.frozen=true;
        }
    }
    for(int v=0;v<nv;v++)if(fixed[v])nodes[v].frozen=true;
    auto index=[&](const Face& f,int v){for(int k=0;k<3;k++)if(c[f.l[k]].v==v)return k;return -1;};
    int alive=nt;
    for(int pass=1;pass<65 && alive>floor;pass++){
        for(auto& n:nodes){n.star.clear();n.adj.clear();}
        for(int i=0;i<nt;i++)if(faces[i].alive){
            auto& f=faces[i];
            for(int j=0;j<3;j++){
                Node& n=nodes[c[f.l[j]].v];n.star.push_back(i);
                insert_once(n.adj,c[f.l[(j+1)%3]].v);
                insert_once(n.adj,c[f.l[(j+2)%3]].v);
            }
        }
        vector<Move> moves;
        for(int a=0;a<nv;a++){
            Node& va=nodes[a];
            if(va.frozen || va.adj.empty())continue;
            for(int b:va.adj){
                if(b==a)continue;
                Move m={0,a,b};
                int count=0;
                for(int id:va.star){
                    Face& f=faces[id];int k=index(f,b);
                    if(k<0)continue;
                    if(count<2){m.from[count]=f.l[index(f,a)];m.to[count]=f.l[k];}
                    count++;
                }
                if(count!=2){va.frozen=true;continue;}
                bool seam=!same(m.from[0],m.from[1]);
                if(pass==1 && a<b){
                    Face *f0=nullptr,*f1=nullptr;
                    for(int id:va.star)if(index(faces[id],b)>=0){if(f0)f1=&faces[id];else f0=&faces[id];}
                    if(seam || !same(m.to[0],m.to[1]) || f0->n.dot(f1->n)<.86){
                        V e=(p[b]-p[a]).unit();
                        for(auto* f:{f0,f1}){
                            V n=e.cross(f->n).unit();
                            va.q.add(n,p[a],3.);
                            nodes[b].q.add(n,p[b],3.);
                        }
                    }
                }
                if(seam!=(!same(m.to[0],m.to[1])))continue;
                int shared=0;
                for(int x:va.adj)if(find(nodes[b].adj.begin(),nodes[b].adj.end(),x)!=nodes[b].adj.end())shared++;
                if(shared!=2 || (va.adj.size()==3 && nodes[b].adj.size()<=3))continue;
                V e=p[b]-p[a];double dist=e.len();
                if(dist>8.)continue;
                double worst=0;
                bool ok=true;
                for(int id:va.star){
                    Face& f=faces[id];
                    if(index(f,b)>=0)continue;
                    int k=index(f,a),l=f.l[k];
                    int s=same(l,m.from[0])?0:(same(l,m.from[1])?1:-1);
                    if(s<0){ok=false;break;}
                    int x=m.to[s],y=f.l[(k+1)%3],z=f.l[(k+2)%3];
                    V r=world(y)-p[b],t=world(z)-p[b],cross=r.cross(t);
                    double area=cross.len();
                    if(area<1e-10 || cross.dot(f.n)<area*mincos){ok=false;break;}
                    double ratio=uvarea(x,y,z)/(area*f.density);
                    if(ratio<1./uvlim || ratio>uvlim){ok=false;break;}
                    // A small position error can still move the bevel highlight across a large flat.
                    // Extrapolate the new corner attributes back into the original triangle.
                    double h0=cross.dot((p[a]-p[b]).cross(t))/(area*area);
                    double h1=cross.dot(r.cross(p[a]-p[b]))/(area*area);
                    double w=1.-h0-h1;
                    if(protect && w>=-.05 && h0>=-.05 && h1>=-.05) {
                        V dn=(c[x].n*w+c[y].n*h0+c[z].n*h1).unit()-c[l].n;
                        V du=c[x].uv*w+c[y].uv*h0+c[z].uv*h1-c[l].uv;
                        if(dn.len() > (area>1.0?.055:.58) || du.len() > (area>1.0?1.2:3.0)){
                            ok=false;break;
                        }
                    }
                    if(protect && area>2. && (c[x].n-c[l].n).len()>.14 && c[y].n.dot(c[z].n)>.996){ok=false;break;}
                    double cost=1.-cross.dot(f.n)/area;
                    worst=max(worst,cost);
                }
                if(!ok)continue;
                double nd=1.-min(c[m.from[0]].n.dot(c[m.to[0]].n),c[m.from[1]].n.dot(c[m.to[1]].n));
                if(nd>.25)continue;
                m.cost=(dist*.003)*(dist*.003)+max(0.,nd)*.001+worst*.002;
                moves.push_back(m);
            }
        }
        for(auto& m:moves)m.cost+=nodes[m.a].q.cost(p[m.b]);
        sort(moves.begin(),moves.end(),[](const Move& l,const Move& r){return l.cost<r.cost;});
        int changed=0;
        for(auto& m:moves){
            if(alive<=floor || m.cost>limit*limit)break;
            Node &a=nodes[m.a],&b=nodes[m.b];
            if(a.frozen || a.stamp==pass || b.stamp==pass)continue;
            bool collision=false;
            for(int x:a.adj)if(nodes[x].stamp==pass){collision=true;break;}
            if(collision)continue;
            a.stamp=b.stamp=pass;
            for(int x:a.adj)nodes[x].stamp=pass;
            for(int i=0;i<10;i++)b.q.q[i]+=a.q.q[i];
            for(int id:a.star){
                auto& f=faces[id];
                if(index(f,m.b)>=0){f.alive=false;alive--;continue;}
                int k=index(f,m.a);
                f.l[k]=m.to[same(f.l[k],m.from[0])?0:1];
            }
            ++changed;
        }
        if(!changed)break;
    }
    int n=0;
    for(const auto& f:faces)if(f.alive)for(int l:f.l)result[n++]=l;
    return n/3;
}
