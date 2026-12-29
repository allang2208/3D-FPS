#include "Saiga12KAttachments.h"
#include "M24Attachments.h"
#include "SniperSkeletonStock.h"
#include "WeaponGripProfile.h"
#include "HK416Attachments.h"
#include "QBZ191Obsidian.h"
#include "Super90RearGripAssets.h"
#include "M870FurnitureAssets.h"
#include "HK416WeaponAssets.h"
#include "AR416Furniture.h"
#include "LMG201Attachments.h"
#include "../FPSGAMECharacter.h"
#include "A762Attachments.h"
#include "PKMAttachments.h"
#include "M249Attachments.h"
#include "M16Attachments.h"
#include "AKMSovietCalibration.h"
#include "AKMBodyExterior.h"
#include "M4EnergyAccelerator.h"
#include "RearGripStandardSRGI1.h"
#include "DanWesson715FittedParts.h"
#include "PistolGripSurface.h"
#include "M1911SplitBolt.h"
#include "PitViperVenomBite.h"
#include "M1911DeadeyeBounty.h"
#include "RSH12HeavyGrip.h"
#include "GunsmithSystem.h"
#include "Engine/GameInstance.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Rendering/SkeletalMeshRenderData.h"

namespace
{
bool IsFactoryRearGrip(const FName& Slot)
{
    const FString Name=Slot.ToString();
    return Name.Contains(TEXT("Grip_Default"))||Name.Contains(TEXT("FactoryRearGrip"))||Name==TEXT("M_M16_PistolGrip");
}
}

UWeaponGripProfile* AFPSGAMECharacter::M24MeleeHandProfile(UWeaponGripProfile* SharedGrip) const
{
    const bool Extended = MagazineAttachmentId == M24Attachments::ExtendedMagazine;
    auto* Carbon = WeaponGripProfiles.FindRef(SniperSkeletonStock::M24CarbonMeleeSlot(Extended)).Get();
    return Carbon && SharedGrip && Carbon->Family == SharedGrip->Family ? Carbon : SharedGrip;
}

