#include "HandBrainMonster.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "MonsterMeleeFootwork.h"
#include "UObject/Package.h"
#include "HandBrainEffects.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../Movement/FPSTraversalComponent.h"
#include "../UI/StatusEffectsComponent.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "FPSCombatHealthComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Mutant3PounceCameraShake.h"
#include "HandBrainFearComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterTargeting.h"
#include "MonsterSpellAim.h"
#include "../Skills/FPSFrostSurfaceMesh.h"
#include "Components/DynamicMeshComponent.h"
#include "../Combat/RangedAttackQuery.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkinnedAssetCommon.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Rendering/SkeletalMeshRenderData.h"

namespace HandBrainSpecial
{
    // Real attack seconds, corresponding R3 clip seconds and the instantaneous
    // playback rate. Matching derivatives keep the transitions smooth on both
    // sides of the network, even when a client joins mid-attack.
    struct FBeat { float Time, Clip, Rate; };
    constexpr FBeat SweepStart{.50f,.75f,1.60f};
    constexpr FBeat SweepEnd{.70f,1.07f,1.60f};
    constexpr FBeat Plant{.84f,1.25f,1.23f};
    constexpr FBeat SweepFinish{1.52f,121.f/60.f,1.15f};
    constexpr FBeat SweepBeats[]={
        {0.f,0.f,1.28f}, SweepStart, SweepEnd, Plant,
        // Keep the fist planted as the head and shoulder compress. The
        // attacking segment ends before this beat and cannot deal a second hit.
        {1.02f,85.f/60.f,1.10f}, SweepFinish
    };
    // The eight hands are fully extended by clip time .44. Present an open
    // crown when the circle appears, then curl once into the R9 grip.
    constexpr FBeat GraspBeats[]={
        {0.f,0.f,1.55f}, {.20f,.30f,1.42f}, {HandBrainSeal::Reveal,.705f,1.24f},
        {.65f,.90f,1.18f}, {.80f,1.03f,1.18f}, {HandBrainSeal::Close,1.35f,1.15f},
        {1.10f,1.432f,.07f}, {1.64f,1.45f,0.f}, {1.84f,1.08f,-2.f}, {2.13f,0.f,0.f}
    };
    constexpr float BindLength=HandBrainSeal::Bind;
    constexpr float SealEnd=2.13f;
    template<SIZE_T N>
    float ClipTime(const FBeat (&Beats)[N],float Seconds)
    {
        for(SIZE_T I=1;I<N;++I)
        {
            const FBeat& B=Beats[I];
            if(Seconds>B.Time)continue;
            const FBeat& A=Beats[I-1];
            const float Span=B.Time-A.Time;
            const float T=FMath::Clamp((Seconds-A.Time)/Span,0.f,1.f);
            return FMath::CubicInterp(A.Clip,A.Rate*Span,B.Clip,B.Rate*Span,T);
        }
        return Beats[N-1].Clip;
    }

    // This layer belongs only to the player who actually took damage. The
    // spatial swing/plant and palm cues still play for nearby observers.
    void ConfirmContact(APawn* Victim,USoundBase* Sound,float Applied,bool bGrasp)
    {
        if(Applied<=0.f||!Sound||!IsValid(Victim))return;
        if(auto* PC=Cast<APlayerController>(Victim->GetController()))
            PC->ClientPlaySound(Sound,bGrasp?.50f:.72f,bGrasp?.75f:.91f);
    }

    bool ClearArm(const AHandBrainMonster* Monster,const FVector& Ray)
    {
        const FVector Origin=Monster->GetActorLocation();
        FCollisionQueryParams Params(SCENE_QUERY_STAT(HandBrainArmCover),false,Monster);
        FCollisionObjectQueryParams Objects(ECC_WorldStatic);
        Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
        return !Monster->GetWorld()->SweepTestByObjectType(Origin,Origin+Ray*177.,FQuat::Identity,
            Objects,FCollisionShape::MakeSphere(19.f),Params);
    }

