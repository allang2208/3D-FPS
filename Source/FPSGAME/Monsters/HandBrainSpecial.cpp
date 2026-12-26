#include "HandBrainMonster.h"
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
    constexpr FBeat Stamps[]={{.20f,.30f,1.42f},{.65f,.90f,1.18f}};
    constexpr FBeat Grips[]={{1.00f,1.35f,1.15f},{1.45f,1.95f,1.15f}};
    constexpr FBeat GraspFinish{2.16f,2.85f,1.14f};
    constexpr FBeat GraspBeats[]={
        {0.f,0.f,1.55f}, Stamps[0], Stamps[1],
        // Accelerate through the finger roll, hold the squeeze, then release.
        {.80f,1.03f,1.18f}, Grips[0], {1.10f,1.455f,1.02f},
        {1.25f,1.63f,1.33f}, Grips[1], {1.55f,2.055f,1.02f}, GraspFinish
    };
    constexpr float PalmRadius=150.f;
    constexpr float BindLength=.8f;
    constexpr float SealEnd=2.58f;
    template<SIZE_T N>
    float ClipTime(const FBeat (&Beats)[N],float Seconds);

    // A stationary target creates only one imprint. Stay clenched through the
    // hold and skip the unused second squeeze. A missed first sample can still
    // lead to the second imprint, without a phantom first clench.
    float GraspPose(float Time,uint8 Marks)
    {
        if(Time<=Stamps[1].Time)return ClipTime(GraspBeats,Time);
        if(Marks==1||Marks==2)
        {
            // Uncurl the first fist in reverse rather than jumping across the
            // second fist or sampling an unrelated closed pose on recovery.
            const bool Late=Marks==2;
            if(Late&&Time<1.10f)
            {
                constexpr FBeat Wait[]={{.65f,.90f,1.18f},{.88f,.965f,0.f},{1.10f,.90f,0.f}};
                return ClipTime(Wait,Time);
            }
            const float LocalTime=Time-(Late?.45f:0.f);
            if(LocalTime<=1.f)return ClipTime(GraspBeats,LocalTime);
            constexpr FBeat Single[]={{1.f,1.35f,1.15f},{1.10f,1.432f,.07f},
                {1.64f,1.45f,0.f},{1.84f,1.08f,-2.f},{2.13f,0.f,0.f}};
            return ClipTime(Single,LocalTime);
        }
        if(Time<Grips[1].Time)return ClipTime(GraspBeats,Time);
        constexpr FBeat Hold[]={{1.45f,1.95f,1.15f},{1.55f,2.043f,.08f},
            {2.11f,2.06f,.02f},{2.36f,2.54f,1.8f},{SealEnd,2.85f,1.14f}};
        return ClipTime(Hold,Time);
    }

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
    else SweepLeftSeconds=8.f;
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
            const float Applied=UGameplayStatics::ApplyDamage(P,PhysicalAttack*.9f,GetController(),this,UHandBrainSweepDamage::StaticClass());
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

bool AHandBrainMonster::PalmPoint(const APawn* Victim,FVector& Point,FVector& Up) const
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
    FHitResult FloorHit;
    if(!Floor(this,Center,Center-FVector(0,0,Half+65.),FloorHit))return false;
    Point=FloorHit.ImpactPoint;
    Up=FloorHit.ImpactNormal;
    if(FMath::Abs(Point.Z-(GetActorLocation().Z-102.))>145.)return false;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(HandBrainMarkSight),false,this);
    Q.AddIgnoredActor(Victim);Q.AddIgnoredActor(Body);
    return !RangedAttackQuery::LineTraceTest(GetWorld(),this,GetActorLocation()+FVector(0,0,30),
        Point+Up*14.,ECC_Visibility,Q);
}

void AHandBrainMonster::StampPalm(int32 Index)
{
    FVector Point,Up;
    if(!PalmPoint(CastTarget.Get(),Point,Up))return;
    if(Index&&(AttackCast.Marks&1)&&FVector::DistSquared2D(Point,AttackCast.First)<14400.)return;
    (Index?AttackCast.Second:AttackCast.First)=Point;
    (Index?AttackCast.SecondUp:AttackCast.FirstUp)=Up;
    AttackCast.Marks|=1<<Index;
    ForceNetUpdate();
}

