#include "DrownedNunLord.h"
#include "DrownedNunTracks.inl"
#include "DrownedNunWater.h"
#include "DrownedNunTuning.h"
#include "../Movement/EntityBodyContact.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "MonsterCombatComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterCorpseRagdollComponent.h"
#include "MonsterRagdollPhysics.h"
#include "FatZombieAnimInstance.h"
#include "Animation/AnimSequence.h"
#include "Animation/PoseSnapshot.h"
#include "ChaosCloth/ChaosClothingSimulationInteractor.h"
#include "ClothingAsset.h"
#include "ClothingSimulationFactory.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"
#include "TimerManager.h"

void ADrownedNunLord::OnRep_Motion()
{
    if(!HasAuthority()&&GetWorld())
    {
        SampleAt=GetWorld()->GetTimeSeconds();
        // Ward properties can arrive before the first usable actor clock.
        if(WardHealth>0.f&&!bWardRegistered)UpdateWard();
    }
    if(Motion.Action==EDNAction::Death)
    {
        ResetWard();
        if(auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>())Contacts->UnregisterEntity(this);
        GetCharacterMovement()->DisableMovement();
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        // Never wipe ragdoll floor collision when Motion.ElapsedMs replicates every 230ms on clients!
        if(Corpse&&(Corpse->WasAttempted()||Corpse->IsFrozen()))return;
        if(GetNetMode()==NM_DedicatedServer||IsRunningDedicatedServer())
            GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        else
            GetMesh()->SetCollisionResponseToChannel(ECC_Visibility,ECR_Ignore);
    }
    if(bLoaded)Present(0.f);
}
void ADrownedNunLord::PlayCue(FName Id,FVector Point,float Gain,float Seek,bool Follow)
{
    if(!Attenuation||GetNetMode()==NM_DedicatedServer)return;
    auto* Sound=Waves.FindRef(Id).Get();
    if(!Sound||Seek>=Sound->GetDuration())return;
#if WITH_EDITOR
    static const bool Audit=FParse::Param(FCommandLine::Get(),TEXT("NunWire"));
    if(Audit)UE_LOG(LogTemp,Display,TEXT("DN_SOUND serial=%u id=%s time=%.4f"),Motion.Serial,*Id.ToString(),PresentedAge);
#endif
    if(Follow)
    {
        if(auto* V=UGameplayStatics::SpawnSoundAttached(Sound,GetMesh(),NAME_None,Point,
            EAttachLocation::KeepWorldPosition,true,Gain,1.f,Seek,Attenuation))Voices.Add(V);
    }
    else UGameplayStatics::PlaySoundAtLocation(this,Sound,Point,Gain,1.f,Seek,Attenuation);
}
void ADrownedNunLord::MulticastContact_Implementation(FVector_NetQuantize10 At,bool Flesh)
{
    PlayCue(Flesh?TEXT("Contact"):TEXT("Splash"),At,.94f,0,false);
}
void ADrownedNunLord::Audio(float From,float Until,float Length,bool Loop)
{
    if(GetNetMode()==NM_DedicatedServer)return;
    Voices.RemoveAll([](const TObjectPtr<UAudioComponent>& V){return !IsValid(V.Get())||!V->IsPlaying();});
    const auto Emit=[&](float Stamp,FName Id,float Volume,bool Follow=true,int32 Well=-1)
    {
        const float At=Loop?Stamp+FMath::FloorToFloat((Until-Stamp)/Length)*Length:Stamp;
        if(At<0.f||At<=From||At>Until||Until-At>.46f)return;
        FVector P=GetActorLocation()+FVector(0,0,40);
        if(Well>=0)
        {
            FVector W=DNTracks::Wells[Well];W.X=DNBalance::SpringX(W.X);
            if(Motion.Limits.Num()&&W.X>Motion.Limits[0])return;
            W.Z=21+(Motion.Bed.IsValidIndex(Well)?Motion.Bed[Well]:0);P=WorldPoint(W);
        }
        else if(!Follow)P=GetMesh()->GetSocketLocation(TEXT("chalice"));
        PlayCue(Id,P,Volume,FMath::Max(0.f,Until-At),Follow);
    };
    switch(Motion.Action)
    {
    case EDNAction::Idle:
        Emit(.08f,TEXT("Drip"),.29f);Emit(1.34f,TEXT("Hush"),.29f);Emit(3.15f,TEXT("Beads"),.16f);break;
    case EDNAction::Move:
        Emit(.03f,TEXT("WetL"),.43f);Emit(1.03f,TEXT("WetR"),.43f);Emit(.55f,TEXT("Hem"),.18f);break;
    case EDNAction::Hit:Emit(0,TEXT("Ache"),.82f);Emit(.09f,TEXT("Beads"),.32f);break;
    case EDNAction::Stun:Emit(.03f,TEXT("Vertigo"),.53f);Emit(1.58f,TEXT("Hush"),.45f);break;
    case EDNAction::Push:Emit(.0f,TEXT("Slip"),.87f);Emit(.32f,TEXT("WetR"),.55f);Emit(.67f,TEXT("WetL"),.5f);break;
    case EDNAction::Death:
        Emit(0,TEXT("Drown"),1.f);Emit(.65f,TEXT("Beads"),.6f);
        Emit(1.01f,TEXT("Crash"),1.12f,false);Emit(1.25f,TEXT("Rim"),.69f,false);Emit(1.42f,TEXT("Slump"),.8f,false);break;
    case EDNAction::Drive:
        Emit(.04f,TEXT("Raise"),.68f);Emit(.37f,TEXT("Hem"),.68f);Emit(.50f,TEXT("WetL"),.62f);
        Emit(.60f,TEXT("Rim"),1.f,false);Emit(.72f,TEXT("Splash"),.53f,false);break;
    case EDNAction::Crescent:
        Emit(.08f,TEXT("Prime"),.63f);Emit(.47f,TEXT("WetR"),.52f);Emit(.64f,TEXT("Hem"),.78f);
        Emit(.77f,TEXT("Tide"),1.f);Emit(1.54f,TEXT("Fall"),.86f,false);break;
    case EDNAction::Votive:
        Emit(.08f,TEXT("Psalm"),.87f);Emit(.35f,TEXT("Inhale"),.85f);Emit(1.54f,TEXT("Hem"),.85f);
        Emit(1.79f,TEXT("Rim"),1.f,false);
        for(int32 I=0;I<9;++I)Emit(DNTracks::Rise[I]/60.f,I<6?TEXT("Font"):TEXT("FontDeep"),I%3?.31f:.76f,false,I);
        Emit(3.45f,TEXT("Fall"),.62f,false,8);break;
    case EDNAction::Volley:
        Emit(.04f,TEXT("Raise"),.59f);Emit(.33f,TEXT("Psalm"),.58f);
        for(int32 I=0;I<3;++I)
        {
            Emit(DNTracks::Time[I]-.249f,TEXT("Prime"),.49f);
            Emit(DNTracks::Time[I],I==2?TEXT("LanceHeavy"):TEXT("Lance"),1.f,false);
        }
        Emit(2.43f,TEXT("Beads"),.35f);break;
    }
}
void ADrownedNunLord::ShowFlights()
{
    uint8 Running=0;
    if(!IsMonsterDead())for(const auto& F:Flights)
    {
        const int32 I=F.Shot;
        if(I>=3||F.bStopped||I>=Bolts.Num())continue;
        const float Distance=FMath::Max(0.f,float(Clock()-F.At)*DNTracks::Speed[I]);
        if(Distance>=F.EndDistance||Distance<.5f)continue;
        Running|=1u<<I;
        auto* Bolt=Bolts[I].Get();
        const float Side=I==2?1.17f:1.f;
        const FVector Dir=F.Direction;
        const FQuat Rotation=Dir.Rotation().Quaternion()*GetMesh()->GetRelativeRotation().Quaternion();
        Bolt->SetWorldTransform(FTransform(Rotation,F.Origin+Dir*Distance,FVector(Side,FMath::Min(Distance,DNTracks::Length[I])/172.f,Side)));
        Bolt->SetVisibility(true);
    }
    for(int32 I=0;I<Bolts.Num();++I)if(!(Running&(1u<<I)))Bolts[I]->SetVisibility(false);
}
void ADrownedNunLord::Present(float Dt)
{
    auto* MeshComp=GetMesh();
    auto* Player=Cast<UFatZombieAnimInstance>(MeshComp->GetAnimInstance());
    const EDNAction A=Motion.Action;
    auto* Clip=Clips[int32(A)].Get();
    if(!Player||!Clip)return;
    const bool Dedicated=GetNetMode()==NM_DedicatedServer;
    const bool Start=!bPresented||Presented!=Motion.Serial;
    const bool Loop=A<=EDNAction::Move||A==EDNAction::Stun;
    const float Length=FMath::Max(.01f,Clip->GetPlayLength());
    const float Age=FMath::Max(0.f,float(Clock()-Motion.Start));
    const float Speed=A==EDNAction::Move?WalkSpeed/42.05f:A==EDNAction::Votive?DNBalance::RiseRate:1.f;
    const float Next=Age*Speed;
    if(Start)
    {
        for(UAudioComponent* V:Voices)if(IsValid(V))V->FadeOut(.059f,0.f);
        Voices.Reset();Water->ClearSurface();PresentedAge=Next;Presented=Motion.Serial;bPresented=true;
        AudioAge=Next<=.15f?-.001f:Next-.15f;
        FMonsterClipTransition T;T.StartTime=Loop?FMath::Fmod(Next,Length):FMath::Min(Length,Next);
        T.bContinueOutgoingLoop=Loop;Player->TransitionTo(Clip,Loop,true,Loop?.145f:.08f,T);
        if(A==EDNAction::Death&&!Dedicated)Corpse->PrepareDeath(MeshComp);
    }
    PresentedAge=FMath::Max(PresentedAge,Next);
    const float T=Loop?FMath::Fmod(PresentedAge,Length):FMath::Min(Length,PresentedAge);
    Player->SetCombatTime(T);
    if(Dedicated)return;
    Audio(AudioAge,PresentedAge,Length,Loop);AudioAge=PresentedAge;
    ShowFlights();
    const bool bRecent=MeshComp->WasRecentlyRendered(.45f);
    // Active water can enter the viewer's frustum before the caster is visible.
    // Cosmetic idle drips still use the recent-render gate.
    if(bRecent||Casting())
    {
        const FTransform X=Casting()?FTransform(FRotator(0,Motion.Yaw,0),Motion.Origin):
            FTransform(FRotator(0,GetActorRotation().Yaw,0),GetActorLocation()-FVector(0,0,98.15));
        if(!BowlOptics)
        {
            const int32 Slot=MeshComp->GetMaterialIndex(TEXT("M_DN_Spring"));
            if(Slot!=INDEX_NONE)BowlOptics=MeshComp->CreateDynamicMaterialInstance(Slot);
        }
        if(BowlOptics)
        {
            const FVector Center=MeshComp->GetSocketLocation(TEXT("spring"));
            BowlOptics->SetVectorParameterValue(TEXT("SpringOrigin"),FLinearColor(Center.X,Center.Y,Center.Z,1.f));
        }
        Water->SetWorldTransform(X);Water->Show(int32(A),T,Motion.Limits,Motion.Bed);
    }
    else Water->ClearSurface();
    ClothProbe-=Dt;
    if(ClothProbe<=0.f||Start)
    {
        ClothProbe=.2f;bDrape=false;
        if(A==EDNAction::Death)
        {
            // Death releases the distance/CC budget gate and loosens standing combat cloth springs
            // per-instance so wet robes slump naturally onto the floor instead of staying board-stiff.
            bDrape=true;
            if(Start)
            {
                ApplyDeathClothRelaxation(MeshComp->IsClothingSimulationSuspended()||MeshComp->ClothBlendWeight<0.1f);
            }
        }
        else if(bRecent&&!Combat->IsImmobileReaction())
            for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
            {
                auto* PC=It->Get();if(!PC||!PC->IsLocalController())continue;
                FVector Eye;FRotator View;PC->GetPlayerViewPoint(Eye,View);
                if(FVector::DistSquared(GetActorLocation(),Eye)<FMath::Square(1750.f)){bDrape=true;break;}
            }
    }
    const bool FullDrape=bDrape||MeshComp->ClothBlendWeight>0.f;
    const int32 Forced=FullDrape?1:0;
    if(MeshComp->GetForcedLOD()!=Forced)MeshComp->SetForcedLOD(Forced);
    MeshComp->bEnableUpdateRateOptimizations=!FullDrape&&A<=EDNAction::Move&&!HasAuthority();
    if(bDrape&&MeshComp->IsClothingSimulationSuspended())
    {MeshComp->ResumeClothingSimulation();MeshComp->ForceClothNextUpdateTeleportAndReset();}
    const float Weight=A==EDNAction::Death?1.0f:.68f;
    MeshComp->ClothBlendWeight=FMath::FInterpConstantTo(MeshComp->ClothBlendWeight,bDrape?Weight:0.f,Dt,A==EDNAction::Death?8.f:4.f);
    if(!bDrape&&MeshComp->ClothBlendWeight<=0.f&&!MeshComp->IsClothingSimulationSuspended())MeshComp->SuspendClothingSimulation();
    if(A!=EDNAction::Death)return;
    if(!Corpse->WasAttempted()&&Age<Length)
    {
        Corpse->RecordDeathPose(MeshComp,Dt);
        if(Age>=Length*MonsterCombatTuning::DeathAnimationFraction&&Corpse->Start(MeshComp,FVector::ZeroVector,true))
        {Water->ClearSurface();SetActorTickEnabled(false);return;}
    }
    if(Age>=Length){Water->ClearSurface();Corpse->FreezeAnimatedPose(MeshComp);SetActorTickEnabled(false);}
}