    bool Floor(const AHandBrainMonster* Monster,FVector From,FVector To,FHitResult& Out)
    {
        FCollisionQueryParams Params(SCENE_QUERY_STAT(HandBrainPalmFloor),false,Monster);
        FCollisionObjectQueryParams Objects(ECC_WorldStatic);
        Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
        return Monster->GetWorld()->LineTraceSingleByObjectType(Out,From,To,Objects,Params)
            && Out.ImpactNormal.Z>=.71 && !Out.bStartPenetrating;
    }

    bool FearGrace(const APawn* P)
    {
        const auto* Fear=P->FindComponentByClass<UHandBrainFearComponent>();
        return Fear&&Fear->ProtectsAgainstGrasp(P->GetWorld()->GetTimeSeconds());
    }
}

bool AHandBrainMonster::IsSpecialAttack() const
{
    return State==EHandBrainState::SweepRight||State==EHandBrainState::SweepLeft||State==EHandBrainState::Grasp;
}

EHandBrainState AHandBrainMonster::ChooseAttack(APawn* Victim) const
{
    using namespace HandBrainSpecial;
    if(!IsValid(Victim)||Dead()||State==EHandBrainState::Stagger||IsSpecialAttack())return EHandBrainState::Idle;
    const bool CanSpecial=MonsterTargeting::IsLivingOpponent(Victim);
    if(CanSpecial&&SweepLeftSeconds<=0&&SweepLeftClip&&SweepRightClip)
    {
        const FVector Delta=MonsterTargeting::ContactBody(Victim)->GetActorLocation()-GetActorLocation();
        const double Yaw=FMath::FindDeltaAngleDegrees(GetActorRotation().Yaw,Delta.Rotation().Yaw);
        if(Delta.SizeSquared2D()<=40000.&&FMath::Abs(Delta.Z)<=110.&&FMath::Abs(Yaw)>=60.&&FMath::Abs(Yaw)<=150.
            &&CanSee(Victim,GetActorLocation()))
        {
            const double Sign=Yaw>0?1.:-1.;
            if(ClearArm(this,FRotator(0,GetActorRotation().Yaw+Sign*20.,0).Vector()))
                return Yaw>0?EHandBrainState::SweepRight:EHandBrainState::SweepLeft;
        }
    }
    if(CanSlamTarget(Victim))return EHandBrainState::Slam;
    if(CanHowlTarget(Victim))return EHandBrainState::Howl;
    FVector Point,Up;
    if(CanSpecial&&GraspLeftSeconds<=0&&GraspClip&&PalmMaterial&&PalmPoint(Victim,Point,Up))
        return EHandBrainState::Grasp;
    return EHandBrainState::Idle;
}

bool AHandBrainMonster::StartChosenAttack(APawn* Victim)
{
    if(!HasAuthority()||Combat->IsBusy())return false;
    const EHandBrainState Chosen=ChooseAttack(Victim);
    if(Chosen==EHandBrainState::Idle)return false;
    Target=Victim;
    if(Chosen==EHandBrainState::Slam||Chosen==EHandBrainState::Howl)return StartAttack(Chosen==EHandBrainState::Howl);
    if(Chosen==EHandBrainState::Grasp)
    {
        GraspLeftSeconds=14.f;
        CastTarget=Victim;
        SetActorRotation(FRotator(0,(Victim->GetActorLocation()-GetActorLocation()).Rotation().Yaw,0));
    }
    else
    {
        SweepLeftSeconds=8.f;
        SweepStepYaw=(Victim->GetActorLocation()-GetActorLocation()).Rotation().Yaw;
    }
    SetState(Chosen);
    return true;
}

