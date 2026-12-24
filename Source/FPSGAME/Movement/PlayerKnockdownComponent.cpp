#include "PlayerKnockdownComponent.h"
#include "PlayerKnockdownMotion.h"
#include "PlayerGuardBreakComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Weapons/RuneSwordComponent.h"
#include "FPSFurnitureRestComponent.h"
#include "EntityBodyContact.h"
#include "FPSCharacterMovementComponent.h"
#include "FPSTraversalComponent.h"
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

bool UPlayerKnockdownComponent::IsPinned(const AActor* Owner)
{
    const auto* Found=Find(Owner);
    return Found&&Found->IsPinned();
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
    DOREPLIFETIME(UPlayerKnockdownComponent,PinStartedAt);
    DOREPLIFETIME(UPlayerKnockdownComponent,PinEndsAt);
    DOREPLIFETIME(UPlayerKnockdownComponent,PinCaptor);
    DOREPLIFETIME(UPlayerKnockdownComponent,PinAimOffsetLocal);
    DOREPLIFETIME(UPlayerKnockdownComponent,PinBodyYaw);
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

bool UPlayerKnockdownComponent::BeginPinnedKnockdown(AActor* InCaptor, float HoldSeconds, const FVector& InCaptorAimOffsetLocal)
{
    auto* Pawn=Cast<ACharacter>(GetOwner());
    UWorld* World=GetWorld();
    if(!Pawn||!World||!Pawn->HasAuthority()||IsOwnerDead()||UFPSFurnitureRestComponent::IsResting(Pawn))return false;
    const auto* Move=Pawn->GetCharacterMovement();
    if(Move&&(Move->IsSwimming()||Move->IsFlying()))return false;
    if(bPinnedActive&&PinCaptor.IsValid()&&PinCaptor.Get()!=InCaptor)return false;

    bPendingLanding=false;
    bBuckOffAirborne=false;
    bBuckOffAutoCommitAuthority=false;
    SetComponentTickEnabled(false);
    PushClearOfBackWall();

    const float SafeHold=FMath::Max(0.65f,HoldSeconds);
    const double Now=PlayerKnockdownRuntime::ServerNow(World);
    PinCaptor=InCaptor;
    PinAimOffsetLocal=InCaptorAimOffsetLocal;
    PinBodyYaw=Pawn->GetActorRotation().Yaw;
    StartedAt=-1.;
    BuckOffStartedAt=-1.;
    PinStartedAt=Now;
    PinEndsAt=Now+SafeHold;
    Pawn->ForceNetUpdate();
    BeginPinLocal(0.f);
    World->GetTimerManager().SetTimer(PinFailsafeTimer,this,&UPlayerKnockdownComponent::OnPinFailsafeExpired,SafeHold+0.25f,false);
    return true;
}

void UPlayerKnockdownComponent::ClearPinCollisionIgnore()
{
    auto* Pawn=Cast<ACharacter>(GetOwner());
    if(bPinIgnoredCaptor)
    {
        if(IsValid(Pawn)&&IgnoredPinCaptor.IsValid())
        {
            Pawn->MoveIgnoreActorRemove(IgnoredPinCaptor.Get());
            if(auto* BossChar=Cast<ACharacter>(IgnoredPinCaptor.Get()))BossChar->MoveIgnoreActorRemove(Pawn);
        }
        IgnoredPinCaptor.Reset();
        bPinIgnoredCaptor=false;
    }
    if(bPinOverrodePawnCollision)
    {
        if(IsValid(Pawn))
        {
            if(auto* ContactSub=Pawn->GetWorld()?Pawn->GetWorld()->GetSubsystem<UEntityContactSubsystem>():nullptr)
                ContactSub->ReleasePassthroughLease(Pawn,TEXT("PlayerPinKnockdown"));
            else if(auto* Cap=Pawn->GetCapsuleComponent())
                Cap->SetCollisionResponseToChannel(ECC_Pawn,SavedPinPawnCollision);
        }
        bPinOverrodePawnCollision=false;
    }
    if(bPinLockedMovement)
    {
        if(IsValid(Pawn))if(auto* Move=Pawn->GetCharacterMovement())
        {
            if(Move->MovementMode==MOVE_None)
                Move->SetMovementMode(MOVE_Walking);
        }
        bPinLockedMovement=false;
    }
}

FVector UPlayerKnockdownComponent::ComputeSteadyPinCaptorAimWorld() const
{
    // Rock-steady Actor-space head/chest target on the crouched Boss (learned from USymbioticHeartGrabVictimComponent:
    // never chases an oscillating animated bone so the player's camera stays dead-centered & jitter-free!).
    const AActor* Boss=PinCaptor.Get();
    if(!IsValid(Boss))return FVector::ZeroVector;
    const ACharacter* BossChar=Cast<ACharacter>(Boss);
    const float BossHalfH=(BossChar&&BossChar->GetCapsuleComponent())?BossChar->GetCapsuleComponent()->GetScaledCapsuleHalfHeight():82.f;
    const FVector BossFloor=Boss->GetActorLocation()-FVector(0.f,0.f,BossHalfH);
    const FVector BossFwd=Boss->GetActorForwardVector().GetSafeNormal2D();
    return BossFloor+BossFwd*PinAimOffsetLocal.X+FVector(0.f,0.f,PinAimOffsetLocal.Z);
}

void UPlayerKnockdownComponent::EndPinnedKnockdown(AActor* InCaptor)
{
    auto* Pawn=Cast<ACharacter>(GetOwner());
    UWorld* World=GetWorld();
    if(!Pawn||!World||!Pawn->HasAuthority()||!bPinnedActive)return;
    if(InCaptor&&PinCaptor.IsValid()&&PinCaptor.Get()!=InCaptor)return;

    World->GetTimerManager().ClearTimer(PinFailsafeTimer);
    ClearPinCollisionIgnore();
    PinCaptor.Reset();
    bPinnedActive=false;
    PinEndedLocalAt=World->GetTimeSeconds();
    PinStartedAt=-1.;
    PinEndsAt=-1.;
    if(Pawn->IsLocallyControlled())
    {
        if(auto* PC=Cast<APlayerController>(Pawn->GetController()))
            PC->SetControlRotation(FRotator(0.f,PinLockedBodyYaw,0.f));
    }

    if(IsOwnerDead())
    {
        // Keep lying death hold latched cleanly via existing UpdateDeathLatch()/DeathHoldTime().
        Release();
        Pawn->ForceNetUpdate();
        return;
    }

    // Seamlessly transition from the pinned back-lying pose (1.05s) directly into the native
    // 1P+3P player stand-up animation (1.05s -> 2.60s: sit up -> kneel -> stand -> settle)!
    constexpr float StandUpStartClipTime=1.05f;
    StartedAt=PlayerKnockdownRuntime::ServerNow(World)-StandUpStartClipTime;
    Pawn->ForceNetUpdate();
    Begin(StandUpStartClipTime);
}

void UPlayerKnockdownComponent::OnPinFailsafeExpired()
{
    if(bPinnedActive&&GetOwner()&&GetOwner()->HasAuthority())
        EndPinnedKnockdown(nullptr);
}

void UPlayerKnockdownComponent::BeginPinLocal(float InitialElapsed)
{
    auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    UWorld* World=GetWorld();
    if(!Pawn||!World)return;
    const bool bWasAlreadyActive=bActive;
    CachedHealth=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    CachedBody=Pawn->FindComponentByClass<UFPSPlayerBodyComponent>();
    bBuckOffAirborne=false;
    bPinnedActive=true;
    bActive=true;
    bDeathLatched=false;
    LocalPinStartedAt=World->GetTimeSeconds()-FMath::Max(0.f,InitialElapsed);
    World->GetTimerManager().ClearTimer(Timer);

    // Learned from USymbioticHeartGrabVictimComponent::ApplyRestraint: cleanly cancel traversal/dodge/crouch &
    // suppress Boss<->Victim capsule depenetration jitter on BOTH host & remote client!
    if(auto* Traversal=Pawn->FindComponentByClass<UFPSTraversalComponent>())Traversal->Cancel();
    if(auto* FPSMove=Cast<UFPSCharacterMovementComponent>(Pawn->GetCharacterMovement()))FPSMove->CancelDodge();
    if((Pawn->HasAuthority()||Pawn->IsLocallyControlled())&&Pawn->bIsCrouched)Pawn->UnCrouch();
    // Learned from USymbioticHeartGrabVictimComponent::ApplyRestraint:
    // 1) Freeze MovementMode = MOVE_None so CharacterMovement floor-snap / network correction NEVER jitters the capsule!
    // 2) Freeze bUseControllerRotationYaw = false & capture PinLockedBodyYaw once so the lying body NEVER twists on the floor!
    if(auto* Move=Pawn->GetCharacterMovement())
    {
        Move->StopMovementImmediately();
        Move->SetMovementMode(MOVE_None);
        bPinLockedMovement=true;
    }
    if(!bPinSavedControllerYaw)
    {
        bPinOrigControllerYaw=Pawn->bUseControllerRotationYaw;
        bPinSavedControllerYaw=true;
    }
    Pawn->bUseControllerRotationYaw=false;
    PinLockedBodyYaw=PinBodyYaw;
    Pawn->SetActorRotation(FRotator(0.f,PinLockedBodyYaw,0.f));
    PinInitialPitch=0.f;
    if(auto* PC=Cast<APlayerController>(Pawn->GetController()))
        PinInitialPitch=FRotator::NormalizeAxis(PC->GetControlRotation().Pitch);
    bHasPinnedCameraBlend=false;
    bPinLatchedTorsoZ=false;
    PinLatchedTorsoMaxZ=-1e9f;

    if(AActor* Boss=PinCaptor.Get();IsValid(Boss))
    {
        ClearPinCollisionIgnore();
        IgnoredPinCaptor=Boss;
        Pawn->MoveIgnoreActorAdd(Boss);
        if(auto* BossChar=Cast<ACharacter>(Boss))BossChar->MoveIgnoreActorAdd(Pawn);
        bPinIgnoredCaptor=true;
    }
    if(auto* Cap=Pawn->GetCapsuleComponent();Cap&&!bPinOverrodePawnCollision)
    {
        SavedPinPawnCollision=Cap->GetCollisionResponseToChannel(ECC_Pawn);
        if(auto* ContactSub=World->GetSubsystem<UEntityContactSubsystem>())
            ContactSub->AcquirePassthroughLease(Pawn,TEXT("PlayerPinKnockdown"),10.0f,/*bIgnoreAllPawns=*/true);
        else
            Cap->SetCollisionResponseToChannel(ECC_Pawn,ECR_Ignore);
        bPinOverrodePawnCollision=true;
    }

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
        if(auto* Sword=Pawn->FindComponentByClass<URuneSwordComponent>())Sword->PresentKnockdown(FMath::Min(InitialElapsed,0.95f));
        BeginViewmodelDrop();
    }
}

