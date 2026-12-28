#pragma once
#include "CoreMinimal.h"
class AActor;
class USkeletalMeshComponent;
class UStaticMeshComponent;

namespace M870TubeMagazineAssets
{
inline constexpr const TCHAR* Part=TEXT("m870_tube_extension");
inline constexpr const TCHAR* MeshPath=TEXT("/Game/Weapons/M870/ExtendedTube20261017/Meshes/SM_M870_ExtendedTube");
inline constexpr const TCHAR* ChokeMeshPath=TEXT("/Game/Weapons/ShotgunMuzzles_20261226/Meshes/SM_CK12F_Choke");
inline constexpr const TCHAR* SuppressorMeshPath=TEXT("/Game/Weapons/ShotgunMuzzles_20261226/Meshes/SM_SV12XLP_Suppressor");
// Measured barrel front rim centerline on SK_M870_MW19_Manny & SK_M870_V7 (component cm);
// SM_M870_ExtendedTube top sits at Z=-74.7551 cm (-17.08 mm below bore -> +3.48 mm clearance).
inline const FVector MuzzleSeat(0.f,-50.9051f,-73.0469f);
UStaticMeshComponent* Configure(AActor* Owner,USkeletalMeshComponent* Host,UStaticMeshComponent* Existing,bool Enabled);
}
