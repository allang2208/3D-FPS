// Offline CPU evaluation of exported animation keys and saved V10 skinning.
// No editor/runtime dependencies. All positions are centimetres in component space.
#include "../../../Source/FPSGAME/Characters/FPSArmSurfaceSolve.h"
#include <algorithm>
#include <cmath>
#include <vector>
#include <cstring>
#include <cstdint>
using namespace std;
struct V {
    double x,y,z;
    V operator+(V a)const{return {x+a.x,y+a.y,z+a.z};}
    V operator-(V a)const{return {x-a.x,y-a.y,z-a.z};}
    V operator*(double f)const{return {x*f,y*f,z*f};}
    V mul(V a)const{return {x*a.x,y*a.y,z*a.z};}
    double dot(V a)const{return x*a.x+y*a.y+z*a.z;}
    V cross(V a)const{return {y*a.z-z*a.y,z*a.x-x*a.z,x*a.y-y*a.x};}
    double sq()const{return dot(*this);}
    V unit()const{double a=sq();return a>1.e-26?(*this)*(1/sqrt(a)):V{};}
};
struct Q{
    double x,y,z,w;
    Q inv()const{return {-x,-y,-z,w};}
    Q operator*(const Q& a)const{
        return {w*a.x+x*a.w+y*a.z-z*a.y,w*a.y+y*a.w+z*a.x-x*a.z,w*a.z+z*a.w+x*a.y-y*a.x,w*a.w-x*a.x-y*a.y-z*a.z};
    }
    V rotate(V a)const{V u{x,y,z};V c=u.cross(a);return a+(c*w+u.cross(c))*2.;}
    Q unit()const{double r=1/sqrt(x*x+y*y+z*z+w*w);return {x*r,y*r,z*r,w*r};}
};
struct Pose{V p;Q q;V s;};
struct Xf { V ax,ay,az,p;
    V rotate(V v)const{return ax*v.x+ay*v.y+az*v.z;}
    V apply(V v)const{return p+rotate(v);}
};
static constexpr double D=57.29577951308232;
static double sat(double x){return clamp(x,0.,1.);}
static double angle(V a,V b){return acos(clamp(a.unit().dot(b.unit()),-1.,1.))*D;}
static double tent(double x,double a,double b,double c){return x<b?sat((x-a)/max(1.e-6,b-a)):sat((c-x)/(c-b));}
static void signature(const int* ix,const Pose* bind,const Pose* pose,double* sig){
    if(ix[0]<0){fill(sig,sig+9,0.);return;}
    auto P=[&](int i){return pose[ix[i]].p;};
    auto R=[&](int i){return bind[ix[i]].p;};
    V f=(R(4)-R(2)).unit(),rad=R(5)-R(14);rad=(rad-f*f.dot(rad)).unit();
    V h=bind[ix[3]].q.rotate(pose[ix[3]].q.inv().rotate((P(4)-P(2)).unit()));
    sig[0]=angle(P(1)-P(0),P(2)-P(1));
    sig[1]=atan2(-h.dot(f.cross(rad)),h.dot(f))*D;sig[2]=atan2(h.dot(rad),h.dot(f))*D;
    Q rel=pose[ix[1]].q.inv()*pose[ix[2]].q*bind[ix[2]].q.inv()*bind[ix[1]].q;
    double a=V{rel.x,rel.y,rel.z}.dot(bind[ix[1]].q.inv().rotate((R(2)-R(1)).unit()));
    sig[3]=2*D*atan2(rel.w<0?-a:a,abs(rel.w));
    for(int j=0;j<4;j++){
        int k=5+3*j;
        sig[4+j]=max(0.,angle(P(k+1)-P(k),P(k+2)-P(k+1))-angle(R(k+1)-R(k),R(k+2)-R(k+1)));
    }
    sig[8]=angle(R(1)-R(0),R(2)-R(1));
}
static double weight(const double* m,const double* s){
    const double sigmas[]={12.,12.,10.,20.,15.,15.,15.,15.};
    const double elbow=s[0],f=s[1],d=s[2],rest=s[8];
    double k=sat((max(abs(f),abs(d))-95)/40.),sane=1.-k*k*(3-2*k);
    switch(int(m[1])){
    case 20:return rest>21?sat((rest-elbow)/(rest-20)):0;
    case 75:return tent(elbow,rest,75,110);
    case 110:return tent(elbow,75,110,135);
    case 135:return sat((elbow-110)/25);
    case 1:return sat(f/40)*sane;case 2:return sat(-f/40)*sane;
    case 3:return sat(d/20)*sane;case 4:return sat(-d/35)*sane;
    case 5:case 6:{
        double dist=0;for(int j=m[1]==5?4:0;j<8;j++){
            double delta=s[j]-m[j+2];
            if(j==3)delta=remainder(delta,360.);
            double norm=delta/(m[1]==5?12.:sigmas[j]);dist+=norm*norm;
        }
        return dist>13.81551?0:exp(-.5*dist);
    }
    default:return 0;
    }
}
struct Face {int a,b,c,code;};
struct Influence{int idx;float wt;};
struct Delta{int i;float x,y,z;};
struct Metric {int l,r,wl,wr,front,wfront;float flexL,devL,flexR,devR,elbowL,elbowR;};
static_assert(sizeof(Pose)==80 && sizeof(Metric)==48);
extern "C" __declspec(dllexport) int scan(int nf,int nb,int nv,int nt,int nm,
 const int* parents,const int* ix,const Pose* ref,const Pose* locals,const V* rest,
 const Influence* skin,const Face* tri,const int* weld,const double* meta,const int* index,const Delta* delta,
 Metric* metrics,int* totals,unsigned char* worst,Pose* savePose,int outputs,int passes,float* diag){
    using ArmFold::Topology;using ArmFold::Work;using ArmFold::Point;
    Topology topology;
    topology.groups=1+*max_element(weld,weld+nv);topology.outputs=outputs;
    topology.weld.assign(weld,weld+nv);topology.rest.resize(nv);
    for(int i=0;i<nt;i++)topology.tri.push_back({{tri[i].a,tri[i].b,tri[i].c},tri[i].code});
    topology.index();Work work;work.init(topology);
    vector<Pose> pose(nb);vector<Xf> mats(nb);vector<V> P(nv),X(nv),norm(nv),fn(nt);
    for(int f=0;f<nf;f++){
        auto& met=metrics[f];met={};
        for(int i=0;i<nb;i++){
            const Pose& l=locals[f*nb+i];const int parent=parents[i];
            if(parent>=i)return 1;
            Pose b=l;
            if(parent>=0){
                auto& pa=pose[parent];
                b={pa.p+pa.q.rotate(l.p.mul(pa.s)),pa.q*l.q,pa.s.mul(l.s)};
            }
            b.q=b.q.unit();pose[i]=b;
            Q rot=b.q*ref[i].q.inv();
            auto& M=mats[i];auto rs=ref[i].s;
            if(!isfinite(rot.w)||!isfinite(b.p.sq())||abs(rs.x*rs.y*rs.z)<1e-14)return 2;
            M.ax=rot.rotate({b.s.x/rs.x,0,0});M.ay=rot.rotate({0,b.s.y/rs.y,0});M.az=rot.rotate({0,0,b.s.z/rs.z});
            M.p=b.p-M.rotate(ref[i].p);
        }
        if(savePose)memcpy(savePose+f*nb,pose.data(),nb*sizeof(Pose));
        double sig[18];signature(ix,ref,pose.data(),sig);signature(ix+17,ref,pose.data(),sig+9);
        met.flexL=float(sig[1]);met.devL=float(sig[2]);met.flexR=float(sig[10]);met.devR=float(sig[11]);met.elbowL=float(sig[0]);met.elbowR=float(sig[9]);
        memcpy(X.data(),rest,nv*sizeof(V));
        for(int m=0;m<nm;m++){
            const double* row=meta+10*m;
            double w=weight(row,sig+9*int(row[0]));
            if(w<.0001)continue;
            for(int i=index[m];i<index[m+1];i++){
                const Delta& d=delta[i];
                X[d.i]=X[d.i]+V{d.x,d.y,d.z}*w;
            }
        }
        for(int i=0;i<nv;i++){
            V sum={};
            for(int k=0;k<12;k++){
                const auto b=skin[i*12+k];if(!b.wt)break;
                sum=sum+mats[b.idx].apply(X[i])*b.wt;
            }
            P[i]=sum;
        }
        if(outputs){
            for(int i=0;i<nv;i++){
                work.x[i]=work.pos[i]={(float)P[i].x,(float)P[i].y,(float)P[i].z};
                auto& M=work.linear[i];M={};
                if(weld[i]>=outputs)continue;
                for(int j=0;j<12;j++){
                    auto b=skin[12*i+j];if(!b.wt)break;
                    const auto& a=mats[b.idx];
                    auto C=[&](V x){return Point{float(x.x*b.wt),float(x.y*b.wt),float(x.z*b.wt)};};
                    M.x=M.x+C(a.ax);M.y=M.y+C(a.ay);M.z=M.z+C(a.az);
                }
            }
            int n=work.solve(topology,passes);
            float peak=0;int changed=0;
            for(auto x:work.delta){peak=max(peak,x.sq());changed+=(x.sq()>1.e-12);}
            if(diag){diag[3*f]=diag[3*f+1]=diag[3*f+2]=0.f;}
            if(n>0)for(int j=0;j<nv;j++)if(weld[j]<outputs){
                Point q=work.delta[weld[j]];
                auto quant=[](float v){return abs(v)<.00005f?0.f:v;};
                auto d=work.linear[j].rotate({quant(q.x),quant(q.y),quant(q.z)});
                P[j]=P[j]+V{d.x,d.y,d.z};
            }
        }
        fill(norm.begin(),norm.end(),V{});
        for(int i=0;i<nt;i++){
            auto t=tri[i];V n=(P[t.b]-P[t.a]).cross(P[t.c]-P[t.a]);fn[i]=n;
            for(int v:{weld[t.a],weld[t.b],weld[t.c]})norm[v]=norm[v]+n;
        }
        for(int i=0;i<nv;i++)norm[i]=norm[i].unit();
        for(int i=0;i<nt;i++){
            auto t=tri[i];if(!t.code)continue;
            V n=norm[weld[t.a]]+norm[weld[t.b]]+norm[weld[t.c]];
            if(fn[i].dot(n)>=0)continue;
            if(diag){
                V a=P[t.a],b=P[t.b],c=P[t.c];
                const double twice=sqrt(fn[i].sq()),edge=sqrt(max({(a-b).sq(),(a-c).sq(),(b-c).sq()}));
                const double tilt=max(0.,-fn[i].unit().dot(n.unit()));
                const double height=10.*twice/max(1e-15,edge);
                diag[f*3]=max(diag[f*3],float(height*tilt));
                diag[f*3+1]=max(diag[f*3+1],float(50.*twice));
                diag[f*3+2]=max(diag[f*3+2],float(height));
            }
            totals[i]++;if(worst)worst[f*nt+i]=1;
            bool wr=abs(t.code)==2;
            if(t.code<0){met.l++;met.wl+=wr;}else{met.r++;met.wr+=wr;}
            V p=P[t.a]+P[t.b]+P[t.c];
            if(abs(p.x)<-1.73205*p.y&&abs(p.z)<-p.y){met.front++;met.wfront+=wr;}
        }
    }
    return 0;
}