void UPlayerKnockdownComponent::OnRep_PinState()
{
    if(!GetOwner()||GetOwner()->HasAuthority())return;
    UWorld* World=GetWorld();
    if(!World)return;
    if(PinStartedAt>=0.&&PinEndsAt>PinStartedAt)
    {
        const double Now=PlayerKnockdownRuntime::ServerNow(World);
        if(Now<PinEndsAt+0.15)
        {
            const float Elapsed=FMath::Max(0.f,float(Now-PinStartedAt));
            BeginPinLocal(Elapsed);
        }
    }
    else if(bPinnedActive)
    {
        ClearPinCollisionIgnore();
        bPinnedActive=false;
        PinEndedLocalAt=World->GetTimeSeconds();
        if(auto* Pawn=Cast<ACharacter>(GetOwner());Pawn&&Pawn->IsLocallyControlled())
        {
            if(auto* PC=Cast<APlayerController>(Pawn->GetController()))
                PC->SetControlRotation(FRotator(0.f,PinLockedBodyYaw,0.f));
        }
        // If StartedAt replicated simultaneously for stand-up transition, OnRep_StartedAt will take over;
        // otherwise release cleanly if stand-up wasn't triggered (e.g. victim died).
        if(StartedAt<0.)Release();
    }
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
        // On non-authority peers, transition immediately on local ground contact;
        // on authority, commit automatically when launched by a non-horse source (e.g. Boss grab throw) so 1P & 3P get-up ALWAYS plays!
        if(Move->IsMovingOnGround() && AirAge>.06f && (!Pawn->HasAuthority() || bBuckOffAutoCommitAuthority))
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
        bPinnedActive=false;
        SetComponentTickEnabled(false);
        Begin(FMath::Max(0.f,Seconds));
    }
}