void ADrownedNunLord::ApplyDeathClothRelaxation(bool bResetAndTeleport)
{
    USkeletalMeshComponent* MeshComp=GetMesh();
    if(!MeshComp||GetNetMode()==NM_DedicatedServer||IsRunningDedicatedServer())return;
    MeshComp->SetAllowClothActors(true);
    MeshComp->bDisableClothSimulation=false;
    MeshComp->bCollideWithEnvironment=true;
    MeshComp->bForceCollisionUpdate=true;
    MeshComp->bEnableUpdateRateOptimizations=false;
    MeshComp->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    MeshComp->SetForcedLOD(1);
#if WITH_EDITOR
    if(IsRunningCommandlet()||(GetWorld()&&!GetWorld()->IsGameWorld()))
    {
        MeshComp->SetUpdateAnimationInEditor(true);
        MeshComp->SetUpdateClothInEditor(true);
    }
#endif
    if(MeshComp->GetClothingSimulationInstances().IsEmpty()&&MeshComp->GetSkeletalMeshAsset()&&!MeshComp->GetSkeletalMeshAsset()->GetMeshClothingAssets().IsEmpty())
    {
        MeshComp->RecreateClothingActors();
        bResetAndTeleport=true;
    }
    if(MeshComp->GetClothingSimulationInstances().IsEmpty()&&MeshComp->GetSkeletalMeshAsset())
    {
        TArray<UClothingAssetBase*> UsedAssets;
        MeshComp->GetSkeletalMeshAsset()->GetClothingAssetsInUse(UsedAssets);
        UClothingAssetBase* FirstCloth=MeshComp->GetSkeletalMeshAsset()->GetMeshClothingAssets().IsEmpty()?nullptr:MeshComp->GetSkeletalMeshAsset()->GetMeshClothingAssets()[0].Get();
        UClothingSimulationFactory* Factory=FirstCloth?UClothingSimulationFactory::GetClothingSimulationFactory(FirstCloth):nullptr;
        UE_LOG(LogTemp,Warning,TEXT("[DrownedNunCloth] RecreateClothingActors yielded 0 instances! allow=%d disable=%d reg=%d used=%d/%d firstValid=%d factory=%s worldType=%d cmdlet=%d"),
            MeshComp->GetAllowClothActors()?1:0,MeshComp->bDisableClothSimulation?1:0,MeshComp->IsRegistered()?1:0,
            UsedAssets.Num(),MeshComp->GetSkeletalMeshAsset()->GetMeshClothingAssets().Num(),
            (FirstCloth&&FirstCloth->IsValid())?1:0,*GetNameSafe(Factory),
            GetWorld()?int32(GetWorld()->WorldType):-1,IsRunningCommandlet()?1:0);
    }
    // Standing combat MaxDistance is authored tight (3.7..5.8 cm) so robes never snag legs while running,
    // and bone-skinned trim (Turned edge gilt border + Edge waterweed in DN5_03_Mantle) tracks the skeleton.
    // On death, relax travel to 1.30x (4.8..7.5 cm) and zero per-instance AnimDrive so soaked linen softens
    // and pools cleanly onto the floor WITHOUT detaching from the bone-skinned gold trim or waterweed fringe!
    MeshComp->SetClothMaxDistanceScale(1.30f);
    MeshComp->ClothBlendWeight=1.0f;
    if(MeshComp->IsClothingSimulationSuspended())
    {
        MeshComp->ResumeClothingSimulation();
        bResetAndTeleport=true;
    }
    if(!MeshComp->ClothTickFunction.IsTickFunctionRegistered())
    {
        MeshComp->RegisterClothTick(true);
    }
    MeshComp->ClothTickFunction.SetTickFunctionEnable(true);

    int32 AppliedDrivers=0;
    int32 TotalPanels=0;
    if(USkeletalMesh* Asset=MeshComp->GetSkeletalMeshAsset())
    {
        for(UClothingAssetBase* BaseAsset : Asset->GetMeshClothingAssets())
        {
            const auto* Cloth=Cast<UClothingAssetCommon>(BaseAsset);
            if(!Cloth)continue;
            ++TotalPanels;
            UClothingSimulationInteractor* Sim=MeshComp->GetClothingSimulationInteractor(Cloth->GetFName());
            if(!Sim)Sim=MeshComp->GetClothingSimulationInteractor(NAME_None);
            if(Sim)
            {
                if(auto* Driver=Cast<UChaosClothingInteractor>(Sim->GetClothingInteractor(Cloth->GetFName())))
                {
                    // Per-instance command queue: never mutates the shared combat cloth asset!
                    Driver->SetAnimDrive(FVector2D(0.f,0.f),FVector2D(0.f,0.f));
                    Driver->SetMaterial(FVector2D(0.93f,0.93f),FVector2D(0.016f,0.016f),FVector2D(0.82f,0.82f));
                    Driver->SetMaterialBuckling(FVector2D(0.55f,0.55f),FVector2D(0.007f,0.007f));
                    Driver->SetLongRangeAttachment(FVector2D(0.78f,0.78f),FVector2D(1.045f,1.045f));
                    Driver->SetDamping(0.045f,0.075f);
                    Driver->SetGravity(1.30f,false,FVector(0.f,0.f,-980.665f));
                    Driver->SetCollision(1.45f,0.50f,true,1.4f);
                    Driver->SetVelocityScale(FVector(0.42f),0.32f,0.28f);
                    ++AppliedDrivers;
                }
            }
        }
    }
    if(bResetAndTeleport)
    {
        MeshComp->ForceClothNextUpdateTeleportAndReset();
    }
    else
    {
        MeshComp->ForceClothNextUpdateTeleport();
    }
    UE_LOG(LogTemp,Display,TEXT("[DrownedNunCloth] ApplyDeathClothRelaxation applied=%d/%d inst=%d simData=%d canSim=%d tickReg=%d tickEn=%d recent=%d reset=%d"),
        AppliedDrivers,TotalPanels,MeshComp->GetClothingSimulationInstances().Num(),
        MeshComp->GetCurrentClothingData_AnyThread().Num(),
        MeshComp->CanSimulateClothing()?1:0,
        MeshComp->ClothTickFunction.IsTickFunctionRegistered()?1:0,
        MeshComp->ClothTickFunction.IsTickFunctionEnabled()?1:0,
        MeshComp->WasRecentlyRendered(0.5f)?1:0,
        bResetAndTeleport?1:0);
}

