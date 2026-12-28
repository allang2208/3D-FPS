#pragma once
// Shared by the offline sequence reader and first-person pose evaluation.
// Centimetres. All sources and destinations are vertices of skin sections only.
#include <algorithm>
#include <cmath>
#include <vector>
#include <cstdint>
namespace ArmFold
{
struct Point
{
    float x,y,z;
    Point operator+(Point b)const{return {x+b.x,y+b.y,z+b.z};}
    Point operator-(Point b)const{return {x-b.x,y-b.y,z-b.z};}
    Point operator*(float f)const{return {x*f,y*f,z*f};}
    float dot(Point b)const{return x*b.x+y*b.y+z*b.z;}
    Point cross(Point b)const{return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x};}
    float sq()const{return dot(*this);}
    Point unit()const{return (*this)*(1.f/std::sqrt(std::max(1.e-18f,sq())));}
    Point limit(float radius)const{return sq()>radius*radius?unit()*radius:*this;}
};
struct Basis
{
    Point x,y,z;
    Point rotate(Point p)const{return x*p.x+y*p.y+z*p.z;}
    Point transpose(Point p)const{return {p.dot(x),p.dot(y),p.dot(z)};}
};
struct Face
{
    int v[3];
    int region;
};
struct Link {int point;float x,y,z;};
struct Joint {int bone;float weight;};
struct Matrix {Basis axes;Point origin;};
struct Topology
{
    int groups=0,outputs=0;
    std::vector<Point> rest;
    std::vector<int> weld;
    std::vector<Face> tri;
    std::vector<int> start,adj;
    void index()
    {
        start.assign(groups+1,0);adj.resize(tri.size()*3);
        for(const auto& t:tri)for(int j:t.v)++start[weld[j]+1];
        for(int i=1;i<=groups;++i)start[i]+=start[i-1];
        auto offset=start;
        for(int i=0;i<int(tri.size());++i)for(int j:tri[i].v)adj[offset[weld[j]]++]=i;
    }
};
struct Work
{
    std::vector<float> travel;
    std::vector<Point> slope;
    std::vector<int> changed;
    std::vector<unsigned> tagged;
    unsigned tag=0;
    std::vector<Point> x,pos,fn,sum,normal,delta;
    std::vector<Basis> linear;
    std::vector<int> dirty,local,fan;
    std::vector<unsigned> seen,marked;
    unsigned stamp=0;
    void init(const Topology& t)
    {
        travel.assign(t.outputs,.225f);
        for(const auto& face:t.tri)if(std::abs(face.region)==3)
            for(int j:face.v)if(t.weld[j]<t.outputs)travel[t.weld[j]]=.32f;
        slope.resize(t.outputs);tagged.resize(t.outputs);changed.reserve(32);
        x=t.rest;pos.resize(x.size());linear.resize(x.size());
        fn.resize(t.tri.size());seen.resize(t.tri.size());
        sum.resize(t.groups);normal.resize(t.groups);marked.resize(t.groups);
        delta.resize(t.outputs);dirty.reserve(128);local.reserve(192);fan.reserve(48);
    }
    static Point face(const Face& t,const Point* p)
    {
        const Point a=p[t.v[0]];
        return (p[t.v[1]]-a).cross(p[t.v[2]]-a);
    }

