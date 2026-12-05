#include "FPSFireTornadoComponent.h"
#include "FireTornadoPath.h"
#include "FPSFireTornado.h"
#include "FPSFireballComponent.h"
#include "NetCastUtils.h"
#include "PlayerSkillPreparation.h"
#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "../Building/VoxelBuildComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Weapons/RuneSwordComponent.h"
#include "../Weapons/Staff/StaffCastMotion.h"
#include "../Weapons/Staff/StaffChargeFlow.h"
#include "../Weapons/Staff/StaffWeaponComponent.h"
#include "Camera/CameraComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"

UFPSFireTornadoComponent::UFPSFireTornadoComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void UFPSFireTornadoComponent::BeginPlay()
{
    Super::BeginPlay();
    AddTickPrerequisiteActor(GetOwner());
    if (auto* Sword = GetOwner()->FindComponentByClass<URuneSwordComponent>()) AddTickPrerequisiteComponent(Sword);

    const TCHAR* const* Paths = AFPSFireTornado::AssetPaths();
    TArray<FSoftObjectPath> Requests;
    for (int32 I = 0; I < AFPSFireTornado::AssetCount; ++I) Requests.Emplace(Paths[I]);
    PlayerSkillAssets::Defer(GetOwner(), TEXT("fireTornado"), FSimpleDelegate::CreateWeakLambda(this, [this, Requests]()
    {
        Assets.Reset();
        for (const auto& Path : Requests) Assets.Add(Path.ResolveObject());
        bAssetsReady = AFPSFireTornado::HasBasicAssets(Assets) && Assets.IsValidIndex(4) && Assets[0] && Assets[4];
    }), Requests);
}

UColdSteelStatusModel* UFPSFireTornadoComponent::Model() const { return NetCast::LocalModel(*this); }
UFPSFireballComponent* UFPSFireTornadoComponent::Hands() const { return GetOwner()->FindComponentByClass<UFPSFireballComponent>(); }

bool UFPSFireTornadoComponent::InputAvailable(bool bContinuing) const
{
    const auto* P = Cast<AFPSGAMECharacter>(GetOwner());
    const auto* PC = P ? Cast<APlayerController>(P->GetController()) : nullptr;
    if (!PC || P->IsChoosingAmmo() || (bContinuing ? AFPSGAMEPlayerController::BlocksActionContinuation(PC) :
        (PC->bShowMouseCursor || AFPSGAMEPlayerController::BlocksOngoingActions(PC)))) return false;
    const auto* Builder = PC->FindComponentByClass<UVoxelBuildComponent>();
    return !Builder || !Builder->IsBuilding();
}

void UFPSFireTornadoComponent::Feedback(const FString& Text)
{
    Message = Text;
    MessageUntil = GetWorld() ? GetWorld()->GetTimeSeconds() + 1.6 : 0.0;
}

bool UFPSFireTornadoComponent::IsHandOccupiedNotice() const
{
    const auto* P = Cast<AFPSGAMECharacter>(GetOwner());
    return P && P->IsSpellHandHeld() && GetWorld() && HandNotice.Active(GetWorld()->GetTimeSeconds());
}
float UFPSFireTornadoComponent::HandNoticeAlpha() const { return GetWorld() ? HandNotice.Alpha(GetWorld()->GetTimeSeconds()) : 0.f; }
float UFPSFireTornadoComponent::HandNoticeRise() const { return GetWorld() ? HandNotice.Rise(GetWorld()->GetTimeSeconds()) : 0.f; }

float UFPSFireTornadoComponent::CooldownFraction() const
{
    const auto* M = Model();
    return M && !bCommitted ? FMath::Clamp(M->FireTornadoCooldown() / FMath::Max(.1f, M->FireTornadoCooldownDuration()), 0.f, 1.f) : 0.f;
}

