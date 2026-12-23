#include "LoadbearerLord.h"
#include "FatZombieAnimInstance.h"
#include "MonsterCombatComponent.h"
#include "../Weapons/FPSImpactFXSubsystem.h"
#include "Components/DecalComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Materials/MaterialInterface.h"
#include "TimerManager.h"

namespace LoadbearerDrag
{
#include "LoadbearerBlade.inl"
    constexpr int32 MaxScores=28;
    constexpr double TickStep=1./30.;
    // Support function of the actual bevel. Evaluate in local space, not one transform per vertex.
    FVector Support(const FQuat& Q,const FVector& Normal)
    {
        const FVector Local=Q.UnrotateVector(Normal);
        double Min=DBL_MAX;
        FVector Best=FVector::ZeroVector;
        for(const FVector& P:Blade)
        {
            const double D=P|Local;
            if(D<Min){Min=D;Best=P;}
        }
        return Q.RotateVector(Best)*LoadbearerSize::Scale;
    }
}

void ALoadbearerLord::ResetDrag()
{
    LastContactAt=-1.;
    NextGroundAt=0.;
    SparkTravel=0.f;
    if(bTilted && Axe && Axe->GetAttachParent()==GetMesh()) Axe->SetRelativeRotation(RestAttachment);
    bTilted=false;
}

void ALoadbearerLord::HideGrooves()
{
    for(UDecalComponent* D : Grooves) if(IsValid(D)) D->SetVisibility(false);
}

void ALoadbearerLord::DrawGroove(const FVector& Start,const FVector& End,const FVector& Normal,double Time)
{
    if(!ScoreMaterial) return;
    const FVector Span=FVector::VectorPlaneProject(End-Start,Normal);
    if(Span.SizeSquared()<1.)return;
    // The material fades from its creation time, independent of the owner's tick or ragdoll budget.
    if(GrooveIndex>=Grooves.Num())
    {
        auto* D=NewObject<UDecalComponent>(this);
        D->SetMobility(EComponentMobility::Movable);
        D->SetUsingAbsoluteLocation(true);
        D->SetUsingAbsoluteRotation(true);
        D->SetDecalMaterial(ScoreMaterial);
        D->SetFadeScreenSize(.0018f);
        D->SetSortOrder(2);
        D->DecalSize=FVector(3.8,5.4,1.)*BodyScale;
        D->SetVisibility(false);
        D->RegisterComponent();
        Grooves.Add(D);
    }
    UDecalComponent* Mark=Grooves[GrooveIndex];
    GrooveIndex=(GrooveIndex+1)%LoadbearerDrag::MaxScores;
    // UE decal U follows local Z. A shallow projection avoids darkening nearby vertical faces.
    const FQuat Rotation=FRotationMatrix::MakeFromXZ(-Normal,Span.GetSafeNormal()).ToQuat();
    Mark->SetWorldTransform(FTransform(Rotation,(Start+End)*.5,FVector(1.,1.,Span.Size()*.5+.6)));
    Mark->SetDecalColor(FLinearColor(FMath::FRand(),float(Time),0.f,1.f));
    Mark->SetVisibility(true);
    GetWorldTimerManager().SetTimer(HideGroovesTimer,this,&ThisClass::HideGrooves,4.2f,false);
}