void AHandBrainMonster::SweepContacts(float Phase)
{
    using namespace HandBrainSpecial;
    // The authoring curve uses smoothstep. Subdivide even a long frame so the
    // advancing arm cannot tunnel, or deliver hits through a wall across an arc.
    const float End=Phase*Phase*(3.f-2.f*Phase);
    const float Begin=FMath::Max(0.f,LastSweep);
    if(LastSweep>=End)return;
    LastSweep=End;
    const int32 Steps=FMath::Max(1,FMath::CeilToInt((End-Begin)*28.f));
    const float Side=State==EHandBrainState::SweepRight?1.f:-1.f;
    TArray<APawn*> Victims;
    const FVector Origin=GetActorLocation();
    MonsterTargeting::GatherAreaOpponents(GetWorld(),Origin,235.f,Victims);
    for(int32 Step=0;Step<=Steps;++Step)
    {
        const float T=FMath::Lerp(Begin,End,float(Step)/Steps);
        const FVector Radial=FRotator(0,AttackCast.Yaw+Side*(20.f+140.f*T),0).Vector();
        if(!ClearArm(this,Radial)){SetState(EHandBrainState::Recovery);return;}
        const FVector Elbow=Origin+Radial*72.+FVector(0,0,31);
        const FVector Fist=Origin+Radial*174.-FVector(0,0,18);
        for(APawn* P:Victims)
        {
            if(!MonsterTargeting::IsLivingOpponent(P)||SpecialVictims.Contains(P))continue;
            const APawn* Body=MonsterTargeting::ContactBody(P);
            const FVector Center=Body->GetActorLocation();
            if(FVector::DistSquared2D(Origin,Center)>40000.)continue;
            float R,H;
            Body->GetSimpleCollisionCylinder(R,H);
            const FVector Extent(0,0,FMath::Max(0.f,H-R));
            FVector OnArm,OnBody;
            FMath::SegmentDistToSegmentSafe(Elbow,Fist,Center-Extent,Center+Extent,OnArm,OnBody);
            if(FVector::DistSquared(OnArm,OnBody)>FMath::Square(26.f+R)||!CanSee(P,Origin))continue;
            SpecialVictims.Add(P);
            const float Applied=UGameplayStatics::ApplyDamage(P,FMath::Max(0.f,PhysicalAttack*SweepDamageMultiplier),GetController(),this,UHandBrainSweepDamage::StaticClass());
            ConfirmContact(P,SlamSound,Applied,false);
            if(State!=EHandBrainState::SweepRight&&State!=EHandBrainState::SweepLeft)return;
            if(Applied>0.f&&MonsterTargeting::IsLivingOpponent(P)&&MonsterTargeting::ContactBody(P)==P)
            {
                const FVector Tangent=FVector::CrossProduct(FVector::UpVector,Radial)*Side;
                if(auto* Move=Cast<UFPSCharacterMovementComponent>(P->GetMovementComponent()))
                    Move->ApplyImpactPush((Tangent+.36f*Radial).GetSafeNormal2D(),125.f,false);
                if(auto* PC=Cast<APlayerController>(P->GetController()))
                    PC->ClientStartCameraShake(UMutant3PounceCameraShake::StaticClass(),.76f);
            }
        }
    }
}

bool AHandBrainMonster::PalmPoint(const APawn* Victim,FVector& Point,FVector& Up,bool bPredict) const
{
    using namespace HandBrainSpecial;
    if(!IsValid(Victim)||!MonsterTargeting::IsLivingOpponent(Victim)||FearGrace(Victim))return false;
    const APawn* Body=MonsterTargeting::ContactBody(Victim);
    const FVector Center=Body->GetActorLocation();
    const FVector Delta=Center-GetActorLocation();
    if(Delta.SizeSquared2D()<160000.||Delta.SizeSquared2D()>1960000.||FMath::Abs(Delta.Z)>170.)return false;
    if(!CanSee(Victim,GetActorLocation()+FVector(0,0,30)))return false;
    float Radius,Half;
    Body->GetSimpleCollisionCylinder(Radius,Half);
    FHitResult Foot;
    if(!Floor(this,Center,Center-FVector(0,0,Half+65.),Foot))return false;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(HandBrainMarkSight),false,this);
    Q.AddIgnoredActor(Victim);Q.AddIgnoredActor(Body);
    const auto Visible=[&](const FHitResult& Ground)
    {
        return FMath::Abs(Ground.ImpactPoint.Z-(GetActorLocation().Z-102.))<=145.
            &&!RangedAttackQuery::LineTraceTest(GetWorld(),this,GetActorLocation()+FVector(0,0,30),
                Ground.ImpactPoint+Ground.ImpactNormal*14.,ECC_Visibility,Q);
    };
    if(!Visible(Foot))return false;
    Point=Foot.ImpactPoint;
    Up=Foot.ImpactNormal;
    if(!bPredict)return true;

    // Sample horizontal velocity once, sweeping the target capsule against
    // geometry. Falling off a ledge or predicting past cover keeps the foot anchor.
    const FVector Aim=MonsterSpellAim::PredictTargetPosition(this,Body,HandBrainSeal::Warning,HandBrainSeal::MaxLead);
    if(Aim.Equals(Center,1.))return true;
    FHitResult Ground;
    if(Floor(this,Aim,Aim-FVector(0,0,Half+65.),Ground)
        &&FVector::DistSquared2D(Aim,GetActorLocation())<=1960000.
        &&FMath::Abs(Ground.ImpactPoint.Z-Point.Z)<=42.
        &&Visible(Ground)
        &&!RangedAttackQuery::LineTraceTest(GetWorld(),this,Ground.ImpactPoint+FVector(0,0,20),Center,ECC_Visibility,Q))
    {
        Point=Ground.ImpactPoint;
        Up=Ground.ImpactNormal;
    }
    return true;
}