FString UFPSFireTornadoComponent::StatusText() const
{
    if (IsHandOccupiedNotice()) return TEXT("左手占用");
    if (GetWorld() && GetWorld()->GetTimeSeconds() < MessageUntil) return Message;
    if (bCommitted)
    {
        if (!bGathered) return TEXT("凝聚");
        if (bReleaseRequested) return TEXT("释放");
        if (bAimPreview) return bPreviewValid ? (bPreviewBlocked ? TEXT("遇障驻留") : TEXT("瞄准路径")) : PreviewFailure;
        return TEXT("释放");
    }
    if (bQueued) return TEXT("等待施法");
    if (const auto* M = Model(); M && M->FireTornadoCooldown() > 0.f)
        return FString::Printf(TEXT("%.1f"), M->FireTornadoCooldown());
    return TEXT("");
}

bool UFPSFireTornadoComponent::Allowed(const FFireTornadoCast& Spell, FString& Failure) const
{
    const auto* M = Model();
    if (!M) return false;
    if (Spell.bRequiresStaff && !M->HasEquippedStaff()) { Failure = TEXT("需要法杖"); return false; }
    if (M->FireTornadoCooldown() > 0.f) { Failure = TEXT("冷却"); return false; }
    if (!M->CanSpendMana(Spell.ManaCost)) { Failure = TEXT("缺蓝"); return false; }
    if (!bAssetsReady) { Failure = Assets.Num() == AFPSFireTornado::AssetCount ? TEXT("火龙卷素材不可用") : TEXT("火龙卷素材加载中"); return false; }
    if (GetWorld()->GetNetMode() == NM_Client && !NetCast::StateFor(Cast<APawn>(GetOwner())))
    { Failure = TEXT("等待联机角色就绪"); return false; }
    if (ActiveTornadoes.Num() >= FMath::Max(1, Spell.MaxActive)) { Failure = TEXT("火龙卷数量上限"); return false; }
    return true;
}

void UFPSFireTornadoComponent::Trigger()
{
    if (bNetAwaitingRelease || bNetAwaitingCancel) return;
    if (UBoundCongregateCaptureComponent::IsCaptured(GetOwner())) return;
    auto* P = Cast<AFPSGAMECharacter>(GetOwner());
    auto* M = Model();
    if (!P || !M || !P->IsLocallyControlled() || !InputAvailable()) return;
    if (const auto* Health = P->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead()) return;
    if (M->FireTornadoDefinition().FireTornado.bRequiresStaff && !M->HasEquippedStaff())
    { CancelPending(); Feedback(TEXT("需要法杖")); return; }
    if (const auto* H = Hands(); H && H->HasOtherPreparedSpell(this))
    { bQueued = false; Feedback(TEXT("先释放已积蓄魔法")); return; }
    if (P->IsSpellHandHeld()) { bQueued = false; HandNotice.Show(GetWorld()->GetTimeSeconds()); return; }

    if (bCommitted)
    {
        if (bReleaseRequested) return;
        FString Failure;
        if (!FireTornadoPath::ResolveLaunchFrame(P, CastSnapshot.Radius, LockedOrigin, LockedForward, Failure))
        { Feedback(Failure); return; }
        bReleaseRequested = true;
        SetAimPreview(false);
        ServiceQueue();
        return;
    }

    FString Failure;
    if (!Allowed(M->FireTornadoStats(), Failure)) { Feedback(Failure); return; }
    if (auto* Sword = P->FindComponentByClass<URuneSwordComponent>(); Sword && Sword->IsGuarding()) Sword->ReleaseGuard();
    bQueued = true;
    MessageUntil = 0.0;
    ServiceQueue();
}