void ALoadbearerLord::UpdateDrag()
{
    // Finalized bones include network smoothing, the current pose blend and any skipped URO frames.
    if(!Axe || bDeathStarted || !HasActorBegunPlay() || GetNetMode()==NM_DedicatedServer)return;
    if(Motion.Pose!=ELoadbearerPose::Move && Motion.Pose!=ELoadbearerPose::Idle)return;
    UWorld* World=GetWorld();
    const double Now=World->GetTimeSeconds();
    if(Now<NextGroundAt)return;
    USkeletalMeshComponent* Rig=GetMesh();
    if(!Rig->WasRecentlyRendered(.32f) || !GetCharacterMovement()->IsMovingOnGround())
    {
        ResetDrag();
        NextGroundAt=Now+.1;
        return;
    }
    const auto* Player=Cast<UFatZombieAnimInstance>(Rig->GetAnimInstance());
    if(!Player || (Player->BlendAlpha<.78f && Player->PreviousPose.bIsValid && !bTilted))
    {
        LastContactAt=-1.;
        return;
    }
    NextGroundAt=Now+(Motion.Pose==ELoadbearerPose::Move?LoadbearerDrag::TickStep:.075);
    const FTransform Socket=Rig->GetSocketTransform(TEXT("grip_r"));
    const FVector Grip=Socket.GetLocation();
    const FQuat Raw=Socket.GetRotation()*RestAttachment;
    const FVector Guess=Grip+LoadbearerDrag::Support(Raw,FVector::UpVector);
    FCollisionQueryParams Q(SCENE_QUERY_STAT(LoadbearerDrag),false,this);
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_WorldStatic);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    auto FloorAt=[&](const FVector& P,FHitResult& Hit)
    {
        return World->LineTraceSingleByObjectType(Hit,P+FVector::UpVector*67.,P-FVector::UpVector*78.,Objects,Q)
            && Hit.ImpactNormal.Z>.63 && Hit.bBlockingHit && !Hit.bStartPenetrating;
    };
    FHitResult Floor;
    if(!FloorAt(Guess,Floor))
    {
        ResetDrag();
        NextGroundAt=Now+.06;
        return;
    }
    // Pivot about the actual grip. Changing angle can move the supporting point along the curved edge.
    FQuat Fitted=Raw;
    for(int Pass=0;Pass<3;++Pass)
    {
        const FVector N=Floor.ImpactNormal;
        const FVector Offset=LoadbearerDrag::Support(Fitted,N);
        const double Length=Offset.Size();
        if(Length<1.)return;
        const double Target=(Floor.ImpactPoint-Grip)|N;
        const double Current=Offset|N;
        if(FMath::Abs(Target-Current)<.16)break;
        const double Pitch=FMath::Asin(FMath::Clamp(Target/Length,-1.,1.))-
            FMath::Asin(FMath::Clamp(Current/Length,-1.,1.));
        const FVector Axis=(Offset^N).GetSafeNormal();
        if(Axis.IsNearlyZero())break;
        const FQuat Candidate=FQuat(Axis,Pitch)*Fitted;
        const double Angle=Raw.AngularDistance(Candidate);
        const double Limit=FMath::DegreesToRadians(25.);
        Fitted=Angle>Limit ? FQuat::Slerp(Raw,Candidate,Limit/Angle) : Candidate;
        if(!Pass)
        {
            const FVector Refined=Grip+LoadbearerDrag::Support(Fitted,N);
            if(FVector::DistSquared2D(Refined,Guess)>FMath::Square(5.))
            {
                FHitResult Nearby;
                if(!FloorAt(Refined,Nearby)) {ResetDrag();return;}
                Floor=Nearby;
            }
        }
    }
    Axe->SetRelativeRotation(Socket.GetRotation().Inverse()*Fitted);
    bTilted=true;
    const FVector Normal=Floor.ImpactNormal;
    const FVector Edge=Grip+LoadbearerDrag::Support(Fitted,Normal);
    const double Gap=(Edge-Floor.ImpactPoint)|Normal;
    if(Motion.Pose!=ELoadbearerPose::Move || FMath::Abs(Gap)>2.8 ||
       Combat->IsImmobileReaction() || GetVelocity().SizeSquared2D()<36.)
    {
        LastContactAt=-1.;SparkTravel=0.f;
        return;
    }
    const FVector P=Edge-Gap*Normal;
    const FVector Origin=Rig->GetComponentLocation();
    const double Elapsed=Now-LastContactAt;
    const double Step=FVector::Dist(P,LastContact);
    const double OriginStep=FVector::Dist2D(Origin,PreviousOrigin);
    if(LastContactAt<0. || Elapsed>.21 || Elapsed<=0. || Step>27. || OriginStep>24. ||
       (LastNormal|Normal)<.9 || FMath::Abs((P-LastContact)|Normal)>3.)
    {
        // New relevance, teleports, ledges and stopping must never be joined into a long ribbon.
        GrooveStart=P;SparkTravel=0.f;
    }
    else if(OriginStep>.055 && Step>.12)
    {
        const FVector Advance=P-LastContact;
        const FVector Travel=Advance.GetSafeNormal();
        SparkTravel+=float(FMath::Min(Step,OriginStep*1.5));
        if(SparkTravel>=3.4f)
        {
            SparkTravel=FMath::Fmod(SparkTravel,3.4f);
            if(auto* FX=World->GetSubsystem<UFPSImpactFXSubsystem>())
                FX->SpawnGrindingSparks(P,Normal,Travel,float(OriginStep/Elapsed));
        }
        if(FVector::DistSquared(P,GrooveStart)>FMath::Square(13.))
        {
            DrawGroove(GrooveStart,P,Normal,Now);
            GrooveStart=P;
        }
    }
    LastContact=P;LastNormal=Normal;PreviousOrigin=Origin;LastContactAt=Now;
}
