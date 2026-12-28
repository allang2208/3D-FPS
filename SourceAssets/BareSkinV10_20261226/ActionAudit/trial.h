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
    // Project each affected triangle against its current one-ring, in the
    // pre-skin frame. Transpose derivatives stay bounded near singular blends.
    int solve(const Topology& t,int maxPass=12)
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
        for(int i=0;i<count;++i)if(t.tri[i].region && guide(t.tri[i]).dot(fn[i])<0.f)dirty.push_back(i);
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
            for(int j:local)if(t.tri[j].region&&guide(t.tri[j]).dot(fn[j])<0.f)dirty.push_back(j);
        }
        return projected;
    }
};
}
