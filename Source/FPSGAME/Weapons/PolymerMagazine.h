#pragma once
#include "CoreMinimal.h"
class UStaticMeshComponent;
class USkeletalMeshComponent;
class AActor;

namespace PolymerMagazine
{
    // Keep the V5 ID for existing gear, saved presets and learned blueprints.
    inline constexpr const TCHAR* Standard=TEXT("qbz191_obsidian_magazine");
    inline constexpr const TCHAR* Extended=TEXT("polymer_extended_magazine");
    inline constexpr int32 DataIndex=15;
    inline constexpr int32 MaxVisible=50;
    inline bool IsOption(const FString& Id){return Id==Standard || Id==Extended;}
    inline bool Supports(const FString& Def){return Def==TEXT("ue_qbz191")||Def==TEXT("ue_lmg201");}
    inline bool SupportsName(FName Def){return Def==TEXT("ue_qbz191")||Def==TEXT("ue_lmg201");}
    const TCHAR* MeshPath(bool b201,bool bExtended);
    int32 Capacity(const UStaticMeshComponent* Part);
    void Show(UStaticMeshComponent* Part,int32 Rounds);
    void CopyCount(const UStaticMeshComponent* From,UStaticMeshComponent* To);
    bool Attach(AActor* Owner,USkeletalMeshComponent* Rifle,UStaticMeshComponent*& Part,bool b201,bool bExtended,int32 Rounds);
}
