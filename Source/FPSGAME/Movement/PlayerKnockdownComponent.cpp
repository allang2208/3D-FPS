#include "PlayerKnockdownComponent.h"
#include "PlayerKnockdownMotion.h"
#include "PlayerGuardBreakComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Weapons/RuneSwordComponent.h"
#include "FPSFurnitureRestComponent.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Net/UnrealNetwork.h"
#include "TimerManager.h"
#include "UObject/ObjectKey.h"

namespace PlayerKnockdownRuntime
{
constexpr float BuckOffTouchdownClipTime=.58f;
double ServerNow(const UWorld* World)
{
    const auto* State=World?World->GetGameState():nullptr;
    return State?State->GetServerWorldTimeSeconds():(World?World->GetTimeSeconds():0.);
}
float BuckOffAirSampleTime(float AirAge)
{
    return .18f+.38f*(1.f-FMath::Exp(-FMath::Max(0.f,AirAge)/.22f));
}
/** Owner -> component. Read every frame by the body animation, camera and first-person body: no component scans. */
TMap<TObjectKey<AActor>,TWeakObjectPtr<UPlayerKnockdownComponent>>& Registry()
{
    static TMap<TObjectKey<AActor>,TWeakObjectPtr<UPlayerKnockdownComponent>> Map;
    return Map;
}
}

UPlayerKnockdownComponent::UPlayerKnockdownComponent()
{
    SetIsReplicatedByDefault(true);
    // Only the server's wait for a landing or airborne buck-off alignment ticks; everything else runs on timers and the readers' frames.
    PrimaryComponentTick.bCanEverTick=true;PrimaryComponentTick.bStartWithTickEnabled=false;
}

void UPlayerKnockdownComponent::OnRegister()
{
    Super::OnRegister();
    if(AActor* Owner=GetOwner())PlayerKnockdownRuntime::Registry().Add(Owner,this);
}

void UPlayerKnockdownComponent::OnUnregister()
{
    if(AActor* Owner=GetOwner())
        if(const auto* Found=PlayerKnockdownRuntime::Registry().Find(Owner);Found&&Found->Get()==this)
            PlayerKnockdownRuntime::Registry().Remove(Owner);
    Super::OnUnregister();
}

UPlayerKnockdownComponent* UPlayerKnockdownComponent::GetOrCreate(AActor* Owner)
{
    if(!Owner)return nullptr;
    if(auto* Found=Find(Owner))return Found;
    if(!Owner->HasAuthority())return nullptr;
    auto* Created=NewObject<UPlayerKnockdownComponent>(Owner);
    Owner->AddInstanceComponent(Created);Created->RegisterComponent();
    return Created;
}

UPlayerKnockdownComponent* UPlayerKnockdownComponent::Find(const AActor* Owner)
{
    if(!Owner)return nullptr;
    const auto* Found=PlayerKnockdownRuntime::Registry().Find(Owner);
    return Found?Found->Get():nullptr;
}

bool UPlayerKnockdownComponent::IsKnockedDown(const AActor* Owner)
{
    const auto* Found=Find(Owner);
    return Found&&Found->IsRunning();
}

const USceneComponent* UPlayerKnockdownComponent::ViewmodelFrame(const AActor* Owner,const USceneComponent* FallbackCamera,const USceneComponent* Component)
{
    if(const auto* Found=Find(Owner);Found&&Found->bActive&&Found->ViewmodelDropRoot
        &&(!Component||Component->IsAttachedTo(Found->ViewmodelDropRoot)))
        return Found->ViewmodelDropRoot.Get();
    return FallbackCamera;
}

USceneComponent* UPlayerKnockdownComponent::MutableViewmodelFrame(const AActor* Owner,USceneComponent* FallbackCamera)
{
    if(auto* Found=Find(Owner);Found&&Found->bActive&&Found->ViewmodelDropRoot)
        return Found->ViewmodelDropRoot.Get();
    return FallbackCamera;
}

bool UPlayerKnockdownComponent::HidesOwnerLowerBody(const AActor* Owner)
{
    const auto* Found=Find(Owner);
    return Found&&Found->IsRunning()&&!Found->HasFullBody();
}

bool UPlayerKnockdownComponent::GetDeathHoldView(const AActor* Owner,FVector& Eye,FRotator& Rotation)
{
    const auto* Found=Find(Owner);
    return Found&&Found->DeathHoldView(Eye,Rotation);
}

void UPlayerKnockdownComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    // Everyone receives the start: the world body of every observer plays the same clock.
    DOREPLIFETIME(UPlayerKnockdownComponent,StartedAt);
    DOREPLIFETIME(UPlayerKnockdownComponent,BuckOffStartedAt);
    DOREPLIFETIME(UPlayerKnockdownComponent,BuckOffDirection);
}

void UPlayerKnockdownComponent::PushClearOfBackWall()
{
    auto* Pawn=Cast<ACharacter>(GetOwner());
    UWorld* World=GetWorld();
    const auto* Cap=Pawn?Pawn->GetCapsuleComponent():nullptr;
    if(!Pawn||!World||!Cap)return;
    const FVector Origin=Pawn->GetActorLocation();
    const FVector Back=-Pawn->GetActorForwardVector().GetSafeNormal2D();
    if(Back.IsNearlyZero())return;
    // J_Knockdown_Standing places the head/shoulders ~90 cm behind the capsule along -ActorForward.
    constexpr float RequiredBackRoomCm=94.f;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(KnockdownBackClearance),false,Pawn);
    FHitResult Hit;
    if(!World->SweepSingleByChannel(Hit,Origin,Origin+Back*RequiredBackRoomCm,FQuat::Identity,ECC_Pawn,
        FCollisionShape::MakeSphere(FMath::Min(24.f,Cap->GetScaledCapsuleRadius()*.6f)),Query))
        return;
    const float HitDist=Hit.bStartPenetrating?0.f:Hit.Time*RequiredBackRoomCm;
    const float PushCm=FMath::Clamp(RequiredBackRoomCm-HitDist,0.f,76.f);
    if(PushCm>1.f)Pawn->AddActorWorldOffset((-Back)*PushCm,true);
}

bool UPlayerKnockdownComponent::Apply()
{
    auto* Pawn=Cast<ACharacter>(GetOwner());
    if(!Pawn||!Pawn->HasAuthority()||bActive||bPendingLanding||IsOwnerDead())return false;
    // Seated or lying on furniture the rest system owns body, camera and exit; it has no knockdown branch.
    if(UFPSFurnitureRestComponent::IsResting(Pawn))return false;
    const auto* Move=Pawn->GetCharacterMovement();
    // The clip lies on a floor; there is none to lie on in water or while flying.
    if(Move&&(Move->IsSwimming()||Move->IsFlying()))return false;
    if(Move&&Move->IsFalling())
    {
        bPendingLanding=true;PendingSince=GetWorld()->GetTimeSeconds();SetComponentTickEnabled(true);
        return true;
    }
    PushClearOfBackWall();
    StartedAt=PlayerKnockdownRuntime::ServerNow(GetWorld());
    Pawn->ForceNetUpdate();
    Begin(0.f);
    return true;
}

bool UPlayerKnockdownComponent::BeginBuckOff(const FVector& FallDirection, bool bAutoCommitLandingOnAuthority)
{
    auto* Pawn=Cast<ACharacter>(GetOwner());
    if(!Pawn||!Pawn->HasAuthority()||IsOwnerDead()||UFPSFurnitureRestComponent::IsResting(Pawn))return false;
    const FVector Dir=FVector(FallDirection.X,FallDirection.Y,0.f).GetSafeNormal2D();
    BuckOffDirection=Dir.IsNearlyZero()?-Pawn->GetActorForwardVector().GetSafeNormal2D():Dir;
    BuckOffStartedAt=PlayerKnockdownRuntime::ServerNow(GetWorld());
    bBuckOffAutoCommitAuthority=bAutoCommitLandingOnAuthority;
    bPendingLanding=false;
    Pawn->ForceNetUpdate();
    StartBuckOffAirborneLocal(BuckOffDirection,0.f);
    return true;
}