    struct Coefficient { int id; Point d; };
    struct Row { int begin,end;float target,inv,lambda; };
    std::vector<Coefficient> coefficients;
    std::vector<Row> equations;
    std::vector<Point> offset;
    std::vector<int> handles;
    // A small set of narrow triangles share an edge with another crease.
    // Solve them jointly after applying the same cutoff as the morph bank.
    // The vertex travel limits remain identical to the first projection.
    bool finish(const Topology& t,unsigned hidden,int budget,bool moved)
    {
        const auto* w=t.weld.data();
        const int count=int(t.tri.size());
        auto guide=[&](const Face& a){return (normal[w[a.v[0]]]+normal[w[a.v[1]]]+normal[w[a.v[2]]]).unit();};
        // Each external delta is stored on a 0.5 cm basis. UE discards
        // components whose weight falls below the 0.0001 active threshold.
        auto snap=[](float q){return std::abs(q)<.00005f?0.f:q;};
        auto at=[&](int j){
            int k=w[j];
            if(k>=t.outputs)return x[j];
            const auto q=delta[k];
            return x[j]+linear[j].rotate({snap(q.x),snap(q.y),snap(q.z)});
        };
        auto risk=[&](int i){
            const auto& tr=t.tri[i];
            if(!enabled(tr.region,hidden))return false;
            const Point g=normal[w[tr.v[0]]]+normal[w[tr.v[1]]]+normal[w[tr.v[2]]];
            const float a=fn[i].dot(g);
            if(a>.00065f)return false;
            const auto e=pos[tr.v[1]]-pos[tr.v[0]];
            const auto f=pos[tr.v[2]]-pos[tr.v[0]];
            const float edge=std::sqrt(std::max({e.sq(),f.sq(),(e-f).sq()}));
            // Compare projected height in cm. Sub-millimetre edges need
            // more headroom after rounding than larger triangles.
            return a < (edge < .10f ? .000135f : .000065f)*edge*std::sqrt(g.sq());
        };
        dirty.clear();
        if(moved){
            std::fill(sum.begin(),sum.end(),Point{});
            for(int j=0;j<int(x.size());++j)pos[j]=at(j);
            for(int i=0;i<count;++i){
                auto& tr=t.tri[i];fn[i]=face(tr,pos.data());
                for(int j:tr.v)sum[w[j]]=sum[w[j]]+fn[i];
            }
            for(int i=0;i<t.groups;++i)normal[i]=sum[i].unit();
        }
        for(int i=0;i<count;++i)if(risk(i))dirty.push_back(i);
        if(dirty.empty())return false;
        offset.resize(t.outputs);
        for(int pass=0;pass<budget&&!dirty.empty();++pass)
        {
            if(++stamp==0){std::fill(seen.begin(),seen.end(),0);std::fill(marked.begin(),marked.end(),0);stamp=1;}
            local.clear();fan.clear();
            coefficients.clear();equations.clear();handles.clear();
            for(int i:dirty){
                auto& tr=t.tri[i];const Point n=guide(tr);
                const float a=n.dot(fn[i]);
                if(++tag==0){std::fill(tagged.begin(),tagged.end(),0);tag=1;}
                changed.clear();
                auto derive=[&](const Face& f,Point u){
                    for(int c=0;c<3;++c){
                        int j=f.v[c],k=w[j];if(k>=t.outputs)continue;
                        if(tagged[k]!=tag){tagged[k]=tag;changed.push_back(k);slope[k]={};}
                        auto d=(pos[f.v[(c+1)%3]]-pos[f.v[(c+2)%3]]).cross(u);
                        slope[k]=slope[k]+linear[j].transpose(d);
                    }
                };
                derive(tr,n);
                const auto g=normal[w[tr.v[0]]]+normal[w[tr.v[1]]]+normal[w[tr.v[2]]];
                const Point dc=(fn[i]-n*a)*(1.f/std::sqrt(std::max(1.e-12f,g.sq())));
                for(int j:tr.v){
                    const int k=w[j];auto u=normal[k];
                    const auto ds=(dc-u*u.dot(dc))*(1.f/std::sqrt(std::max(sum[k].sq(),1.e-12f)));
                    for(int p=t.start[k];p<t.start[k+1];++p)derive(t.tri[t.adj[p]],ds);
                }
                float len=0;
                for(int k:changed){
                    const float d2=delta[k].sq(),pull=delta[k].dot(slope[k]);
                    if(d2>.999f*travel[k]*travel[k]&&pull>0)slope[k]=slope[k]-delta[k]*(pull/d2);
                    len+=slope[k].sq();
                }
                if(len<1.e-14f)continue;
                const int begin=int(coefficients.size());
                for(int k:changed)if(slope[k].sq()>1.e-17f)coefficients.push_back({k,slope[k]});
                equations.push_back({begin,int(coefficients.size()),.000065f-a,1.f/len,0.f});
            }
            // Shared edges must satisfy both faces simultaneously. Solve the local
            // linear inequalities before advancing the skin to the next iterate.
            for(auto& c:coefficients)offset[c.id]={};
            for(int it=0;it<40;++it){
                float peak=0;
                for(auto& eq:equations){
                    float gap=eq.target;
                    for(int j=eq.begin;j<eq.end;++j){
                        const auto& c=coefficients[j];gap-=c.d.dot(offset[c.id]);
                    }
                    peak=std::max(peak,gap);
                    const float diff=std::max(-eq.lambda,gap*eq.inv);
                    eq.lambda+=diff;
                    for(int j=eq.begin;j<eq.end;++j){
                        const auto& c=coefficients[j];offset[c.id]=offset[c.id]+c.d*diff;
                    }
                }
                if(peak<1.e-7f)break;
            }
            if(++tag==0){std::fill(tagged.begin(),tagged.end(),0);tag=1;}
            for(auto& c:coefficients)if(tagged[c.id]!=tag){tagged[c.id]=tag;handles.push_back(c.id);}
            {
                for(int k:handles){
                    delta[k]=(delta[k]+offset[k].limit(.024f)).limit(travel[k]);
                    for(int p=t.start[k];p<t.start[k+1];++p){
                        int h=t.adj[p];if(seen[h]!=stamp){seen[h]=stamp;local.push_back(h);}
                    }
                }
            }
            for(int i:local){
                auto& tr=t.tri[i];
                for(int j:tr.v){
                    const int k=w[j];if(k<t.outputs)pos[j]=at(j);
                    if(marked[k]!=stamp){marked[k]=stamp;fan.push_back(k);}
                }
                auto f=face(tr,pos.data());auto d=f-fn[i];fn[i]=f;
                for(int j:tr.v)sum[w[j]]=sum[w[j]]+d;
            }
            dirty.clear();
            for(int k:fan){
                normal[k]=sum[k].unit();
                for(int p=t.start[k];p<t.start[k+1];++p){
                    int i=t.adj[p];if(seen[i]!=stamp){seen[i]=stamp;local.push_back(i);}
                }
            }
            bool unresolved=false;
            for(int i:local)if(enabled(t.tri[i].region,hidden)){
                const float area=guide(t.tri[i]).dot(fn[i]);
                if(area<.00016f)dirty.push_back(i);
                if(area<.000020f&&risk(i))unresolved=true;
            }
            if(!unresolved)break;
        }
        return true;
    }
    // Project each affected triangle against its current one-ring, in the
    // pre-skin frame. Transpose derivatives stay bounded near singular blends.
    // Signed region identifies the arm. A zero-scale arm deliberately parked
    // by an offhand layer must not generate impulses from roundoff at the pole.
    static bool enabled(int region,unsigned hidden)
    {
        return region!=0 && (hidden & (region<0?1u:2u))==0;
    }
    int solve(const Topology& t,int maxPass=12,unsigned hidden=0)
    {
        if(!t.outputs)return 0;
        std::fill(delta.begin(),delta.end(),Point{});
        std::fill(sum.begin(),sum.end(),Point{});
        const auto* w=t.weld.data();
        const int count=int(t.tri.size());
        for(int i=0;i<count;++i)
        {
            const auto& tr=t.tri[i];
            const auto f=fn[i]=face(tr,pos.data());
            for(int j:tr.v)sum[w[j]]=sum[w[j]]+f;
        }
        for(int i=0;i<t.groups;++i)normal[i]=sum[i].unit();
        auto guide=[&](const Face& a){return normal[w[a.v[0]]]+normal[w[a.v[1]]]+normal[w[a.v[2]]];};
        dirty.clear();
        for(int i=0;i<count;++i)if(enabled(t.tri[i].region,hidden) && guide(t.tri[i]).dot(fn[i])<0.f)dirty.push_back(i);
        int projected=0;
        for(int step=0;step<maxPass&&!dirty.empty();++step)
        {
            if(++stamp==0){std::fill(seen.begin(),seen.end(),0);std::fill(marked.begin(),marked.end(),0);stamp=1;}
            fan.clear();local.clear();
            for(int i:dirty)
            {
                const auto& tr=t.tri[i];const Point n=guide(tr).unit();
                const float signedArea=n.dot(fn[i]);
                if(signedArea>=0.f)continue;
                if(++tag==0){std::fill(tagged.begin(),tagged.end(),0);tag=1;}
                changed.clear();
                auto add=[&](int j,Point g)
                {
                    const int k=w[j];if(k>=t.outputs)return;
                    if(tagged[k]!=tag){tagged[k]=tag;changed.push_back(k);slope[k]={};}
                    slope[k]=slope[k]+linear[j].transpose(g);
                };
                auto derive=[&](const Face& a,Point s)
                {
                    for(int c=0;c<3;c++)add(a.v[c],(pos[a.v[(c+1)%3]]-pos[a.v[(c+2)%3]]).cross(s));
                };
                derive(tr,n);
                // At narrow creases the fan normal can turn with the face.
                // Include its derivative instead of repeatedly pushing the same edge.
                if(step>0 || changed.empty())
                {
                    const float scale=1.f/std::sqrt(std::max(guide(tr).sq(),1.e-10f));
                    const Point d=(fn[i]-n*signedArea)*scale;
                    for(int j:tr.v)
                    {
                        int g=w[j];const Point u=normal[g];
                        Point ds=(d-u*u.dot(d))*(1.f/std::sqrt(std::max(sum[g].sq(),1.e-12f)));
                        for(int h=t.start[g];h<t.start[g+1];++h)derive(t.tri[t.adj[h]],ds);
                    }
                }
                float len=0;
                for(int k:changed)
                {
                    // At the travel limit, distribute movement to adjacent free
                    // corners instead of accumulating a clipped outward offset.
                    const float d2=delta[k].sq();
                    const float pull=delta[k].dot(slope[k]);
                    if(d2>.994f*travel[k]*travel[k] && pull>0.f)
                        slope[k]=slope[k]-delta[k]*(pull/d2);
                    len+=slope[k].sq();
                }
                if(len<1.e-14f)continue;
                const float rate=(.00015f+.105f*std::sqrt(fn[i].sq())-signedArea)*(step==0?1.20f:1.07f)/len;
                for(int k:changed)
                {
                    delta[k]=(delta[k]+(slope[k]*rate).limit(.06f)).limit(travel[k]);
                    for(int p=t.start[k];p<t.start[k+1];++p)
                    {
                        const int j=t.adj[p];
                        if(seen[j]!=stamp){seen[j]=stamp;local.push_back(j);}
                    }
                }
                ++projected;
            }
            if(local.empty())break;
            for(int i:local)
            {
                const auto& tr=t.tri[i];
                for(int j:tr.v)
                {
                    const int k=w[j];
                    if(k<t.outputs)pos[j]=x[j]+linear[j].rotate(delta[k]);
                    if(marked[k]!=stamp){marked[k]=stamp;fan.push_back(k);}
                }
                const Point f=face(tr,pos.data());const auto diff=f-fn[i];fn[i]=f;
                for(int j:tr.v)sum[w[j]]=sum[w[j]]+diff;
            }
            if(step+1==maxPass)break;
            dirty.clear();
            for(int k:fan)
            {
                normal[k]=sum[k].unit();
                for(int p=t.start[k];p<t.start[k+1];++p)
                {
                    int j=t.adj[p];if(seen[j]!=stamp){seen[j]=stamp;local.push_back(j);}
                }
            }
            for(int j:local)if(enabled(t.tri[j].region,hidden)&&guide(t.tri[j]).dot(fn[j])<0.f)dirty.push_back(j);
        }
        if(finish(t,hidden,96,projected!=0))++projected;
        return projected;
    }
};
}