bool AHandBrainMonster::StampPalm()
{
    if(!PalmPoint(CastTarget.Get(),AttackCast.First,AttackCast.FirstUp,true))return false;
    // Re-anchor both clocks on the actual reveal tick. No accumulated
    // overshoot is carried into the warning; the R9 grip stays at frame 120.
    StateSeconds=HandBrainSeal::Reveal;
    AttackAgeMs=uint16(FMath::RoundToInt(StateSeconds*1000.f));
    NetworkStateStarted=GetWorld()->GetTimeSeconds()-StateSeconds;
    AttackCast.Started=NetworkStateStarted;
    AttackCast.Marks=1;
    ForceNetUpdate();
    return true;
}

void AHandBrainMonster::ClosePalm(const FVector& Point)
{
    using namespace HandBrainSpecial;
    constexpr uint8 Bit=1;
    AttackCast.Resolved|=Bit;
    ForceNetUpdate();
    FHitResult Support;
    if(!Floor(this,Point+FVector(0,0,18),Point-FVector(0,0,18),Support)
        ||FMath::Abs(Support.ImpactPoint.Z-Point.Z)>8.)
    {
        AttackCast.Marks&=~Bit;
        return;
    }
    TArray<APawn*> Victims;
    MonsterTargeting::GatherAreaOpponents(GetWorld(),Point,HandBrainSeal::Radius+90.f,Victims);
    for(APawn* P:Victims)
    {
        if(!MonsterTargeting::IsLivingOpponent(P)||SpecialVictims.Contains(P)||FearGrace(P))continue;
        const APawn* Body=MonsterTargeting::ContactBody(P);
        const FVector Center=Body->GetActorLocation();
        const FVector Offset=Center-Point;
        float R,H;
        Body->GetSimpleCollisionCylinder(R,H);
        const double Height=FVector::DotProduct(Offset-FVector(0,0,H),Support.ImpactNormal);
        if(Offset.SizeSquared2D()>FMath::Square(HandBrainSeal::Radius)||Height< -42.||Height>60.)continue;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(HandBrainGripSight),false,this);
        Q.AddIgnoredActor(P);Q.AddIgnoredActor(Body);
        if(!CanSee(P,GetActorLocation()+FVector(0,0,30))||
            RangedAttackQuery::LineTraceTest(GetWorld(),this,Point+FVector(0,0,20),Center,ECC_Visibility,Q))continue;
        SpecialVictims.Add(P);
        AttackCast.Consumed.AddUnique(P);
        const float Applied=UGameplayStatics::ApplyDamage(P,FMath::Max(0.f,MagicAttack*SealDamageMultiplier),GetController(),this,UHandBrainSealDamage::StaticClass());
        ConfirmContact(P,SlamSound,Applied,true);
        if(State!=EHandBrainState::Grasp)return;
        if(Applied<=0.f)continue;
        AttackCast.Connected|=Bit;
        if(!MonsterTargeting::IsLivingOpponent(P)||CombatControl::IsImmune(P)||FearGrace(P)
            ||MonsterTargeting::ContactBody(P)!=P)continue;
        auto* Status=UCombatStatusFormula::GetOrAdd(P);
        if(!Status||Status->BlocksMovement()||UCombatStatusFormula::DebuffDurationMultiplier(P)<=0.f)continue;
        auto* Lease=P->FindComponentByClass<UHandBrainGripLease>();
        if(!Lease)
        {
            Lease=NewObject<UHandBrainGripLease>(P,NAME_None,RF_Transient);
            P->AddInstanceComponent(Lease);
            Lease->SetIsReplicated(true);
            Lease->RegisterComponent();
        }
        if(Lease->EndAt>0.)Lease->Release();
        Status->AddBind(BindLength);
        if(!Status->BlocksMovement())continue;
        Lease->Started=AttackCast.Started;
        Lease->GrantedSeconds=BindLength*UCombatStatusFormula::DebuffDurationMultiplier(P);
        Lease->EndAt=GetWorld()->GetTimeSeconds()+Lease->GrantedSeconds;
        Lease->OtherUntil=0.;
        Lease->Source=this;
        UStatusEffectsComponent::GetOrCreate(P)->SetTimedDisplay(TEXT("bind"),float(Lease->EndAt-GetWorld()->GetTimeSeconds()),
            -1,TEXT("千手禁锢"),FString(),TEXT("#d25354"));
        if(auto* Traversal=P->FindComponentByClass<UFPSTraversalComponent>())Traversal->Cancel();
        if(auto* Movement=P->GetMovementComponent())
        {
            Movement->Velocity.X=Movement->Velocity.Y=0.f;
            Movement->UpdateComponentVelocity();
        }
        AttackCast.CaughtFirst.AddUnique(P);
        // Commit the status snapshot before replication. ForceNetUpdate alone
        // would still send the previous 100 ms sample on the first packet.
        if(auto* StateSync=P->FindComponentByClass<UFPSStatusReplicationComponent>())
            StateSync->PublishWorldTargetEffects();
        else P->ForceNetUpdate();
    }
}

