#include "LMG201Attachments.h"
#include "HK416WeaponAssets.h"
#include "HK416Attachments.h"
#include "../FPSGAMECharacter.h"
#include "A762Attachments.h"
#include "SVDAttachments.h"
#include "PKMAttachments.h"
#include "M16Attachments.h"
#include "AKMAttachmentVisual.h"
#include "QBZ191Attachments.h"
#include "ASH12Attachments.h"
#include "ASH12WeaponAssets.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"
#include "Animation/AnimSequence.h"
#include "VerticalGripAnimationFamily.h"
#include "M4EnergyAccelerator.h"

void AFPSGAMECharacter::InitializeVerticalGripAnimations()
{
    VerticalGripAnimations.Reset();
    if(InitializeWeaponGripFamily(TEXT("vertical"),VerticalGripAnimations))return;
    if(LMG201WeaponAssets::Matches(AKMViewmodel)){LMG201Attachments::LoadGripFamily(TEXT("vertical"),VerticalGripAnimations);return;}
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
        const FString Path=IsHK416Weapon()?HK416WeaponAssets::AnimationPath(FCString::Strcmp(Pair.Value,TEXT("equip"))==0?TEXT("equip_charge"):Pair.Value,TEXT("vertical")):SVDWeaponAssets::Matches(AKMViewmodel)?SVDAttachments::AnimationPath(TEXT("vertical"),Pair.Value):PKMLowpolyWeaponAssets::Matches(AKMViewmodel)?PKMAttachments::AnimationPath(TEXT("vertical"),Pair.Value):A762WeaponAssets::Matches(AKMViewmodel)?A762Attachments::AnimationPath(TEXT("vertical"),Pair.Value):bUseM16?M16Attachments::AnimationPath(TEXT("vertical"),Pair.Value):bUseASH12?ASH12WeaponAssets::GripAnimationPath(TEXT("vertical"),Pair.Value):bUseQBZ191?QBZ191Attachments::AnimationPath(TEXT("vertical"),Pair.Value):AKMSoviet::Matches(AKMViewmodel)?AKMAttachment::GripAnimationPath(TEXT("vertical"),Pair.Value):VerticalGripAnimationFamily::M4ClipPath(VerticalGripAnimationFamily::EContactProfile::Vertical,Pair.Value);
        auto* Clip=LoadObject<UAnimSequence>(nullptr,*Path);
        if(Pair.Key&&Clip&&FMath::IsNearlyEqual(Pair.Key->GetPlayLength(),Clip->GetPlayLength(),.001f))VerticalGripAnimations.Add(Pair.Key,Clip);
        else UE_LOG(LogTemp,Error,TEXT("VERTICAL_GRIP: missing or mismatched clip %s"),*Path);
    }
    if (IsHK416Weapon() && InspectAnimation)
    {
        if (auto* Clip=LoadObject<UAnimSequence>(nullptr,*HK416WeaponAssets::AnimationPath(TEXT("inspect"),TEXT("vertical"))))
            VerticalGripAnimations.Add(InspectAnimation,Clip);
    }
    if((bUseM16||SVDWeaponAssets::Matches(AKMViewmodel)||PKMLowpolyWeaponAssets::Matches(AKMViewmodel))&&InspectAnimation)
        if(auto* Clip=LoadObject<UAnimSequence>(nullptr,*(SVDWeaponAssets::Matches(AKMViewmodel)?SVDAttachments::AnimationPath(TEXT("vertical"),TEXT("inspect")):PKMLowpolyWeaponAssets::Matches(AKMViewmodel)?PKMAttachments::AnimationPath(TEXT("vertical"),TEXT("inspect")):M16Attachments::AnimationPath(TEXT("vertical"),TEXT("inspect")))))
            VerticalGripAnimations.Add(InspectAnimation,Clip);
}

