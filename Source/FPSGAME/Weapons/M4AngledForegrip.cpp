#include "HK416Attachments.h"
#include "HK416WeaponAssets.h"
#include "LMG201Attachments.h"
#include "../FPSGAMECharacter.h"
#include "A762Attachments.h"
#include "SVDAttachments.h"
#include "PKMAttachments.h"
#include "M16Attachments.h"
#include "AKMAttachmentVisual.h"
#include "QBZ191Attachments.h"
#include "ASH12Attachments.h"
#include "ASH12WeaponAssets.h"
#include "M4EnergyAccelerator.h"
#include "Animation/AnimSequence.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"

void AFPSGAMECharacter::InitializeForegripAnimations()
{
    ForegripAnimations.Reset();
    if(InitializeWeaponGripFamily(TEXT("angled"),ForegripAnimations))return;
    if(IsHK416Weapon())
    {
        const TPair<UAnimSequence*,const TCHAR*> Clips[]={{IdleAnimation,TEXT("idle")},{AimAnimation,TEXT("aim")},{FireAnimation,TEXT("fire")},{AimFireAnimation,TEXT("aim_fire")},{EquipAnimation,TEXT("equip_charge")},{ReloadAnimation,TEXT("reload")},{ReloadEmptyAnimation,TEXT("reload_empty")},{DrumReloadAnimation,TEXT("drum_reload")},{DrumReloadEmptyAnimation,TEXT("drum_reload_empty")},{InspectAnimation,TEXT("inspect")}};
        for(const auto& Pair:Clips) if(Pair.Key)
            if(auto* Clip=LoadObject<UAnimSequence>(nullptr,*HK416WeaponAssets::AnimationPath(Pair.Value,TEXT("angled")))) ForegripAnimations.Add(Pair.Key,Clip);
        return;
    }

    if(LMG201WeaponAssets::Matches(AKMViewmodel)){LMG201Attachments::LoadGripFamily(TEXT("angled"),ForegripAnimations);return;}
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
        const FString Path=AKMSoviet::Matches(AKMViewmodel)?FString::Printf(TEXT("/Game/Weapons/AKMIntegration/SovietFab/Attachments/angled/A_AKM_angled_%s"),Pair.Value):FString::Printf(TEXT("/Game/Weapons/M4ForegripWristNatural/A_M4_Foregrip_%s"),Pair.Value);
        const FString ResolvedPath=SVDWeaponAssets::Matches(AKMViewmodel)?SVDAttachments::AnimationPath(TEXT("angled"),Pair.Value):PKMLowpolyWeaponAssets::Matches(AKMViewmodel)?PKMAttachments::AnimationPath(TEXT("angled"),Pair.Value):A762WeaponAssets::Matches(AKMViewmodel)?A762Attachments::AnimationPath(TEXT("angled"),Pair.Value):bUseM16?M16Attachments::AnimationPath(TEXT("angled"),Pair.Value):bUseASH12?ASH12WeaponAssets::GripAnimationPath(TEXT("angled"),Pair.Value):bUseQBZ191?QBZ191Attachments::AnimationPath(TEXT("angled"),Pair.Value):AKMSoviet::Matches(AKMViewmodel)?AKMAttachment::GripAnimationPath(TEXT("angled"),Pair.Value):Path;
        auto* Clip=LoadObject<UAnimSequence>(nullptr,*ResolvedPath);
        if(Pair.Key&&Clip&&FMath::IsNearlyEqual(Pair.Key->GetPlayLength(),Clip->GetPlayLength(),.001f))ForegripAnimations.Add(Pair.Key,Clip);
        else UE_LOG(LogTemp,Error,TEXT("FOREGRIP: missing or mismatched clip %s"),*Path);
    }
    if((bUseM16||SVDWeaponAssets::Matches(AKMViewmodel)||PKMLowpolyWeaponAssets::Matches(AKMViewmodel))&&InspectAnimation)
        if(auto* Clip=LoadObject<UAnimSequence>(nullptr,*(SVDWeaponAssets::Matches(AKMViewmodel)?SVDAttachments::AnimationPath(TEXT("angled"),TEXT("inspect")):PKMLowpolyWeaponAssets::Matches(AKMViewmodel)?PKMAttachments::AnimationPath(TEXT("angled"),TEXT("inspect")):M16Attachments::AnimationPath(TEXT("angled"),TEXT("inspect")))))
            ForegripAnimations.Add(InspectAnimation,Clip);
}