UDynamicMeshComponent* AHandBrainMonster::SealSurface() const
{
    // BuildConformingDisc owns the MID on the disc. The plane fallback
    // creates its MID on this actor instead.
    return FirstPalm?Cast<UDynamicMeshComponent>(FirstPalm->GetOuter()):nullptr;
}

void AHandBrainMonster::ResetSealSurface()
{
    // The legacy plane remains a BP subobject and is only a fallback for the seal.
    SlamRing->SetVisibility(false);
    SlamRing->SetMaterial(0,nullptr);
    if(auto* Surface=SealSurface())Surface->DestroyComponent();
    FirstPalm=nullptr;
}

void AHandBrainMonster::PresentPalms()
{
    if(GetNetMode()==NM_DedicatedServer||!PalmMaterial)return;
    const float Age=StateSeconds-HandBrainSeal::Reveal;
    const float Since=Age-HandBrainSeal::Warning;
    if(!AttackCast.Marks||Age<0.f||Since>=.14f)
    {
        if(FirstPalm)ResetSealSurface();
        return;
    }
    const FVector Point=AttackCast.First;
    if(!FirstPalm)
    {
        const FVector Forward=FRotator(0,AttackCast.Yaw,0).Vector();
        // Same occlusion-aware polar mesh as the mine construct. Only build
        // once per lock, with fewer spokes for the 150 cm footprint.
        auto* Surface=FrostSurfaceMesh::BuildConformingDisc(this,GetRootComponent(),nullptr,
            Point,Forward,HandBrainSeal::Radius,HandBrainSeal::Radius,PalmMaterial,FirstPalm,40,5,true,3.5f);
        if(Surface)
        {
            Surface->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
            Surface->SetVisibleInRayTracing(false);
            Surface->bAffectDistanceFieldLighting=false;
            Surface->bReceivesDecals=false;
            Surface->SetCastShadow(false);
            Surface->SetTranslucentSortPriority(3);
        }
        else
        {
            FirstPalm=UMaterialInstanceDynamic::Create(PalmMaterial,this);
            SlamRing->SetMaterial(0,FirstPalm);
            SlamRing->SetWorldLocationAndRotation(Point+AttackCast.FirstUp*3.5,
                FRotationMatrix::MakeFromZX(AttackCast.FirstUp,Forward).Rotator());
            SlamRing->SetWorldScale3D(FVector(HandBrainSeal::Radius*.02,HandBrainSeal::Radius*.02,1.));
            SlamRing->SetVisibility(true);
        }
        if(!FirstPalm){if(Surface)Surface->DestroyComponent();ResetSealSurface();return;}
        // Pick a shared, immutable starting glyph from the replicated cast.
        const float Phase=float(FMath::Fmod(AttackCast.Started*17.,32.));
        FirstPalm->SetScalarParameterValue(TEXT("RunePhase"),FMath::FloorToFloat(Phase)*(2.f*PI/32.f));
    }
    const float Progress=FMath::Clamp(Age/HandBrainSeal::Warning,0.f,1.f);
    const float Fade=1.f-FMath::SmoothStep(0.f,.14f,Since);
    FirstPalm->SetScalarParameterValue(TEXT("Progress"),Progress);
    FirstPalm->SetScalarParameterValue(TEXT("Fade"),Fade);
    FirstPalm->SetScalarParameterValue(TEXT("PulseFlash"),FMath::SmoothStep(.72f,1.f,Progress)*Fade);
    for(int32 J=0;J<2;++J)
    {
        const uint8 Bit=1<<J;
        const float Elapsed=J?Since:Age;
        if((SoundEvents&Bit)||Elapsed<0)continue;
        SoundEvents|=Bit;
        const bool Hit=J&&AttackCast.Connected;
        if(Elapsed<.14f)ColdSteelSpatialAudio::PlayAtLocation(this, Hit?SlamSound.Get():MoveSound.Get(), Point, EColdSteelAudioTier::SkillAndMagic, Hit?.79f:.50f, Hit?.86f:(J?1.24f:1.65f));
    }
}