void AFPSGAMECharacter::SetVerticalForegrip(bool bEnabled)
{
    if (IsHK416Weapon()) { VerticalForegrip=HK416Attachments::Configure(this,AKMViewmodel,VerticalForegrip,TEXT("vertical"),bEnabled&&bInventoryWeaponReady); return; }

    if(VerticalForegrip&&VerticalForegrip->GetStaticMesh()&&
        VerticalForegrip->GetStaticMesh()->GetName()==TEXT("SM_TacticalVerticalForegrip"))
        VerticalForegrip->EmptyOverrideMaterials();
    if(SVDWeaponAssets::Matches(AKMViewmodel)){VerticalForegrip=SVDAttachments::Configure(this,AKMViewmodel,VerticalForegrip,TEXT("vertical"),bEnabled&&bInventoryWeaponReady);return;}
    if(LMG201WeaponAssets::Matches(AKMViewmodel)){VerticalForegrip=LMG201Attachments::Configure(this,AKMViewmodel,VerticalForegrip,TEXT("vertical"),bEnabled&&bInventoryWeaponReady);return;}
    if(PKMLowpolyWeaponAssets::Matches(AKMViewmodel)){VerticalForegrip=PKMAttachments::Configure(this,AKMViewmodel,VerticalForegrip,TEXT("vertical"),bEnabled&&bInventoryWeaponReady);return;}
    if(A762WeaponAssets::Matches(AKMViewmodel)){VerticalForegrip=A762Attachments::Configure(this,AKMViewmodel,VerticalForegrip,TEXT("vertical"),bEnabled&&bInventoryWeaponReady);return;}
    if(bUseM16){VerticalForegrip=M16Attachments::Configure(this,AKMViewmodel,VerticalForegrip,TEXT("vertical"),bEnabled&&bInventoryWeaponReady);return;}
    if(bUseASH12){VerticalForegrip=ASH12Attachments::Configure(this,AKMViewmodel,VerticalForegrip,TEXT("vertical"),bEnabled&&bInventoryWeaponReady);return;}
    if(bUseQBZ191){VerticalForegrip=QBZ191Attachments::Configure(this,AKMViewmodel,VerticalForegrip,TEXT("vertical"),(bEnabled)&&bInventoryWeaponReady);return;}
    if(AKMSoviet::Matches(AKMViewmodel)){VerticalForegrip=AKMAttachment::Configure(this,AKMViewmodel,VerticalForegrip,TEXT("vertical"),bEnabled&&bInventoryWeaponReady);return;}
    const bool Enabled=bEnabled&&bUsingM4Infima&&bInventoryWeaponReady;
    if(VerticalForegrip)VerticalForegrip->SetVisibility(false);
    if(!Enabled)return;
    auto* Rifle=AKMViewmodel->GetSkeletalMeshAsset();
    if(!Rifle)return;
    const auto& Ref=Rifle->GetRefSkeleton();
    for(const TCHAR* Name:{TEXT("WPN_root"),TEXT("WPN_RearSight"),TEXT("WPN_FrontSight")})
        if(Ref.FindBoneIndex(Name)==INDEX_NONE)return;
    auto* HandstopMesh=LoadObject<UStaticMesh>(nullptr,TEXT("/Game/Weapons/M4VerticalGripCompact75/SM_VerticalForegrip"));
    if(!HandstopMesh){UE_LOG(LogTemp,Error,TEXT("VERTICAL_GRIP: missing mesh"));return;}
    if(!VerticalForegrip)
    {
        VerticalForegrip=NewObject<UStaticMeshComponent>(this,TEXT("M4VerticalForegrip"));
        VerticalForegrip->SetStaticMesh(HandstopMesh);
        VerticalForegrip->SetupAttachment(AKMViewmodel,TEXT("WPN_root"));
        VerticalForegrip->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        VerticalForegrip->SetCastShadow(false);VerticalForegrip->bReceivesDecals=false;
        VerticalForegrip->RegisterComponent();
    }
    // Restore the original model when switching back from the tactical option.
    if(VerticalForegrip->GetStaticMesh()!=HandstopMesh)
    {
        VerticalForegrip->EmptyOverrideMaterials();
        VerticalForegrip->SetStaticMesh(HandstopMesh);
    }
    auto Bone=[&](const TCHAR* Name){FTransform T=FTransform::Identity;for(int32 I=Ref.FindBoneIndex(Name);I!=INDEX_NONE;I=Ref.GetParentIndex(I))T=T*Ref.GetRefBonePose()[I];return T;};
    const auto Root=Bone(TEXT("WPN_root")),Rear=Bone(TEXT("WPN_RearSight")),Front=Bone(TEXT("WPN_FrontSight"));
    const FVector Forward=(Front.GetLocation()-Rear.GetLocation()).GetSafeNormal();
    const FVector Up=Rear.GetRotation().GetAxisZ();
    // Visual mount measured in the current M4 export's sight frame. Asset pivot
    // is the top of its saddle, with X forward and Z up; UE units are cm.
    const FTransform Mount(FRotationMatrix::MakeFromXZ(Forward,Up).ToQuat(),Rear.GetLocation()+Forward*27.f-Up*8.05f);
    VerticalForegrip->SetRelativeTransform(Mount.GetRelativeTransform(Root));
    VerticalForegrip->SetVisibility(true);
    M4EnergyAccelerator::FitForegrip(AKMViewmodel, VerticalForegrip, M4EnergyAccelerator::EForegripSeat::Vertical);
}

bool AFPSGAMECharacter::HasVerticalForegrip() const
{
    return VerticalForegrip&&VerticalForegrip->IsVisible()&&VerticalForegrip->GetStaticMesh();
}
