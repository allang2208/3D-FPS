#include "HolographicOpticAssets.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "M4EnergyAccelerator.h"
#include "QBZ191Obsidian.h"
#include "ASH12Eclipse.h"
#include "M16DawnVerdict.h"
#include "M16AstralOrrery.h"

namespace HolographicOpticAssets
{
    const TCHAR* KeyForDefinition(const FString& Definition, bool bAKMRedRidge, bool bCustomRail, bool bDawn)
    {
        if (Definition==TEXT("ue_akm")) return bAKMRedRidge ? TEXT("Picatinny_R5_Ridge") : TEXT("AKM_R5");
        if (Definition==TEXT("ue_m4a1")) return bCustomRail ? TEXT("Picatinny_R5_Energy") : TEXT("Picatinny_R5_M4");
        if (Definition==TEXT("ue_qbz191")) return bCustomRail ? TEXT("Picatinny_R5_QBZ") : TEXT("Picatinny_R5");
        if (Definition==TEXT("ue_ash12")) return bCustomRail ? TEXT("ASH12_R5_Rose") : TEXT("ASH12_R5");
        if (Definition==TEXT("ue_hk416")) return TEXT("HK416_R5");
        if (Definition==M16AstralOrrery::Weapon)
            return bCustomRail ? TEXT("M16A2_R5_Astral") : (bDawn ? TEXT("M16A2_R5_Dawn") : TEXT("M16A2_R5"));
        if (Definition==TEXT("ue_m1911")) return TEXT("M1911_R5");
        if (Definition==TEXT("ue_g18")) return TEXT("G18_R5");
        if (Definition==TEXT("ue_pit_viper2011")) return TEXT("PitViper2011_R5");
        if (Definition==TEXT("ue_desert_eagle")) return TEXT("DesertEagle_R5");
        if (Definition==TEXT("ue_dan_wesson715")) return TEXT("DanWesson715_R5");
        if (Definition==TEXT("ue_a762")) return TEXT("Picatinny_R5_A762");
        if (Definition==TEXT("ue_pkm_lowpoly")) return TEXT("Picatinny_R5_PKM");
        if (Definition==TEXT("ue_lmg201")) return TEXT("Picatinny_R5_LMG");
        if (Definition==TEXT("ue_m249")) return TEXT("Picatinny_R5_M249");
        if (Definition==TEXT("ue_m24")) return TEXT("Picatinny_R5_M24");
        if (Definition==TEXT("ue_super90")) return TEXT("Picatinny_R5_S90");
        if (Definition==TEXT("ue_saiga12k") || Definition==TEXT("ue_m870")) return TEXT("Picatinny_R5_Short");
        if (Definition==TEXT("ue_svch") || Definition==TEXT("ue_svd") || Definition==TEXT("ue_725")) return TEXT("Picatinny_R5");
        return nullptr;
    }

    FString MeshPath(const FString& Definition, bool bAKMRedRidge, const FString& Body)
    {
        const bool bCustom=(Definition==M4EnergyAccelerator::Weapon && Body==M4EnergyAccelerator::Id)
            || (Definition==M16AstralOrrery::Weapon && Body==M16AstralOrrery::Id)
            || (Definition==ASH12Eclipse::Weapon && Body==ASH12Eclipse::RoseId)
            || (Definition==QBZ191Obsidian::Weapon && (Body==QBZ191Obsidian::Id || Body==QBZ191Argent::Id));
        const TCHAR* Key=KeyForDefinition(Definition,bAKMRedRidge,bCustom,Body==M16DawnVerdict::Id);
        return Key ? MeshPathByKey(Key) : FString();
    }

    void Seat(UStaticMeshComponent* Optic, const FString& Definition, bool bAKMRedRidge,
                     const USkeletalMeshComponent* Host)
    {
        if (!Optic || !Optic->IsVisible() || !Optic->GetStaticMesh()) return;
        const bool bCustom=Host && ((Definition==M4EnergyAccelerator::Weapon && M4EnergyAccelerator::InstalledOn(Host))
            || (Definition==M16AstralOrrery::Weapon && M16AstralOrrery::InstalledOn(Host))
            || (Definition==ASH12Eclipse::Weapon && ASH12Eclipse::RoseOn(Host))
            || (Definition==QBZ191Obsidian::Weapon && QBZ191Obsidian::CustomOn(Host)));
        const bool bDawn=Host && Definition==M16DawnVerdict::Weapon && M16DawnVerdict::InstalledOn(Host);
        const TCHAR* Key=KeyForDefinition(Definition,bAKMRedRidge,bCustom,bDawn);
        if (!Key || Optic->GetStaticMesh()->GetFName()==FName(*FString::Printf(TEXT("SM_HX10_%s"),Key))) return;
        if (UStaticMesh* Model=LoadObject<UStaticMesh>(nullptr,*MeshPathByKey(Key)))
        {
            Optic->EmptyOverrideMaterials();
            Optic->SetStaticMesh(Model);
        }
    }
}