void UPlayerKnockdownComponent::StartBuckOffAirborneLocal(const FVector& FallDirection,float InitialAirAge)
{
    auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    UWorld* World=GetWorld();
    if(!Pawn||!World||IsOwnerDead())return;
    if(bBuckOffAirborne)return;
    CachedHealth=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    CachedBody=Pawn->FindComponentByClass<UFPSPlayerBodyComponent>();
    const FVector Dir=FVector(FallDirection.X,FallDirection.Y,0.f).GetSafeNormal2D();
    BuckOffStartYaw=Pawn->GetActorRotation().Yaw;
    BuckOffTargetYaw=Dir.IsNearlyZero()?BuckOffStartYaw:(-Dir).Rotation().Yaw;
    BuckOffAirLocalStart=World->GetTimeSeconds()-FMath::Max(0.f,InitialAirAge);
    bBuckOffAirborne=true;
    bActive=true;
    bDeathLatched=false;
    World->GetTimerManager().ClearTimer(Timer);

    if((Pawn->HasAuthority()||Pawn->IsLocallyControlled())&&Pawn->bIsCrouched)Pawn->UnCrouch();
    if(auto* PC=Cast<APlayerController>(Pawn->GetController()))
    {
        if(Pawn->IsLocallyControlled())
        {
            Pawn->InterruptActionsForPriority(false);
            Pawn->SuspendWeaponForMenu();
        }
        else Pawn->InterruptActionsForPriority(true);
        Pawn->StopJumping();Pawn->ConsumeMovementInputVector();
        if(!LockedController.IsValid())
        {
            LockedController=PC;PC->SetIgnoreMoveInput(true);PC->SetIgnoreLookInput(true);Pawn->DisableInput(PC);
        }
    }
    if(Pawn->IsLocallyControlled())
    {
        if(auto* Sword=Pawn->FindComponentByClass<URuneSwordComponent>())Sword->PresentKnockdown(.18f);
        BeginViewmodelDrop();
    }
    SetComponentTickEnabled(true);
}

void UPlayerKnockdownComponent::CommitBuckOffLanding()
{
    auto* Pawn=Cast<ACharacter>(GetOwner());
    UWorld* World=GetWorld();
    if(!Pawn||!World)return;
    bPendingLanding=false;
    bBuckOffAirborne=false;
    bBuckOffAutoCommitAuthority=false;
    Pawn->SetActorRotation(FRotator(0.f,BuckOffTargetYaw,0.f));
    if(Pawn->IsLocallyControlled())
        if(auto* PC=Cast<APlayerController>(Pawn->GetController()))
        {
            FRotator Look=PC->GetControlRotation();
            Look.Yaw=BuckOffTargetYaw;
            PC->SetControlRotation(Look);
        }
    if(Pawn->HasAuthority())
    {
        PushClearOfBackWall();
        BuckOffStartedAt=-1.;
        StartedAt=PlayerKnockdownRuntime::ServerNow(World)-PlayerKnockdownRuntime::BuckOffTouchdownClipTime;
        Pawn->ForceNetUpdate();
    }
    Begin(PlayerKnockdownRuntime::BuckOffTouchdownClipTime);
    SetComponentTickEnabled(false);
}

void UPlayerKnockdownComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta,Type,Tick);
    if(bBuckOffAirborne)
    {
        auto* Pawn=Cast<ACharacter>(GetOwner());
        const auto* Move=Pawn?Pawn->GetCharacterMovement():nullptr;
        const float AirAge=float(GetWorld()->GetTimeSeconds()-BuckOffAirLocalStart);
        if(!Pawn||!Move||IsOwnerDead()||AirAge>PlayerKnockdownMotion::LandingWait||Move->IsSwimming()||Move->IsFlying())
        {
            bBuckOffAirborne=false;
            bBuckOffAutoCommitAuthority=false;
            SetComponentTickEnabled(false);
            Release();
            return;
        }
        // Smoothly rotate body & locked view over 0.16s so -ActorForward aligns with flight momentum before touchdown.
        const float AlignAlpha=FMath::SmoothStep(0.f,.16f,AirAge);
        const float CurYaw=BuckOffStartYaw+FMath::FindDeltaAngleDegrees(BuckOffStartYaw,BuckOffTargetYaw)*AlignAlpha;
        Pawn->SetActorRotation(FRotator(0.f,CurYaw,0.f));
        if(Pawn->IsLocallyControlled())
            if(auto* PC=Cast<APlayerController>(Pawn->GetController()))
            {
                FRotator Look=PC->GetControlRotation();
                Look.Yaw=CurYaw;
                PC->SetControlRotation(Look);
            }
        // Non-authority peers commit immediately on local ground contact; authority commits via HorseRiderComponent or auto-commits for monster knockdowns.
        if(Move->IsMovingOnGround() && AirAge>.05f && (!Pawn->HasAuthority() || bBuckOffAutoCommitAuthority))
            CommitBuckOffLanding();
        return;
    }
    if(!bPendingLanding){SetComponentTickEnabled(false);return;}
    const auto* Pawn=Cast<ACharacter>(GetOwner());
    const auto* Move=Pawn?Pawn->GetCharacterMovement():nullptr;
    const bool bExpired=GetWorld()->GetTimeSeconds()-PendingSince>PlayerKnockdownMotion::LandingWait;
    if(!Move||IsOwnerDead()||bExpired||Move->IsSwimming()||Move->IsFlying())
    {bPendingLanding=false;SetComponentTickEnabled(false);return;}
    if(!Move->IsMovingOnGround())return;
    bPendingLanding=false;SetComponentTickEnabled(false);
    Apply();
}