void AHandBrainMonster::PoseSpecialAttack()
{
    using namespace HandBrainSpecial;
    const bool Grasp=State==EHandBrainState::Grasp;
    const float At=Grasp?ClipTime(GraspBeats,StateSeconds):ClipTime(SweepBeats,StateSeconds);
    GetMesh()->SetPosition(At,false);
    if(Grasp&&GraspCrown&&GraspCrown->IsVisible())GraspCrown->SetPosition(At,false);
}

void AHandBrainMonster::TickSpecialAttack()
{
    using namespace HandBrainSpecial;
    const bool Grasp=State==EHandBrainState::Grasp;
    const bool Authority=HasAuthority();
    if(Authority&&Combat->IsControlled()){SetState(EHandBrainState::Stagger);return;}
    if(AttackCast.Started!=NetworkStateStarted)return;
    if(Grasp)
    {
        // Do not spend the reaction budget on a long server frame. Even if
        // reveal was late, the only resolution is half a second after it.
        if(Authority&&!AttackCast.Marks&&StateSeconds>=HandBrainSeal::Reveal&&!StampPalm())
        {SetState(EHandBrainState::Recovery);return;}
        // Never play an unconfirmed close while waiting for the replicated point.
        if(!Authority&&!AttackCast.Marks)StateSeconds=FMath::Min(StateSeconds,HandBrainSeal::Reveal);
        if(Authority&&AttackCast.Marks&&!AttackCast.Resolved&&StateSeconds>=HandBrainSeal::Close)
        {
            ClosePalm(AttackCast.First);
            if(State!=EHandBrainState::Grasp)return;
            if(!AttackCast.Marks){SetState(EHandBrainState::Recovery);return;}
        }
        PoseSpecialAttack();
        if(GetNetMode()!=NM_DedicatedServer)PresentPalms();
    }
    else
    {
        PoseSpecialAttack();
        if(Authority)
            MonsterMeleeSpacing::SideSweep(this, Target.Get(), StateSeconds-GetWorld()->GetDeltaSeconds(), StateSeconds, SweepStart.Time, SweepStepYaw);
        if(StateSeconds<SweepStart.Time)return;
        const float PoseTime=ClipTime(SweepBeats,StateSeconds);
        if(!(SoundEvents&1)&&GetNetMode()!=NM_DedicatedServer)
        {
            SoundEvents|=1;
            if(StateSeconds<SweepEnd.Time)ColdSteelSpatialAudio::PlayAtLocation(this, MoveSound, GetActorLocation(), EColdSteelAudioTier::SkillAndMagic, .90f, .96f);
        }
        if(Authority)SweepContacts(FMath::Clamp((PoseTime-SweepStart.Clip)/(SweepEnd.Clip-SweepStart.Clip),0.f,1.f));
        // The support beat is after the damaging arc. Never replay it after a
        // wall stop, parry or late network relevancy change.
        if(IsSpecialAttack()&&StateSeconds>=Plant.Time&&!(SoundEvents&2)&&GetNetMode()!=NM_DedicatedServer)
        {
            SoundEvents|=2;
            if(SlamSound&&StateSeconds<Plant.Time+.12f)
            {
                const double Side=State==EHandBrainState::SweepRight?1.:-1.;
                const FVector At=GetActorLocation()+FRotator(0,AttackCast.Yaw+Side*171.,0).Vector()*138.-FVector(0,0,102);
                ColdSteelSpatialAudio::PlayAtLocation(this, SlamSound, At, EColdSteelAudioTier::SkillAndMagic, .74f, .78f);
            }
        }
    }
    const bool Finished=Grasp?StateSeconds>=SealEnd:StateSeconds>=SweepFinish.Time;
    if(Authority&&IsSpecialAttack()&&Finished)SetState(EHandBrainState::Recovery);
}

