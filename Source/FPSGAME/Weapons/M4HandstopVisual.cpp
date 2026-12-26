#include "Saiga12KAttachments.h"
#include "M24Attachments.h"
#include "SniperSkeletonStock.h"
#include "HK416Attachments.h"
#include "HK416WeaponAssets.h"
#include "LMG201Attachments.h"
#include "../FPSGAMECharacter.h"
#include "A762Attachments.h"
#include "SVDAttachments.h"
#include "SVCHForegripAssets.h"
#include "PKMAttachments.h"
#include "M249Attachments.h"
#include "M16Attachments.h"
#include "AKMAttachmentVisual.h"
#include "AKMRedRidge.h"
#include "QBZ191Attachments.h"
#include "ASH12Attachments.h"
#include "ResonanceGripR2.h"
#include "CantedGripAssets.h"
#include "VerticalGripAssets.h"
#include "PrismHandstopAssets.h"
#include "Misc/ScopeExit.h"
#include "ASH12WeaponAssets.h"
#include "PKMLowpolyWeaponAssets.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"
#include "Animation/AnimSequence.h"
#include "VerticalGripAnimationFamily.h"
#include "RSH12ForegripAssets.h"
#include "Super90ForegripAssets.h"
#include "M870FurnitureAssets.h"
#include "M4EnergyAccelerator.h"

void AFPSGAMECharacter::InitializePrismGripAnimations()
{
    PrismGripAnimations.Reset();
    if(InitializeWeaponGripFamily(TEXT("prism"),PrismGripAnimations))return;
    if(IsHK416Weapon())
    {
        const TPair<UAnimSequence*,const TCHAR*> Clips[]={{IdleAnimation,TEXT("idle")},{AimAnimation,TEXT("aim")},{FireAnimation,TEXT("fire")},{AimFireAnimation,TEXT("aim_fire")},{EquipAnimation,TEXT("equip_charge")},{ReloadAnimation,TEXT("reload")},{ReloadEmptyAnimation,TEXT("reload_empty")},{DrumReloadAnimation,TEXT("drum_reload")},{DrumReloadEmptyAnimation,TEXT("drum_reload_empty")},{InspectAnimation,TEXT("inspect")}};
        for(const auto& Pair:Clips) if(Pair.Key)
            if(auto* Clip=LoadObject<UAnimSequence>(nullptr,*HK416WeaponAssets::AnimationPath(Pair.Value,TEXT("prism")))) PrismGripAnimations.Add(Pair.Key,Clip);
        return;
    }

    if(LMG201WeaponAssets::Matches(AKMViewmodel)){LMG201Attachments::LoadGripFamily(TEXT("prism"),PrismGripAnimations);return;}
    if(!bUsingM4Infima&&!AKMSoviet::Matches(AKMViewmodel)&&!A762WeaponAssets::Matches(AKMViewmodel)&&!PKMLowpolyWeaponAssets::Matches(AKMViewmodel))return;
    const TPair<UAnimSequence*,const TCHAR*> Clips[]={
        {IdleAnimation,TEXT("idle")},{AimAnimation,TEXT("aim")},
        {FireAnimation,TEXT("fire")},{AimFireAnimation,TEXT("aim_fire")},
        {EquipAnimation,TEXT("equip")},{ReloadAnimation,TEXT("reload")},
        {ReloadEmptyAnimation,TEXT("reload_empty")},{DrumReloadAnimation,TEXT("drum_reload")},
        {DrumReloadEmptyAnimation,TEXT("drum_reload_empty")}};
    for(const auto& Pair:Clips)
    {
        if(!Pair.Key)continue;
        const FString Path=AKMSoviet::Matches(AKMViewmodel)?FString::Printf(TEXT("/Game/Weapons/AKMIntegration/SovietFab/Attachments/prism/A_AKM_prism_%s"),Pair.Value):VerticalGripAnimationFamily::M4ClipPath(VerticalGripAnimationFamily::EContactProfile::Prism,Pair.Value);
        const FString ResolvedPath=SVDWeaponAssets::Matches(AKMViewmodel)?SVDAttachments::AnimationPath(TEXT("prism"),Pair.Value):PKMLowpolyWeaponAssets::Matches(AKMViewmodel)?PKMAttachments::AnimationPath(TEXT("prism"),Pair.Value):A762WeaponAssets::Matches(AKMViewmodel)?A762Attachments::AnimationPath(TEXT("prism"),Pair.Value):bUseM16?M16Attachments::AnimationPath(TEXT("prism"),Pair.Value):bUseASH12?ASH12WeaponAssets::GripAnimationPath(TEXT("prism"),Pair.Value):bUseQBZ191?QBZ191Attachments::AnimationPath(TEXT("prism"),Pair.Value):AKMSoviet::Matches(AKMViewmodel)?AKMAttachment::GripAnimationPath(TEXT("prism"),Pair.Value):Path;
        auto* Clip=LoadObject<UAnimSequence>(nullptr,*ResolvedPath);
        if(Pair.Key&&Clip&&FMath::IsNearlyEqual(Pair.Key->GetPlayLength(),Clip->GetPlayLength(),.001f))PrismGripAnimations.Add(Pair.Key,Clip);
        else UE_LOG(LogTemp,Error,TEXT("PRISM_GRIP: missing or mismatched clip %s"),*Path);
    }
    if((bUseM16||SVDWeaponAssets::Matches(AKMViewmodel)||PKMLowpolyWeaponAssets::Matches(AKMViewmodel))&&InspectAnimation)
        if(auto* Clip=LoadObject<UAnimSequence>(nullptr,*(SVDWeaponAssets::Matches(AKMViewmodel)?SVDAttachments::AnimationPath(TEXT("prism"),TEXT("inspect")):PKMLowpolyWeaponAssets::Matches(AKMViewmodel)?PKMAttachments::AnimationPath(TEXT("prism"),TEXT("inspect")):M16Attachments::AnimationPath(TEXT("prism"),TEXT("inspect")))))
            PrismGripAnimations.Add(InspectAnimation,Clip);
}