void UPlayerKnockdownComponent::OnRep_BuckOffStartedAt()
{
    if(BuckOffStartedAt<0.||GetOwner()->HasAuthority())return;
    const float AirAge=float(PlayerKnockdownRuntime::ServerNow(GetWorld())-BuckOffStartedAt);
    if(AirAge<PlayerKnockdownMotion::LandingWait && !bActive)
        StartBuckOffAirborneLocal(BuckOffDirection,FMath::Max(0.f,AirAge));
}

void UPlayerKnockdownComponent::OnRep_StartedAt()
{
    if(StartedAt<0.||GetOwner()->HasAuthority())return;
    // A late or repeated receipt of a finished knockdown does nothing.
    const float Seconds=float(PlayerKnockdownRuntime::ServerNow(GetWorld())-StartedAt);
    if(Seconds<PlayerKnockdownMotion::Duration-.05f)
    {
        bBuckOffAirborne=false;
        SetComponentTickEnabled(false);
        Begin(FMath::Max(0.f,Seconds));
    }
}

float UPlayerKnockdownComponent::Age() const
{
    if(!bActive)return PlayerKnockdownMotion::Duration;
    if(bBuckOffAirborne)
        return PlayerKnockdownRuntime::BuckOffAirSampleTime(float(GetWorld()->GetTimeSeconds()-BuckOffAirLocalStart));
    return FMath::Clamp(float(GetWorld()->GetTimeSeconds()-LocalStartedAt),0.f,PlayerKnockdownMotion::Duration);
}

bool UPlayerKnockdownComponent::IsOwnerDead() const
{
    const UFPSCombatHealthComponent* Health=CachedHealth.Get();
    if(!Health&&GetOwner())Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();
    return Health&&Health->IsDead();
}

void UPlayerKnockdownComponent::UpdateDeathLatch() const
{
    if(bDeathLatched||!bActive||!IsOwnerDead())return;
    bDeathLatched=true;DeathAge=Age();DeathAt=GetWorld()->GetTimeSeconds();
}

float UPlayerKnockdownComponent::DeathHoldTime() const
{
    if(!bDeathLatched||DeathAge>=PlayerKnockdownMotion::DeathStandingFrom)return -1.f;
    const float Since=float(GetWorld()->GetTimeSeconds()-DeathAt);
    // Not yet settled: finish the fall onto the back. Already rising: sink back down at real speed.
    return DeathAge<=PlayerKnockdownMotion::DeathLieSeconds
        ?FMath::Min(DeathAge+Since,PlayerKnockdownMotion::DeathLieSeconds)
        :FMath::Max(PlayerKnockdownMotion::DeathLieSeconds,DeathAge-Since);
}

void UPlayerKnockdownComponent::BodyAnimationSample(float& Seconds,float& Weight) const
{
    UpdateDeathLatch();
    if(const float Hold=DeathHoldTime();Hold>=0.f){Seconds=Hold;Weight=1.f;return;}
    // Died (almost) upright: the standing death owns the body from here.
    if(!bActive||bDeathLatched)return;
    if(bBuckOffAirborne)
    {
        const float AirAge=FMath::Max(0.f,float(GetWorld()->GetTimeSeconds()-BuckOffAirLocalStart));
        Seconds=PlayerKnockdownRuntime::BuckOffAirSampleTime(AirAge);
        Weight=FMath::SmoothStep(0.f,.11f,AirAge);
        return;
    }
    Seconds=Age();Weight=PlayerKnockdownMotion::BodyWeight(Seconds);
}

