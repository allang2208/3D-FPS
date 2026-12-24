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
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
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
            // Death releases the distance/CC budget gate. Retain cloth through the
            // animated lead, physical handoff and the last pose snapshot.
            bDrape=true;
            if(Start)
            {
                MeshComp->bDisableClothSimulation=false;
                MeshComp->bCollideWithEnvironment=true;
                MeshComp->SetClothMaxDistanceScale(1.55f);
                MeshComp->bEnableUpdateRateOptimizations=false;
                MeshComp->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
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
    const float Weight=A==EDNAction::Death?.94f:.68f;
    MeshComp->ClothBlendWeight=FMath::FInterpConstantTo(MeshComp->ClothBlendWeight,bDrape?Weight:0.f,Dt,4.f);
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

bool ADrownedNunLord::SettleDeathDrape()
{
    USkeletalMeshComponent* MeshComp=GetMesh();
    if(!MeshComp||!GetWorld()||!IsMonsterDead()||GetNetMode()==NM_DedicatedServer||IsRunningDedicatedServer())return false;
    // The corpse pose now holds only bones. Keep the six Chaos outputs alive for
    // a short settle against that final pose before caching the cloth as well.
    MeshComp->SetComponentTickEnabled(true);
    MeshComp->bDisableClothSimulation=false;
    MeshComp->bCollideWithEnvironment=true;
    MeshComp->ClothBlendWeight=.94f;
    MeshComp->SetClothMaxDistanceScale(1.55f);
    if(MeshComp->IsClothingSimulationSuspended())MeshComp->ResumeClothingSimulation();
    MeshComp->ForceClothNextUpdateTeleport();
    SetActorTickEnabled(false);
    GetWorldTimerManager().SetTimer(DrapeTimer,this,&ADrownedNunLord::FinishDeathDrape,.65f,false);
    return true;
}

void ADrownedNunLord::FinishDeathDrape()
{
    USkeletalMeshComponent* MeshComp=GetMesh();
    if(!MeshComp||!Corpse||!Corpse->IsFrozen()||!IsMonsterDead())return;
    MeshComp->WaitForExistingParallelClothSimulation_GameThread();
    // Suspend preserves the solver output. Zeroing the blend would discard it.
    MeshComp->ClothBlendWeight=.94f;
    MeshComp->MarkRenderDynamicDataDirty();
    const bool HoldDrape=!MeshComp->GetCurrentClothingData_AnyThread().IsEmpty();
    MonsterRagdollPhysics::RetireCorpseTicks(MeshComp);
    // RegisterFrozenMesh resets the forced LOD. A suspended solver cannot
    // reconstruct its saved folds after visiting an unmapped reduction LOD.
    // Only the short-lived, already settled hero corpse needs this exception.
    if(HoldDrape)MeshComp->SetForcedLOD(1);
}
