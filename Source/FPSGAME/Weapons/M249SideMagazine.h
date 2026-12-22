#pragma once
#include "CoreMinimal.h"
#include "M249MW19Assets.h"
class AActor;
class USkeletalMeshComponent;
class UStaticMeshComponent;
namespace M249SideMagazine
{
inline bool Supports(const FString& Id)
{return Id==TEXT("m249_side_mag_30")||Id==TEXT("m249_side_mag_45");}
inline FString MeshPath(const FString& Id)
{return TEXT("/Game/Weapons/M249/SideMagazine20261108/Meshes/SM_")+Id;}
// Deprecated: SM_M249_SidePort adapter removed (2026-12-21); magazines seat directly in the native receiver STANAG magwell.
inline constexpr const TCHAR* PortMesh=TEXT("/Game/Weapons/M249/SideMagazine20261108/Meshes/SM_M249_SidePort");
inline FString AnimationPath(bool Empty)
{return M249MW19Assets::AnimationPath(Empty?TEXT("reload_smag_empty"):TEXT("reload_smag"));}
// Contacts in the authored MW19 M249 side-magazine clips (60 Hz).
inline constexpr float Out=M249MW19Assets::SideMagOut, Insert=M249MW19Assets::SideMagInsert, Seat=M249MW19Assets::SideMagInsert;
inline constexpr float EmptyInsert=M249MW19Assets::SideMagEmptyInsert, CycleBegin=M249MW19Assets::SideMagEmptyCycleBegin;
inline constexpr float ChargePull=M249MW19Assets::SideMagChargePull, ChargeRear=M249MW19Assets::SideMagChargeRear;
inline constexpr float ChargePush=M249MW19Assets::SideMagChargePush, ChargeClosed=M249MW19Assets::SideMagChargeClosed;
inline constexpr float HiddenBegin=M249MW19Assets::SideMagHideBegin, HiddenEnd=M249MW19Assets::SideMagHideEnd;
inline constexpr float EmptyHiddenBegin=M249MW19Assets::SideMagEmptyHideBegin, EmptyHiddenEnd=M249MW19Assets::SideMagEmptyHideEnd;
UStaticMeshComponent* Configure(AActor* Owner,USkeletalMeshComponent* Host,UStaticMeshComponent* Existing,const FString& Id,bool Enabled);
void RemovePort(AActor* Owner);
}