bool UPlayerKnockdownComponent::HasFullBody() const
{
    const UFPSPlayerBodyComponent* Body=CachedBody.Get();
    if(!Body&&GetOwner())Body=GetOwner()->FindComponentByClass<UFPSPlayerBodyComponent>();
    FVector Eye;
    // The eye track is only loaded when its recorded animation matches the active "Knockdown" clip.
    return Body&&Body->GetBodyMesh()&&Body->SampleFurnitureEye(PlayerKnockdownMotion::BodyClipRole,0.f,Eye);
}

bool UPlayerKnockdownComponent::DeathHoldView(FVector& Eye,FRotator& Rotation) const
{
    UpdateDeathLatch();
    const float T=DeathHoldTime();
    if(T<0.f||!bHasLastView)return false;
    const UFPSPlayerBodyComponent* Body=CachedBody.Get();
    FVector EyeInMesh;
    Eye=Body&&Body->GetBodyMesh()&&Body->SampleFurnitureEye(PlayerKnockdownMotion::BodyClipRole,T,EyeInMesh)
        ?Body->GetBodyMesh()->GetComponentTransform().TransformPosition(EyeInMesh):LastEye;
    const auto S=PlayerKnockdownMotion::Camera(T,LastBaseEyeCm,LastBasePitch);
    Rotation=FRotator(S.Pitch,LastYaw+S.YawAdd,LastRoll+S.Roll);
    return true;
}

void UPlayerKnockdownComponent::Begin(float InitialAge)
{
    auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    if(!Pawn)return;
    const bool bWasAlreadyActive=bActive;
    CachedHealth=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    CachedBody=Pawn->FindComponentByClass<UFPSPlayerBodyComponent>();
    bActive=true;bDeathLatched=false;LocalStartedAt=GetWorld()->GetTimeSeconds()-InitialAge;
    // The clip stands up at full height: leave a crouch on the machines that simulate this character's movement.
    if((Pawn->HasAuthority()||Pawn->IsLocallyControlled())&&Pawn->bIsCrouched)Pawn->UnCrouch();
    // Same lock as the guard-break stun: no movement, look or action input until the character stands.
    if(auto* PC=Cast<APlayerController>(Pawn->GetController()))
    {
        if(!bWasAlreadyActive)
        {
            if(Pawn->IsLocallyControlled())
            {
                Pawn->InterruptActionsForPriority(false);
                Pawn->SuspendWeaponForMenu();
            }
            else Pawn->InterruptActionsForPriority(true);
        }
        Pawn->StopJumping();Pawn->ConsumeMovementInputVector();
        if(auto* Move=Pawn->GetCharacterMovement();Move && !Move->IsFalling())Move->StopMovementImmediately();
        if(!LockedController.IsValid())
        {
            LockedController=PC;PC->SetIgnoreMoveInput(true);PC->SetIgnoreLookInput(true);Pawn->DisableInput(PC);
        }
    }
    if(Pawn->IsLocallyControlled())
    {
        if(auto* Sword=Pawn->FindComponentByClass<URuneSwordComponent>())Sword->PresentKnockdown(InitialAge);
        BeginViewmodelDrop();
    }
    GetWorld()->GetTimerManager().SetTimer(Timer,this,&UPlayerKnockdownComponent::Release,
        FMath::Max(.01f,PlayerKnockdownMotion::Duration-InitialAge),false);
    UE_LOG(LogTemp,Display,TEXT("KNOCKDOWN begin %s age=%.3f local=%d fullbody=%d"),*Pawn->GetName(),InitialAge,
        Pawn->IsLocallyControlled()?1:0,HasFullBody()?1:0);
}

void UPlayerKnockdownComponent::Release()
{
    // A death during the knockdown must be latched before the running flag drops (it decides the death hold).
    UpdateDeathLatch();
    if(UWorld* World=GetWorld())World->GetTimerManager().ClearTimer(Timer);
    bActive=false;
    bBuckOffAirborne=false;
    EndViewmodelDrop();
    auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    if(auto* PC=LockedController.Get())
    {
        // Move/look ignores are counted; the key bindings are not. A guard-break stun that is still running owns
        // them until its own release.
        PC->SetIgnoreMoveInput(false);PC->SetIgnoreLookInput(false);
        const auto* Stun=Pawn?Pawn->FindComponentByClass<UPlayerGuardBreakComponent>():nullptr;
        if(Pawn&&!Pawn->IsActorBeingDestroyed()&&!IsOwnerDead()&&!(Stun&&Stun->IsActive()))Pawn->EnableInput(PC);
    }
    LockedController.Reset();
}

void UPlayerKnockdownComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    bPendingLanding=false;
    bBuckOffAirborne=false;
    bBuckOffAutoCommitAuthority=false;
    Release();Super::EndPlay(Reason);
}

void UPlayerKnockdownComponent::RestoreCamera(UCameraComponent& Camera)
{
    if(!bCameraApplied)return;
    bCameraApplied=false;
    Camera.SetRelativeLocation(CameraBaseRelative);
}

void UPlayerKnockdownComponent::ApplyCamera(UCameraComponent& Camera)
{
    if(!bActive)return;
    auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    if(!Pawn||!Pawn->IsLocallyControlled()||!Pawn->GetCapsuleComponent())return;
    const float T=Age();
    SyncViewmodelDrop();
    if(ViewmodelDropRoot&&!DroppedViewmodels.IsEmpty())ViewmodelDropRoot->SetRelativeTransform(PlayerKnockdownMotion::ViewmodelDrop(T));
    const UFPSPlayerBodyComponent* Body=CachedBody.Get();
    const FVector Base=Camera.GetComponentLocation();
    const FRotator View=Camera.GetComponentRotation();
    const float FloorZ=Pawn->GetActorLocation().Z-Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    // A death stops the character's tick (and this call); the death camera continues from these.
    LastEye=Base;LastBaseEyeCm=Base.Z-FloorZ;LastBasePitch=FRotator::NormalizeAxis(View.Pitch);
    LastYaw=View.Yaw;LastRoll=View.Roll;bHasLastView=true;
    // The observation camera keeps its own view of the falling body; only the first-person eye falls.
    if(Body&&Body->IsThirdPersonViewEnabled())return;
    const auto S=PlayerKnockdownMotion::Camera(T,Base.Z-FloorZ,FRotator::NormalizeAxis(View.Pitch));
    FVector Desired=Base;
    FVector EyeInMesh;
    if(Body&&Body->GetBodyMesh()&&Body->SampleFurnitureEye(PlayerKnockdownMotion::BodyClipRole,T,EyeInMesh))
    {
        const FVector Head=Body->GetBodyMesh()->GetComponentTransform().TransformPosition(EyeInMesh);
        const float TrackW=bBuckOffAirborne
            ? FMath::SmoothStep(0.f,.24f,float(GetWorld()->GetTimeSeconds()-BuckOffAirLocalStart))*.65f
            : PlayerKnockdownMotion::EyeTrackWeight(T);
        Desired=FMath::Lerp(Base,Head,TrackW);
    }
    else if(!bBuckOffAirborne)
    {
        Desired=Base+FRotator(0.f,View.Yaw,0.f).RotateVector(FVector(S.BackCm,S.SideCm,0.f));
        Desired.Z=FloorZ+S.EyeHeightCm;
    }
    UWorld* World=GetWorld();
    FCollisionQueryParams Query(SCENE_QUERY_STAT(PlayerKnockdownCamera),false,Pawn);
    if(!bBuckOffAirborne)
    {
        FHitResult Floor;
        if(World->LineTraceSingleByChannel(Floor,Desired+FVector(0.f,0.f,30.f),Desired-FVector(0.f,0.f,80.f),ECC_Camera,Query)
            &&Floor.ImpactNormal.Z>.3f)
            Desired.Z=FMath::Max(Desired.Z,Floor.ImpactPoint.Z+PlayerKnockdownMotion::MinFloorClearanceCm);
    }
    const FVector Pivot=Pawn->GetActorLocation();
    FHitResult Hit;
    if(World->SweepSingleByChannel(Hit,Pivot,Desired,FQuat::Identity,ECC_Camera,FCollisionShape::MakeSphere(10.f),Query))
        Desired=Hit.bStartPenetrating?Pivot:Hit.Location;
    CameraBaseRelative=Camera.GetRelativeLocation();bCameraApplied=true;
    Camera.SetWorldLocation(Desired);
    Camera.SetWorldRotation(FRotator(S.Pitch,View.Yaw+S.YawAdd,View.Roll+S.Roll));
    LastEye=Desired;
}

