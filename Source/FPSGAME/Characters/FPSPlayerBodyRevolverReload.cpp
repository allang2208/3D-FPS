#include "FPSPlayerBodyComponent.h"
#include "FPSBodyWeaponMeshComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Weapons/DanWesson715WeaponAssets.h"
#include "../Weapons/DualAkimboMW19Assets.h"
#include "../Weapons/RevolverCaseSubsystem.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "Engine/World.h"

namespace FPSBodyRevolver
{
FTransform Rigid(FTransform Frame){Frame.SetScale3D(FVector::OneVector);return Frame;}
float Ease(float Begin,float End,float Time){return FMath::SmoothStep(Begin,End,Time);}
void Show(UStaticMeshComponent* Part,bool Visible,float Opacity=1.f)
{
    if(!Part)return;
    if(Part->IsVisible()!=Visible)Part->SetVisibility(Visible);
    if(Part->bHiddenInGame==Visible)Part->SetHiddenInGame(!Visible);
    Part->SetCustomPrimitiveDataFloat(0,Opacity);
}
}

void UFPSPlayerBodyComponent::PrepareRevolverReload(FFPSBodyMotionBinding& Binding)
{
    using namespace FPSBodyRevolver;
    auto* Weapon=Binding.Mesh.Get();
    // The server validates the replicated chambers and cartridge soft paths.
    // Visible loader props and cosmetic case physics only belong to viewers.
    if(GetNetMode()==NM_DedicatedServer||!Weapon||!Binding.Definition.bGunRevolver)return;
    auto& Reload=Binding.Revolver;
    const auto& Skeleton=Weapon->GetSkeletalMeshAsset()->GetRefSkeleton();
    Reload.Cylinder=Skeleton.FindBoneIndex(TEXT("WPN_Cylinder"));
    const int32 HandBone=Skeleton.FindBoneIndex(Binding.Definition.GripBone);
    if(Reload.Cylinder==INDEX_NONE||HandBone==INDEX_NONE||Binding.NativeWeaponRoot==INDEX_NONE)return;
    const bool RSH=Binding.Definition.GunDefinition==TEXT("ue_rsh12");
    if(auto* Cases=GetWorld()->GetSubsystem<URevolverCaseSubsystem>())Cases->Prime(RSH);
    const int32 Capacity=RSH?5:6;
    const FString Prefix=FString::Printf(TEXT("/Game/Weapons/DualRevolverReload20261022/SM_%s_%s_"),
        RSH?TEXT("RSH12"):TEXT("DW715"),Binding.Definition.AttachHand?TEXT("l"):TEXT("r"));
    const auto Load=[&](const FString& Suffix)->UStaticMesh*
    {
        auto* Asset=LoadObject<UStaticMesh>(nullptr,*(Prefix+Suffix));
        if(Asset)WorldRevolverAssets.AddUnique(Asset);
        return Asset;
    };
    const auto Create=[&](UStaticMesh* Asset)->UStaticMeshComponent*
    {
        auto* Part=NewObject<UStaticMeshComponent>(GetOwner(),NAME_None,RF_Transient);
        Part->ComponentTags.Add(TEXT("FPSRevolverReloadProp"));
        GetOwner()->AddInstanceComponent(Part);Part->SetStaticMesh(Asset);Part->SetupAttachment(Weapon);
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);Part->bReceivesDecals=false;
        Part->bAffectDistanceFieldLighting=false;Part->bAffectDynamicIndirectLighting=false;
        FPSBodyEquipment::ApplyOwnerVisibilityFlags(Part,false,!IsThirdPersonViewEnabled());
        Part->SetVisibleInRayTracing(false);
        Part->SetVisibility(false);Part->SetHiddenInGame(true);Part->RegisterComponent();
        WorldParts.Add(Part);WorldEquipmentHands.Add(Part,Binding.Definition.AttachHand);
        return Part;
    };
    Reload.GunInHand=Binding.FrozenPose[Binding.NativeWeaponRoot].GetRelativeTransform(FPSBodyRevolver::Rigid(Binding.FrozenPose[HandBone]));
    const FTransform FrozenCylinder=FPSBodyRevolver::Rigid(Binding.FrozenPose[Reload.Cylinder]);
    for(int32 Chamber=0;Chamber<Capacity;++Chamber)
    {
        const int32 Case=Skeleton.FindBoneIndex(*FString::Printf(TEXT("WPN_Case_%d"),Chamber));
        const int32 Round=Skeleton.FindBoneIndex(*FString::Printf(TEXT("WPN_Round_%d"),Chamber));
        auto* CaseAsset=Load(FString::Printf(TEXT("Case_%d"),Chamber));
        auto* LiveAsset=Load(FString::Printf(TEXT("Live_%d"),Chamber));
        const auto* Travel=LiveAsset?LiveAsset->FindSocket(TEXT("InsertTravel")):nullptr;
        if(Case==INDEX_NONE||Round==INDEX_NONE||!CaseAsset||!Travel)return;
        Reload.Cases.Add(Case);Reload.Rounds.Add(Round);Reload.CaseAssets.Add(CaseAsset);Reload.LiveAssets.Add(LiveAsset);
        Reload.CaseInCylinder.Add(Binding.FrozenPose[Case].GetRelativeTransform(FrozenCylinder));
        Reload.RoundInCase.Add(Binding.FrozenPose[Round].GetRelativeTransform(FPSBodyRevolver::Rigid(Binding.FrozenPose[Case])));
        Reload.InsertTravel.Add(Travel->RelativeLocation);Reload.IncomingRounds.Add(Create(LiveAsset));
    }
    auto* LoaderAsset=Load(TEXT("Loader"));
    const auto* LoaderSeat=LoaderAsset?LoaderAsset->FindSocket(TEXT("SeatInCylinder")):nullptr;
    if(!LoaderSeat)return;
    Reload.Loader=Create(LoaderAsset);
    Reload.LoaderInCylinder=FTransform(LoaderSeat->RelativeRotation,LoaderSeat->RelativeLocation);
    const int32 LoaderBone=Skeleton.FindBoneIndex(TEXT("WPN_Loader"));
    for(int32 Bone:Binding.Definition.MotionBones)
    {
        if(Skeleton.GetBoneName(Bone).ToString().StartsWith(TEXT("WPN_")))Reload.Mechanisms.Add(Bone);
        if(Bone==LoaderBone||(LoaderBone!=INDEX_NONE&&Skeleton.BoneIsChildOf(Bone,LoaderBone)))Reload.LoaderBones.Add(Bone);
    }
    Reload.bPrepared=true;
}

