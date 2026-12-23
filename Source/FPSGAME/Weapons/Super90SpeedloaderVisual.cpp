#include "../FPSGAMECharacter.h"
#include "Super90SpeedloaderAssets.h"
#include "Super90WeaponAssets.h"
#include "Super90MW22Assets.h"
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
void SetMatchSaverShellVisible(USkeletalMeshComponent* Mesh,bool Show)
{
    const auto* Asset=Mesh?Mesh->GetSkeletalMeshAsset():nullptr;
    const auto* Render=Asset?Asset->GetResourceForRendering():nullptr;
    if(!Render)return;
    for(int32 L=0;L<Render->LODRenderData.Num();++L)
        for(int32 S=0;S<Render->LODRenderData[L].RenderSections.Num();++S)
        {
            const int32 M=Render->LODRenderData[L].RenderSections[S].MaterialIndex;
            if(Asset->GetMaterials().IsValidIndex(M)
                &&Asset->GetMaterials()[M].MaterialSlotName==Super90MW22Assets::MatchSaverShellMaterial
                &&Mesh->IsMaterialSectionShown(M,L)!=Show)
                Mesh->ShowMaterialSection(M,S,Show,L);
        }
}
}

void AFPSGAMECharacter::InitializeSuper90Speedloader()
{
    Super90LoaderNormal.Reset();Super90LoaderEmpty.Reset();Super90LoaderSounds.Reset();
    Super90LoaderPropMesh=nullptr;M870SpeedloaderDropMesh=nullptr;bM870SpeedloaderDroppedThisReload=false;
    if(!IsTubeShotgunWeapon())return;
    using namespace Super90SpeedloaderAssets;
    // Index 0 is the standalone chamber cycle (M870: pump_cycle; Super90: bolt_cycle).
    const bool M870=IsM870Weapon();
    Super90LoaderNormal.SetNum(Capacity+1);Super90LoaderEmpty.SetNum(Capacity+1);
    for(int32 Count=0;Count<=Capacity;++Count)
    {
        if(Count)Super90LoaderNormal[Count]=LoadObject<UAnimSequence>(nullptr,*Animation(Count,false,M870));
        Super90LoaderEmpty[Count]=LoadObject<UAnimSequence>(nullptr,*Animation(Count,true,M870));
    }
    Super90LoaderPropMesh=LoadObject<USkeletalMesh>(nullptr,PropsFor(M870));
    // Load once with the equipped weapon, never at a mechanical contact/tick (skip 1P cosmetic drop & WAVs on Dedicated Server).
    if(!IsRunningDedicatedServer() && GetNetMode()!=NM_DedicatedServer)
    {
        M870SpeedloaderDropMesh=LoadObject<UStaticMesh>(nullptr,DropMeshFor(M870));
        for(const auto& Cue:Super90LoaderAudioReference::Cues)
            Super90LoaderSounds.Add(LoadObject<USoundBase>(nullptr,Cue.Asset));
    }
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
    else if(Super90LoaderProps&&Super90LoaderPropMesh&&Super90LoaderProps->GetSkeletalMeshAsset()!=Super90LoaderPropMesh)
    {
        Super90LoaderProps->SetSkeletalMeshAsset(Super90LoaderPropMesh);
    }
}

void AFPSGAMECharacter::UpdateSuper90SpeedloaderVisual()
{
    if(!IsTubeShotgunWeapon())return;
    const bool bM870=IsM870Weapon();
    const float Time=Super90ReloadSourceTime(WeaponStateElapsed);
    const float TailStart=bM870?M870MW19Assets::TailBegin:Super90MW22Assets::TailBeginFor(bPendingEmptyReload);
    // Native feed clips need the cartridge; idle and loader clips retain its
    // off-screen parking pose. On Super90 MatchSaverZ empty reload, hide static 12gauge_mounted
    // at EmptyMatchSaverHideBegin (0.400s) and seamlessly hand off to animated WPN_Shell!
    const bool bMatchSaverWindow=!bM870&&IsReloading()&&!bSuper90SpeedReload&&bPendingEmptyReload&&Super90ReloadCount>0
        &&Time>=Super90MW22Assets::EmptyMatchSaverHideBegin;
    if(!bM870)Super90WeaponAssets::SetMatchSaverShellVisible(AKMViewmodel,!bMatchSaverWindow);
    const bool bInspectBrass=!bM870&&WeaponState==EAKMWeaponState::Inspecting&&ActiveActionAnimation==InspectAnimation
        &&WeaponStateElapsed*FMath::Max(.01f,ActionPlayRate)>=175.f/60.f&&WeaponStateElapsed*FMath::Max(.01f,ActionPlayRate)<=368.f/60.f;
    const bool bS90EmptyShellActive=bM870||!bPendingEmptyReload
        ||(Time>=Super90MW22Assets::EmptyMatchSaverHideBegin&&Time<=47.f/60.f)
        ||(Time>=82.f/60.f);
    const bool bNativeFeed=(IsReloading()&&!bSuper90SpeedReload&&Super90ReloadCount>0
        &&WeaponStateElapsed>=ActionBlendIn&&Time<TailStart&&bS90EmptyShellActive) || bInspectBrass;
    Super90WeaponAssets::SetLooseShellVisible(AKMViewmodel,bNativeFeed);
    if(!Super90LoaderProps)return;
    // M870 & Super90 R6 speedloader: at exact wrist-flick release (f=74 = 1.2333s), hand off seamlessly from
    // skinned Hero speedloader to client-local physical spent SM_M870_Speedloader_Dropped (+0 MB VRAM)!
    const float DropAt=Super90SpeedloaderAssets::DropReleaseFor(bM870);
    if(bSuper90SpeedReload&&Super90ReloadCount>0&&IsReloading()&&AKMViewmodel&&AKMViewmodel->IsVisible()
        &&!bM870SpeedloaderDroppedThisReload&&Time>=DropAt)
    {
        bM870SpeedloaderDroppedThisReload=true;
        if(Super90LoaderProps->IsVisible())Super90LoaderProps->SetVisibility(false);
        if(!IsRunningDedicatedServer()&&GetNetMode()!=NM_DedicatedServer&&IsLocallyControlled()&&M870SpeedloaderDropMesh)
        {
            const FTransform ShellWorld=AKMViewmodel->GetSocketTransform(TEXT("WPN_Shell"),RTS_World);
            const FTransform DropXform(ShellWorld.GetRotation(),ShellWorld.GetLocation(),FVector::OneVector);
            SpawnDroppedMagazineFromComponent(M870SpeedloaderDropMesh,DropXform,Super90LoaderProps,false,
                0.24f,FVector(38.f,-118.f,-68.f),FVector(-195.f,130.f,-240.f));
        }
        return;
    }
    const bool Show=bSuper90SpeedReload&&Super90ReloadCount>0&&IsReloading()&&AKMViewmodel->IsVisible()
        &&Time>=Super90SpeedloaderAssets::PropsVisibleBeginFor(bM870)
        &&Time<Super90SpeedloaderAssets::PropsVisibleEnd(Super90ReloadCount,bM870)
        &&!bM870SpeedloaderDroppedThisReload;
    if(Super90LoaderProps->IsVisible()!=Show)Super90LoaderProps->SetVisibility(Show);
}

