#include "../FPSGAMECharacter.h"
#include "Super90SpeedloaderAssets.h"
#include "Super90WeaponAssets.h"
#include "M870MW19Assets.h"
#include "TubeShotgunAssets.h"
#include "Super90LoaderAudioReference.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Sound/SoundBase.h"

namespace Super90WeaponAssets
{
void SetLooseShellVisible(USkeletalMeshComponent* Mesh,bool Show)
{
    const auto* Asset=Mesh?Mesh->GetSkeletalMeshAsset():nullptr;
    const auto* Render=Asset?Asset->GetResourceForRendering():nullptr;
    if(!Render)return;
    for(int32 L=0;L<Render->LODRenderData.Num();++L)
        for(int32 S=0;S<Render->LODRenderData[L].RenderSections.Num();++S)
        {
            const int32 M=Render->LODRenderData[L].RenderSections[S].MaterialIndex;
            // M870 carries the same WPN_Shell cartridge under its imported slot
            // name; the loader tube reuses that bone, so it must hide there too.
            if(Asset->GetMaterials().IsValidIndex(M)
                &&(Asset->GetMaterials()[M].MaterialSlotName==LooseShellMaterial||Asset->GetMaterials()[M].MaterialSlotName==TEXT("M_S90_12gauge"))
                &&Mesh->IsMaterialSectionShown(M,L)!=Show)
                Mesh->ShowMaterialSection(M,S,Show,L);
        }
}
}

void AFPSGAMECharacter::InitializeSuper90Speedloader()
{
    Super90LoaderNormal.Reset();Super90LoaderEmpty.Reset();Super90LoaderSounds.Reset();Super90LoaderPropMesh=nullptr;
    if(!IsTubeShotgunWeapon())return;
    using namespace Super90SpeedloaderAssets;
    // Index 0 is the standalone chamber cycle (M870: its own pump cycle).
    const bool M870=IsM870Weapon();
    Super90LoaderNormal.SetNum(Capacity+1);Super90LoaderEmpty.SetNum(Capacity+1);
    for(int32 Count=0;Count<=Capacity;++Count)
    {
        if(Count)Super90LoaderNormal[Count]=LoadObject<UAnimSequence>(nullptr,*Animation(Count,false,M870));
        Super90LoaderEmpty[Count]=LoadObject<UAnimSequence>(nullptr,*Animation(Count,true,M870));
    }
    Super90LoaderPropMesh=LoadObject<USkeletalMesh>(nullptr,Props);
    // Load once with the equipped weapon, never at a mechanical contact/tick (skip 1P WAVs on Dedicated Server).
    if(!IsRunningDedicatedServer() && GetNetMode()!=NM_DedicatedServer)
        for(const auto& Cue:Super90LoaderAudioReference::Cues)
            Super90LoaderSounds.Add(LoadObject<USoundBase>(nullptr,Cue.Asset));
}