void ADrownedNunLord::OnDeathRagdollStarted()
{
    if(GetNetMode()==NM_DedicatedServer||IsRunningDedicatedServer())return;
    // Ensure ClothBlendWeight=1.0 and relaxed cloth springs are active even on distant kills or late client arrivals
    // before UMonsterCorpseRagdollComponent::Start disables Actor Tick.
    ApplyDeathClothRelaxation(GetMesh()&&GetMesh()->GetCurrentClothingData_AnyThread().IsEmpty());
}

void ADrownedNunLord::RelaxDeathGarmentPose(FPoseSnapshot& Pose)
{
    USkeletalMeshComponent* MeshComp=GetMesh();
    if(!MeshComp||!MeshComp->GetSkeletalMeshAsset()||!Pose.bIsValid||Pose.LocalTransforms.IsEmpty())return;
    if(GetNetMode()==NM_DedicatedServer||IsRunningDedicatedServer())return;

    const FReferenceSkeleton& Ref=MeshComp->GetSkeletalMeshAsset()->GetRefSkeleton();
    const int32 NumBones=FMath::Min(Pose.LocalTransforms.Num(),Ref.GetNum());
    if(NumBones<=0)return;

    // Build reference component-space pose to extract each garment chain's authored local forward/drape axis.
    TArray<FTransform> RefCS=Ref.GetRefBonePose();
    for(int32 I=0;I<RefCS.Num();++I)
    {
        const int32 P=Ref.GetParentIndex(I);
        if(P>=0)RefCS[I]*=RefCS[P];
    }

    const FTransform MeshWorld=MeshComp->GetComponentTransform();
    TArray<FTransform> WorldPose;
    WorldPose.SetNum(NumBones);
    auto RebuildWorldPose=[&]()
    {
        for(int32 I=0;I<NumBones;++I)
        {
            const int32 P=Ref.GetParentIndex(I);
            const FTransform ParentW=(P>=0&&P<NumBones)?WorldPose[P]:MeshWorld;
            WorldPose[I]=Pose.LocalTransforms[I]*ParentW;
        }
    };
    RebuildWorldPose();

    const int32 PelvisIdx=Ref.FindBoneIndex(TEXT("pelvis"));
    const FVector PelvisW=(PelvisIdx>=0&&PelvisIdx<NumBones)?WorldPose[PelvisIdx].GetLocation():MeshWorld.GetLocation();

    // Sample true blocking floor below the settled corpse pelvis (falls back cleanly to pelvis Z - 18 cm).
    double DefaultFloorZ=PelvisW.Z-18.0;
    if(UWorld* World=GetWorld())
    {
        FHitResult FloorHit;
        if(MonsterRagdollPhysics::TraceBlockingFloor(World,PelvisW+FVector(0,0,120),PelvisW-FVector(0,0,260),this,FloorHit,0.45f))
        {
            DefaultFloorZ=FloorHit.ImpactPoint.Z;
        }
    }

    // All 17 unsimulated garment bones (no rigid bodies in SK_DrownedNun_PhysicsAsset):
    // When ragdoll rolls/tilts pelvis/thigh/spine_03/lowerarm, these bones would otherwise stay rigidly
    // welded at mid-fall local angles, sticking out like cardboard fins and pulling Chaos Cloth anchors up!
    // Skirt chains respect sibling calf/foot height so the gown drapes OVER the legs instead of sinking under them.
    struct FGarmentLink
    {
        const TCHAR* Bone;
        const TCHAR* Child;
        const TCHAR* ClearanceBone;
        float ClearanceOffsetCm;
        float FallbackLenCm;
        float RelaxAlpha;
        float MaxRotDeg;
    };
    const FGarmentLink Links[]={
        {TEXT("skirt_01_l"),  TEXT("skirt_02_l"),  TEXT("calf_l"), 7.5f, 26.f, 0.72f, 55.f},
        {TEXT("skirt_02_l"),  nullptr,             TEXT("foot_l"), 5.5f, 25.f, 0.85f, 70.f},
        {TEXT("skirt_01_r"),  TEXT("skirt_02_r"),  TEXT("calf_r"), 7.5f, 26.f, 0.72f, 55.f},
        {TEXT("skirt_02_r"),  nullptr,             TEXT("foot_r"), 5.5f, 25.f, 0.85f, 70.f},
        {TEXT("train_01"),    TEXT("train_02"),    nullptr,        0.0f, 48.f, 0.80f, 75.f},
        {TEXT("train_02"),    TEXT("train_03"),    nullptr,        0.0f, 38.f, 0.88f, 80.f},
        {TEXT("train_03"),    nullptr,             nullptr,        0.0f, 52.f, 0.92f, 85.f},
        {TEXT("mantle_01"),   TEXT("mantle_02"),   nullptr,        0.0f, 26.f, 0.68f, 55.f},
        {TEXT("mantle_02"),   nullptr,             nullptr,        0.0f, 29.f, 0.86f, 75.f},
        {TEXT("veil_01"),     TEXT("veil_02"),     nullptr,        0.0f, 24.f, 0.65f, 55.f},
        {TEXT("veil_02"),     TEXT("veil_03"),     nullptr,        0.0f, 27.f, 0.82f, 70.f},
        {TEXT("veil_03"),     nullptr,             nullptr,        0.0f, 22.f, 0.90f, 80.f},
        {TEXT("sleeve_01_l"), TEXT("sleeve_02_l"), nullptr,        0.0f, 22.f, 0.58f, 60.f},
        {TEXT("sleeve_02_l"), TEXT("sleeve_03_l"), nullptr,        0.0f, 25.f, 0.78f, 75.f},
        {TEXT("sleeve_03_l"), nullptr,             nullptr,        0.0f, 26.f, 0.86f, 80.f},
        {TEXT("sleeve_01_r"), TEXT("sleeve_02_r"), nullptr,        0.0f, 22.f, 0.58f, 60.f},
        {TEXT("sleeve_02_r"), TEXT("sleeve_03_r"), nullptr,        0.0f, 25.f, 0.78f, 75.f},
        {TEXT("sleeve_03_r"), nullptr,             nullptr,        0.0f, 26.f, 0.86f, 80.f},
        {TEXT("cord_01"),     nullptr,             nullptr,        0.0f, 14.f, 0.82f, 75.f},
        {TEXT("cord_02"),     nullptr,             nullptr,        0.0f, 21.f, 0.82f, 75.f},
    };

    // Extract the rig's universal bone-local length axis (Blender +Y mapped through FBX import) from a known
    // chain pair so tip bones with horizontal rest orientation (especially train_03!) use their TRUE head->tail
    // bone axis instead of assuming bind-pose -Z (which would pitch train_03 +75 deg straight into the sky!).
    FVector RigPrimaryLocalAxis=FVector::YAxisVector;
    {
        const int32 S1=Ref.FindBoneIndex(TEXT("skirt_01_l"));
        const int32 S2=Ref.FindBoneIndex(TEXT("skirt_02_l"));
        if(S1>=0&&S2>=0)
        {
            const FVector RefSeg=(RefCS[S2].GetLocation()-RefCS[S1].GetLocation()).GetSafeNormal();
            const FVector LocalSeg=RefCS[S1].InverseTransformVectorNoScale(RefSeg).GetSafeNormal();
            if(!LocalSeg.IsNearlyZero())RigPrimaryLocalAxis=LocalSeg;
        }
    }

    for(const FGarmentLink& L : Links)
    {
        const int32 B=Ref.FindBoneIndex(L.Bone);
        if(B<=0||B>=NumBones)continue;
        const int32 Parent=Ref.GetParentIndex(B);
        if(Parent<0||Parent>=NumBones)continue;
        const int32 Child=L.Child?Ref.FindBoneIndex(L.Child):INDEX_NONE;

        const FVector JointW=WorldPose[B].GetLocation();
        FVector CurDir=FVector::ZeroVector;
        float SegLen=L.FallbackLenCm;
        if(Child>=0&&Child<NumBones)
        {
            const FVector Delta=WorldPose[Child].GetLocation()-JointW;
            const double Len=Delta.Size();
            if(Len>2.0)
            {
                CurDir=Delta/Len;
                SegLen=float(Len);
            }
        }
        if(CurDir.IsNearlyZero())
        {
            // Use the bone's true local primary axis (head->tail) rather than bind-pose -Z.
            CurDir=WorldPose[B].TransformVectorNoScale(RigPrimaryLocalAxis).GetSafeNormal();
        }
        if(CurDir.IsNearlyZero())continue;

        double LocalFloorZ=DefaultFloorZ;
        if(UWorld* World=GetWorld())
        {
            FHitResult LocalHit;
            if(MonsterRagdollPhysics::TraceBlockingFloor(World,JointW+FVector(0,0,90),JointW-FVector(0,0,220),this,LocalHit,0.45f))
            {
                LocalFloorZ=LocalHit.ImpactPoint.Z;
            }
        }

        // Preserve horizontal outward flow so skirt/train/veil spread naturally across the floor rather than collapsing inward.
        FVector Horiz=FVector(CurDir.X,CurDir.Y,0.0).GetSafeNormal();
        if(Horiz.IsNearlyZero())
        {
            Horiz=FVector(JointW.X-PelvisW.X,JointW.Y-PelvisW.Y,0.0).GetSafeNormal();
        }
        if(Horiz.IsNearlyZero())Horiz=FVector::ForwardVector;

        double TargetTipZ=LocalFloorZ+2.5;
        if(L.ClearanceBone)
        {
            const int32 ClearIdx=Ref.FindBoneIndex(L.ClearanceBone);
            if(ClearIdx>=0&&ClearIdx<NumBones)
            {
                const FVector ClearW=WorldPose[ClearIdx].GetLocation();
                const FVector ProjectedTipXY=JointW+Horiz*double(SegLen);
                if(FVector::DistSquared2D(ProjectedTipXY,ClearW)<FMath::Square(34.0)||
                   FVector::DistSquared2D(JointW,ClearW)<FMath::Square(34.0))
                {
                    TargetTipZ=FMath::Max(TargetTipZ,ClearW.Z+double(L.ClearanceOffsetCm));
                }
            }
        }
        const double Dz=FMath::Clamp((TargetTipZ-JointW.Z)/FMath::Max(10.0,double(SegLen)),-0.92,0.12);
        const double HorizMag=FMath::Sqrt(FMath::Max(0.0,1.0-Dz*Dz));
        const FVector DesiredDir=(Horiz*HorizMag+FVector(0.0,0.0,Dz)).GetSafeNormal();

        const FQuat FullRot=FQuat::FindBetweenNormals(CurDir,DesiredDir);
        const double FullAngleRad=FullRot.GetAngle();
        const double MaxRad=FMath::DegreesToRadians(double(L.MaxRotDeg));
        const double EffectiveAlpha=(FullAngleRad>1e-4)?FMath::Min(double(L.RelaxAlpha),MaxRad/FullAngleRad):double(L.RelaxAlpha);
        const FQuat BlendRot=FQuat::Slerp(FQuat::Identity,FullRot,EffectiveAlpha).GetNormalized();
        FTransform NewWorld=WorldPose[B];
        NewWorld.SetRotation((BlendRot*WorldPose[B].GetRotation()).GetNormalized());
        Pose.LocalTransforms[B]=NewWorld.GetRelativeTransform(WorldPose[Parent]);

        // Propagate immediately to child links in the same chain before relaxing them!
        RebuildWorldPose();
    }
}