void AFPSGAMECharacter::SetGunsmithHandstop(const FString& Variant)
{
    // Every branch below establishes the weapon's native socket and transform.
    // Finish after the family-specific adjustments, including early-return rigs.
    ON_SCOPE_EXIT
    {
        if(Variant==TEXT("angled_foregrip") && bInventoryWeaponReady)
            ResonanceGrip::Seat(AngledForegrip.Get(),ActiveInventoryWeaponDefinition,AKMViewmodel.Get());
        if(Variant==TEXT("canted_foregrip") && bInventoryWeaponReady)
            CantedGripAssets::Seat(CantedForegrip.Get(),ActiveInventoryWeaponDefinition,AKMViewmodel.Get());
        if(VerticalGripAssets::IsVerticalVariant(Variant) && bInventoryWeaponReady)
            VerticalGripAssets::Seat(VerticalForegrip.Get(),Variant,ActiveInventoryWeaponDefinition,AKMViewmodel.Get());
        if(Variant==TEXT("prism_handstop") && bInventoryWeaponReady && !IsM24Weapon())
            PrismHandstopAssets::Seat(PrismHandstop.Get(),ActiveInventoryWeaponDefinition,AKMViewmodel.Get());
        if(bInventoryWeaponReady && AKMSoviet::Matches(AKMViewmodel))
            for (auto* Grip : {AngledForegrip.Get(), CantedForegrip.Get(), VerticalForegrip.Get(), PrismHandstop.Get()})
                AKMRedRidge::FitForegrip(AKMViewmodel, Grip);
    };
    const bool Stable=Variant==LMGStabilityGrip::Id&&LMGStabilityGrip::Supports(ActiveInventoryWeaponDefinition);
    if(M249WeaponAssets::Matches(AKMViewmodel))
    {
        const FString Key=M249Attachments::Key(Variant);
        AngledForegrip=M249Attachments::Configure(this,AKMViewmodel,AngledForegrip,TEXT("angled"),bInventoryWeaponReady&&Key==TEXT("angled"));
        CantedForegrip=M249Attachments::Configure(this,AKMViewmodel,CantedForegrip,TEXT("canted"),bInventoryWeaponReady&&Key==TEXT("canted"));
        VerticalForegrip=M249Attachments::Configure(this,AKMViewmodel,VerticalForegrip,Stable?Variant:Key,bInventoryWeaponReady&&(Stable||Key==TEXT("vertical")||Key==TEXT("tactical_vertical")));
        if(VerticalForegrip){VerticalForegrip->ComponentTags.Remove(TEXT("LMGStabilityGrip"));if(Stable)VerticalForegrip->ComponentTags.AddUnique(TEXT("LMGStabilityGrip"));}
        PrismHandstop=M249Attachments::Configure(this,AKMViewmodel,PrismHandstop,TEXT("prism"),bInventoryWeaponReady&&Key==TEXT("prism"));
        // The former factory grip is now an optional, independently tracked part.
        M249Attachments::FactorySection(AKMViewmodel,TEXT("M249_Factory_Foregrip"),false);
        return;
    }
    if(IsM24Weapon())
    {
        // M24 has no foregrip slot. Reuse this managed attachment channel for
        // its chassis so visibility, world snapshots and cleanup stay shared.
        PrismHandstop=M24Attachments::Configure(this,AKMViewmodel,PrismHandstop,Variant,
            bInventoryWeaponReady&&Variant==M24Attachments::AdvancedAction);
        const bool Independent=SniperSkeletonStock::UsesM24DirectStock(StockAttachment);
        if(PrismHandstop&&Independent)
            if(auto* Front=LoadObject<UStaticMesh>(nullptr,*SniperSkeletonStock::M24FrontMeshPath()))
            {PrismHandstop->EmptyOverrideMaterials();PrismHandstop->SetStaticMesh(Front);}
        // Hide the native front only after its replacement actually loaded.
        // The factory buttstock, wrist and independent rear grips remain.
        M24Attachments::FactoryChassisSections(AKMViewmodel,PrismHandstop==nullptr);
        if(Independent)SniperSkeletonStock::FactorySections(AKMViewmodel,false);
        if(bHolographicOptic&&HolographicOptic)SetM24Optic(OpticVariant);
        return;
    }
    if(SVCHWeaponAssets::Matches(AKMViewmodel))
    {
        AngledForegrip=SVCHForegripAssets::Configure(this,AKMViewmodel,AngledForegrip,TEXT("angled"),bInventoryWeaponReady&&Variant==TEXT("angled_foregrip"));
        CantedForegrip=SVCHForegripAssets::Configure(this,AKMViewmodel,CantedForegrip,TEXT("canted"),bInventoryWeaponReady&&Variant==TEXT("canted_foregrip"));
        const bool Tactical=Variant==TEXT("tactical_vertical_foregrip");
        VerticalForegrip=SVCHForegripAssets::Configure(this,AKMViewmodel,VerticalForegrip,Tactical?TEXT("tactical_vertical"):TEXT("vertical"),bInventoryWeaponReady&&(Tactical||Variant==TEXT("vertical_foregrip")));
        PrismHandstop=SVCHForegripAssets::Configure(this,AKMViewmodel,PrismHandstop,TEXT("prism"),bInventoryWeaponReady&&Variant==TEXT("prism_handstop"));
        return;
    }
    if(IsSaiga12KWeapon())
    {
        const FString Family=Saiga12KAttachments::ForegripFamily(Variant);
        AngledForegrip=Saiga12KAttachments::Configure(this,AKMViewmodel,AngledForegrip,TEXT("angled"),bInventoryWeaponReady&&Family==TEXT("angled"));
        CantedForegrip=Saiga12KAttachments::Configure(this,AKMViewmodel,CantedForegrip,TEXT("canted"),bInventoryWeaponReady&&Family==TEXT("canted"));
        const bool Tactical=Family==TEXT("tactical_vertical");
        VerticalForegrip=Saiga12KAttachments::Configure(this,AKMViewmodel,VerticalForegrip,Tactical?TEXT("tactical_vertical"):TEXT("vertical"),bInventoryWeaponReady&&(Tactical||Family==TEXT("vertical")));
        PrismHandstop=Saiga12KAttachments::Configure(this,AKMViewmodel,PrismHandstop,TEXT("prism"),bInventoryWeaponReady&&Family==TEXT("prism"));
        return;
    }
    if(IsM870Weapon())
    {
        AngledForegrip=M870FurnitureAssets::ConfigureForegrip(this,AKMViewmodel,AngledForegrip,TEXT("angled"),bInventoryWeaponReady&&Variant==TEXT("angled_foregrip"));
        CantedForegrip=M870FurnitureAssets::ConfigureForegrip(this,AKMViewmodel,CantedForegrip,TEXT("canted"),bInventoryWeaponReady&&Variant==TEXT("canted_foregrip"));
        const bool Tactical=Variant==TEXT("tactical_vertical_foregrip");
        VerticalForegrip=M870FurnitureAssets::ConfigureForegrip(this,AKMViewmodel,VerticalForegrip,Tactical?TEXT("tactical_vertical"):TEXT("vertical"),bInventoryWeaponReady&&(Tactical||Variant==TEXT("vertical_foregrip")));
        PrismHandstop=M870FurnitureAssets::ConfigureForegrip(this,AKMViewmodel,PrismHandstop,TEXT("prism"),bInventoryWeaponReady&&Variant==TEXT("prism_handstop"));
        return;
    }
    if(IsSuper90Weapon())
    {
        AngledForegrip=Super90ForegripAssets::Configure(this,AKMViewmodel,AngledForegrip,TEXT("angled"),bInventoryWeaponReady&&Variant==TEXT("angled_foregrip"));
        CantedForegrip=Super90ForegripAssets::Configure(this,AKMViewmodel,CantedForegrip,TEXT("canted"),bInventoryWeaponReady&&Variant==TEXT("canted_foregrip"));
        const bool Tactical=Variant==TEXT("tactical_vertical_foregrip");
        VerticalForegrip=Super90ForegripAssets::Configure(this,AKMViewmodel,VerticalForegrip,Tactical?TEXT("tactical_vertical"):TEXT("vertical"),bInventoryWeaponReady&&(Tactical||Variant==TEXT("vertical_foregrip")));
        PrismHandstop=Super90ForegripAssets::Configure(this,AKMViewmodel,PrismHandstop,TEXT("prism"),bInventoryWeaponReady&&Variant==TEXT("prism_handstop"));
        return;
    }
    if(IsRSH12Weapon())
    {
        AngledForegrip=RSH12ForegripAssets::Configure(this,AKMViewmodel,AngledForegrip,TEXT("angled"),bInventoryWeaponReady&&Variant==TEXT("angled_foregrip"));
        CantedForegrip=RSH12ForegripAssets::Configure(this,AKMViewmodel,CantedForegrip,TEXT("canted"),bInventoryWeaponReady&&Variant==TEXT("canted_foregrip"));
        const bool Tactical=Variant==TEXT("tactical_vertical_foregrip");
        VerticalForegrip=RSH12ForegripAssets::Configure(this,AKMViewmodel,VerticalForegrip,Tactical?TEXT("tactical_vertical"):TEXT("vertical"),bInventoryWeaponReady&&(Tactical||Variant==TEXT("vertical_foregrip")));
        PrismHandstop=RSH12ForegripAssets::Configure(this,AKMViewmodel,PrismHandstop,TEXT("prism"),bInventoryWeaponReady&&Variant==TEXT("prism_handstop"));
        // Eagerly bind the active RSh-12 foregrip profile right after attaching the mesh so Frame 0 of
        // StartEquipCharge() -> UpdateActionPose(0.f) already has a valid GripProfile for FRevolverBasiliskFit.
        if (bInventoryWeaponReady && !WeaponGripProfiles.IsEmpty())
        {
            const FName RshFamily = Variant == TEXT("angled_foregrip") ? FName(TEXT("angled"))
                : (Variant == TEXT("vertical_foregrip") || Tactical) ? FName(TEXT("vertical"))
                : Variant == TEXT("canted_foregrip") ? FName(TEXT("canted"))
                : Variant == TEXT("prism_handstop") ? FName(TEXT("prism")) : FName(NAME_None);
            if (!RshFamily.IsNone() && !WeaponGripProfiles.Contains(RshFamily))
            {
                TMap<TObjectPtr<UAnimSequence>, TObjectPtr<UAnimSequence>> RshUnused;
                InitializeWeaponGripFamily(RshFamily, RshUnused);
            }
        }
        return;
    }
    SetAngledForegrip(Variant==TEXT("angled_foregrip"));
    const bool bTacticalVertical=Variant==TEXT("tactical_vertical_foregrip");
    // Both upright grips use this rifle's existing contact and return animation
    // family. The catalog ID, appearance and handling modifiers stay independent.
    SetVerticalForegrip(Variant==TEXT("vertical_foregrip")||bTacticalVertical||Stable);
    if(VerticalForegrip){VerticalForegrip->ComponentTags.Remove(TEXT("LMGStabilityGrip"));if(Stable)VerticalForegrip->ComponentTags.AddUnique(TEXT("LMGStabilityGrip"));}
    if(Stable&&!WeaponGripProfiles.Contains(TEXT("stability")))
    {
        TMap<TObjectPtr<UAnimSequence>,TObjectPtr<UAnimSequence>> Shared;
        InitializeWeaponGripFamily(TEXT("stability"),Shared);
    }
    if(Stable&&HasVerticalForegrip())
        if(auto* GripMesh=LoadObject<UStaticMesh>(nullptr,*LMGStabilityGrip::MeshPath(ActiveInventoryWeaponDefinition)))
        {VerticalForegrip->EmptyOverrideMaterials();VerticalForegrip->SetStaticMesh(GripMesh);}
    if(bTacticalVertical&&HasVerticalForegrip())
    {
        const TCHAR* Rifle=bUseASH12?TEXT("ASH12"):bUseQBZ191?TEXT("QBZ191"):
            AKMSoviet::Matches(AKMViewmodel)?TEXT("AKM"):TEXT("M4");
        const FString AshGrip=bUseASH12?ASH12DirectFit::GripPath(ASH12DirectFit::BodyIndex(AKMViewmodel),TEXT("tactical_vertical")):FString();
        const FString Path=!AshGrip.IsEmpty()?AshGrip:IsHK416Weapon()?HK416WeaponAssets::AttachmentPath(TEXT("tactical_vertical")):LMG201WeaponAssets::Matches(AKMViewmodel)?LMG201Attachments::MeshPath(TEXT("tactical_vertical")):SVDWeaponAssets::Matches(AKMViewmodel)?SVDAttachments::MeshPath(TEXT("tactical_vertical")):PKMLowpolyWeaponAssets::Matches(AKMViewmodel)?PKMAttachments::MeshPath(TEXT("tactical_vertical")):A762WeaponAssets::Matches(AKMViewmodel)?A762Attachments::MeshPath(TEXT("tactical_vertical")):bUseM16?M16DirectFit::Grip(M16DirectFit::BodyIndex(AKMViewmodel.Get()),TEXT("tactical_vertical")):(AKMSoviet::Matches(AKMViewmodel)&&AKMBlackFalcon::InstalledOn(AKMViewmodel))?AKMBlackFalcon::GripMeshPath(TEXT("tactical_vertical")):FString::Printf(TEXT("/Game/Weapons/TacticalVerticalForegrip20260919/%s/SM_TacticalVerticalForegrip"),Rifle);
        if(auto* TacticalGripMesh=LoadObject<UStaticMesh>(nullptr,*Path))
        {
            VerticalForegrip->EmptyOverrideMaterials();
            VerticalForegrip->SetStaticMesh(TacticalGripMesh);
            if(bUseQBZ191)
                VerticalForegrip->SetRelativeTransform(QBZ191Attachments::GripMount(AKMViewmodel,TEXT("tactical_vertical")));
        }
        else
        {
            VerticalForegrip->SetVisibility(false);
            UE_LOG(LogTemp,Error,TEXT("TACTICAL_VERTICAL_GRIP: missing %s"),*Path);
        }
    }
    SetCantedForegrip(Variant==TEXT("canted_foregrip"));
    if(IsHK416Weapon()){PrismHandstop=HK416Attachments::Configure(this,AKMViewmodel,PrismHandstop,TEXT("prism"),Variant==TEXT("prism_handstop")&&bInventoryWeaponReady);return;}
    if(SVDWeaponAssets::Matches(AKMViewmodel)){PrismHandstop=SVDAttachments::Configure(this,AKMViewmodel,PrismHandstop,TEXT("prism"),Variant==TEXT("prism_handstop")&&bInventoryWeaponReady);return;}
    if(LMG201WeaponAssets::Matches(AKMViewmodel)){PrismHandstop=LMG201Attachments::Configure(this,AKMViewmodel,PrismHandstop,TEXT("prism"),Variant==TEXT("prism_handstop")&&bInventoryWeaponReady);return;}
    if(PKMLowpolyWeaponAssets::Matches(AKMViewmodel)){PrismHandstop=PKMAttachments::Configure(this,AKMViewmodel,PrismHandstop,TEXT("prism"),Variant==TEXT("prism_handstop")&&bInventoryWeaponReady);return;}
    if(A762WeaponAssets::Matches(AKMViewmodel)){PrismHandstop=A762Attachments::Configure(this,AKMViewmodel,PrismHandstop,TEXT("prism"),Variant==TEXT("prism_handstop")&&bInventoryWeaponReady);return;}
    if(bUseM16){PrismHandstop=M16Attachments::Configure(this,AKMViewmodel,PrismHandstop,TEXT("prism"),Variant==TEXT("prism_handstop")&&bInventoryWeaponReady);return;}
    if(bUseASH12){PrismHandstop=ASH12Attachments::Configure(this,AKMViewmodel,PrismHandstop,TEXT("prism"),Variant==TEXT("prism_handstop")&&bInventoryWeaponReady);return;}
    if(bUseQBZ191){PrismHandstop=QBZ191Attachments::Configure(this,AKMViewmodel,PrismHandstop,TEXT("prism"),(Variant==TEXT("prism_handstop"))&&bInventoryWeaponReady);return;}
    if(AKMSoviet::Matches(AKMViewmodel))
    {
        PrismHandstop=AKMAttachment::Configure(this,AKMViewmodel,PrismHandstop,TEXT("prism"),Variant==TEXT("prism_handstop")&&bInventoryWeaponReady);
        for (auto* Grip : {AngledForegrip.Get(), CantedForegrip.Get(), VerticalForegrip.Get(), PrismHandstop.Get()})
            AKMRedRidge::FitForegrip(AKMViewmodel,Grip);
        // Lazy-load only the active modern-chassis grip profile when needed; factory/RedRidge AKMs and
        // presentation-only icon/pickup rigs (empty WeaponGripProfiles) pay zero load cost.
        if (AKMBlackFalcon::InstalledOn(AKMViewmodel) && !WeaponGripProfiles.IsEmpty())
        {
            const FName BfFamily = Variant == TEXT("angled_foregrip") ? FName(TEXT("bf_angled"))
                : (Variant == TEXT("vertical_foregrip") || bTacticalVertical) ? FName(TEXT("bf_vertical"))
                : Variant == TEXT("canted_foregrip") ? FName(TEXT("bf_canted"))
                : Variant == TEXT("prism_handstop") ? FName(TEXT("bf_prism")) : FName(NAME_None);
            if (!BfFamily.IsNone() && !WeaponGripProfiles.Contains(BfFamily))
            {
                TMap<TObjectPtr<UAnimSequence>, TObjectPtr<UAnimSequence>> BfUnused;
                InitializeWeaponGripFamily(BfFamily, BfUnused);
            }
        }
        return;
    }
    const bool Enabled=Variant==TEXT("prism_handstop")&&bUsingM4Infima&&bInventoryWeaponReady;
    if(PrismHandstop)PrismHandstop->SetVisibility(false);
    if(!Enabled)return;
    auto* Rifle=AKMViewmodel->GetSkeletalMeshAsset();
    if(!Rifle)return;
    const auto& Ref=Rifle->GetRefSkeleton();
    for(const TCHAR* Name:{TEXT("WPN_root"),TEXT("WPN_RearSight"),TEXT("WPN_FrontSight")})
        if(Ref.FindBoneIndex(Name)==INDEX_NONE)return;
    if(!PrismHandstop)
    {
        auto* HandstopMesh=LoadObject<UStaticMesh>(nullptr,TEXT("/Game/Weapons/AttachmentFinish20260913/M4/Meshes/SM_PrismHandstop"));
        if(!HandstopMesh){UE_LOG(LogTemp,Error,TEXT("PRISM_HANDSTOP: missing mesh"));return;}
        PrismHandstop=NewObject<UStaticMeshComponent>(this,TEXT("M4PrismHandstop"));
        PrismHandstop->SetStaticMesh(HandstopMesh);
        PrismHandstop->SetupAttachment(AKMViewmodel,TEXT("WPN_root"));
        PrismHandstop->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        PrismHandstop->SetCastShadow(false);PrismHandstop->bReceivesDecals=false;
        PrismHandstop->SetVisibleInRayTracing(false);PrismHandstop->SetAffectDistanceFieldLighting(false);PrismHandstop->SetAffectDynamicIndirectLighting(false);
        PrismHandstop->RegisterComponent();
    }
    auto Bone=[&](const TCHAR* Name){FTransform T=FTransform::Identity;for(int32 I=Ref.FindBoneIndex(Name);I!=INDEX_NONE;I=Ref.GetParentIndex(I))T=T*Ref.GetRefBonePose()[I];return T;};
    const auto Root=Bone(TEXT("WPN_root")),Rear=Bone(TEXT("WPN_RearSight")),Front=Bone(TEXT("WPN_FrontSight"));
    const FVector Forward=(Front.GetLocation()-Rear.GetLocation()).GetSafeNormal();
    const FVector Up=Rear.GetRotation().GetAxisZ();
    // Visual mount measured in the current M4 export's sight frame. Asset pivot
    // is the top of its saddle, with X forward and Z up; UE units are cm.
    const FTransform Mount(FRotationMatrix::MakeFromXZ(Forward,Up).ToQuat(),Rear.GetLocation()+Forward*27.f-Up*8.05f);
    PrismHandstop->SetRelativeTransform(Mount.GetRelativeTransform(Root));
    PrismHandstop->SetVisibility(true);
    M4EnergyAccelerator::FitForegrip(AKMViewmodel, PrismHandstop, M4EnergyAccelerator::EForegripSeat::Prism);
}

bool AFPSGAMECharacter::HasPrismHandstop() const
{
    return !IsM24Weapon()&&PrismHandstop&&PrismHandstop->IsVisible()&&PrismHandstop->GetStaticMesh();
}