void UPlayerKnockdownComponent::BeginViewmodelDrop()
{
    auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    UCameraComponent* Camera=Pawn?Pawn->FirstPersonCamera.Get():nullptr;
    if(!Camera)return;
    if(!ViewmodelDropRoot)
    {
        ViewmodelDropRoot=NewObject<USceneComponent>(Pawn,TEXT("KnockdownViewmodelDrop"),RF_Transient);
        ViewmodelDropRoot->SetupAttachment(Camera);ViewmodelDropRoot->RegisterComponent();
    }
    ViewmodelDropRoot->SetRelativeTransform(PlayerKnockdownMotion::ViewmodelDrop(Age()));
    SyncViewmodelDrop();
}

void UPlayerKnockdownComponent::SyncViewmodelDrop()
{
    auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    UCameraComponent* Camera=Pawn?Pawn->FirstPersonCamera.Get():nullptr;
    if(!Camera||!ViewmodelDropRoot)return;
    // A weapon with its own knockdown clip keeps it: the camera child that carries the sword arms stays.
    const USceneComponent* Keep=nullptr;
    if(const auto* Sword=Pawn->FindComponentByClass<URuneSwordComponent>();Sword&&Sword->IsEquipped()&&Sword->IsKnockdownPose())
        for(const USceneComponent* Node=Sword->ArmsMesh();Node;Node=Node->GetAttachParent())
            if(Node->GetAttachParent()==Camera){Keep=Node;break;}
    TArray<USceneComponent*> ToDrop;
    for(USceneComponent* Child:Camera->GetAttachChildren())
    {
        if(!Child||Child==ViewmodelDropRoot||Child==Keep)continue;
        // Only first-person presentation: owner-only primitives somewhere below this child.
        bool bViewmodel=false;
        if(const auto* RootPrim=Cast<UPrimitiveComponent>(Child);RootPrim&&RootPrim->bOnlyOwnerSee)bViewmodel=true;
        else
        {
            TArray<USceneComponent*> Subtree;Child->GetChildrenComponents(true,Subtree);
            for(const USceneComponent* Node:Subtree)
                if(const auto* SubPrim=Cast<UPrimitiveComponent>(Node);SubPrim&&SubPrim->bOnlyOwnerSee){bViewmodel=true;break;}
        }
        if(bViewmodel)ToDrop.Add(Child);
    }
    for(USceneComponent* Child:ToDrop)
    {
        // Keep the relative transform: each weapon still animates its own component, now inside the drop root.
        Child->AttachToComponent(ViewmodelDropRoot,FAttachmentTransformRules::KeepRelativeTransform);
        DroppedViewmodels.AddUnique(Child);
    }
}

void UPlayerKnockdownComponent::EndViewmodelDrop()
{
    auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    UCameraComponent* Camera=Pawn?Pawn->FirstPersonCamera.Get():nullptr;
    if(ViewmodelDropRoot)ViewmodelDropRoot->SetRelativeTransform(FTransform::Identity);
    for(const auto& Weak:DroppedViewmodels)
        if(USceneComponent* Child=Weak.Get();Child&&Camera&&Child->GetAttachParent()==ViewmodelDropRoot)
            Child->AttachToComponent(Camera,FAttachmentTransformRules::KeepRelativeTransform);
    DroppedViewmodels.Reset();
}

void AFPSGAMECharacter::KnockdownTestPressed()
{
#if !UE_BUILD_SHIPPING
    if(!IsLocallyControlled())return;
    UE_LOG(LogTemp,Display,TEXT("KNOCKDOWN test key Y (two-handed sword=%d)"),RuneSword&&RuneSword->IsEquipped()?1:0);
    ServerTestKnockdown();
#endif
}

void AFPSGAMECharacter::ServerTestKnockdown_Implementation()
{
    // Development entry only: a shipping server ignores it, so no client can knock itself down on demand.
#if !UE_BUILD_SHIPPING
    // The test key stands in for a blow from straight ahead: fall backwards.
    if(auto* Knockdown=UPlayerKnockdownComponent::GetOrCreate(this))Knockdown->Apply();
#endif
}