bool ADrownedNunLord::SettleDeathDrape()
{
    USkeletalMeshComponent* MeshComp=GetMesh();
    if(!MeshComp||!GetWorld()||!IsMonsterDead()||GetNetMode()==NM_DedicatedServer||IsRunningDedicatedServer())return false;
    // FreezePose has just switched AnimInstance to UMonsterCorpsePoseAnimInstance and
    // RelaxDeathGarmentPose has already slumped all 17 unsimulated garment bones flush onto the floor.
    // Re-apply per-instance relaxed cloth springs and let the six wet Chaos panels settle for 1.35s before freezing!
    MeshComp->SetComponentTickEnabled(true);
    MeshComp->bPauseAnims=false;
    ApplyDeathClothRelaxation(MeshComp->GetCurrentClothingData_AnyThread().IsEmpty());
    SetActorTickEnabled(false);
    GetWorldTimerManager().SetTimer(DrapeTimer,this,&ADrownedNunLord::FinishDeathDrape,1.35f,false);
    return true;
}

void ADrownedNunLord::FinishDeathDrape()
{
    USkeletalMeshComponent* MeshComp=GetMesh();
    if(!MeshComp||!Corpse||!Corpse->IsFrozen()||!IsMonsterDead())return;
    MeshComp->WaitForExistingParallelClothSimulation_GameThread();
    const int32 PreFallbackSimData=MeshComp->GetCurrentClothingData_AnyThread().Num();
    // Offscreen / headless fallback: if ClothTickFunction was culled because the corpse was not recently
    // rendered during the 1.35s settle window, step the six wet Chaos panels synchronously so they still
    // drape flush onto the floor instead of staying in stiff skeletal skinning (simData=0)!
    if(PreFallbackSimData==0&&!MeshComp->GetClothingSimulationInstances().IsEmpty())
    {
        ApplyDeathClothRelaxation(true);
        MeshComp->UpdateClothTransform(ETeleportType::TeleportPhysics);
        constexpr float StepDt=1.f/60.f;
        for(int32 Step=0;Step<48;++Step)
        {
            MeshComp->WaitForExistingParallelClothSimulation_GameThread();
            MeshComp->UpdateClothStateAndSimulate(StepDt,MeshComp->PrimaryComponentTick);
            MeshComp->WaitForExistingParallelClothSimulation_GameThread();
            MeshComp->CompleteParallelClothSimulation();
        }
        MeshComp->UpdateBounds();
    }
    MeshComp->bForceCollisionUpdate=false;
    // Suspend preserves the solver output. Zeroing the blend would discard it.
    MeshComp->ClothBlendWeight=1.0f;
    MeshComp->MarkRenderDynamicDataDirty();
    const bool HoldDrape=!MeshComp->GetCurrentClothingData_AnyThread().IsEmpty();
    UE_LOG(LogTemp,Display,TEXT("[DrownedNunCloth] FinishDeathDrape preFallback=%d simData=%d inst=%d holdDrape=%d blend=%.2f maxDist=%.2f forcedLOD=%d"),
        PreFallbackSimData,
        MeshComp->GetCurrentClothingData_AnyThread().Num(),
        MeshComp->GetClothingSimulationInstances().Num(),
        HoldDrape?1:0,MeshComp->ClothBlendWeight,MeshComp->GetClothMaxDistanceScale(),MeshComp->GetForcedLOD());
    // Pass bLockClothLOD=HoldDrape so RetireCorpseTicks never bounces through SetForcedLOD(0)
    // or registers the draped corpse in UpdateFrozenLODs (which would drop it to clothless LOD1/LOD2!).
    MonsterRagdollPhysics::RetireCorpseTicks(MeshComp,HoldDrape);
}