void AFPSGAMECharacter::ClearSuper90SpeedloaderAction()
{
    if(Super90LoaderProps)Super90LoaderProps->SetVisibility(false);
    if(IsTubeShotgunWeapon())
    {
        Super90WeaponAssets::SetLooseShellVisible(AKMViewmodel,false);
        if(!IsM870Weapon())Super90WeaponAssets::SetMatchSaverShellVisible(AKMViewmodel,true);
    }
    bSuper90SpeedReload=false;
    bM870SpeedloaderDroppedThisReload=false;
}

void AFPSGAMECharacter::SetSuper90LoaderCues()
{
    MechanicalCueTimes.Reset();MechanicalCueSounds.Reset();MechanicalCueGains.Reset();
    const bool M870=IsM870Weapon();
    const float Ready=Super90SpeedloaderAssets::Release(Super90ReloadCount,M870);
    auto AddLoader=[this](float At,int32 Idx,float Gain)
    {
        MechanicalCueTimes.Add(At);
        MechanicalCueSounds.Add(Super90LoaderSounds.IsValidIndex(Idx)?Super90LoaderSounds[Idx].Get():nullptr);
        MechanicalCueGains.Add(Gain);
    };
    if(M870)
    {
        using namespace M870MW19Assets;
        auto AddMW19=[this](float At,const TCHAR* Key,float Gain)
        {
            MechanicalCueTimes.Add(At);
            MechanicalCueSounds.Add(GetCachedMechanicalSound(SoundPath(Key)));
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
    using namespace Super90MW22Assets;
    auto AddMW22=[this](float At,const TCHAR* Key,float Gain)
    {
        MechanicalCueTimes.Add(At);
        MechanicalCueSounds.Add(GetCachedMechanicalSound(SoundPath(Key)));
        MechanicalCueGains.Add(Gain);
    };
    if(Super90ReloadCount==0)
    {
        AddMW22(CycleBoltReleaseCue,TEXT("bolt_release"),1.02f);
    }
    else
    {
        AddMW22(0.000f,TEXT("reload_start_rotate"),0.90f);
        AddLoader(LoaderDrawCue,0,0.94f);
        AddLoader(LoaderDockCue,1,0.96f);
        AddLoader(LoaderDriveCue,2,0.96f);
        AddLoader(LoaderSeatCue,3,1.00f);
        AddLoader(LoaderDetachCue,4,0.92f);
        if(bPendingEmptyReload)
        {
            AddMW22(LoaderTurnoverCue,TEXT("empty_rotate"),0.88f);
            AddMW22(LoaderEmptyBoltCue,TEXT("bolt_release"),1.04f);
            AddMW22(LoaderEmptyClosed+0.08f,TEXT("reload_end"),0.90f);
        }
        else
        {
            AddMW22(LoaderTurnoverCue,TEXT("reload_end"),0.92f);
        }
    }
    ReloadStages={Super90ReloadTail,LoaderLastContact,Ready};
    NextMechanicalCue=0;
    const float SourceTime=Super90ReloadSourceTime(WeaponStateElapsed);
    while(NextMechanicalCue<MechanicalCueTimes.Num()&&MechanicalCueTimes[NextMechanicalCue]<SourceTime)
        ++NextMechanicalCue;
}