void UFPSFireTornadoComponent::ServiceQueue()
{
    if (bNetAwaitingRelease || bNetAwaitingCancel) return;
    if (!bQueued && !bReleaseRequested) return;
    auto* P = Cast<AFPSGAMECharacter>(GetOwner());
    auto* M = Model();
    auto* H = Hands();
    if (!P || !M || !H) return;
    if ((bCommitted ? CastSnapshot.bRequiresStaff : M->FireTornadoDefinition().FireTornado.bRequiresStaff) && !M->HasEquippedStaff())
    { CancelPending(); Feedback(TEXT("需要法杖")); return; }
    if (H->HasOtherPreparedSpell(this)) { bQueued = bReleaseRequested = false; Feedback(TEXT("先释放已积蓄魔法")); return; }
    if (!InputAvailable()) { SuspendPreview(); return; }
    if (P->IsSpellHandHeld()) { bQueued = bReleaseRequested = false; HandNotice.Show(GetWorld()->GetTimeSeconds()); return; }
    if (H->BlocksNewLeftHandAction() || P->IsSpellHandBusy()) return;

    if (bQueued)
    {
        const auto Spell = M->FireTornadoStats();
        FString Failure;
        if (!Allowed(Spell, Failure)) { bQueued = false; Feedback(Failure); return; }
        if (!H->TryBeginSpellGesture(this, false, Spell.CastSpeed, FSimpleDelegate::CreateUObject(this, &ThisClass::Gathered))) return;
        bQueued = false;
        const float Before = M->Snapshot().Mana;
        if (!M->BeginFireTornadoCast(Spell)) { H->CancelSpellGesture(this); return; }
        CastSnapshot = Spell;
        bCommitted = true;
        bGathered = bReleaseRequested = false;
        bStaffGather = H->IsStaffCasting();
        PaidMana = FMath::Max(0.f, Before - M->Snapshot().Mana);
        PreparedAge = PreviewAge = 0.f;

        if (auto* GatherSys = Cast<UNiagaraSystem>(Assets[0]))
        {
            GatherFX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(), GatherSys, GatherOrigin(),
                FRotator::ZeroRotator, FVector(1.f), false, false);
            if (GatherFX)
            {
                GatherFX->AddTickPrerequisiteComponent(this);
                GatherFX->SetTickBehavior(ENiagaraTickBehavior::UsePrereqs);
                GatherFX->SetCastShadow(false);
                UpdateGatherVortex();
                GatherFX->Activate(true);
            }
        }
        MessageUntil = 0.0;
        if (auto* Status = P->FindComponentByClass<UCombatStatusFormula>()) Status->ConsumeChainSpell();
        if (GetWorld()->GetNetMode() == NM_Client)
        {
            bNetPaid = true;
            bNetPrepared = false;
            NetCast::Send(P, TEXT("fireTornado"), 0);
        }
        return;
    }

    if (bReleaseRequested && bCommitted && bGathered && !H->IsSpellGesture(this) &&
        (GetWorld()->GetNetMode() != NM_Client || bNetPrepared))
    {
        H->TryBeginSpellGesture(this, true, CastSnapshot.CastSpeed, FSimpleDelegate::CreateUObject(this, &ThisClass::ReleaseAtContact));
    }
}

void UFPSFireTornadoComponent::Gathered()
{
    if (bCommitted) { bGathered = true; PreparedAge = 0.f; }
}

