// Replay unrounded UE game frame matrices and morph weights on exactly the packet used by this component.
#include "surface.h"
#include <fstream>
#include <iostream>
#include <string>
#include <chrono>
#include <stdexcept>
using namespace ArmFold;
using std::vector;
using std::string;
using std::cout;
using namespace std::chrono;
struct Pair {int group,id;};
struct Slice {int slot,first,size,skin;};
struct Reader {
    std::ifstream f;
    Reader(const char* p):f(p,std::ios::binary){if(!f)throw std::runtime_error(p);}
    void bytes(void* out,size_t n){if(n&&!f.read((char*)out,n))throw std::runtime_error("short read");}
    int i(){int n;bytes(&n,4);return n;}
    string s(){int n=i();if(n<0||n>500)throw std::runtime_error("name");string s(n,0);bytes(s.data(),n);return s;}
    template<class T>void a(vector<T>& v){int n=i();if(n<0||n>2000000)throw std::runtime_error("size");v.resize(n);bytes(v.data(),n*sizeof(T));}
};
static_assert(sizeof(Matrix)==48&&sizeof(Face)==16&&sizeof(Point)==12&&sizeof(Joint)==8);
struct Measures{
    int bad=0,wrist=0,peakFace=-1,immobile=0;
    float maxMM=0,maxD=0,area=0;
};
Measures measure(Topology& G,Work& W,unsigned mask,bool after,vector<int>& totals){
    Measures m;
    auto Q=W.x;
    if(after){
        for(int k=0;k<G.outputs;++k){
            const auto d=W.delta[k];
            m.maxD=std::max(m.maxD,10.f*std::sqrt(d.sq()));
            if(!std::isfinite(d.sq())||d.sq()>W.travel[k]*W.travel[k]+1.e-6f)throw std::runtime_error("displacement");
        }
        for(int j=0;j<int(Q.size());++j)if(G.weld[j]<G.outputs){
            auto V=W.delta[G.weld[j]];
            auto cut=[](float x){return std::abs(x)<.00005f?0.f:x;};
            Q[j]=Q[j]+W.linear[j].rotate({cut(V.x),cut(V.y),cut(V.z)});
        }
    }
    vector<Point> n(G.groups);
    for(auto& f:G.tri){
        auto v=Work::face(f,Q.data());
        for(int j:f.v)n[G.weld[j]]=n[G.weld[j]]+v;
    }
    for(auto& v:n)v=v.unit();
    for(int i=0;i<int(G.tri.size());++i){
        auto& f=G.tri[i];if(!Work::enabled(f.region,mask))continue;
        auto N=Work::face(f,Q.data());
        auto g=n[G.weld[f.v[0]]]+n[G.weld[f.v[1]]]+n[G.weld[f.v[2]]];
        if(N.dot(g)>=0)continue;
        ++m.bad;if(std::abs(f.region)==2)++m.wrist;
        if(after)++totals[i];
        int free=0;for(int j:f.v)free+=G.weld[j]<G.outputs;
        m.immobile+=!free;
        auto A=Q[f.v[0]],B=Q[f.v[1]],C=Q[f.v[2]];
        float longest=std::sqrt(std::max({(A-B).sq(),(B-C).sq(),(C-A).sq()}));
        float d=-10.f*N.dot(g.unit())/std::max(1.e-12f,longest);
        if(d>m.maxMM){m.maxMM=d;m.peakFace=i;m.area=50.f*std::sqrt(N.sq());}
    }
    return m;
}
int main(int argc,char** argv)try{
    if(argc<4)return 3;
    Reader pkt(argv[1]),pose(argv[2]);
    if(pkt.i()!=0x31474641)return 4;
    const auto path=pkt.s();pkt.i();vector<Slice> sec;pkt.a(sec);
    int bones=pkt.i();for(int i=0;i<bones;i++)pkt.s();
    Topology G;G.groups=pkt.i();G.outputs=pkt.i();
    pkt.a(G.rest);pkt.a(G.weld);pkt.a(G.tri);
    vector<Joint> weights;pkt.a(weights);vector<int> ends;pkt.a(ends);
    vector<Pair> out;pkt.a(out);
    vector<vector<Link>> curves(pkt.i());for(auto& ch:curves){pkt.s();pkt.a(ch);}
    if(pkt.f.peek()!=EOF)throw std::runtime_error("trailing");
    G.index();Work W;W.init(G);
    vector<int> totals(G.tri.size());
    vector<Matrix> skin(bones);
    vector<float> w(curves.size());
    std::ofstream table(argv[3]);
    table<<"frame,mask,before,after,wrist,mm,peakFace,area,immobile,travel,us\n";
    int sample=0;
    while(pose.f.peek()!=EOF){
        int frame=pose.i();unsigned hidden=pose.i();
        pose.bytes(skin.data(),skin.size()*sizeof(Matrix));pose.bytes(w.data(),w.size()*4);
        W.pos=G.rest;
        for(int c=0;c<int(curves.size());c++)if(std::abs(w[c])>=.0001f){
            for(const auto& d:curves[c])W.pos[d.point]=W.pos[d.point]+Point{d.x,d.y,d.z}*w[c];
        }
        int im=0;
        for(int i=0;i<int(ends.size());++i){
            const auto p=W.pos[i];Point sum{};Basis b{};
            for(;im<ends[i];++im){
                const auto j=weights[im];const auto& m=skin[j.bone];sum=sum+(m.origin+m.axes.rotate(p))*j.weight;
                if(G.weld[i]<G.outputs){b.x=b.x+m.axes.x*j.weight;b.y=b.y+m.axes.y*j.weight;b.z=b.z+m.axes.z*j.weight;}
            }
            W.x[i]=W.pos[i]=sum;W.linear[i]=b;
        }
        auto before=measure(G,W,hidden,false,totals);
        auto start=steady_clock::now();int changed=W.solve(G,96,hidden);
        auto ns=duration_cast<nanoseconds>(steady_clock::now()-start).count();
        auto m=measure(G,W,hidden,changed!=0,totals);
        if(argc==6&&sample==std::stoi(argv[4])){
            auto Q=W.x;
            for(int j=0;j<int(Q.size());++j)if(G.weld[j]<G.outputs&&changed){
                auto V=W.delta[G.weld[j]];
                auto cut=[](float x){return std::abs(x)<.00005f?0.f:x;};
                Q[j]=Q[j]+W.linear[j].rotate({cut(V.x),cut(V.y),cut(V.z)});
            }
            std::ofstream f(argv[5],std::ios::binary);
            f.write((char*)Q.data(),Q.size()*sizeof(Point));
            return f?0:6;
        }
        ++sample;
        table<<frame<<','<<hidden<<','<<before.bad<<','<<m.bad<<','<<m.wrist<<','<<m.maxMM<<','<<m.peakFace<<','<<m.area<<','<<m.immobile<<','<<m.maxD<<','<<ns*.001<<"\n";
    }
    std::ofstream hits(string(argv[3])+".hits",std::ios::binary);
    hits.write((char*)totals.data(),totals.size()*sizeof(int));return 0;
}catch(const std::exception& e){std::cerr<<e.what();return 5;}