void AFPSGAMECharacter::SetAngledForegrip(bool bEnabled)
{
    if(IsHK416Weapon()){AngledForegrip=HK416Attachments::Configure(this,AKMViewmodel,AngledForegrip,TEXT("angled"),bEnabled&&bInventoryWeaponReady);return;}
    if(SVDWeaponAssets::Matches(AKMViewmodel)){AngledForegrip=SVDAttachments::Configure(this,AKMViewmodel,AngledForegrip,TEXT("angled"),bEnabled&&bInventoryWeaponReady);return;}
    if(LMG201WeaponAssets::Matches(AKMViewmodel)){AngledForegrip=LMG201Attachments::Configure(this,AKMViewmodel,AngledForegrip,TEXT("angled"),bEnabled&&bInventoryWeaponReady);return;}
    if(PKMLowpolyWeaponAssets::Matches(AKMViewmodel)){AngledForegrip=PKMAttachments::Configure(this,AKMViewmodel,AngledForegrip,TEXT("angled"),bEnabled&&bInventoryWeaponReady);return;}
    if(A762WeaponAssets::Matches(AKMViewmodel)){AngledForegrip=A762Attachments::Configure(this,AKMViewmodel,AngledForegrip,TEXT("angled"),bEnabled&&bInventoryWeaponReady);return;}
    if(bUseM16){AngledForegrip=M16Attachments::Configure(this,AKMViewmodel,AngledForegrip,TEXT("angled"),bEnabled&&bInventoryWeaponReady);return;}
    if(bUseASH12){AngledForegrip=ASH12Attachments::Configure(this,AKMViewmodel,AngledForegrip,TEXT("angled"),bEnabled&&bInventoryWeaponReady);return;}
    if(bUseQBZ191){AngledForegrip=QBZ191Attachments::Configure(this,AKMViewmodel,AngledForegrip,TEXT("angled"),(bEnabled)&&bInventoryWeaponReady);return;}
    if(AKMSoviet::Matches(AKMViewmodel)){AngledForegrip=AKMAttachment::Configure(this,AKMViewmodel,AngledForegrip,TEXT("angled"),bEnabled&&bInventoryWeaponReady);return;}
    bEnabled=bEnabled&&bUsingM4Infima&&bInventoryWeaponReady;
    if(AngledForegrip)AngledForegrip->SetVisibility(false);
    if(!bEnabled)return;
    auto* Rifle=AKMViewmodel->GetSkeletalMeshAsset();if(!Rifle)return;
    const auto& Ref=Rifle->GetRefSkeleton();const int32 Root=Ref.FindBoneIndex(TEXT("WPN_root"));if(Root==INDEX_NONE)return;
    if(!AngledForegrip)
    {
        auto* GripMesh=LoadObject<UStaticMesh>(nullptr,TEXT("/Game/Weapons/ResonanceGrip20260913/MeshyIntegration/M4/SM_ResonanceGrip"));if(!GripMesh)return;
        AngledForegrip=NewObject<UStaticMeshComponent>(this,TEXT("M4AngledForegrip"));AngledForegrip->SetStaticMesh(GripMesh);
        AngledForegrip->SetupAttachment(AKMViewmodel,TEXT("WPN_root"));AngledForegrip->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        AngledForegrip->SetCastShadow(false);AngledForegrip->bReceivesDecals=false;AngledForegrip->RegisterComponent();
    }
    // Mesh is exported in the rifle bind space. Cancel that space once, then follow WPN_root.
    FTransform Bone=FTransform::Identity;
    for(int32 I=Root;I!=INDEX_NONE;I=Ref.GetParentIndex(I))Bone=Bone*Ref.GetRefBonePose()[I];
    AngledForegrip->SetRelativeTransform(FTransform::Identity.GetRelativeTransform(Bone));
    AngledForegrip->SetVisibility(true);
    M4EnergyAccelerator::FitForegrip(AKMViewmodel, AngledForegrip, M4EnergyAccelerator::EForegripSeat::Angled);
}

bool AFPSGAMECharacter::HasAngledForegrip() const
{
    return AngledForegrip&&AngledForegrip->IsVisible()&&AngledForegrip->GetStaticMesh();
}