float UPlayerKnockdownComponent::Age() const
{
    if(!bActive)return PlayerKnockdownMotion::Duration;
    if(bPinnedActive)
    {
        const float Elapsed=FMath::Max(0.f,float(GetWorld()->GetTimeSeconds()-LocalPinStartedAt));
        if(Elapsed<=PlayerKnockdownMotion::Impact)return Elapsed;
        // Settle cleanly onto the back and hold rock-steady (0.000 oscillation!) until EndPinnedKnockdown chains into 1.05..2.60s stand-up!
        const float Settle=FMath::SmoothStep(PlayerKnockdownMotion::Impact,0.88f,Elapsed);
        return FMath::Lerp(PlayerKnockdownMotion::Impact,0.88f,Settle);
    }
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
    if(UWorld* World=GetWorld())
    {
        World->GetTimerManager().ClearTimer(Timer);
        World->GetTimerManager().ClearTimer(PinFailsafeTimer);
    }
    bActive=false;
    bPinnedActive=false;
    bHasPinnedCameraBlend=false;
    bPinLatchedTorsoZ=false;
    PinLatchedTorsoMaxZ=-1e9f;
    ClearPinCollisionIgnore();
    PinCaptor.Reset();
    bBuckOffAirborne=false;
    bBuckOffAutoCommitAuthority=false;
    EndViewmodelDrop();
    auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    if(bPinSavedControllerYaw)
    {
        if(IsValid(Pawn))Pawn->bUseControllerRotationYaw=bPinOrigControllerYaw;
        bPinSavedControllerYaw=false;
    }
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
    // The observation camera keeps its own view of the falling body; in 3rd-person aim control rotation cleanly
    // from behind the lying victim's head across their body straight onto the Boss!
    if(Body&&Body->IsThirdPersonViewEnabled())
    {
        if(bPinnedActive&&PinCaptor.IsValid())
        {
            const FVector SteadyCaptor=ComputeSteadyPinCaptorAimWorld();
            const FVector VictimFwd=FRotator(0.f,PinLockedBodyYaw,0.f).Vector();
            const FVector LyingHeadRef=Pawn->GetActorLocation()-VictimFwd*90.f+FVector(0.f,0.f,32.f);
            const FVector ToCaptor=(SteadyCaptor-LyingHeadRef).GetSafeNormal();
            if(!ToCaptor.IsNearlyZero())
            {
                if(auto* PC=Cast<APlayerController>(Pawn->GetController()))
                {
                    FRotator TargetCtrl=ToCaptor.Rotation();
                    TargetCtrl.Pitch=FMath::Clamp(FRotator::NormalizeAxis(TargetCtrl.Pitch),-25.f,35.f);
                    TargetCtrl.Roll=0.f;
                    const float Dt=GetWorld()?FMath::Clamp(GetWorld()->GetDeltaSeconds(),0.f,0.05f):0.016f;
                    const FRotator SmoothCtrl=FMath::RInterpTo(PC->GetControlRotation(),TargetCtrl,Dt,10.5f);
                    PC->SetControlRotation(FRotator(SmoothCtrl.Pitch,SmoothCtrl.Yaw,0.f));
                }
            }
        }
        return;
    }

    UWorld* World=GetWorld();
    // ── ROCK-STEADY PINNED CAMERA PATH (SymbioticHeart zero-jitter + Approved 1P Lower-Body torso clearance!) ──
    // 1) Reuses FPSGAME's approved 1P Lower-Body clearance contract (CalculateAnatomicalCameraOffset):
    //    - Positions lying 1P eye forward past the neckline/collar (-72 cm instead of -90 cm) AND strictly
    //      above the settled upper-torso/jacket envelope (>= MaxTorsoBoneZ + 22 cm, >= FloorZ + 46 cm)!
    //    - Latches MaxTorsoBoneZ ONCE when settled (0.000 cm oscillation!), keeping lower torso/legs naturally
    //      visible at bottom of frame with ZERO shirt/collar/jacket clipping into the lens!
    //    - Backed by FPSPlayerBodyCamera's approved bRideEyeOccluded proximity guard in cramped wall corners!
    // 2) ZERO skeletal eye-bone 1-frame lag, ZERO ECC_Camera dynamic bounce, ZERO ControlRotation feedback loop!
    if(bPinnedActive&&PinCaptor.IsValid())
    {
        const float PinElapsed=World?FMath::Max(0.f,float(World->GetTimeSeconds()-LocalPinStartedAt)):0.5f;
        // Once the body has settled flat on its back (T >= 0.62s, MOVE_None), latch the highest chest/collar bone Z ONCE
        // so bulky jackets/coats never clip the lens AND camera Z never oscillates!
        if(!bPinLatchedTorsoZ&&PinElapsed>=0.62f&&Body&&Body->GetBodyMesh())
        {
            const USkeletalMeshComponent* Mesh=Body->GetBodyMesh();
            float MaxZ=FloorZ+22.f;
            static const FName TorsoBones[]={TEXT("spine_01"),TEXT("spine_03"),TEXT("spine_05"),TEXT("neck_01"),TEXT("head")};
            for(const FName Bone:TorsoBones)
            {
                if(Mesh->GetBoneIndex(Bone)!=INDEX_NONE)
                {
                    MaxZ=FMath::Max(MaxZ,float(Mesh->GetSocketLocation(Bone).Z));
                }
            }
            PinLatchedTorsoMaxZ=FMath::Clamp(MaxZ,FloorZ+16.f,FloorZ+44.f);
            bPinLatchedTorsoZ=true;
        }

        const FVector VictimFwd=FRotator(0.f,PinLockedBodyYaw,0.f).Vector();
        const float PinEyeZ=FMath::Max(FloorZ+46.f,bPinLatchedTorsoZ?(PinLatchedTorsoMaxZ+22.f):(FloorZ+46.f));
        const FVector LyingEye(
            Pawn->GetActorLocation().X-VictimFwd.X*72.f,
            Pawn->GetActorLocation().Y-VictimFwd.Y*72.f,
            PinEyeZ);
        const float FallAlpha=FMath::SmoothStep(0.05f,0.56f,PinElapsed);
        FVector Desired=FMath::Lerp(Base,LyingEye,FallAlpha);

        FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(PlayerKnockdownPinCamStatic),false,Pawn);
        WallQuery.AddIgnoredActor(PinCaptor.Get());
        if(World)
        {
            FHitResult FloorHit;
            if(World->LineTraceSingleByChannel(FloorHit,Desired+FVector(0.f,0.f,30.f),Desired-FVector(0.f,0.f,70.f),ECC_WorldStatic,WallQuery)
                &&FloorHit.ImpactNormal.Z>.3f)
            {
                Desired.Z=FMath::Max(Desired.Z,FloorHit.ImpactPoint.Z+32.f);
            }
            const FVector Pivot=Pawn->GetActorLocation();
            FHitResult WallHit;
            if(World->SweepSingleByChannel(WallHit,Pivot,Desired,FQuat::Identity,ECC_WorldStatic,FCollisionShape::MakeSphere(10.f),WallQuery))
            {
                Desired=WallHit.bStartPenetrating?Pivot:WallHit.Location;
            }
        }

        const FVector SteadyCaptor=ComputeSteadyPinCaptorAimWorld();
        const FVector EyeToBoss=(SteadyCaptor-Desired).GetSafeNormal();
        FRotator FinalRot(PinInitialPitch,PinLockedBodyYaw,0.f);
        if(!EyeToBoss.IsNearlyZero())
        {
            FRotator LookAtBoss=EyeToBoss.Rotation();
            LookAtBoss.Pitch=FMath::Clamp(FRotator::NormalizeAxis(LookAtBoss.Pitch),-35.f,70.f);
            LookAtBoss.Roll=0.f;
            const float LockAlpha=FMath::SmoothStep(0.05f,0.38f,PinElapsed);
            FinalRot=FQuat::Slerp(FinalRot.Quaternion(),LookAtBoss.Quaternion(),LockAlpha).Rotator();
            FinalRot.Roll=0.f;
        }

        CameraBaseRelative=Camera.GetRelativeLocation();bCameraApplied=true;
        Camera.SetWorldLocation(Desired);
        Camera.SetWorldRotation(FinalRot);
        LastPinnedCameraRot=FinalRot;
        bHasPinnedCameraBlend=true;
        LastEye=Desired;
        return;
    }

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
    FCollisionQueryParams Query(SCENE_QUERY_STAT(PlayerKnockdownCamera),false,Pawn);
    if(PinCaptor.IsValid())Query.AddIgnoredActor(PinCaptor.Get());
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

    FRotator FinalRot(S.Pitch,View.Yaw+S.YawAdd,View.Roll+S.Roll);
    if(bHasPinnedCameraBlend&&World)
    {
        // Smooth 0.40s handoff from pinned Boss lock into the native stand-up camera pitch (zero 1-frame snap!).
        const float PostPinElapsed=float(World->GetTimeSeconds()-PinEndedLocalAt);
        if(PostPinElapsed>=0.f&&PostPinElapsed<0.40f)
        {
            const float KeepAlpha=1.f-FMath::SmoothStep(0.f,0.40f,PostPinElapsed);
            FinalRot=FQuat::Slerp(FinalRot.Quaternion(),LastPinnedCameraRot.Quaternion(),KeepAlpha).Rotator();
        }
        else
        {
            bHasPinnedCameraBlend=false;
        }
    }
    Camera.SetWorldRotation(FinalRot);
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
        // Only first-person presentation: owner-only primitives somewhere below this child (plus the mirror container).
        bool bViewmodel=(Child==Pawn->ViewmodelMirror.Get());
        if(!bViewmodel)
        {
            if(const auto* RootPrim=Cast<UPrimitiveComponent>(Child);RootPrim&&RootPrim->bOnlyOwnerSee)bViewmodel=true;
            else
            {
                TArray<USceneComponent*> Subtree;Child->GetChildrenComponents(true,Subtree);
                for(const USceneComponent* Node:Subtree)
                    if(const auto* SubPrim=Cast<UPrimitiveComponent>(Node);SubPrim&&SubPrim->bOnlyOwnerSee){bViewmodel=true;break;}
            }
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
