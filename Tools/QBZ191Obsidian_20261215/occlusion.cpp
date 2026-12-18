// Atlas ray bake for the illustrated prop. Libraries from the UE distribution.
#include <embree4/rtcore.h>
#include <cmath>
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <vector>
#include <omp.h>
struct V {float x,y,z;
 V operator+(V v)const{return {x+v.x,y+v.y,z+v.z};}
 V operator-(V v)const{return {x-v.x,y-v.y,z-v.z};}
 V operator*(float a)const{return {x*a,y*a,z*a};}
 float dot(V v)const{return x*v.x+y*v.y+z*v.z;}
 V cross(V v)const{return {y*v.z-z*v.y,z*v.x-x*v.z,x*v.y-y*v.x};}
 float len()const{return sqrtf(dot(*this));}
 V norm()const{return *this*(1.f/std::max(len(),.000000001f));}
};
struct UV {float x,y;};
struct Tri {V p[3];UV uv[3];V n;float edge[3];float surf,atlas;};
struct Px {V p;V n;float material,ao,edge;};
static_assert(sizeof(Tri)==23*4);
extern "C" __declspec(dllexport) int shade(const Tri *ts,int num,int skip,int atlas,int N,int samples,Px *dest){
 auto dev=rtcNewDevice("threads=12");if(!dev)return -1;
 auto scene=rtcNewScene(dev);
 auto geo=rtcNewGeometry(dev,RTC_GEOMETRY_TYPE_TRIANGLE);
 auto* vv=(V*)rtcSetNewGeometryBuffer(geo,RTC_BUFFER_TYPE_VERTEX,0,RTC_FORMAT_FLOAT3,12,num*3);
 auto* ii=(unsigned*)rtcSetNewGeometryBuffer(geo,RTC_BUFFER_TYPE_INDEX,0,RTC_FORMAT_UINT3,12,num);
 for(int i=0;i<num;i++)for(int k=0;k<3;k++){
  vv[3*i+k]=ts[i].p[k];ii[3*i+k]=(ts[i].surf==skip?0:3*i+k);
 }
 rtcCommitGeometry(geo);rtcAttachGeometry(scene,geo);rtcReleaseGeometry(geo);rtcCommitScene(scene);
 if(auto err=rtcGetDeviceError(dev);err!=RTC_ERROR_NONE)return -2;
 for(int i=0;i<num;++i){
  const auto& t=ts[i];if((int)t.atlas!=atlas)continue;
  auto a=t.uv[0],b=t.uv[1],c=t.uv[2];
  double den=(b.y-c.y)*(a.x-c.x)+(c.x-b.x)*(a.y-c.y);
  if(fabs(den)<1e-9)continue;
  int left=std::max(0,int(std::min({a.x,b.x,c.x}))),right=std::min(N-1,int(std::max({a.x,b.x,c.x})));
  int top=std::max(0,int(std::min({a.y,b.y,c.y}))),bottom=std::min(N-1,int(std::max({a.y,b.y,c.y})));
  const V* p=t.p;
  const float area=(p[0]-p[2]).cross(p[1]-p[2]).len();
  const float d0=area/std::max(.000001f,(p[1]-p[2]).len());
  const float d1=area/std::max(.000001f,(p[0]-p[2]).len());
  const float d2=area/std::max(.000001f,(p[0]-p[1]).len());
  for(int y=top;y<=bottom;y++)for(int x=left;x<=right;x++){
    double u=((b.y-c.y)*(x+.5-c.x)+(c.x-b.x)*(y+.5-c.y))/den;if(u<-.0000001||u>1.000001)continue;
    double v=((c.y-a.y)*(x+.5-c.x)+(a.x-c.x)*(y+.5-c.y))/den;if(v<-.0000001||u+v>1.000001)continue;
    float w=float(1-u-v);auto& out=dest[y*N+x];
    out.p=p[0]*float(u)+p[1]*float(v)+p[2]*w;out.n=t.n;out.material=1+t.surf;
    out.edge=std::max({t.edge[0]*expf(-float(u)*d0*3.1f),t.edge[1]*expf(-float(v)*d1*3.1f),t.edge[2]*expf(-w*d2*3.1f)});
  }
 }
 std::vector<V> dirs;
 for(int i=0;i<samples;i++){
  float f=(i+.5f)/samples,t=i*2.399963f;
  dirs.push_back({sqrtf(f)*cosf(t),sqrtf(f)*sinf(t),sqrtf(1-f)});
 }
 #pragma omp parallel for schedule(dynamic, 2048) num_threads(12)
 for(int k=0;k<N*N;k++){
    auto& p=dest[k];if(!p.material)continue;
    V n=p.n;V U=n.cross(fabs(n.z)<.91?V{0,0,1}:V{1,0,0}).norm(),Vn=n.cross(U);
    V start=p.p+n*.039f;
    unsigned hash=unsigned(k)*747796405u+2891336453u; hash=((hash>>((hash>>28u)+4u))^hash)*277803737u;hash=(hash>>22)^hash;
    float angle=hash*1.4629181e-9f;
    V A=U*cosf(angle)+Vn*sinf(angle),B=n.cross(A);
    float count=0;
    for(int j=0;j<samples;j++){
        V d=dirs[j],q=A*d.x+B*d.y+n*d.z;
        RTCRay ray={};ray.org_x=start.x;ray.org_y=start.y;ray.org_z=start.z;
        ray.dir_x=q.x;ray.dir_y=q.y;ray.dir_z=q.z;ray.tnear=.027f;ray.tfar=6.f+float(j%5)*5.2f;
        ray.mask=~0u;rtcOccluded1(scene,&ray);count+=float(ray.tfar<0);
    }
    p.ao=1.f-count/samples;
 }
 rtcReleaseScene(scene);rtcReleaseDevice(dev);
 return 0;
}