void UFPSFireTornadoComponent::ReleaseAtContact()
{
    if (!bCommitted || !bGathered || !bReleaseRequested || bNetAwaitingRelease) return;
    auto* P = Cast<APawn>(GetOwner());
    auto* M = Model();
    if (M && CastSnapshot.bRequiresStaff && !M->HasEquippedStaff())
    { CancelPending(); Feedback(TEXT("需要法杖")); return; }
    if (!P || !M || !InputAvailable(true))
    { bReleaseRequested = false; Feedback(TEXT("当前无法施法")); return; }

    FString Failure;
    if (!FireTornadoPath::ValidateLaunchFrame(P, CastSnapshot.Radius, LockedOrigin, LockedForward, Failure))
    { bReleaseRequested = false; Feedback(Failure); return; }

    if (GetWorld()->GetNetMode() == NM_Client)
    {
        bNetAwaitingRelease = true;
        NetWaitSince = GetWorld()->GetTimeSeconds();
        SetAimPreview(false);
        if (GatherFX) GatherFX->SetVisibility(false);
        NetCast::Send(P, TEXT("fireTornado"), 1, LockedOrigin, FVector::UpVector, 0, nullptr, 0.f, LockedForward);
        return;
    }

    ActiveTornadoes.RemoveAll([](const auto& T) { return !T.IsValid(); });
    if (ActiveTornadoes.Num() >= FMath::Max(1, CastSnapshot.MaxActive))
    { bReleaseRequested = false; Feedback(TEXT("火龙卷数量上限")); return; }

    FActorSpawnParameters Params;
    Params.Owner = P;
    Params.Instigator = P;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Tornado = GetWorld()->SpawnActor<AFPSFireTornado>(LockedOrigin, FRotator::ZeroRotator, Params);
    if (!Tornado || !Tornado->InitializeTornado(P, CastSnapshot, LockedOrigin, LockedForward, Assets) || !M->CommitFireTornadoRelease())
    {
        if (Tornado) Tornado->Destroy();
        CancelPending();
        Feedback(TEXT("火龙卷释放失败"));
        return;
    }
    ActiveTornadoes.Add(Tornado);
    Tornado->ActivateTornado();
    CompleteRelease();
}

void UFPSFireTornadoComponent::CompleteRelease()
{
    bCommitted = bGathered = bReleaseRequested = bNetPaid = bNetPrepared = bNetAwaitingRelease = false;
    PaidMana = 0.f;
    PreparedAge = 0.f;
    SetAimPreview(false);
    if (GatherFX) { GatherFX->DestroyComponent(); GatherFX = nullptr; }
    auto* P = Cast<APawn>(GetOwner());
    if (!P) return;
    if (auto* Status = UCombatStatusFormula::GetOrAdd(P))
    {
        if (CastSnapshot.bGrantChain) Status->AddChainSpell();
        if (CastSnapshot.CastHasteStacks > 0) Status->AddHaste(CastSnapshot.CastHasteStacks, CastSnapshot.CastHasteDuration);
    }
}

void UFPSFireTornadoComponent::CancelPending()
{
    bQueued = bAimPreview = bPreviewValid = bPreviewBlocked = bReleaseRequested = bGathered = false;
    if (AimPlane) AimPlane->SetHiddenInGame(true);
    if (GatherFX) { GatherFX->DestroyComponent(); GatherFX = nullptr; }
    if (auto* H = Hands()) H->CancelSpellGesture(this);
    if (bNetAwaitingRelease) return;
    if (bCommitted)
    {
        bCommitted = false;
        if (auto* M = Model()) M->RefundUnreleasedCast(PaidMana, TEXT("fireTornado"));
        if (GetWorld() && GetWorld()->GetNetMode() == NM_Client && bNetPaid)
        {
            bNetAwaitingCancel = true;
            NetWaitSince = GetWorld()->GetTimeSeconds();
            NetCast::Send(GetOwner(), TEXT("fireTornado"), 2);
        }
    }
    bNetPaid = bNetPrepared = false;
    PaidMana = 0.f;
    PreparedAge = 0.f;
}