void AFPSGAMECharacter::SetGunsmithRearGrip(const FString& Variant, const FGunsmithWeapon* Weapon, const FString& GripBody)
{
    RearGripStandardSRGI1::ClearAdapter(AKMViewmodel);
    if (!M4EnergyAccelerator::InstalledOn(AKMViewmodel))
        M4EnergyAccelerator::ConfigureRearGripExtension(this, AKMViewmodel, RearGripAttachment, Variant, false);
    if(M249WeaponAssets::Matches(AKMViewmodel))
    {
        const bool bUseM249Grip=bInventoryWeaponReady&&M249Attachments::IsRearGrip(Variant);
        if(bUseM249Grip&&RearGripStandardSRGI1::IsStandardizedForHost(AKMViewmodel,StockAttachment,Variant))
            RearGripAttachment=RearGripStandardSRGI1::Configure(this,AKMViewmodel,StockAttachment,RearGripAttachment,Variant,true);
        else
            RearGripAttachment=M249Attachments::Configure(this,AKMViewmodel,RearGripAttachment,Variant,bUseM249Grip);
        M249Attachments::FactorySection(AKMViewmodel,TEXT("M249_Factory_RearGrip"),!(RearGripAttachment&&RearGripAttachment->IsVisible()));
        return;
    }
    if(IsM24Weapon())
    {
        // The body is assembled first for equipped, preview and pickup rigs.
        // Only M24 Advanced Action (`PrismHandstop`) unlocks aftermarket rear grips.
        // A direct skeleton/carbon stock still needs its default grip when locked.
        const FString GripVariant=PrismHandstop?Variant:FString();
        for (const bool Extended : {false, true})
            WeaponGripProfiles.Remove(SniperSkeletonStock::M24CarbonMeleeSlot(Extended));
        if(bInventoryWeaponReady&&SniperSkeletonStock::UsesM24DirectStock(StockAttachment))
        {
            if(RearGripStandardSRGI1::IsStandardizedForHost(AKMViewmodel,StockAttachment,GripVariant))
                RearGripAttachment=RearGripStandardSRGI1::Configure(this,AKMViewmodel,StockAttachment,RearGripAttachment,GripVariant,true);
            else
                RearGripAttachment=SniperSkeletonStock::ConfigureM24Grip(this,AKMViewmodel,RearGripAttachment,GripVariant);
            TMap<TObjectPtr<UAnimSequence>,TObjectPtr<UAnimSequence>> Unused;
            for(const bool Extended:{false,true})
            {
                const FName Family=SniperSkeletonStock::M24GripFamily(RearGripAttachment,Extended);
                if(!WeaponGripProfiles.Contains(Family))InitializeWeaponGripFamily(Family,Unused);
                if (StockAttachment->GetStaticMesh()->GetPathName().StartsWith(SniperSkeletonStock::M24CarbonMeshPrefix))
                {
                    auto* Carbon = LoadObject<UWeaponGripProfile>(nullptr, *SniperSkeletonStock::M24CarbonMeleePath(Family));
                    if (Carbon && Carbon->Family == Family)
                        WeaponGripProfiles.Add(SniperSkeletonStock::M24CarbonMeleeSlot(Extended), Carbon);
                }
            }
            return;
        }
        // Factory furniture retains its fitted skins; the skeleton-stock
        // assembly above replaces the complete independent pistol-grip mesh.
        if(RearGripAttachment)RearGripAttachment->EmptyOverrideMaterials();
        RearGripAttachment=M24Attachments::Configure(this,AKMViewmodel,RearGripAttachment,
            GripVariant,bInventoryWeaponReady&&M24Attachments::IsRearGrip(GripVariant));
        return;
    }
    if(IsSaiga12KWeapon())
    {
        const bool bUseSaigaGrip=bInventoryWeaponReady&&Saiga12KAttachments::SupportsRearGrip(Variant);
        if(bUseSaigaGrip&&RearGripStandardSRGI1::IsStandardizedForHost(AKMViewmodel,StockAttachment,Variant))
            RearGripAttachment=RearGripStandardSRGI1::Configure(this,AKMViewmodel,StockAttachment,RearGripAttachment,Variant,true);
        else
            RearGripAttachment=Saiga12KAttachments::Configure(this,AKMViewmodel,RearGripAttachment,Variant,bUseSaigaGrip);
        Saiga12KAttachments::FactorySection(AKMViewmodel,TEXT("Saiga12K_RearGrip"),!(RearGripAttachment&&RearGripAttachment->IsVisible()));
        return;
    }
    if(IsM870Weapon())
    {
        auto* Stock=StockAttachment.Get();auto* Grip=RearGripAttachment.Get();
        M870FurnitureAssets::ConfigureRear(this,AKMViewmodel,Stock,Grip,M870FurnitureAssets::InstalledPart(Stock),bInventoryWeaponReady);
        StockAttachment=Stock;RearGripAttachment=Grip;
        bSkeletonStock=Stock&&Stock->IsVisible();if(Stock)StockMount=Stock->GetRelativeTransform();
        return;
    }
    if(IsSuper90Weapon())
    {
        RearGripAttachment=Super90RearGripAssets::Configure(this,AKMViewmodel,RearGripAttachment,Variant,bInventoryWeaponReady);
        return;
    }
    if (IsHK416Weapon())
    {
        const bool Enabled=bInventoryWeaponReady&&(Variant==HK416WeaponAssets::RearGripPart||Variant==TEXT("phantom_reargrip")||Variant==TEXT("stable_antislip_reargrip")||Variant==TEXT("balanced_reargrip"));
        if(Enabled&&RearGripStandardSRGI1::IsStandardizedForHost(AKMViewmodel,StockAttachment,Variant))
            RearGripAttachment=RearGripStandardSRGI1::Configure(this,AKMViewmodel,StockAttachment,RearGripAttachment,Variant,true);
        else
            RearGripAttachment=HK416Attachments::Configure(this,AKMViewmodel,RearGripAttachment,Variant,Enabled);
        HK416Attachments::FactorySections(AKMViewmodel,TEXT("FactoryRearGrip"),!(Enabled&&RearGripAttachment&&RearGripAttachment->IsVisible()));
        return;
    }
    // RSH shares 715 animations, but its original grip receives a surface skin.
    if (bUseDanWesson715 && !IsRSH12Weapon())
    {
        RearGripAttachment = DanWesson715FittedParts::Configure(this, AKMViewmodel,
            RearGripAttachment, Variant, bInventoryWeaponReady, false);
        return;
    }
    if (!Weapon && GetGameInstance())
        if (auto* Gunsmith = GetGameInstance()->GetSubsystem<UGunsmithSystem>())
            Weapon = Gunsmith->Weapon(ActiveInventoryWeaponDefinition);
    if(IsRSH12Weapon())
    {
        RSH12HeavyGrip::Configure(this,AKMViewmodel,GripBodyAttachment,RearGripAttachment,Weapon,GripBody,Variant,bInventoryWeaponReady);
        return;
    }
    if (PistolGripSurface::Supports(Weapon))
    {
        RearGripAttachment = PistolGripSurface::Configure(this, AKMViewmodel,
            RearGripAttachment, Weapon, Variant, bInventoryWeaponReady);
        if (IsNightjarWeapon())
            M1911SplitBolt::ShowFactoryGrip(AKMViewmodel, !(RearGripAttachment && RearGripAttachment->IsVisible()));
        if (IsPitViperWeapon())
            PitViperVenomBite::ShowGrip(AKMViewmodel, !(RearGripAttachment && RearGripAttachment->IsVisible()));
        return;
    }
    auto* Rifle=AKMViewmodel.Get();auto* Asset=Rifle?Rifle->GetSkeletalMeshAsset():nullptr;
    if(!Asset)return;
    const bool Falcon=AKMBlackFalcon::InstalledOn(Rifle);
    const bool StableGrip=Variant==TEXT("stable_antislip_reargrip") || (Falcon&&AKMBlackFalcon::IsFactoryOption(Variant));
    const bool BalancedGrip=Variant==TEXT("balanced_reargrip");
    const bool Grip416=Variant==HK416WeaponAssets::RearGripPart&&AR416Furniture::Supports(ActiveInventoryWeaponDefinition);
    const bool Argent=bUseQBZ191&&Variant==QBZ191Argent::Grip;
    const bool Obsidian=bUseQBZ191&&Variant==QBZ191Obsidian::Grip;
    bool Enabled=bInventoryWeaponReady&&(Argent||Obsidian||Grip416||Variant==TEXT("phantom_reargrip")||StableGrip||BalancedGrip);
    bool HasFactory=false;
    for(const auto& Material:Asset->GetMaterials())HasFactory|=IsFactoryRearGrip(Material.MaterialSlotName);
    if(Enabled&&HasFactory)
    {
        const FString EffectiveVariant = (StableGrip && Variant != TEXT("stable_antislip_reargrip")) ? FString(TEXT("stable_antislip_reargrip")) : Variant;
        if(RearGripStandardSRGI1::IsStandardizedForHost(Rifle,StockAttachment,EffectiveVariant))
        {
            RearGripAttachment=RearGripStandardSRGI1::Configure(this,Rifle,StockAttachment,RearGripAttachment,EffectiveVariant,true);
            Enabled=RearGripAttachment&&RearGripAttachment->IsVisible()&&RearGripAttachment->GetStaticMesh()!=nullptr;
        }
        else
        {
            const TCHAR* Family=bUseQBZ191?TEXT("QBZ191"):AKMSoviet::Matches(Rifle)?TEXT("AKM"):TEXT("M4");
            const FString Path=Argent?QBZ191Argent::PartPath(Variant,false):Obsidian?QBZ191Obsidian::PartPath(Variant,false):Grip416?AR416Furniture::MeshPath(ActiveInventoryWeaponDefinition,Variant):LMG201WeaponAssets::Matches(Rifle)?LMG201Attachments::MeshPath(Variant):PKMLowpolyWeaponAssets::Matches(Rifle)?PKMAttachments::MeshPath(Variant):A762WeaponAssets::Matches(Rifle)?A762Attachments::MeshPath(Variant):bUseM16?M16Attachments::MeshPath(Variant):StableGrip
                ?FString::Printf(TEXT("/Game/Weapons/StableRearGripV2_20261214/%s/SM_%s_StableAntiSlipRearGrip.SM_%s_StableAntiSlipRearGrip"),Family,Family,Family)
                :BalancedGrip
                    ?(FCString::Strcmp(Family,TEXT("M4"))==0
                        ?(M4EnergyAccelerator::InstalledOn(Rifle)
                            ?FString(M4EnergyAccelerator::BalancedRearGripMeshPath)
                            :FString(TEXT("/Game/Weapons/RearGripFinish20260913/M4/balanced/Seam20260914/SM_BalancedRearGrip.SM_BalancedRearGrip")))
                        :FString::Printf(TEXT("/Game/Weapons/RearGripFinish20260913/%s/balanced/SM_BalancedRearGrip.SM_BalancedRearGrip"),Family))
                    :FString::Printf(TEXT("/Game/Weapons/RearGripFinish20260913/%s/phantom/SM_PhantomRearGrip.SM_PhantomRearGrip"),Family);
            if(auto* GripMesh=LoadObject<UStaticMesh>(nullptr,*Path))
            {
                if(!RearGripAttachment)
                {
                    RearGripAttachment=NewObject<UStaticMeshComponent>(this,TEXT("PhantomRearGrip"));
                    RearGripAttachment->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                    RearGripAttachment->SetCastShadow(false);RearGripAttachment->bReceivesDecals=false;
                    RearGripAttachment->SetVisibleInRayTracing(false);RearGripAttachment->SetAffectDistanceFieldLighting(false);RearGripAttachment->SetAffectDynamicIndirectLighting(false);
                    RearGripAttachment->SetupAttachment(Rifle,TEXT("WPN_root"));RearGripAttachment->RegisterComponent();
                }
                if(RearGripAttachment->GetStaticMesh()!=GripMesh)RearGripAttachment->EmptyOverrideMaterials();
                RearGripAttachment->SetStaticMesh(GripMesh);
                RearGripAttachment->AttachToComponent(Rifle,FAttachmentTransformRules::KeepRelativeTransform,TEXT("WPN_root"));
                RearGripAttachment->SetFirstPersonPrimitiveType(Rifle->FirstPersonPrimitiveType);
                RearGripAttachment->SetOnlyOwnerSee(Rifle->bOnlyOwnerSee);
                RearGripAttachment->SetOwnerNoSee(Rifle->bOwnerNoSee);
                // Each fitted FBX is authored in its rifle's root frame. Bone scale is 100x.
                RearGripAttachment->SetRelativeTransform(FTransform(FQuat::Identity,FVector::ZeroVector,FVector(.01f)));
            }
            else Enabled=false;
        }
    }
    else Enabled=false;
    if(RearGripAttachment){RearGripAttachment->SetVisibility(Enabled);if(AKMSoviet::Matches(Rifle)&&!Enabled)RearGripAttachment->SetStaticMesh(nullptr);}
    if(const auto* Render=Asset->GetResourceForRendering())
        for(int32 L=0;L<Render->LODRenderData.Num();++L)
            for(int32 S=0;S<Render->LODRenderData[L].RenderSections.Num();++S)
            {
                const int32 M=Render->LODRenderData[L].RenderSections[S].MaterialIndex;
                if(Asset->GetMaterials().IsValidIndex(M)&&IsFactoryRearGrip(Asset->GetMaterials()[M].MaterialSlotName))
                    Rifle->ShowMaterialSection(M,S,!Enabled,L);
            }
    M4EnergyAccelerator::ConfigureRearGripExtension(this, Rifle, RearGripAttachment, Enabled ? Variant : FString(), bInventoryWeaponReady && bUsingM4Infima);
}
