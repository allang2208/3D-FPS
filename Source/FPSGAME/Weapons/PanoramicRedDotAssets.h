#pragma once
#include "CoreMinimal.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"

namespace PanoramicRedDotAssets
{
    inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/PanoramicRedDot_20261220");

    inline constexpr const TCHAR* AllKeys[] = {
        TEXT("Picatinny"),
        TEXT("HK416"),
        TEXT("M16A2"),
        TEXT("ASH12"),
        TEXT("M1911"),
        TEXT("G18"),
        TEXT("PitViper2011"),
        TEXT("DesertEagle"),
        TEXT("DanWesson715"),
        TEXT("RSH12"),
    };

    inline FString MeshPathByKey(const TCHAR* Key)
    {
        return FString::Printf(TEXT("/Game/Weapons/PanoramicRedDot_20261220/Meshes/SM_RD01_%s"), Key);
    }

    // Saiga-12K keeps its dedicated S12K_Game_R3 RD-01 optic & rebuilt rail seat in-place.
    inline const TCHAR* KeyForDefinition(const FString& Definition)
    {
        if (Definition == TEXT("ue_hk416")) return TEXT("HK416");
        if (Definition == TEXT("ue_m16a2")) return TEXT("M16A2");
        if (Definition == TEXT("ue_ash12")) return TEXT("ASH12");
        if (Definition == TEXT("ue_m1911")) return TEXT("M1911");
        if (Definition == TEXT("ue_g18")) return TEXT("G18");
        if (Definition == TEXT("ue_pit_viper2011")) return TEXT("PitViper2011");
        if (Definition == TEXT("ue_desert_eagle")) return TEXT("DesertEagle");
        if (Definition == TEXT("ue_dan_wesson715")) return TEXT("DanWesson715");
        if (Definition == TEXT("ue_rsh12")) return TEXT("RSH12");
        if (Definition == TEXT("ue_m4a1") || Definition == TEXT("ue_svch") || Definition == TEXT("ue_akm")
            || Definition == TEXT("ue_qbz191") || Definition == TEXT("ue_a762") || Definition == TEXT("ue_svd")
            || Definition == TEXT("ue_pkm_lowpoly") || Definition == TEXT("ue_lmg201") || Definition == TEXT("ue_m249")
            || Definition == TEXT("ue_m24") || Definition == TEXT("ue_super90") || Definition == TEXT("ue_m870"))
            return TEXT("Picatinny");
        return nullptr;
    }

    inline FString MeshPath(const FString& Definition)
    {
        const TCHAR* Key = KeyForDefinition(Definition);
        return Key ? MeshPathByKey(Key) : FString();
    }

    inline void Seat(UStaticMeshComponent* Optic, const FString& Definition)
    {
        if (!Optic || !Optic->IsVisible() || !Optic->GetStaticMesh())
            return;
        const TCHAR* Key = KeyForDefinition(Definition);
        if (!Key)
            return;
        const FString TargetName = FString::Printf(TEXT("SM_RD01_%s"), Key);
        if (Optic->GetStaticMesh()->GetFName() == FName(*TargetName))
            return;
        if (UStaticMesh* Model = LoadObject<UStaticMesh>(nullptr, *MeshPathByKey(Key)))
        {
            Optic->EmptyOverrideMaterials();
            Optic->SetStaticMesh(Model);
        }
    }
}