bool UFPSFireTornadoComponent::NetCommitTornado(APawn* Caster, const FColdSteelNetCastRequest& Req, UColdSteelStatusModel* Shadow, const FFireTornadoCast& Spell)
{
    ActiveTornadoes.RemoveAll([](const auto& T) { return !T.IsValid(); });
    if (!Caster || !Caster->HasAuthority() || !Shadow || !bAssetsReady ||
        ActiveTornadoes.Num() >= FMath::Max(1, Spell.MaxActive) ||
        (Spell.bRequiresStaff && !Shadow->HasEquippedStaff())) return false;

    FVector SpawnOrigin = Req.AimPoint;
    FVector SpawnFwd = Req.AimAxis;
    FString Failure;
    if (!FireTornadoPath::ValidateLaunchFrame(Caster, Spell.Radius, SpawnOrigin, SpawnFwd, Failure)) return false;

    FActorSpawnParameters Params;
    Params.Owner = Caster;
    Params.Instigator = Caster;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Tornado = GetWorld()->SpawnActor<AFPSFireTornado>(SpawnOrigin, FRotator::ZeroRotator, Params);
    if (!Tornado || !Tornado->InitializeTornado(Caster, Spell, SpawnOrigin, SpawnFwd, Assets) ||
        (!UnknownSpell::IsCaster(Caster) && !Shadow->CommitFireTornadoRelease()))
    {
        if (Tornado) Tornado->Destroy();
        return false;
    }
    ActiveTornadoes.Add(Tornado);
    Tornado->ActivateTornado();
    if (auto* Status = UCombatStatusFormula::GetOrAdd(Caster))
    {
        if (Spell.bGrantChain) Status->AddChainSpell();
        if (Spell.CastHasteStacks > 0) Status->AddHaste(Spell.CastHasteStacks, Spell.CastHasteDuration);
    }
    return true;
}

void UFPSFireTornadoComponent::NetCastAccepted(uint8 Phase)
{
    if (Phase == 0) { if (bNetPaid && !bNetAwaitingCancel) bNetPrepared = true; return; }
    if (Phase != 1 || !bNetAwaitingRelease) return;
    if (auto* M = Model(); M && M->Snapshot().bFireTornadoReserved) M->CommitFireTornadoRelease();
    CompleteRelease();
}

void UFPSFireTornadoComponent::NetCastRejected(uint8 Phase, uint8 /*Code*/)
{
    if (bNetAwaitingCancel && Phase < 2) return;
    if (!bNetPaid && !bNetAwaitingRelease && !bNetAwaitingCancel) return;
    bNetPaid = bNetAwaitingRelease = bNetAwaitingCancel = false;
    CancelPending();
    Feedback(TEXT("施法失败，已退还消耗"));
}

void UFPSFireTornadoComponent::NetCastCancelled(uint8 /*Phase*/)
{
    bNetAwaitingCancel = false;
}

void UFPSFireTornadoComponent::InterruptPending(bool bCancelVortex)
{
    if (bCancelVortex || (bCommitted && !bGathered)) CancelPending();
    else SuspendPreview();
}

void UFPSFireTornadoComponent::SuspendPreview()
{
    if (bNetAwaitingRelease) { SetAimPreview(false); return; }
    bQueued = bReleaseRequested = false;
    SetAimPreview(false);
    if (bCommitted && !bGathered) { CancelPending(); return; }
    if (auto* H = Hands(); H && H->IsSpellGesture(this)) H->CancelSpellGesture(this);
}

void UFPSFireTornadoComponent::SetAimPreview(bool bActive)
{
    if (bActive && (!IsPrepared() || !InputAvailable())) return;
    bAimPreview = bActive;
    if (!bActive)
    {
        bPreviewValid = false;
        bPreviewBlocked = false;
        if (AimPlane) AimPlane->SetHiddenInGame(true);
        return;
    }
    MessageUntil = 0.0;
    PreviewAge = 0.f;
    RefreshPreview();
}