void AFPSGAMECharacter::SetSuper90Speedloader(bool bEnabled)
{
    bEnabled=bEnabled&&bInventoryWeaponReady&&IsTubeShotgunWeapon();
    if(!bEnabled)
    {
        if(Super90LoaderGuide){Super90LoaderGuide->DestroyComponent();Super90LoaderGuide=nullptr;}
        if(Super90LoaderProps){Super90LoaderProps->DestroyComponent();Super90LoaderProps=nullptr;}
        return;
    }
    // Each tube shotgun has its own port adapter; a swap between two guns that
    // both carry the loader must not keep the previous gun's guide mesh.
    auto* GuideMesh=LoadObject<UStaticMesh>(nullptr,Super90SpeedloaderAssets::GuideFor(IsM870Weapon()));
    if(!GuideMesh)return;
    if(!Super90LoaderGuide)
    {
        Super90LoaderGuide=NewObject<UStaticMeshComponent>(this,TEXT("Super90LoaderGuide"));
        AddInstanceComponent(Super90LoaderGuide);Super90LoaderGuide->SetupAttachment(AKMViewmodel,TEXT("WPN_root"));
        Super90LoaderGuide->SetCollisionEnabled(ECollisionEnabled::NoCollision);Super90LoaderGuide->SetCastShadow(false);
        Super90LoaderGuide->bReceivesDecals=false;
        Super90LoaderGuide->SetVisibleInRayTracing(false);Super90LoaderGuide->bAffectDistanceFieldLighting=false;
        Super90LoaderGuide->SetOnlyOwnerSee(AKMViewmodel->bOnlyOwnerSee);
        Super90LoaderGuide->SetFirstPersonPrimitiveType(AKMViewmodel->FirstPersonPrimitiveType);
        Super90LoaderGuide->RegisterComponent();
    }
    if(Super90LoaderGuide->GetStaticMesh()!=GuideMesh)Super90LoaderGuide->SetStaticMesh(GuideMesh);
    const auto& Ref=AKMViewmodel->GetSkeletalMeshAsset()->GetRefSkeleton();FTransform Root=FTransform::Identity;
    for(int32 Bone=Ref.FindBoneIndex(TEXT("WPN_root"));Bone!=INDEX_NONE;Bone=Ref.GetParentIndex(Bone))Root=Root*Ref.GetRefBonePose()[Bone];
    Super90LoaderGuide->SetRelativeTransform(FTransform::Identity.GetRelativeTransform(Root));
    Super90LoaderGuide->SetVisibility(true);
    // Presentation-only actors load only the installed guide. Transient reload
    // props never enter workbench/icon bounds and follow the complete V7 pose.
    if(!Super90LoaderProps&&Super90LoaderPropMesh)
    {
        Super90LoaderProps=NewObject<USkeletalMeshComponent>(this,TEXT("Super90LoaderProps"));
        Super90LoaderProps->ComponentTags.Add(TEXT("WeaponReloadProp"));
        AddInstanceComponent(Super90LoaderProps);Super90LoaderProps->SetupAttachment(AKMViewmodel);
        Super90LoaderProps->SetSkeletalMeshAsset(Super90LoaderPropMesh);
        Super90LoaderProps->SetCollisionEnabled(ECollisionEnabled::NoCollision);Super90LoaderProps->SetCastShadow(false);
        Super90LoaderProps->bReceivesDecals=false;Super90LoaderProps->SetOnlyOwnerSee(true);
        Super90LoaderProps->SetVisibleInRayTracing(false);Super90LoaderProps->bAffectDistanceFieldLighting=false;
        Super90LoaderProps->SetFirstPersonPrimitiveType(AKMViewmodel->FirstPersonPrimitiveType);
        // Like the modular arms, these rigid props follow the viewmodel pose.
        // Their imported bind bounds describe a parked tube, not its reload
        // path; culling must use the visible viewmodel's bounds instead.
        Super90LoaderProps->bUseAttachParentBound=true;
        Super90LoaderProps->SetLeaderPoseComponent(AKMViewmodel);Super90LoaderProps->RegisterComponent();
        Super90LoaderProps->SetVisibility(false);
    }
}

void AFPSGAMECharacter::UpdateSuper90SpeedloaderVisual()
{
    if(!IsTubeShotgunWeapon())return;
    const bool bM870=IsM870Weapon();
    const float Time=Super90ReloadSourceTime(WeaponStateElapsed);
    const float TailStart=bM870?M870MW19Assets::TailBegin:Super90WeaponAssets::TailBegin;
    // Native feed clips need the cartridge; idle and loader clips retain its
    // off-screen parking pose. Keep it hidden while blending out of idle too.
    const bool bNativeFeed=IsReloading()&&!bSuper90SpeedReload&&Super90ReloadCount>0
        &&WeaponStateElapsed>=ActionBlendIn&&Time<TailStart;
    Super90WeaponAssets::SetLooseShellVisible(AKMViewmodel,bNativeFeed);
    if(!Super90LoaderProps)return;
    const bool Show=bSuper90SpeedReload&&Super90ReloadCount>0&&IsReloading()&&AKMViewmodel->IsVisible()
        &&Time>=Super90SpeedloaderAssets::PropsVisibleBeginFor(bM870)
        &&Time<Super90SpeedloaderAssets::PropsVisibleEnd(Super90ReloadCount,bM870);
    if(Super90LoaderProps->IsVisible()!=Show)Super90LoaderProps->SetVisibility(Show);
}