void AHandBrainMonster::ClosePalm(int32 Index,const FVector& Point)
{
    using namespace HandBrainSpecial;
    const uint8 Bit=1<<Index;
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
    MonsterTargeting::GatherAreaOpponents(GetWorld(),Point,PalmRadius+90.f,Victims);
    for(APawn* P:Victims)
    {
        if(!MonsterTargeting::IsLivingOpponent(P)||SpecialVictims.Contains(P)||FearGrace(P))continue;
        const APawn* Body=MonsterTargeting::ContactBody(P);
        const FVector Center=Body->GetActorLocation();
        const FVector Offset=Center-Point;
        float R,H;
        Body->GetSimpleCollisionCylinder(R,H);
        const double Height=FVector::DotProduct(Offset-FVector(0,0,H),Support.ImpactNormal);
        if(Offset.SizeSquared2D()>FMath::Square(PalmRadius)||Height< -42.||Height>60.)continue;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(HandBrainGripSight),false,this);
        Q.AddIgnoredActor(P);Q.AddIgnoredActor(Body);
        if(!CanSee(P,GetActorLocation()+FVector(0,0,30))||
            RangedAttackQuery::LineTraceTest(GetWorld(),this,Point+FVector(0,0,20),Center,ECC_Visibility,Q))continue;
        SpecialVictims.Add(P);
        AttackCast.Consumed.AddUnique(P);
        const float Applied=UGameplayStatics::ApplyDamage(P,MagicAttack*1.2f,GetController(),this,UHandBrainSealDamage::StaticClass());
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
        if(Lease->Started>=0.)Lease->Release();
        Status->AddBind(BindLength);
        if(!Status->BlocksMovement())continue;
        Lease->Started=AttackCast.Started;
        Lease->EndAt=GetWorld()->GetTimeSeconds()+BindLength*UCombatStatusFormula::DebuffDurationMultiplier(P);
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
        (Index?AttackCast.CaughtSecond:AttackCast.CaughtFirst).AddUnique(P);
        // Commit the status snapshot before replication. ForceNetUpdate alone
        // would still send the previous 100 ms sample on the first packet.
        if(auto* StateSync=P->FindComponentByClass<UFPSStatusReplicationComponent>())
            StateSync->PublishWorldTargetEffects();
        else P->ForceNetUpdate();
    }
}

void AHandBrainMonster::PresentPalms()
{
    using namespace HandBrainSpecial;
    if(!FirstPalm||!SecondPalm)return;
    const float PoseTime=GraspPose(StateSeconds,AttackCast.Marks);
    for(int32 I=0;I<2;++I)
    {
        auto* Plane=I?HowlRing.Get():SlamRing.Get();
        auto* Material=I?SecondPalm.Get():FirstPalm.Get();
        const float Age=StateSeconds-Stamps[I].Time;
        const float Since=StateSeconds-Grips[I].Time;
        if(!(AttackCast.Marks&(1<<I))||Age<0.f||Since>.20f){Plane->SetVisibility(false);continue;}
        const FVector Point=I?AttackCast.Second:AttackCast.First;
        const FVector Up=I?AttackCast.SecondUp:AttackCast.FirstUp;
        const FVector Forward=FRotator(0,AttackCast.Yaw,0).Vector();
        const FRotator Rot=FRotationMatrix::MakeFromZX(Up,Forward).Rotator();
        Plane->SetWorldLocationAndRotation(Point+Up*3.,Rot);
        Plane->SetWorldScale3D(FVector(PalmRadius*.02f,PalmRadius*.02f,1.f));
        Plane->SetVisibility(true);
        const float CloseTime=AttackCast.Marks==2?Grips[0].Clip:Grips[I].Clip;
        Material->SetScalarParameterValue(TEXT("Close"),FMath::Clamp((PoseTime-CloseTime+.23f)/.26f,0.f,1.f));
        Material->SetScalarParameterValue(TEXT("Fade"),FMath::Clamp(1.f-Since/.20f,0.f,1.f));
        const float Flash=Since<0.f||!(AttackCast.Connected&(1<<I))?0.f:FMath::Square(FMath::Max(0.f,1.f-Since/.095f));
        Material->SetVectorParameterValue(TEXT("Tint"),
            FLinearColor(2.4f+2.4f*Flash,.068f+.992f*Flash,.027f+.183f*Flash));
        Material->SetScalarParameterValue(TEXT("Side"),I?1.f:-1.f);
        for(int32 J=0;J<2;++J)
        {
            const uint8 Bit=1<<(I+2*J);
            const float Elapsed=J?Since:Age;
            if((SoundEvents&Bit)||Elapsed<0)continue;
            SoundEvents|=Bit;
            const bool Hit=J&&(AttackCast.Connected&(1<<I));
            if(Elapsed<.2f)UGameplayStatics::PlaySoundAtLocation(this,Hit?SlamSound.Get():MoveSound.Get(),
                Point,Hit?.79f:.50f,Hit?.86f:(J?1.24f:1.65f));
        }
    }
}