void AHandBrainMonster::SetGraspCrown(bool bActive)
{
    if(GetNetMode()==NM_DedicatedServer)return;
    if(!bActive||!GraspCrownMesh||!GraspCrownClip)
    {
        if(GraspCrown)
        {
            GraspCrown->SetVisibility(false);
            GraspCrown->SetComponentTickEnabled(false);
        }
        return;
    }
    // The extra joints are evaluated only during Grasp. The original eight fan
    // bodies still own damage queries and the XPBD binding remains on the body.
    if(!GraspCrown)
    {
        GraspCrown=NewObject<USkeletalMeshComponent>(this,TEXT("HandBrainArticulatedCrown"),RF_Transient);
        GraspCrown->SetupAttachment(GetMesh());
        GraspCrown->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        GraspCrown->SetGenerateOverlapEvents(false);
        GraspCrown->SetCanEverAffectNavigation(false);
        GraspCrown->SetVisibleInRayTracing(false);
        GraspCrown->bAffectDistanceFieldLighting=false;
        GraspCrown->bReceivesDecals=false;
        GraspCrown->SetSkeletalMeshAsset(GraspCrownMesh);
        GraspCrown->bEnableUpdateRateOptimizations=false;
        GraspCrown->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
        GraspCrown->SetVisibility(false);
        GraspCrown->RegisterComponent();
        GraspCrown->AddTickPrerequisiteActor(this);
    }
    GraspCrown->SetComponentTickEnabled(true);
    GraspCrown->PlayAnimation(GraspCrownClip,false);
    GraspCrown->SetPlayRate(0.f);
    GraspCrown->SetPosition(HandBrainSpecial::ClipTime(HandBrainSpecial::GraspBeats,StateSeconds),false);
    GraspCrown->TickAnimation(0.f,false);
    GraspCrown->RefreshBoneTransforms();
    GraspCrown->SetVisibility(true);
}