void UFPSFireTornadoComponent::RefreshPreview()
{
    if (!bAimPreview || !IsPrepared()) return;
    auto* P = Cast<APawn>(GetOwner());
    PreviewFailure.Reset();
    bPreviewValid = FireTornadoPath::ResolveLaunchFrame(P, CastSnapshot.Radius, LockedOrigin, LockedForward, PreviewFailure);
    if (!bPreviewValid)
    {
        bPreviewBlocked = false;
        if (AimPlane) AimPlane->SetHiddenInGame(true);
        return;
    }

    // Re-sample exact obstacle-clipped player-plane corridor reach at ~10 Hz (and immediately on first frame).
    if (PreviewAge <= 0.f || PreviewAge >= 0.10f)
    {
        PreviewLength = FireTornadoPath::MeasureCorridorLength(GetWorld(), P, LockedOrigin, LockedForward,
            CastSnapshot.Distance, CastSnapshot.Radius, &bPreviewBlocked);
        PreviewAge = UE_SMALL_NUMBER;
    }

    const float DisplayLength = FMath::Max(0.f, PreviewLength);
    const FVector Right = FVector::CrossProduct(FVector::UpVector, LockedForward).GetSafeNormal();

    if (!AimPlane && Assets.IsValidIndex(4) && GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
    {
        auto* Mat = Cast<UMaterialInterface>(Assets[4]);
        auto* PlaneMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
        if (Mat && PlaneMesh)
        {
            AimPlane = NewObject<UStaticMeshComponent>(GetOwner(), TEXT("FireTornadoAimCorridor"));
            GetOwner()->AddInstanceComponent(AimPlane);
            AimPlane->SetStaticMesh(PlaneMesh);
            AimPlane->SetMaterial(0, Mat);
            AimPlane->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            AimPlane->SetGenerateOverlapEvents(false);
            AimPlane->SetCastShadow(false);
            AimPlane->SetCanEverAffectNavigation(false);
            AimPlane->SetReceivesDecals(false);
            AimPlane->bVisibleInRayTracing = false;
            AimPlane->SetOnlyOwnerSee(true);
            AimPlane->SetTranslucentSortPriority(10);
            AimPlane->RegisterComponent();
            AimMID = AimPlane->CreateDynamicMaterialInstance(0, Mat);
        }
    }
    if (!AimPlane) return;

    // Anchor floating player-plane corridor 8 cm above caster feet plane so it renders clearly on castle walls and over open drops.
    const FVector Mid = LockedOrigin + LockedForward * (DisplayLength * 0.5f) + FVector(0.f, 0.f, 8.f);
    AimPlane->SetWorldLocation(Mid);
    AimPlane->SetWorldRotation(FRotationMatrix::MakeFromXZ(LockedForward, FVector::UpVector).Rotator());
    const float PlaneLengthCM = DisplayLength + CastSnapshot.Radius * 2.f + 80.f;
    const float PlaneWidthCM = CastSnapshot.Radius * 2.f + 80.f;
    AimPlane->SetWorldScale3D(FVector(PlaneLengthCM / 100.f, PlaneWidthCM / 100.f, 1.f));
    AimPlane->SetHiddenInGame(false);
    if (AimMID)
    {
        AimMID->SetVectorParameterValue(TEXT("StartPos"), FLinearColor(LockedOrigin));
        AimMID->SetVectorParameterValue(TEXT("ForwardDir"), FLinearColor(LockedForward));
        AimMID->SetVectorParameterValue(TEXT("RightDir"), FLinearColor(Right));
        AimMID->SetScalarParameterValue(TEXT("Length"), DisplayLength);
        AimMID->SetScalarParameterValue(TEXT("HalfWidth"), CastSnapshot.Radius);
        AimMID->SetScalarParameterValue(TEXT("BlockedStop"), bPreviewBlocked ? 1.f : 0.f);
        AimMID->SetScalarParameterValue(TEXT("Fade"), 1.f);
    }
}

void UFPSFireTornadoComponent::ReleaseAimPreview()
{
    if (!bAimPreview || !IsPrepared()) return;
    const bool Valid = bPreviewValid;
    const FString Failure = PreviewFailure;
    SetAimPreview(false);
    if (!Valid) { Feedback(Failure); return; }
    bReleaseRequested = true;
    ServiceQueue();
}

FVector UFPSFireTornadoComponent::GatherOrigin() const
{
    const auto* Camera = GetOwner()->FindComponentByClass<UCameraComponent>();
    const auto* H = Hands();
    if (!Camera) return GetOwner()->GetActorLocation();
    if (bStaffGather)
    {
        const auto* Staff = GetOwner()->FindComponentByClass<UStaffWeaponComponent>();
        FVector Focus = StaffCastMotion::Focus(Staff && Staff->IsEquipped() ?
            StaffChargeFlow::Settled(*Staff) : StaffCastMotion::Raised());
        if (!bGathered && H && H->IsSpellGesture(this) && H->IsStaffCasting())
            if (Staff && Staff->IsEquipped())
                Focus = StaffCastMotion::Focus(H->SampleStaffMotion(Staff->CarryPoseInCamera()));
        return Camera->GetComponentTransform().TransformPosition(Focus);
    }
    return H ? H->HeldOrbPosition() : Camera->GetComponentLocation() + Camera->GetForwardVector() * 70.f;
}

void UFPSFireTornadoComponent::UpdateGatherVortex()
{
    if (!GatherFX) return;
    const auto* H = Hands();
    const float Progress = !bGathered && H && H->IsSpellGesture(this) ? H->HandPhaseFraction() : 1.f;
    const float Scale = 0.25f + 0.75f * FMath::Sqrt(FMath::Clamp(Progress, 0.f, 1.f));
    GatherFX->SetWorldLocation(GatherOrigin());
    GatherFX->SetVariableFloat(TEXT("User.Scale"), Scale);
    GatherFX->SetVariableFloat(TEXT("User.Strength"), 0.22f + 0.78f * Progress);
}

void UFPSFireTornadoComponent::ClearTornadoes()
{
    for (auto& T : ActiveTornadoes) if (T.IsValid()) T->Destroy();
    ActiveTornadoes.Reset();
}

void UFPSFireTornadoComponent::FinishTornadoesForRemoval()
{
    if (!GetOwner()->HasAuthority()) return;
    for (auto& T : ActiveTornadoes) if (T.IsValid()) T->FinishForRemoval();
    ActiveTornadoes.Reset();
}

void UFPSFireTornadoComponent::TickComponent(float Delta, ELevelTick Type, FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta, Type, Tick);
    ActiveTornadoes.RemoveAll([](const auto& T) { return !T.IsValid(); });

    // Safety guard: unlock stuck multiplayer release/cancel wait after 3.5 s.
    if ((bNetAwaitingRelease || bNetAwaitingCancel) && GetWorld() && GetWorld()->GetTimeSeconds() - NetWaitSince > 3.5)
    {
        const bool bWasRelease = bNetAwaitingRelease;
        bNetAwaitingRelease = bNetAwaitingCancel = false;
        if (bWasRelease) { CancelPending(); Feedback(TEXT("施法超时，已退还消耗")); }
    }

    const auto* Health = GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();
    if (Health && Health->IsDead()) { CancelPending(); return; }
    if ((bQueued || bCommitted) && !bNetAwaitingRelease)
        if (const auto* M = Model(); M && (bCommitted ? CastSnapshot.bRequiresStaff : M->FireTornadoDefinition().FireTornado.bRequiresStaff) && !M->HasEquippedStaff())
        { CancelPending(); Feedback(TEXT("需要法杖")); return; }

    if (!InputAvailable(true)) SuspendPreview();
    else if (InputAvailable()) ServiceQueue();
    else { bQueued = false; SetAimPreview(false); }

    if (bCommitted && !bNetAwaitingRelease)
    {
        UpdateGatherVortex();
        if (bGathered)
        {
            PreparedAge += Delta;
            if (PreparedAge >= FMath::Max(1.f, CastSnapshot.HoverDuration))
            {
                CancelPending();
                Feedback(TEXT("凝聚到期"));
                return;
            }
        }
        if (bAimPreview)
        {
            PreviewAge += Delta;
            RefreshPreview();
        }
    }
}

void UFPSFireTornadoComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    FinishTornadoesForRemoval();
    if (bNetAwaitingRelease)
    {
        if (auto* M = Model(); M && M->Snapshot().bFireTornadoReserved) M->CommitFireTornadoRelease();
        bCommitted = bNetPaid = bNetAwaitingRelease = false;
    }
    CancelPending();
    if (AimPlane) { AimPlane->DestroyComponent(); AimPlane = nullptr; AimMID = nullptr; }
    Assets.Reset();
    Super::EndPlay(Reason);
}
