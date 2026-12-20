"""Run production price, replication-mask, kettle reservation and turret balance code with local fixtures."""
from pathlib import Path
import sys
src,work=map(Path,sys.argv[1:3])
def get(name):return (src/name).read_text(encoding='utf-8-sig')
def method(body,name):
    i=body.index(name)
    return body[i:body.index('\n}',i)+2]
authority=get('Multiplayer/ColdSteelHarvestAuthority.cpp')
transfer=method(authority,'bool UColdSteelSharedInventorySubsystem::RecordTurretTransfer')
balanced=method(authority,'bool TurretTransfersBalanced')
oil=method(get('WorldGeneration/VillageHotOil.cpp'),'bool AVillageOilKettle::TryDrawOil')
prices=get('WorldGeneration/VillageSiegeUpgrades.h').split('namespace VillageSiegeUpgrades',1)[1]
assert authority.index('if(!TurretTransfersBalanced(') < authority.index('if(!Commit(M,Guest,MoveTemp(Staged)')
wall=get('Building/VoxelBuildWorldPrefab.cpp')
assert 'Dismantler!=ActorPawn' in wall and 'ActorPawn->GetPlayerState()!=UndoPlayer' in wall
assert 'if(!Turret->EjectWeaponSafely(Dismantler,' in wall and 'DropMountedItem(bNetworkTransaction)' in wall
cpp=r'''
#include <cassert>
#include <cstdio>
#include <map>
#include <algorithm>
#include <string>
#include <cmath>
#include <cstdint>
#include <vector>
#define TEXT(x) x
using uint8=uint8_t;using uint64=uint64_t;using uint16=uint16_t;using int32=int;using int64=int64_t;using TCHAR=char;
struct FMath{
template<class T>static constexpr T Clamp(T v,T a,T b){return std::clamp(v,a,b);}
template<class T>static constexpr T Min(T a,T b){return std::min(a,b);}
template<class T>static constexpr T Max(T a,T b){return std::max(a,b);}
static int RoundToInt(double v){return int(std::round(v));} static int CeilToInt(double v){return int(std::ceil(v));}
};
namespace VillageSiegeUpgrades '''+prices+r'''
struct FString:std::string{using std::string::string;bool IsEmpty()const{return empty();}};
struct FColdSteelItem{FString InstanceId;FString Definition;int Count;int Place;FString Container;};
template<class T>struct TArray:std::vector<T>{
 using std::vector<T>::vector;
 template<class P>bool ContainsByPredicate(P p)const{return std::any_of(this->begin(),this->end(),p);}
 T& Add_GetRef(T v){this->push_back(v);return this->back();}
};
struct FColdSteelProfile{TArray<FColdSteelItem> Items;};
struct Pair{FColdSteelProfile Value;};
struct FColdSteelSharedInventoryData{TArray<FColdSteelItem> Drops;TArray<Pair> Containers;};
struct UColdSteelSharedInventorySubsystem{
 bool blocked=false;bool IsBuildingSaveBlocked(){return blocked;}
 FColdSteelSharedInventoryData Current;
 TArray<FColdSteelItem>* ActiveTurretTransfers=nullptr;
 bool RecordTurretTransfer(const FColdSteelItem&,bool);};
''' + transfer+'\n'+balanced+r'''
struct ATemperateHillsWorld{VillageSiegeUpgrades::FRanks ranks;auto GetAllSiegeRanks()const{return ranks;}};
struct UVillageDefenseState{double time=0;void SetOilReadyTime(int,double t){time=t;}};
struct TestWorld{double time=3;UVillageDefenseState s; template<class T>T*GetSubsystem(){return &s;}};
double WorldClock(TestWorld*w){return w->time;}
template<class T> T* Cast(T* v){return v;}
struct AVillageOilKettle{
 double DrawReadyAt=0;bool auth=true,power=true,detached=false;int serial=0;ATemperateHillsWorld village; TestWorld world;
 bool HasAuthority(){return auth;} float GetHealth(){return 10.f;} bool IsActorBeingDestroyed(){return false;}
 bool ActorHasTag(const char*){return detached;}TestWorld*GetWorld(){return &world;}
 ATemperateHillsWorld*GetOwner(){return &village;} void FlushNetDormancy(){} int GetPlacedId(){return 4;}
 void ForceNetUpdate(){++serial;} bool TryDrawOil();
};
namespace TownEnergy {bool Powered(AVillageOilKettle*k){return k->power;}}
''' +oil+r'''
int main(){
 using namespace VillageSiegeUpgrades;
 int steps=0,packs=0;FRanks ranks{};
 for(int i=0;i<Count;++i){
  int last=0;for(int k=0;k<MaxRank(i);++k){
   auto q=Quote(i,k);assert(q.Souls>last);last=q.Souls;
   if(MaxRank(i)==15)assert(q.Packs==((k+1)%5==0?(k+1)/5:0));
   ranks=SetRank(ranks,i,k+1);assert(Rank(ranks,i)==k+1);
   ++steps;packs+=q.Packs;
  }
  assert(Quote(i,MaxRank(i)).Souls==0);
 }
 for(int i=0;i<Count;i++)assert(Rank(ranks,i)==MaxRank(i));
 assert(LightMarkPercent(0)==4&&LightMarkPercent(8)==20);
 for(int k=0;k<=5;++k){
  AVillageOilKettle o;o.village.ranks=SetRank({},OilDrawIdx,k);
  o.auth=false;assert(!o.TryDrawOil());o.auth=true;o.power=false;assert(!o.TryDrawOil());o.power=true;
  assert(o.TryDrawOil());assert(!o.TryDrawOil());assert(o.serial==1);
  assert(o.world.s.time==3+20-2*k);
  o.world.time=o.world.s.time-.001;assert(!o.TryDrawOil());
  o.world.time+=.001;assert(o.TryDrawOil());assert(o.serial==2);
  o.world.time+=100;o.detached=true;assert(!o.TryDrawOil());
 }
 FColdSteelItem gun{"gun-A","ue_akm",1,0,""};
 for(int destination:{0,4,5,2}){
  TArray<FColdSteelItem> list;
  UColdSteelSharedInventorySubsystem net;net.ActiveTurretTransfers=&list;
  auto out=gun;out.Place=destination;
  FColdSteelProfile before,after;FColdSteelSharedInventoryData data;
  assert(net.RecordTurretTransfer(gun,destination==2));assert(!net.RecordTurretTransfer(gun,destination==2));
  auto ok=[&](){return TurretTransfersBalanced(list,before,after,data);};
  assert(!ok());
  if(destination==2)data.Drops.push_back(out);else after.Items.push_back(out);
  assert(ok());before.Items.push_back(gun);assert(!ok());before.Items.clear();
  auto copy=gun;copy.Place=2;data.Drops.push_back(copy);assert(!ok());data.Drops.pop_back();
  after.Items.push_back(gun);assert(!ok());after.Items.pop_back();assert(ok());
 }
 UColdSteelSharedInventorySubsystem net;TArray<FColdSteelItem> list;net.ActiveTurretTransfers=&list;
 net.Current.Drops.push_back(gun);assert(!net.RecordTurretTransfer(gun,false));net.Current.Drops.clear();
 net.Current.Containers.push_back(Pair{{{gun}}});assert(!net.RecordTurretTransfer(gun,false));
 printf("PASS: %d tracks, %d upgrades, %d packs. 6 oil cooldown levels, second draw denied, expiry, no power, detached and guest authority gates. 4 destinations, missing/duplicate/cross-ledger gun rejected. Simulated inputs only.\n",Count,steps,packs);
}'''
(work/'defense_rules.cpp').write_text(cpp.replace('SetRank({},OilDrawIdx,k)','SetRank(FRanks{},OilDrawIdx,k)'),encoding='utf8')