void AHandBrainMonster::UpdateOrgans(EHandBrainState NewState)
{
    if(GetNetMode()==NM_DedicatedServer||!VisualMesh)return;
    const uint8 Mask=(NewState==EHandBrainState::Slam||NewState==EHandBrainState::SweepLeft||NewState==EHandBrainState::SweepRight)?3:
        (NewState==EHandBrainState::Grasp&&(!GraspCrown||!GraspCrown->IsVisible())?2:0);
    if(OrganMask==Mask)return;
    const auto* Render=VisualMesh->GetResourceForRendering();
    if(!Render)return;
    const auto& Materials=VisualMesh->GetMaterials();
    for(int32 L=0;L<Render->LODRenderData.Num();++L)
    {
        const auto& Sections=Render->LODRenderData[L].RenderSections;
        for(int32 S=0;S<Sections.Num();++S)
        {
            const int32 M=Sections[S].MaterialIndex;
            if(!Materials.IsValidIndex(M))continue;
            const FString Name=Materials[M].MaterialSlotName.ToString();
            const int32 Bit=Name.Contains(TEXT("AttackArm"))?1:Name.Contains(TEXT("CrownHands"))?2:0;
            if(Bit&&((OrganMask^Mask)&Bit||OrganMask==255))GetMesh()->ShowMaterialSection(M,S,(Mask&Bit)!=0,L);
        }
    }
    OrganMask=Mask;
}

bool AHandBrainMonster::PositiveSweepIsRight(USkeletalMesh* SourceMesh)
{
    if(!SourceMesh)return false;
    const auto& Ref=SourceMesh->GetRefSkeleton();
    const int32 Index=Ref.FindBoneIndex(TEXT("arm_mount"));
    if(Index==INDEX_NONE)return false;
    FTransform Arm=Ref.GetRefBonePose()[Index];
    for(int32 P=Ref.GetParentIndex(Index);P>=0;P=Ref.GetParentIndex(P))Arm*=Ref.GetRefBonePose()[P];
    // Blender arm_mount is at Y=-17 cm. Account for FBX handedness conversion.
    return Arm.GetLocation().Y<0.;
}

bool AHandBrainMonster::ConfigureHandBrainLODs(USkeletalMesh* SourceMesh)
{
#if WITH_EDITOR
    if(!SourceMesh)return false;
    const FString Package=SourceMesh->GetOutermost()->GetName();
    const bool Corpse=Package==TEXT("/Game/Monsters/SoftCorpseV1/HandBrain/SK_HandBrain_SoftCorpse");
    const bool Crown=Package==TEXT("/Game/Monsters/HandBrain/CombatR3/SK_HB_Crown_R3");
    if(!Corpse&&!Crown&&Package!=TEXT("/Game/Monsters/HandBrain/CombatR2/SK_HandBrain_R2"))return false;
    const auto* Base=SourceMesh->GetLODInfo(0);
    if(!Base||Base->bHasBeenSimplified||SourceMesh->GetLODNum()>3)return false;
    const auto Build=Base->BuildSettings;
    SourceMesh->Modify();
    while(SourceMesh->GetLODNum()<3)SourceMesh->AddLODInfo();
    for(int32 L=1;L<3;++L)
    {
        auto& Info=*SourceMesh->GetLODInfo(L);
        Info.BuildSettings=Build;
        Info.ScreenSize.Default=Corpse?(L==1?.42f:.17f):(L==1?.19f:.073f);
        Info.LODHysteresis=.012f;
        auto& Reduction=Info.ReductionSettings;
        Reduction.BaseLOD=0;
        Reduction.TerminationCriterion=SMTC_NumOfTriangles;
        Reduction.NumOfTrianglesPercentage=Corpse?(L==1?.429f:.161f):(L==1?.478f:.196f);
        if(Crown)
        {
            Info.ScreenSize.Default=L==1?.14f:.055f;
            Reduction.NumOfTrianglesPercentage=L==1?.52f:.245f;
        }
        Reduction.MaxBonesPerVertex=8;
        Reduction.bRecalcNormals=false;
        Reduction.bEnforceBoneBoundaries=true;
        Reduction.bLockEdges=false;
        Reduction.bLockColorBounaries=true;
        Info.bHasBeenSimplified=true;
    }
    SourceMesh->MarkPackageDirty();
    return true;
#else
    return false;
#endif
}
