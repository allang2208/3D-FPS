#include "PKMBipodComponent.h"
#include "UnifiedBipod201Assets.h"
#include "LMGStabilityGrip.h"
#include "LMG201WeaponAssets.h"
#include "PKMBipodContacts.h"
#include "M24Bipod.h"
#include "M24Attachments.h"
#include "WeaponGripProfile.h"
#include "WeaponBipodDeploymentComponent.h"
#include "PKMLowpolyWeaponAssets.h"
#include "M249WeaponAssets.h"
#include "M249Bipod.h"
#include "M249BipodAnimation.h"
#include "M249Attachments.h"
#include "../FPSGAMECharacter.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"

namespace
{
bool IsDedicatedServerBipod(const UActorComponent* Comp)
{
    if (!Comp || Comp->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
        return true;
    const UWorld* W = Comp->GetWorld();
    const UGameInstance* GI = W ? W->GetGameInstance() : nullptr;
    return GI && GI->IsDedicatedServerInstance();
}
// All 6 LMG/Sniper platforms mount the unified QJB-201 4K PBR bipod assembly.
// RelativeMount aligns HingeCm in component-local cm to each weapon's flush underside seat.
FVector BipodPivot(const USkeletalMeshComponent* /*Rifle*/,int32 I){return UnifiedBipod201Assets::PivotsCm[FMath::Clamp(I,0,1)];}
FVector BipodTip(const USkeletalMeshComponent* /*Rifle*/,int32 I){return UnifiedBipod201Assets::FeetCm[FMath::Clamp(I,0,1)];}
FVector BipodHinge(const USkeletalMeshComponent* /*Rifle*/){return UnifiedBipod201Assets::HingeCm;}

// Lightweight deterministic hash in [-1, 1] for subtle per-shot / per-leg micro-asymmetry.
float SignedJitter(uint32& Salt)
{
    Salt = Salt * 1664525u + 1013904223u;
    const float U = static_cast<float>((Salt >> 8) & 0xFFFFu) / 65535.f;
    return U * 2.f - 1.f;
}
}

UPKMBipodComponent::UPKMBipodComponent()
{
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.bStartWithTickEnabled=false;
    PrimaryComponentTick.TickGroup=TG_PostPhysics;
    SetCollisionEnabled(ECollisionEnabled::NoCollision);
    SetCastShadow(false);bReceivesDecals=false;
    SetVisibleInRayTracing(false);
    bAffectDistanceFieldLighting=false;
    SetAffectDynamicIndirectLighting(false);
    SetCullDistance(4500.f);
    ComponentTags.Add(TEXT("PKMBipod"));
}

float UPKMBipodComponent::OpenCurveForPhase(float Phase)
{
    // Unfold across Phase [0.06..0.80] so legs reach the deployed stop ahead of Phase=1.0,
    // leaving [0.80..1.00] for visible under-damped spring overshoot & settle vibration onto cover.
    return UnifiedBipod201Assets::Quintic((Phase - 0.06f) / 0.74f);
}

bool UPKMBipodComponent::Configure(USkeletalMeshComponent* Rifle,bool Enabled,bool bM24AdvancedAction)
{
    if(!Enabled || !UnifiedBipod201Assets::MatchesRifle(Rifle))
    {
        SetVisibility(false,true);SetComponentTickEnabled(false);ResetMotion();return true;
    }
    auto* BaseMesh=LoadObject<UStaticMesh>(nullptr,UnifiedBipod201Assets::Base);
    auto* MeshA=LoadObject<UStaticMesh>(nullptr,UnifiedBipod201Assets::LegA);
    auto* MeshB=LoadObject<UStaticMesh>(nullptr,UnifiedBipod201Assets::LegB);
    if(!BaseMesh || !MeshA || !MeshB)
    {
        SetVisibility(false,true);SetComponentTickEnabled(false);
        UE_LOG(LogTemp,Error,TEXT("PKM_BIPOD: missing unified QJB-201 bipod assets"));return false;
    }
    if(Weapon.Get()!=Rifle)
    {
        if(Weapon.IsValid())RemoveTickPrerequisiteComponent(Weapon.Get());
        Weapon=Rifle;AddTickPrerequisiteComponent(Rifle);
        AttachToComponent(Rifle,FAttachmentTransformRules::KeepRelativeTransform,TEXT("WPN_root"));
    }
    if(auto* Deployment=GetOwner()->FindComponentByClass<UWeaponBipodDeploymentComponent>())
        AddTickPrerequisiteComponent(Deployment);
    if(GetStaticMesh()!=BaseMesh){EmptyOverrideMaterials();SetStaticMesh(BaseMesh);}
    SetRelativeTransform(UnifiedBipod201Assets::RelativeMount(Rifle,bM24AdvancedAction));
    SetOnlyOwnerSee(Rifle->bOnlyOwnerSee);SetFirstPersonPrimitiveType(Rifle->FirstPersonPrimitiveType);
    const auto MakeLeg=[&](TObjectPtr<UStaticMeshComponent>& Leg,UStaticMesh* Asset,const TCHAR* Name,int32 Index)
    {
        if(!Leg)
        {
            Leg=NewObject<UStaticMeshComponent>(GetOwner(),MakeUniqueObjectName(GetOwner(),UStaticMeshComponent::StaticClass(),Name));GetOwner()->AddInstanceComponent(Leg);
            Leg->SetupAttachment(this);Leg->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Leg->SetCastShadow(false);Leg->bReceivesDecals=false;
            Leg->SetVisibleInRayTracing(false);
            Leg->bAffectDistanceFieldLighting=false;
            Leg->SetAffectDynamicIndirectLighting(false);
            Leg->SetCullDistance(4500.f);
            Leg->RegisterComponent();
        }
        if(Leg->GetStaticMesh()!=Asset){Leg->EmptyOverrideMaterials();Leg->SetStaticMesh(Asset);}
        Leg->SetRelativeTransform(FTransform(FQuat::Identity,BipodPivot(Rifle,Index)));
        Leg->SetOnlyOwnerSee(Rifle->bOnlyOwnerSee);Leg->SetFirstPersonPrimitiveType(Rifle->FirstPersonPrimitiveType);
    };
    MakeLeg(FirstLeg,MeshA,TEXT("PKMBipodLegA"),0);MakeLeg(SecondLeg,MeshB,TEXT("PKMBipodLegB"),1);
    ContactWeight=0.f;DeployPhase=0.f;bDeployingState=false;bSeatedState=false;bLegsFrozen=false;
    ResetMotion();SetVisibility(true,true);
    SetComponentTickEnabled(!IsDedicatedServerBipod(this));
    return true;
}

FVector UPKMBipodComponent::GetHingeWorld() const
{
    return GetComponentTransform().TransformPosition(BipodHinge(Weapon.Get()));
}

FVector UPKMBipodComponent::GetRestFootWorld(int32 Leg) const
{
    const int32 I=FMath::Clamp(Leg,0,1);
    const FVector Tip=BipodTip(Weapon.Get(),I);
    return GetComponentTransform().TransformPosition(BipodPivot(Weapon.Get(),I)+Tip);
}

FVector UPKMBipodComponent::GetRestPivotWorld(int32 Leg) const
{
    return GetComponentTransform().TransformPosition(BipodPivot(Weapon.Get(),FMath::Clamp(Leg,0,1)));
}

bool UPKMBipodComponent::CanReachContacts(const FVector& A,const FVector& B,const FVector& MountDelta) const
{
    const FVector Goals[]={A,B};const FTransform Frame=GetComponentTransform();
    for(int32 I=0;I<2;++I)
    {
        const FVector Tip=BipodTip(Weapon.Get(),I);
        const FVector Pivot=Frame.TransformPosition(BipodPivot(Weapon.Get(),I))+MountDelta;
        const FVector Rest=Frame.TransformVector(Tip);
        const FVector Target=Goals[I]-Pivot;
        if(M24Bipod::Matches(Weapon.Get()))
        {
            if(!M24Bipod::CanReachLeg(Rest,Target))return false;
            continue;
        }
        const double Ratio=Target.Size()/FMath::Max(.01,Rest.Size());
        if(Ratio<.92 || Ratio>1.08 || FVector::DotProduct(Rest.GetSafeNormal(),Target.GetSafeNormal())<.78)return false;
    }
    return true;
}

void UPKMBipodComponent::SetDeploymentContacts(const FVector& A,const FVector& B,float Weight)
{
    const float Previous=ContactWeight;ContactWeight=FMath::Clamp(Weight,0.f,1.f);
    ContactPoints[0]=A;ContactPoints[1]=B;
    if(Previous>0.f && ContactWeight<=0.f)ResetMotion();
    ApplyAngle();
}

void UPKMBipodComponent::SetDeploymentState(float Phase, bool bDeploying, bool bSeated)
{
    DeployPhase = FMath::Clamp(Phase, 0.f, 1.f);
    bDeployingState = bDeploying;
    bSeatedState = bSeated;
    bLegsFrozen = bSeated;
    // Non-ticking contexts (tests / immediate release / remote reset) still snap cleanly when Phase hits 0 or 1 without a prior frame.
    if (LastTime < 0. && (DeployPhase <= UE_SMALL_NUMBER || DeployPhase >= 1.f - UE_SMALL_NUMBER))
    {
        const float Open = OpenCurveForPhase(DeployPhase);
        const float GoalPitch = FMath::Lerp(UnifiedBipod201Assets::FoldedPitchRadians, 0.f, Open);
        const float GoalSplay = FMath::Lerp(UnifiedBipod201Assets::FoldedTuckRadians, 0.f, Open);
        for (int32 I = 0; I < 2; ++I)
        {
            Pitch[I] = GoalPitch; Splay[I] = GoalSplay;
            PitchVel[I] = SplayVel[I] = Angles[I] = AngularSpeeds[I] = 0.f;
        }
        ApplyAngle();
    }
}

void UPKMBipodComponent::AddShotImpulse(float Strength)
{
    if (!IsVisible() || bHiddenInGame || Strength <= UE_SMALL_NUMBER) return;
    if (!GetWorld() || IsDedicatedServerBipod(this)) return;
    const float S = FMath::Clamp(Strength, 0.25f, 2.2f);
    const float Open = OpenCurveForPhase(DeployPhase);
    const bool bPlanted = bSeatedState && Open >= 0.98f;
    for (int32 I = 0; I < 2; ++I)
    {
        const float J = SignedJitter(ImpulseSalt);
        const float Sign = (I == 0) ? 1.f : -1.f;
        if (bPlanted)
        {
            // Braced against solid cover: crisp high-frequency steel micro-shudder & subtle splay chatter.
            PitchVel[I] += (-2.25f + 0.65f * J) * S;
            SplayVel[I] += (Sign * 1.15f + 0.45f * J) * S;
        }
        else
        {
            // Carried open legs-down: lively recoil whip kicking hanging legs with asymmetric damped flutter.
            PitchVel[I] += (-3.25f + 0.95f * J) * S;
            SplayVel[I] += (Sign * 1.45f + 0.55f * J) * S;
        }
    }
}

void UPKMBipodComponent::AddImpactImpulse(float Strength, bool bVerticalLand)
{
    if (!IsVisible() || bHiddenInGame || Strength <= UE_SMALL_NUMBER) return;
    if (!GetWorld() || IsDedicatedServerBipod(this)) return;
    const float S = FMath::Clamp(Strength, 0.2f, 2.5f);
    for (int32 I = 0; I < 2; ++I)
    {
        const float J = SignedJitter(ImpulseSalt);
        const float Sign = (I == 0) ? 1.f : -1.f;
        const float PhaseLag = (I == 0) ? 1.0f : 0.86f;
        if (bVerticalLand)
        {
            // Jump touchdown: downward inertia whips hanging legs with visible asymmetric damped bounce.
            PitchVel[I] += (-3.6f * PhaseLag + 0.7f * J) * S;
            SplayVel[I] += (Sign * 1.35f + 0.45f * J) * S;
        }
        else if (bSeatedState || OpenCurveForPhase(DeployPhase) > 0.5f)
        {
            // Deploy-seat cover contact impact: asymmetric under-damped bounce & metallic settle tremor.
            PitchVel[I] += (-3.1f * PhaseLag + 0.7f * J) * S;
            SplayVel[I] += (Sign * 1.35f + 0.5f * J) * S;
        }
        else
        {
            // Release lift-off: legs unseat cleanly back into free-hanging pendulum swing.
            PitchVel[I] += (2.1f * PhaseLag + 0.5f * J) * S;
            SplayVel[I] += (-Sign * 1.05f + 0.4f * J) * S;
        }
    }
}

void UPKMBipodComponent::ResetMotion()
{
    LastTime=-1.;
    const float Open = OpenCurveForPhase(DeployPhase);
    const float GoalPitch = FMath::Lerp(UnifiedBipod201Assets::FoldedPitchRadians, 0.f, Open);
    const float GoalSplay = FMath::Lerp(UnifiedBipod201Assets::FoldedTuckRadians, 0.f, Open);
    for (int32 I = 0; I < 2; ++I)
    {
        Pitch[I] = GoalPitch; Splay[I] = GoalSplay;
        PitchVel[I] = SplayVel[I] = Angles[I] = AngularSpeeds[I] = 0.f;
    }
    LastVelocity=LastSpin=Acceleration=SpinAcceleration=FVector::ZeroVector;
    ApplyAngle();
}

void UPKMBipodComponent::ApplyAngle()
{
    // All 6 platforms keep the original QJB-201 open legs-down rest posture (Pitch=0, Splay=0)
    // with per-leg 240 Hz dual-DOF spring-damper swing, cover-seat bounce & recoil micro-jitter.
    UStaticMeshComponent* Legs[]={FirstLeg,SecondLeg};
    for(int32 I=0;I<2;++I)if(auto* Leg=Legs[I])
    {
        const FQuat FreeRotation = UnifiedBipod201Assets::LegRotation(I, Pitch[I], Splay[I]);
        FQuat Rotation=FreeRotation;double LengthScale=1.;
        if(ContactWeight>0.f)
        {
            const FVector Tip=BipodTip(Weapon.Get(),I);
            const FVector Goal=GetComponentTransform().InverseTransformPosition(ContactPoints[I])-BipodPivot(Weapon.Get(),I);
            Rotation=FQuat::Slerp(FreeRotation,FQuat::FindBetweenNormals(Tip.GetSafeNormal(),Goal.GetSafeNormal()),ContactWeight);
            LengthScale=FMath::Lerp(1.,FMath::Clamp(Goal.Size()/Tip.Size(),.95,1.05),static_cast<double>(ContactWeight));
        }
        Leg->SetRelativeRotation(Rotation);Leg->SetRelativeScale3D(FVector(LengthScale));
    }
}

void UPKMBipodComponent::SetM24DeploymentTime(float Seconds)
{
    // Routed into unified QJB-201 phase when legacy callers invoke this shim directly.
    const float Phase = FMath::Clamp(Seconds / FMath::Max(0.05f, UnifiedBipod201Assets::DeployDurationSeconds), 0.f, 1.f);
    SetDeploymentState(Phase, Phase > DeployPhase, Phase >= 0.999f);
}

void UPKMBipodComponent::SetLegsFrozen(bool bFrozen)
{
    if(bLegsFrozen==bFrozen)return;
    bLegsFrozen=bFrozen;
    bSeatedState=bFrozen;
    if(bFrozen)
    {
        // Smooth transition to deployed seated state without abrupt zero-snap; if called externally
        // in isolated unit tests without Tick, settle Angles cleanly onto rest pose.
        ContactWeight=0.f;
        if(LastTime < 0.)
        {
            DeployPhase=1.f;
            ResetMotion();
        }
        else
        {
            AddImpactImpulse(0.9f, false);
        }
    }
}

void UPKMBipodComponent::SetM249DeploymentWeight(float /*Weight*/)
{
    // Superseded by SetDeploymentState() shared across all 6 bipod platforms.
}

void UPKMBipodComponent::TickComponent(float DeltaTime,ELevelTick TickType,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(DeltaTime,TickType,Tick);
    const auto* World=GetWorld();const auto* Rifle=Weapon.Get();
    if(!World || !World->IsGameWorld() || IsDedicatedServerBipod(this) || !Rifle
       || !Rifle->IsVisible() || Rifle->bHiddenInGame || !IsVisible() || bHiddenInGame
       || GetOwner()->IsHidden() || !GetOwner()->IsActorTickEnabled())
    {ResetMotion();return;}
    if(ContactWeight>0.f)
    {
        const float Settle=FMath::Exp(-22.f*DeltaTime);
        for(int32 I=0;I<2;++I){Angles[I]*=Settle;AngularSpeeds[I]=0.f;PitchVel[I]*=Settle;SplayVel[I]*=Settle;}
        LastTime=-1.;ApplyAngle();return;
    }
    const FTransform Mount=GetComponentTransform();
    const FVector Position=Mount.TransformPosition(BipodHinge(Rifle));
    const FQuat Rotation=Mount.GetRotation();
    const double Now=World->GetTimeSeconds(),Elapsed=Now-LastTime;
    if(LastTime<0. || Elapsed<0. || Elapsed>.25 ||
       FVector::DistSquared(Position,LastPosition)>FMath::Square(80.) || Rotation.AngularDistance(LastRotation)>1.2)
    {
        // Re-anchor inertial tracker without wiping ongoing deploy transition or shot impulse!
        LastTime=Now;LastPosition=Position;LastRotation=Rotation;
        LastVelocity=GetOwner()->GetVelocity();LastSpin=FVector::ZeroVector;
        Acceleration=FVector::ZeroVector;SpinAcceleration=FVector::ZeroVector;
        if (DeltaTime <= UE_SMALL_NUMBER) { ApplyAngle(); return; }
    }
    const double SimElapsed = (Elapsed > UE_SMALL_NUMBER && Elapsed <= .25) ? Elapsed : static_cast<double>(FMath::Clamp(DeltaTime, 0.f, .06f));
    if (SimElapsed <= UE_SMALL_NUMBER) return;

    if (Elapsed > UE_SMALL_NUMBER && Elapsed <= .25)
    {
        const FVector Velocity=(Position-LastPosition)/Elapsed;
        FQuat Delta=Rotation*LastRotation.Inverse();Delta.Normalize();
        FVector SpinAxis;double SpinAngle;Delta.ToAxisAndAngle(SpinAxis,SpinAngle);
        if(SpinAngle>UE_PI)SpinAngle-=2.*UE_PI;
        const FVector Spin=SpinAxis*(SpinAngle/Elapsed);
        const float Filter=1.f-FMath::Exp(-28.f*static_cast<float>(Elapsed));
        Acceleration=FMath::Lerp(Acceleration,((Velocity-LastVelocity)/Elapsed).GetClampedToMaxSize(8000.),Filter);
        SpinAcceleration=FMath::Lerp(SpinAcceleration,((Spin-LastSpin)/Elapsed).GetClampedToMaxSize(160.),Filter);
        LastVelocity=Velocity;LastSpin=Spin;
    }

    const float Open = OpenCurveForPhase(DeployPhase);
    const float GoalPitch = 0.f;
    const float GoalSplay = 0.f;
    const bool bTransiting = (Open > 0.02f && Open < 0.98f);
    const bool bPlanted = (bSeatedState && Open >= 0.98f);

    // Project dynamic weapon linear & angular accelerations + subtle gravity pendulum onto hanging legs-down hinges.
    // Legs stay in their iconic open downward V-stance while reacting vividly to sprint, turns, jumps & gunfire!
    const FVector PitchAxis = Rotation.RotateVector(FVector::ForwardVector);
    const FVector SplayAxis = Rotation.RotateVector(FVector::RightVector);
    const FVector LocalLever = FVector(0., 0.7, -14.2);
    const FVector WorldLever = Mount.TransformVector(LocalLever);
    const float GravityScale = bPlanted ? 0.f : (bTransiting ? 0.10f : 0.25f);
    const FVector DynamicForce = FVector(0., 0., World->GetGravityZ() * GravityScale) - Acceleration * 0.85;
    const double LeverLenSq = FMath::Max(1., WorldLever.SizeSquared());
    const float InertiaGain = bPlanted ? 0.16f : (bTransiting ? 0.52f : 0.88f);

    const float RawPitchInertia = FMath::Clamp(
        static_cast<float>(FVector::DotProduct(PitchAxis, FVector::CrossProduct(WorldLever, DynamicForce)) / LeverLenSq
            - 0.68 * FVector::DotProduct(PitchAxis, SpinAcceleration)),
        -120.f, 120.f) * InertiaGain;
    const float RawSplayInertia = FMath::Clamp(
        static_cast<float>(FVector::DotProduct(SplayAxis, FVector::CrossProduct(WorldLever, DynamicForce)) / LeverLenSq
            - 0.50 * FVector::DotProduct(SplayAxis, SpinAcceleration)),
        -80.f, 80.f) * (InertiaGain * 0.62f);

    // Safe mechanical stop bands around open legs-down rest (Pitch=0, Splay=0).
    constexpr float Deg2Rad = UE_PI / 180.f;
    const float PitchMin = bPlanted ? (-3.2f * Deg2Rad) : (bTransiting ? (-6.0f * Deg2Rad) : (-7.5f * Deg2Rad));
    const float PitchMax = bPlanted ? ( 3.8f * Deg2Rad) : (bTransiting ? ( 6.0f * Deg2Rad) : ( 7.5f * Deg2Rad));
    const float SplayMin = bPlanted ? (-1.4f * Deg2Rad) : (bTransiting ? (-2.2f * Deg2Rad) : (-2.8f * Deg2Rad));
    const float SplayMax = bPlanted ? ( 1.4f * Deg2Rad) : (bTransiting ? ( 2.2f * Deg2Rad) : ( 2.8f * Deg2Rad));
    const float SoftBand = 0.75f * Deg2Rad;

    const double Duration = FMath::Min(SimElapsed, .06);
    const int32 Steps = FMath::Max(1, FMath::CeilToInt(Duration * 240.));
    const float Dt = static_cast<float>(Duration / Steps);

    for (int32 Leg = 0; Leg < 2; ++Leg)
    {
        // Slightly asymmetric natural frequencies & damping between Leg A and Leg B so both legs
        // feel like independent spring-loaded steel struts: weighty hanging swing when carried,
        // tightening smoothly into high-frequency braced steel tension once seated on cover.
        const float PitchFreq = bPlanted ? (Leg == 0 ? 16.5f : 18.2f)
            : (bTransiting ? (Leg == 0 ? 7.6f : 8.3f) : (Leg == 0 ? 4.20f : 4.55f));
        const float PitchZeta = bPlanted ? (Leg == 0 ? 0.24f : 0.27f)
            : (bTransiting ? (Leg == 0 ? 0.33f : 0.36f) : (Leg == 0 ? 0.34f : 0.37f));
        const float OmegaP = 2.f * UE_PI * PitchFreq;

        const float SplayFreq = bPlanted ? (Leg == 0 ? 14.5f : 16.2f)
            : (bTransiting ? (Leg == 0 ? 12.2f : 13.5f) : (Leg == 0 ? 9.4f : 10.6f));
        const float SplayZeta = bPlanted ? (Leg == 0 ? 0.26f : 0.30f) : (Leg == 0 ? 0.28f : 0.32f);
        const float OmegaS = 2.f * UE_PI * SplayFreq;
        const float LegSign = (Leg == 0) ? 1.f : -1.f;

        float& P = Pitch[Leg]; float& PV = PitchVel[Leg];
        float& S = Splay[Leg]; float& SV = SplayVel[Leg];

        for (int32 Step = 0; Step < Steps; ++Step)
        {
            // Pitch DOF: driven toward GoalPitch with progressive mechanical stop bumpers
            const float ErrP = P - GoalPitch;
            const float StopP = 2200.f * (FMath::Max(0.f, PitchMin + SoftBand - P) - FMath::Max(0.f, P - (PitchMax - SoftBand)));
            const float AccP = RawPitchInertia + StopP - (OmegaP * OmegaP) * ErrP - (2.f * PitchZeta * OmegaP) * PV;
            PV += AccP * Dt;
            P += PV * Dt;
            if (P < PitchMin) { P = PitchMin; if (PV < 0.f) PV *= -0.18f; }
            if (P > PitchMax) { P = PitchMax; if (PV > 0.f) PV *= -0.18f; }

            // Splay DOF: subtle lateral chatter + weak cross-coupling from sharp pitch velocity
            const float ErrS = S - GoalSplay;
            const float CrossCouple = FMath::Clamp(PV * 0.14f * LegSign, -12.f, 12.f);
            const float AccS = RawSplayInertia * LegSign + CrossCouple - (OmegaS * OmegaS) * ErrS - (2.f * SplayZeta * OmegaS) * SV;
            SV += AccS * Dt;
            S += SV * Dt;
            if (S < SplayMin) { S = SplayMin; if (SV < 0.f) SV *= -0.14f; }
            if (S > SplayMax) { S = SplayMax; if (SV > 0.f) SV *= -0.14f; }
        }
        Angles[Leg] = P - GoalPitch;
        AngularSpeeds[Leg] = PV;
    }

    ApplyAngle();
    LastTime=Now;LastPosition=Position;LastRotation=Rotation;
}

void UPKMBipodComponent::OnComponentDestroyed(bool bDestroyingHierarchy)
{
    if(IsValid(FirstLeg))FirstLeg->DestroyComponent();
    if(IsValid(SecondLeg))SecondLeg->DestroyComponent();
    FirstLeg=nullptr;SecondLeg=nullptr;
    Super::OnComponentDestroyed(bDestroyingHierarchy);
}

void PKMLowpolyWeaponAssets::ConfigureBipod(AActor* Owner,USkeletalMeshComponent* Weapon,bool Enabled,bool bM24AdvancedAction)
{
    if(!Owner)return;
    auto* Part=Cast<UPKMBipodComponent>(FindBipod(Owner));
    // Remove the whole assembly when unequipped so a later recursive weapon
    // visibility refresh cannot reveal an attachment the player did not equip.
    if(!Enabled || !UnifiedBipod201Assets::MatchesRifle(Weapon)){if(Part)Part->DestroyComponent();return;}
    if(!Part)
    {
        Part=NewObject<UPKMBipodComponent>(Owner);Owner->AddInstanceComponent(Part);
        Part->SetupAttachment(Weapon,TEXT("WPN_root"));Part->RegisterComponent();
    }
    Part->Configure(Weapon,true,bM24AdvancedAction);
}

void AFPSGAMECharacter::SetGunsmithBipod(const FString& Variant)
{
    const bool Installed=bInventoryWeaponReady&&UnifiedBipod201Assets::IsInstalledForMesh(AKMViewmodel,Variant);
    if(M249WeaponAssets::Matches(AKMViewmodel))
    {
        // WeaponGripProfileFor returns nullptr for native MW19 rifles. Their
        // support hand comes from the native clip and grip reference layer.
        if(bInventoryWeaponReady&&!UsesMW19RifleMotion())
        {
            if(!WeaponGripProfiles.Contains(TEXT("base")))
                if(auto* Profile=LoadObject<UWeaponGripProfile>(nullptr,M249BipodAnimation::SupportProfile))
                    WeaponGripProfiles.Add(TEXT("base"),Profile);
            if(!WeaponGripProfiles.Contains(TEXT("handguard")))
                if(auto* Profile=LoadObject<UWeaponGripProfile>(nullptr,LMGStabilityGrip::HandguardProfile))
                    WeaponGripProfiles.Add(TEXT("handguard"),Profile);
        }
        if(BipodDeployment)BipodDeployment->Release(true);
        PKMLowpolyWeaponAssets::ConfigureBipod(this,AKMViewmodel,Installed,false);
        // Always keep baked factory M249_Bipod hidden; mounted bipod uses unified QJB-201 meshes.
        M249Attachments::FactorySection(AKMViewmodel,TEXT("M249_Bipod"),false);
        return;
    }
    const bool bM24=M24Bipod::Matches(AKMViewmodel);
    if(BipodDeployment&&!Installed)BipodDeployment->Release(true);
    PKMLowpolyWeaponAssets::ConfigureBipod(this,AKMViewmodel,Installed,bM24&&PrismHandstop!=nullptr);
}