void AHandBrainMonster::PoseSpecialAttack()
{
    using namespace HandBrainSpecial;
    const bool Grasp=State==EHandBrainState::Grasp;
    const float At=Grasp?GraspPose(StateSeconds,AttackCast.Marks):ClipTime(SweepBeats,StateSeconds);
    GetMesh()->SetPosition(At,false);
    if(Grasp&&GraspCrown&&GraspCrown->IsVisible())GraspCrown->SetPosition(At,false);
}

void AHandBrainMonster::TickSpecialAttack()
{
    using namespace HandBrainSpecial;
    const bool Grasp=State==EHandBrainState::Grasp;
    const float Duration=Grasp?(AttackCast.Marks==1?2.13f:SealEnd):SweepFinish.Time;
    const bool Authority=HasAuthority();
    if(Authority&&Combat->IsControlled()){SetState(EHandBrainState::Stagger);return;}
    if(AttackCast.Started!=NetworkStateStarted)return;
    if(Grasp)
    {
        if(Authority)
        {
            for(int32 I=0;I<2;++I)
            {
                const uint8 Bit=1<<I;
                if(StateSeconds>=Stamps[I].Time&&!(PalmEvents&Bit))
                {
                    PalmEvents|=Bit;
                    if(StateSeconds<Grips[I].Time-.35f)StampPalm(I);
                }
                if(StateSeconds>=Grips[I].Time&&!(PalmEvents&(Bit<<2)))
                {
                    PalmEvents|=Bit<<2;
                    if(AttackCast.Marks&Bit)ClosePalm(I,I?AttackCast.Second:AttackCast.First);
                    if(State!=EHandBrainState::Grasp)return;
                }
            }
            if((PalmEvents&3)==3&&!AttackCast.Marks){SetState(EHandBrainState::Recovery);return;}
        }
        PoseSpecialAttack();
        if(GetNetMode()!=NM_DedicatedServer)PresentPalms();
    }
    else
    {
        PoseSpecialAttack();
        if(StateSeconds<SweepStart.Time)return;
        const float PoseTime=ClipTime(SweepBeats,StateSeconds);
        if(!(SoundEvents&1)&&GetNetMode()!=NM_DedicatedServer)
        {
            SoundEvents|=1;
            if(StateSeconds<SweepEnd.Time)UGameplayStatics::PlaySoundAtLocation(this,MoveSound,GetActorLocation(),.90f,.96f);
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
                UGameplayStatics::PlaySoundAtLocation(this,SlamSound,At,.74f,.78f);
            }
        }
    }
    if(Authority&&IsSpecialAttack()&&StateSeconds>=Duration)SetState(EHandBrainState::Recovery);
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
    GraspCrown->SetPosition(HandBrainSpecial::GraspPose(StateSeconds,AttackCast.Marks),false);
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