void UFPSPlayerBodyComponent::UpdateRevolverReload(FFPSBodyMotionBinding& Binding,TArray<FTransform>& Pose,bool bVisible,float Delta)
{
    using namespace FPSBodyRevolver;
    using namespace DanWesson715WeaponAssets;
    auto& Reload=Binding.Revolver;
    const auto HideProps=[&]()
    {
        for(const auto& Part:Reload.IncomingRounds)Show(Part.Get(),false);
        Show(Reload.Loader.Get(),false);
    };
    if(!Reload.bPrepared)return;
    const auto& Hand=Binding.Definition.AttachHand==0?DisplayState.RightHand:DisplayState.LeftHand;
    const bool Active=DisplayState.bDual&&Hand.bReloading&&Hand.ReloadSourceLength>0.f;
    // The source arm already blends the whole chain back to carry. Once this
    // hand leaves reload its live wrist-space gun (and its parts) owns the
    // grip immediately. A second blend from the frozen loader pose slides
    // the receiver through the fingers when the action is interrupted.
    Reload.HoldWeight=Active?FMath::FInterpConstantTo(Reload.HoldWeight,1.f,Delta,10.f):0.f;
    if(Reload.HoldWeight<=0.f){HideProps();Reload.StartedAt=-100.f;return;}
    const int32 Gun=Binding.NativeWeaponRoot;
    const FTransform OriginalGun=FPSBodyRevolver::Rigid(Pose[Gun]);
    FTransform StableGun;StableGun.Blend(OriginalGun,FPSBodyRevolver::Rigid(Reload.GunInHand),Reload.HoldWeight);
    // Preserve native crane/cylinder/trigger transforms relative to the gun;
    // only remove the camera-framed gun throw relative to the holding palm.
    for(int32 Bone:Reload.Mechanisms)Pose[Bone]=Pose[Bone].GetRelativeTransform(OriginalGun)*StableGun;
    Reload.PresentedParts.SetNum(Binding.Smoothed.Parts.Num(),EAllowShrinking::No);
    for(int32 PartIndex=0;PartIndex<Binding.Smoothed.Parts.Num();++PartIndex)
        Reload.PresentedParts[PartIndex]=Binding.Smoothed.Parts[PartIndex].GetRelativeTransform(OriginalGun)*StableGun;
    for(int32 Bone:Reload.LoaderBones)Pose[Bone].SetScale3D(FVector::ZeroVector);
    if(auto* Prop=Binding.ReloadProp.Get()){Prop->SetVisibility(false);Prop->SetHiddenInGame(true);}
    const float Time=Hand.Progress*Hand.ReloadSourceLength;
    const float LoaderScale=3.85f/NormalReload;
    const bool RSH=Binding.Definition.GunDefinition==TEXT("ue_rsh12");
    const int32 SideIdx=Binding.Definition.AttachHand?1:0;
    const int32 CountSafe=FMath::Max(1,static_cast<int32>(Hand.ReloadCount));
    const bool bMW19Dual=DisplayState.bDual
        && FMath::IsNearlyEqual(Hand.ReloadSourceLength,DualAkimboMW19Assets::RevolverReloadSourceLength(Hand.bSpeedloaderReload,CountSafe),0.02f);
    const float OpenTime=bMW19Dual?(SideIdx?29.f:22.f)/60.f:Open;
    const float EjectTime=bMW19Dual?DualAkimboMW19Assets::RevolverEjectSource(SideIdx)
        :(Hand.bSpeedloaderReload?Eject*LoaderScale:Hand.ReloadStart==0?(RSH?Eject:EmptyCaseClear):Open+.06f);
    if(!FMath::IsNearlyEqual(Reload.StartedAt,Hand.ReloadStartedAt,.01f))
    {
        Reload.StartedAt=Hand.ReloadStartedAt;
        Reload.InitialLive=Hand.LiveRounds;Reload.InitialCases=Hand.Cartridges;
        Reload.bDiscardLive=Hand.bDiscardReloadRounds;
        Reload.bDropArmed=Time<EjectTime;Reload.bDropped=false;Reload.bLoaderReleased=false;
    }
    const FTransform Cylinder=FPSBodyRevolver::Rigid(Pose[Reload.Cylinder]);
    const int32 Capacity=Reload.Cases.Num();
    if(Time>=EjectTime&&!Reload.bDropped)
    {
        Reload.bDropped=true;
        const bool DrawDrop=bVisible&&Character.IsValid()&&(!Character->IsLocallyControlled()||IsThirdPersonViewEnabled());
        if(Reload.bDropArmed&&DrawDrop&&GetNetMode()!=NM_DedicatedServer)
        {
            const int32 First=Reload.bDiscardLive?0:Reload.InitialLive;
            for(int32 Chamber=First;Chamber<FMath::Min(Capacity,Reload.InitialCases);++Chamber)
            {
                FTransform Frame=FPSBodyRevolver::Rigid(Reload.CaseInCylinder[Chamber]*Cylinder);
                const FVector Direction=Frame.GetRotation().RotateVector(Reload.InsertTravel[Chamber].GetSafeNormal());
                Frame.AddToTranslation(Frame.GetRotation().RotateVector(Reload.InsertTravel[Chamber]));
                auto* Weapon=Binding.Mesh.Get();
                DropRevolverCase(Chamber<Reload.InitialLive?Reload.LiveAssets[Chamber].Get():Reload.CaseAssets[Chamber].Get(),
                    Frame*Weapon->GetComponentTransform(),Weapon->GetComponentQuat().RotateVector(Direction));
            }
        }
    }
    const float LoaderSeatTime=bMW19Dual?DualAkimboMW19Assets::RevolverSpeedSeatSource:Seat*LoaderScale;
    const auto SingleSeatAt=[bMW19Dual,SideIdx,&Hand](int32 RoundIndex)
    {
        return bMW19Dual?DualAkimboMW19Assets::RevolverSingleSeatSource(SideIdx,RoundIndex):SingleSeatTime(RoundIndex,Hand.ReloadStart==0);
    };
    const bool WaitingForDiscardedReload=Reload.bDiscardLive&&Time>=EjectTime&&Time<
        (Hand.bSpeedloaderReload?LoaderSeatTime:SingleSeatAt(0));
    const int32 Loaded=WaitingForDiscardedReload?0:Hand.LiveRounds;
    for(int32 Chamber=0;Chamber<Capacity;++Chamber)
    {
        const FTransform Seated=Reload.CaseInCylinder[Chamber]*Cylinder;
        FTransform OldCartridge=Seated;
        const int32 FirstEjected=Reload.bDiscardLive?0:Reload.InitialLive;
        if(Time<EjectTime&&Chamber>=FirstEjected&&Chamber<Reload.InitialCases)
            OldCartridge.AddToTranslation(Seated.GetRotation().RotateVector(Reload.InsertTravel[Chamber])*
                Ease(FMath::Max(OpenTime,EjectTime-.20f),EjectTime,Time));
        Pose[Reload.Cases[Chamber]]=OldCartridge;
        Pose[Reload.Rounds[Chamber]]=Reload.RoundInCase[Chamber]*FPSBodyRevolver::Rigid(OldCartridge);
        const int32 CasesVisible=Time<EjectTime?Reload.InitialCases:Loaded;
        if(Chamber>=CasesVisible)Pose[Reload.Cases[Chamber]].SetScale3D(FVector::ZeroVector);
        if(Chamber>=Loaded)Pose[Reload.Rounds[Chamber]].SetScale3D(FVector::ZeroVector);
        auto* Part=Reload.IncomingRounds[Chamber].Get();
        const int32 LoadingIndex=Chamber-(Hand.bSpeedloaderReload?0:Hand.ReloadStart);
        if(LoadingIndex<0||LoadingIndex>=Hand.ReloadCount){Show(Part,false);continue;}
        const float Contact=Hand.bSpeedloaderReload?LoaderSeatTime:SingleSeatAt(LoadingIndex);
        const float Appear=Hand.bSpeedloaderReload?(bMW19Dual?100.f/60.f:RoundsVisible*LoaderScale):(Contact-(bMW19Dual?.36f:.48f));
        if(Time<Appear||Time>=Contact){Show(Part,false);continue;}
        FTransform Incoming=FPSBodyRevolver::Rigid(Seated);
        Incoming.AddToTranslation(Incoming.GetRotation().RotateVector(Reload.InsertTravel[Chamber])*(1.f-Ease(Appear,Contact,Time)));
        if(Part)
        {
            Part->SetRelativeTransform(Incoming);Show(Part,bVisible,Ease(Appear,Appear+.08f,Time));
            FPSBodyEquipment::ApplyShadowFlags(Part,bVisible&&ShouldWorldBodyCastShadow());
        }
    }
    if(Hand.bSpeedloaderReload)
    {
        const float Appear=bMW19Dual?100.f/60.f:RoundsVisible*LoaderScale;
        const float Withdraw=bMW19Dual?148.f/60.f:2.68f*LoaderScale;
        const float End=bMW19Dual?175.f/60.f:3.02f*LoaderScale;
        FTransform LoaderFrame=Reload.LoaderInCylinder*Cylinder;
        const FVector Extraction=(Reload.CaseInCylinder[0]*Cylinder).GetRotation().RotateVector(Reload.InsertTravel[0]);
        if(Time<LoaderSeatTime)LoaderFrame.AddToTranslation(Extraction*(1.f-Ease(Appear,LoaderSeatTime,Time)));
        else
        {
            if(!Reload.bLoaderReleased)
            {
                Reload.ReleasedLoaderInGun=LoaderFrame.GetRelativeTransform(StableGun);
                Reload.bLoaderReleased=true;
            }
            // Once disengaged, follow the stable gun rather than the closing
            // cylinder. Withdraw in one straight line, then dither away.
            LoaderFrame=Reload.ReleasedLoaderInGun*StableGun;
            const FVector Back=LoaderFrame.GetRotation().RotateVector(Reload.LoaderInCylinder.GetRotation().UnrotateVector(
                Reload.CaseInCylinder[0].GetRotation().RotateVector(Reload.InsertTravel[0].GetSafeNormal())));
            LoaderFrame.AddToTranslation(Back*4.f*Ease(LoaderSeatTime,Withdraw,Time));
        }
        if(auto* Part=Reload.Loader.Get())
        {
            Part->SetRelativeTransform(LoaderFrame);
            Show(Part,bVisible&&Time>=Appear&&Time<End,Ease(Appear,Appear+.08f,Time)*(1.f-Ease(Withdraw,End,Time)));
            FPSBodyEquipment::ApplyShadowFlags(Part,Part->IsVisible()&&ShouldWorldBodyCastShadow());
        }
    }
    else Show(Reload.Loader.Get(),false);
}

void UFPSPlayerBodyComponent::DropRevolverCase(UStaticMesh* Geometry,const FTransform& Frame,const FVector& Direction)
{
    if(!Geometry || !GetOwner())return;
    if(auto* Cases=GetWorld()->GetSubsystem<URevolverCaseSubsystem>())
        Cases->Drop(GetOwner(),Geometry,Frame,GetOwner()->GetVelocity()+Direction*FMath::FRandRange(51.f,84.f)
            +FVector(0.,0.,-16.)+FMath::VRand()*13.);
}