void AFPSGAMECharacter::ClearSuper90SpeedloaderAction()
{
    if(Super90LoaderProps)Super90LoaderProps->SetVisibility(false);
    if(IsTubeShotgunWeapon())Super90WeaponAssets::SetLooseShellVisible(AKMViewmodel,false);
    bSuper90SpeedReload=false;
}

void AFPSGAMECharacter::SetSuper90LoaderCues()
{
    MechanicalCueTimes.Reset();MechanicalCueSounds.Reset();MechanicalCueGains.Reset();
    const bool M870=IsM870Weapon();
    const float Ready=Super90SpeedloaderAssets::Release(Super90ReloadCount,M870);
    if(M870)
    {
        using namespace M870MW19Assets;
        auto AddMW19=[this](float At,const TCHAR* Key,float Gain)
        {
            MechanicalCueTimes.Add(At);
            MechanicalCueSounds.Add(GetCachedMechanicalSound(SoundPath(Key)));
            MechanicalCueGains.Add(Gain);
        };
        auto AddLoader=[this](float At,int32 Idx,float Gain)
        {
            MechanicalCueTimes.Add(At);
            MechanicalCueSounds.Add(Super90LoaderSounds.IsValidIndex(Idx)?Super90LoaderSounds[Idx].Get():nullptr);
            MechanicalCueGains.Add(Gain);
        };
        if(Super90ReloadCount==0)
        {
            AddMW19(CyclePull,TEXT("rechamber_pull_a"),1.00f);
            AddMW19(CyclePush,TEXT("rechamber_push_a"),1.00f);
        }
        else
        {
            AddMW19(0.000f,TEXT("reload_start_twist"),0.90f);
            AddLoader(LoaderDrawCue,0,0.94f);
            AddLoader(LoaderDockCue,1,0.96f);
            AddLoader(LoaderDriveCue,2,0.96f);
            AddLoader(LoaderSeatCue,3,1.00f);
            AddLoader(LoaderDetachCue,4,0.92f);
            if(bPendingEmptyReload)
            {
                AddMW19(LoaderTurnoverCue,TEXT("reload_empty_twist"),0.90f);
                AddMW19(LoaderEmptyPullCue,TEXT("rechamber_pull_a"),1.00f);
                AddMW19(LoaderEmptyPushCue,TEXT("rechamber_push_a"),1.00f);
                AddMW19(LoaderEmptyEndCue,TEXT("reload_empty_end"),0.92f);
            }
            else
            {
                AddMW19(LoaderTurnoverCue,TEXT("reload_end_turnover"),0.90f);
                AddMW19(LoaderTacShoulderCue,TEXT("reload_end_shoulder"),0.90f);
            }
        }
        ReloadStages={Super90ReloadTail,LoaderLastContact,Ready};
        NextMechanicalCue=0;
        const float SourceTime=Super90ReloadSourceTime(WeaponStateElapsed);
        while(NextMechanicalCue<MechanicalCueTimes.Num()&&MechanicalCueTimes[NextMechanicalCue]<SourceTime)
            ++NextMechanicalCue;
        return;
    }
    int32 Index=0;
    for(const auto& Cue:Super90LoaderAudioReference::Cues)
    {
        // Retain loader handling cues; the old overhand bolt pair is retired.
        const bool bBolt=Cue.CycleFrame>=0.f;
        if(Super90ReloadCount>0&&!bBolt)
        {
            MechanicalCueTimes.Add(Cue.Frame/60.f);
            MechanicalCueSounds.Add(Super90LoaderSounds.IsValidIndex(Index)?Super90LoaderSounds[Index].Get():nullptr);
        }
        ++Index;
    }
    if(bPendingEmptyReload)
    {
        MechanicalCueTimes.Add(Ready);
        MechanicalCueSounds.Add(ChargeReleaseSound);
    }
    ReloadStages={Super90ReloadTail,Super90SpeedloaderAssets::FeedContact(Super90ReloadTail,FMath::Max(0,Super90ReloadCount-1)),Ready};
    NextMechanicalCue=0;
    const float SourceTime=Super90ReloadSourceTime(WeaponStateElapsed);
    while(NextMechanicalCue<MechanicalCueTimes.Num()&&MechanicalCueTimes[NextMechanicalCue]<SourceTime)
        ++NextMechanicalCue;
}
