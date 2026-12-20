"""Offline receiver/authority contract test. Extract live C++ decisions. World, controller and save containers are stand-ins."""
from pathlib import Path
import sys
src,work=map(Path,sys.argv[1:3])
def read(p):return (src/p).read_text(encoding="utf-8-sig")
def fn(text,signature):
    a=text.index(signature)
    return text[a:text.index('\n}',a)+2]
net=read("Multiplayer/ColdSteelHarvestAuthority.cpp")
tools=read("UI/ColdSteelProductionTools.cpp")
ore=read("WorldGeneration/ForestOreHarvest.cpp")
growth=read("UI/ColdSteelTreeGrowth.cpp")
assert 'if(GetWorld()->GetNetMode()==NM_Client)return;' in fn(net,'void UColdSteelSharedInventorySubsystem::AdvanceHarvest')
assert 'ReleaseMatureRocks(*GetWorld(),*M,M->Current,Current)' in net
assert 'constexpr uint64 CoordBits = 28;' in ore
assert 'constexpr int32 RequiredHits = 3;' in read("Production/ProductionResource.h")
assert 'constexpr int32 MineralCount = 5;' in read("WorldGeneration/ForestOreHarvest.h")
methods='\n'.join([fn(growth,'bool UColdSteelStatusModel::IsRockRespawned'),fn(tools,'float UColdSteelStatusModel::RockHealthRatio'),fn(net,'void ReleaseMatureRocks')])
poses='\n'.join(fn(ore,s) for s in ['uint64 EncodeCandidateId','bool IsForestOreCandidate','bool DecodeCandidateId'])
data=r'''
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <set>
#include <string>
#include <vector>
#include <cstdint>
#include <memory>
using uint8=uint8_t; using uint32=uint32_t;using int32=int;using uint64=uint64_t;
struct FString:std::string{using std::string::string;int Len()const{return int(size());} const char* operator*()const{return c_str();}};
struct FMath{template<class T> static T Min(T a,T b){return std::min(a,b);}
template<class T>static T Max(T a,T b){return std::max(a,b);}
template<class T>static T Clamp(T a,T b,T c){return std::clamp(a,b,c);}
static int RoundToInt(double x){return int(std::round(x));}};
struct FCString {static uint64 Strtoui64(const char* s,char**p,int i){return std::strtoull(s,p,i);}};
template<int n>struct TInlineAllocator{};
template<class T,class A=void>struct TArray:std::vector<T>{
using std::vector<T>::vector;void Emplace(T t){this->push_back(t);}bool IsEmpty()const{return this->empty();}
template<class P>void RemoveAll(P p){this->erase(std::remove_if(this->begin(),this->end(),p),this->end());}};
template<class T>struct TSet:std::set<T>{
 void Add(const T& s){this->insert(s);}bool IsEmpty()const{return this->empty();}void Remove(const T&s){this->erase(s);}
 bool Contains(const T& s)const{return this->count(s);}
 struct It{TSet* p;typename std::set<T>::iterator it;bool r=false; operator bool()const{return it!=p->end();}
 const T&operator*()const{return *it;}void RemoveCurrent(){r=true;}void operator++(){if(r){it=p->erase(it);r=false;}else ++it;}};
 It CreateIterator(){return {this,this->begin()};}};
template<class T>struct Table{
 struct Entry{FString Key;T Value;};
 std::vector<Entry> values;
 auto begin() const{return values.begin();}auto end()const{return values.end();}
 const T* Find(const FString& k)const{for(auto& e:values)if(e.Key==k)return &e.Value;return nullptr;}
 T FindRef(const FString& k)const{auto p=Find(k);return p?*p:T{};}
 void Remove(const FString& k){std::erase_if(values,[&](const Entry&e){return e.Key==k;});}
 void set(FString k,T t){Remove(k);values.push_back({k,t});}};
struct FVector2D{double X=0,Y=0;static double DistSquared(FVector2D a,FVector2D b){return (a.X-b.X)*(a.X-b.X)+(a.Y-b.Y)*(a.Y-b.Y);}};
using FVector=FVector2D;
struct APawn{FVector pos; FVector GetActorLocation()const{return pos;}};
struct PC{APawn pawn;APawn* GetPawn(){return &pawn;}};
struct FProductionResource{static constexpr int RequiredHits=3;};
enum NetMode{NM_Standalone,NM_ListenServer,NM_Client};
struct UWorld{NetMode mode; NetMode GetNetMode()const{return mode;}std::vector<std::shared_ptr<PC>> players;
struct It{UWorld* w;size_t i=0;operator bool()const{return i<w->players.size();}
It* operator->(){return this;}void operator++(){++i;}PC* Get(){return w->players[i].get();}};
It GetPlayerControllerIterator(){return {this};}};
struct FColdSteelProfile{Table<double>RockDepletedDay;Table<float> RockHealth;Table<int>HarvestProgress;double TreeGrowthDay=0;};
struct FColdSteelHarvestRemoval{int Layer;FString Id;FVector Location;};
struct FColdSteelSharedInventoryData{FColdSteelProfile Harvest;TArray<FColdSteelHarvestRemoval> HarvestRemovals;};
struct UColdSteelStatusModel{UWorld*w;FColdSteelProfile Current;UWorld*GetWorld()const{return w;}
 double RockRespawnDays()const{return w->mode==NM_Client?.05:7.;}
 bool IsRockRespawned(const FString&)const;float RockHealthRatio(const FString&)const;};
namespace ForestOreHarvest{
constexpr uint64 TagMask=0xF000000000000000ULL,TagValue=0xB000000000000000ULL;
constexpr int MineralShift=56,CoordBits=28,CoordMin=-(1<<27),CoordMax=(1<<27)-1,MineralCount=5;
constexpr uint64 CoordMask=(1ull<<28)-1;
int SignExtend28(uint64 v){return int((v&CoordMask)^0x8000000)-0x8000000;}
''' + poses + '\n}\n' + methods + r'''
FString key(FVector p,int type=0){char k[90];std::snprintf(k,90,"test:v1:1:%016llx",ForestOreHarvest::EncodeCandidateId(type,p));return k;}
int main(){
 UWorld host{NM_ListenServer},guest{NM_Client},solo{NM_Standalone};
 UColdSteelStatusModel h{&host},g{&guest},s{&solo};FColdSteelSharedInventoryData data;
 const FVector a{-81200,42760},b{2019,-31236},c{70213,-96310};auto A=key(a),B=key(b,3),C=key(c);
 for(auto k:{A,B,C}){h.Current.RockDepletedDay.set(k,2.);h.Current.RockHealth.set(k,0.f);h.Current.HarvestProgress.set(k,3);}
 h.Current.RockHealth.set(C,.35f);
 h.Current.TreeGrowthDay=8.99;data.Harvest=h.Current;g.Current=data.Harvest;
 data.HarvestRemovals={{1,A,a},{0,"tree",{0,0}}};
 host.players.push_back(std::make_shared<PC>());host.players.push_back(std::make_shared<PC>());
 host.players.back()->pawn.pos=a;
 auto advance=[&]{ReleaseMatureRocks(host,h,h.Current,data);g.Current=data.Harvest;};
 advance();assert(h.RockHealthRatio(A)==0 && g.RockHealthRatio(A)==0 && g.RockHealthRatio(B)==0);
 h.Current.TreeGrowthDay=data.Harvest.TreeGrowthDay=9.;
 s.Current=h.Current;assert(s.RockHealthRatio(A)==1);
 advance();assert(h.RockHealthRatio(A)==0 && g.RockHealthRatio(A)==0 && g.RockHealthRatio(B)==1 && g.RockHealthRatio(C)==.35f);
 assert(data.HarvestRemovals.size()==2);
 host.players.back()->pawn.pos.X+=4499;
 advance();assert(g.RockHealthRatio(A)==0);
 host.players.back()->pawn.pos.X+=1;
 advance();assert(h.RockHealthRatio(A)==1 && g.RockHealthRatio(A)==1);
 assert(data.HarvestRemovals.size()==1 && data.HarvestRemovals[0].Layer==0);
 assert(!h.Current.HarvestProgress.Find(A)&&!g.Current.RockDepletedDay.Find(A));
 advance();assert(g.RockHealthRatio(A)==1);
 h.Current.RockHealth.set(B,0);h.Current.RockDepletedDay.set(B,2);data.Harvest=h.Current;
 host.players[0]->pawn.pos=b;
 advance();assert(g.RockHealthRatio(B)==0);
 host.players.clear();advance();assert(g.RockHealthRatio(B)==0);
 puts("PASS: different client clock policy, 7-day boundary, 44.99m and 45m, second observer, no pawn, late snapshot, legacy XY, partial HP, tree retention, repeated pass, standalone.");
}'''
(work/'rock_respawn.cpp').write_text(data,encoding='utf8')
