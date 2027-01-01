#include "FPSSanctuaryDomainComponent.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "FPSFireballComponent.h"
#include "PlayerSkillPreparation.h"
#include "NetCastUtils.h"
#include "HolyLightTargets.h"
#include "MagicOcclusion.h"
#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/StatusEffectsComponent.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "../Dungeons/WardBreakableGlass.h"
#include "../Weapons/RuneSwordComponent.h"
#include "../Weapons/StarMarrowSpell.h"
#include "Components/CapsuleComponent.h"
#include "Components/DecalComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SplineComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"
#include "UObject/StrongObjectPtr.h"

namespace
{
using namespace UE::Geometry;
constexpr float SanctuaryFadeInSeconds = .35f;
constexpr float SanctuaryFadeOutSeconds = .85f;
constexpr float SanctuaryGroundDecalHalfHeightCM = 260.f;

struct FSanctuaryVisualRig
{
    // Strong refs keep dedicated /Game/Skills/SanctuaryDomain/ assets GC-safe while active (zero UCLASS layout change).
    TStrongObjectPtr<UMaterialInterface> FloatingHaloMat;
    TStrongObjectPtr<UMaterialInterface> ShockwaveMat;
    TStrongObjectPtr<UMaterialInterface> FinaleBeamMat;
    TStrongObjectPtr<UNiagaraSystem> PulseBurstSys;

    TWeakObjectPtr<UDecalComponent> GroundCircleDecal;
    TWeakObjectPtr<UMaterialInstanceDynamic> GroundCircleMID;
    TWeakObjectPtr<UDynamicMeshComponent> UpperHaloMesh;
    TWeakObjectPtr<UMaterialInstanceDynamic> UpperHaloMID;
    TWeakObjectPtr<UPointLightComponent> GroundBounceLight;
    TWeakObjectPtr<UNiagaraComponent> PulseBurstComp;

    // Ground trace throttle cache for non-anchored moving domains (avoids 120 Hz redundant LineTraces while idle)
    bool bHasCachedGround = false;
    double LastGroundSampleAt = -1000.0;
    FVector LastSampledOwnerPos = FVector::ZeroVector;
    FVector LastSampledGroundPos = FVector::ZeroVector;

    void DestroyTransientComponents()
    {
        auto KillWeak = [](auto& WeakPtr)
        {
            if (auto* Comp = WeakPtr.Get()) Comp->DestroyComponent();
            WeakPtr.Reset();
        };
        KillWeak(PulseBurstComp);
        KillWeak(GroundBounceLight);
        KillWeak(UpperHaloMesh);
        KillWeak(GroundCircleDecal);
        GroundCircleMID.Reset();
        UpperHaloMID.Reset();
        bHasCachedGround = false;
        LastGroundSampleAt = -1000.0;
    }
};

TMap<TWeakObjectPtr<const UFPSSanctuaryDomainComponent>, FSanctuaryVisualRig>& VisualRigs()
{
    static TMap<TWeakObjectPtr<const UFPSSanctuaryDomainComponent>, FSanctuaryVisualRig> Map;
    return Map;
}

void PruneStaleVisualRigs()
{
    auto& Map = VisualRigs();
    for (auto It = Map.CreateIterator(); It; ++It)
    {
        if (!It.Key().IsValid()) It.RemoveCurrent();
    }
}

FSanctuaryVisualRig& GetOrAddVisualRig(const UFPSSanctuaryDomainComponent* Comp)
{
    PruneStaleVisualRigs();
    return VisualRigs().FindOrAdd(Comp);
}

FSanctuaryVisualRig* FindVisualRig(const UFPSSanctuaryDomainComponent* Comp)
{
    return VisualRigs().Find(Comp);
}

void RemoveVisualRig(const UFPSSanctuaryDomainComponent* Comp)
{
    auto& Map = VisualRigs();
    if (auto* Rig = Map.Find(Comp))
    {
        Rig->DestroyTransientComponents();
        Map.Remove(Comp);
    }
    PruneStaleVisualRigs();
}

void AddMeshVertex(FDynamicMesh3& Mesh, const FVector3d& Pos, const FVector3f& Normal, const FVector2f& UV)
{
    Mesh.AppendVertex(Pos);
    Mesh.Attributes()->PrimaryNormals()->AppendElement(Normal);
    Mesh.Attributes()->PrimaryUV()->AppendElement(UV);
}

void AddMeshTri(FDynamicMesh3& Mesh, int32 A, int32 B, int32 C)
{
    const int32 Id = Mesh.AppendTriangle(A, B, C);
    Mesh.Attributes()->PrimaryNormals()->SetTriangle(Id, FIndex3i(A, B, C));
    Mesh.Attributes()->PrimaryUV()->SetTriangle(Id, FIndex3i(A, B, C));
}

FDynamicMesh3 BuildHorizontalQuad(float Radius, float Z)
{
    FDynamicMesh3 Mesh;
    Mesh.EnableAttributes();
    AddMeshVertex(Mesh, { -Radius, -Radius, Z }, { 0, 0, 1 }, { 0, 0 });
    AddMeshVertex(Mesh, {  Radius, -Radius, Z }, { 0, 0, 1 }, { 1, 0 });
    AddMeshVertex(Mesh, {  Radius,  Radius, Z }, { 0, 0, 1 }, { 1, 1 });
    AddMeshVertex(Mesh, { -Radius,  Radius, Z }, { 0, 0, 1 }, { 0, 1 });
    AddMeshTri(Mesh, 0, 1, 2);
    AddMeshTri(Mesh, 0, 2, 3);
    return Mesh;
}

FDynamicMesh3 BuildCylinderShell(float BottomR, float TopR, float Height, int32 Sides)
{
    FDynamicMesh3 Mesh;
    Mesh.EnableAttributes();
    for (int32 Row = 0; Row <= 1; ++Row)
    {
        const float R = Row ? TopR : BottomR;
        for (int32 I = 0; I <= Sides; ++I)
        {
            const float U = float(I) / float(Sides);
            const float A = U * 2.f * PI;
            const FVector3f N(FMath::Cos(A), FMath::Sin(A), 0.f);
            AddMeshVertex(Mesh, FVector3d(N.X * R, N.Y * R, Row * Height), N, FVector2f(U, float(Row)));
        }
    }
    for (int32 I = 0; I < Sides; ++I)
    {
        AddMeshTri(Mesh, I, I + 1, I + Sides + 2);
        AddMeshTri(Mesh, I, I + Sides + 2, I + Sides + 1);
    }
    return Mesh;
}
}

UFPSSanctuaryDomainComponent::UFPSSanctuaryDomainComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    SetIsReplicatedByDefault(true);
}

UColdSteelStatusModel* UFPSSanctuaryDomainComponent::Model() const
{
    return NetCast::LocalModel(*this);
}

UFPSFireballComponent* UFPSSanctuaryDomainComponent::Hands() const
{
    return GetOwner() ? GetOwner()->FindComponentByClass<UFPSFireballComponent>() : nullptr;
}

double UFPSSanctuaryDomainComponent::Clock() const
{
    if (const UWorld* W = GetWorld())
        return W->GetGameState() ? W->GetGameState()->GetServerWorldTimeSeconds() : W->GetTimeSeconds();
    return 0.0;
}

const FSanctuaryDomainState& UFPSSanctuaryDomainComponent::View() const
{
    return bAwaiting ? Prediction : State;
}

float UFPSSanctuaryDomainComponent::Remaining() const
{
    const auto& S = View();
    return S.bActive ? float(FMath::Max(0.0, S.StartedAt + double(S.Cast.Duration) - Clock())) : 0.f;
}

FVector UFPSSanctuaryDomainComponent::DomainOrigin() const
{
    const auto& S = View();
    if (S.bActive && S.Cast.bAnchoredInWorld)
        return S.AnchorLocation;
    return GetOwner() ? GetOwner()->GetActorLocation() : FVector::ZeroVector;
}

float UFPSSanctuaryDomainComponent::DamageTakenMultiplier() const
{
    if (Remaining() <= 0.f) return 1.f;
    const auto& S = View();
    if (S.Cast.CasterDamageReduction <= 0.f) return 1.f;
    if (const auto* Status = GetOwner()->FindComponentByClass<UCombatStatusFormula>(); Status && Status->IsImmune()) return 1.f;
    return FMath::Clamp(1.f - S.Cast.CasterDamageReduction, .35f, 1.f);
}

float UFPSSanctuaryDomainComponent::MoveSpeedMultiplier() const
{
    if (Remaining() <= 0.f) return 1.f;
    const auto& S = View();
    if (!S.Cast.bRadiantCitadelCore || S.Cast.AllyMoveSpeedBonus <= 0.f) return 1.f;
    if (const auto* Status = GetOwner()->FindComponentByClass<UCombatStatusFormula>(); Status && Status->IsImmune()) return 1.f;
    if (S.Cast.bAnchoredInWorld && GetOwner())
    {
        if (FVector::DistSquared2D(GetOwner()->GetActorLocation(), S.AnchorLocation) > FMath::Square(S.Cast.RadiusCM))
            return 1.f;
    }
    return 1.f + S.Cast.AllyMoveSpeedBonus;
}

void UFPSSanctuaryDomainComponent::Feedback(const TCHAR* Text)
{
    Message = Text;
    MessageUntil = Clock() + 2.0;
}

bool UFPSSanctuaryDomainComponent::IsHandOccupiedNotice() const
{
    const auto* P = Cast<AFPSGAMECharacter>(GetOwner());
    return P && P->IsSpellHandHeld() && GetWorld() && HandNotice.Active(GetWorld()->GetTimeSeconds());
}

float UFPSSanctuaryDomainComponent::HandNoticeAlpha() const
{
    return GetWorld() ? HandNotice.Alpha(GetWorld()->GetTimeSeconds()) : 0.f;
}

float UFPSSanctuaryDomainComponent::HandNoticeRise() const
{
    return GetWorld() ? HandNotice.Rise(GetWorld()->GetTimeSeconds()) : 0.f;
}

FString UFPSSanctuaryDomainComponent::StatusText() const
{
    if (IsHandOccupiedNotice()) return TEXT("左手占用");
    if (Clock() < MessageUntil) return Message;
    if (bQueued) return TEXT("等待施法");
    if (bCommitted) return TEXT("展开圣域");
    if (Remaining() > 0.f) return FString::Printf(TEXT("圣域 %.1fs"), Remaining());
    if (const auto* M = Model(); M && M->SanctuaryDomainCooldown() > 0.f)
        return FString::Printf(TEXT("%.1f"), M->SanctuaryDomainCooldown());
    return FString();
}

float UFPSSanctuaryDomainComponent::CooldownFraction() const
{
    const auto* M = Model();
    return M ? FMath::Clamp(M->SanctuaryDomainCooldown() / FMath::Max(.1f, M->SanctuaryDomainCooldownDuration()), 0.f, 1.f) : 0.f;
}

void UFPSSanctuaryDomainComponent::BeginPlay()
{
    Super::BeginPlay();
    AddTickPrerequisiteActor(GetOwner());
    if (GetNetMode() == NM_DedicatedServer) return;
    PlayerSkillAssets::Defer(GetOwner(), TEXT("sanctuaryDomain"), FSimpleDelegate::CreateWeakLambda(this, [this]()
    {
        PoolMaterial = PlayerSkillAssets::Resolve<UMaterialInterface>(SanctuaryDomainAssets::MagicCircleDecal);
        BeamMaterial = PlayerSkillAssets::Resolve<UMaterialInterface>(SanctuaryDomainAssets::LightCurtain);
        MoteSystem = PlayerSkillAssets::Resolve<UNiagaraSystem>(SanctuaryDomainAssets::AmbientMotes);
        CastSound = PlayerSkillAssets::Resolve<USoundBase>(SanctuaryDomainAssets::CastSound);
        auto& Rig = GetOrAddVisualRig(this);
        Rig.FloatingHaloMat.Reset(PlayerSkillAssets::Resolve<UMaterialInterface>(SanctuaryDomainAssets::FloatingHalo));
        Rig.ShockwaveMat.Reset(PlayerSkillAssets::Resolve<UMaterialInterface>(SanctuaryDomainAssets::Shockwave));
        Rig.FinaleBeamMat.Reset(PlayerSkillAssets::Resolve<UMaterialInterface>(SanctuaryDomainAssets::FinaleBeam));
        Rig.PulseBurstSys.Reset(PlayerSkillAssets::Resolve<UNiagaraSystem>(SanctuaryDomainAssets::PulseBurst));
        if (Remaining() > 0.f && !bVisualBuilt)
            BuildVisuals(View().Cast, SampleGroundOrigin(DomainOrigin()));
    }));
}

void UFPSSanctuaryDomainComponent::Trigger()
{
    if (UBoundCongregateCaptureComponent::IsCaptured(GetOwner()) || UPlayerKnockdownComponent::IsKnockedDown(GetOwner())) return;
    auto* P = Cast<AFPSGAMECharacter>(GetOwner());
    auto* M = Model();
    if (!P || !M || !P->IsLocallyControlled() || bCommitted) return;
    if (const auto* Health = P->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead()) return;
    if (P->IsSpellHandHeld()) { HandNotice.Show(GetWorld()->GetTimeSeconds()); bQueued = false; return; }
    if (const auto* H = Hands(); H && H->HasOtherPreparedSpell(this)) { bQueued = false; Feedback(TEXT("先释放已积蓄魔法")); return; }
    if (M->SanctuaryDomainCooldown() > 0.f) { Feedback(TEXT("冷却")); return; }
    const auto Spell = M->SanctuaryDomainStats();
    if (Spell.bRequiresStaff && !M->HasEquippedStaff()) { Feedback(TEXT("需要法杖")); return; }
    if (!M->CanSpendMana(Spell.ManaCost)) { Feedback(TEXT("缺蓝")); return; }
    if (auto* Sword = P->FindComponentByClass<URuneSwordComponent>(); Sword && Sword->IsGuarding()) Sword->ReleaseGuard();
    bQueued = true;
    MessageUntil = 0.0;
    ServiceQueue();
}

void UFPSSanctuaryDomainComponent::ServiceQueue()
{
    if (!bQueued) return;
    auto* P = Cast<AFPSGAMECharacter>(GetOwner());
    auto* M = Model();
    auto* H = Hands();
    if (!P || !M || !H) return;
    const auto* PC = Cast<APlayerController>(P->GetController());
    if (!PC || PC->bShowMouseCursor || PC->IsLookInputIgnored() || PC->IsMoveInputIgnored() || AFPSGAMEPlayerController::BlocksOngoingActions(PC))
    { bQueued = false; return; }
    if (P->IsSpellHandHeld()) { HandNotice.Show(GetWorld()->GetTimeSeconds()); bQueued = false; return; }
    if (H->HasOtherPreparedSpell(this)) { Feedback(TEXT("先释放已积蓄魔法")); bQueued = false; return; }
    if (P->IsTraversing() || P->IsDodging() || P->IsSpellHandBusy() || H->BlocksNewLeftHandAction()) return;
    if (UBoundCongregateCaptureComponent::IsCaptured(P) || UPlayerKnockdownComponent::IsKnockedDown(P)) { Feedback(TEXT("受控")); bQueued = false; return; }
    Pending = M->SanctuaryDomainStats();
    if (Pending.bRequiresStaff && !M->HasEquippedStaff()) { Feedback(TEXT("需要法杖")); bQueued = false; return; }
    if (M->SanctuaryDomainCooldown() > 0.f || !M->CanSpendMana(Pending.ManaCost))
    { Feedback(M->SanctuaryDomainCooldown() > 0.f ? TEXT("冷却") : TEXT("缺蓝")); bQueued = false; return; }
    if (!H->TryBeginSpellGesture(this, true, Pending.CastSpeed, FSimpleDelegate::CreateUObject(this, &ThisClass::Release), true)) return;
    bQueued = false;
    const float Before = M->Snapshot().Mana;
    if (!M->BeginSanctuaryDomainCast(Pending)) { H->CancelSpellGesture(this); return; }
    H->RecordGesturePayment(Before, M->Snapshot().Mana, true);
    bCommitted = true;
    PendingRefund = 0.f;
    if (auto* Status = P->FindComponentByClass<UCombatStatusFormula>()) Status->ConsumeChainSpell();
    if (GetNetMode() == NM_Client)
    {
        LocalCastId = NetCast::Send(P, TEXT("sanctuaryDomain"), 0);
        if (!LocalCastId) { Cancel(); Feedback(TEXT("联机施法未就绪")); }
    }
}

void UFPSSanctuaryDomainComponent::Release()
{
    if (!bCommitted) return;
    if (UBoundCongregateCaptureComponent::IsCaptured(GetOwner()) || UPlayerKnockdownComponent::IsKnockedDown(GetOwner()))
    { Cancel(); return; }
    bCommitted = false;
    auto* P = Cast<APawn>(GetOwner());
    PendingRefund = Hands() ? Hands()->TakeGesturePayment() : 0.f;
    const FVector Anchor = P ? P->GetActorLocation() : FVector::ZeroVector;
    if (GetNetMode() == NM_Client)
    {
        NetCast::Send(P, TEXT("sanctuaryDomain"), 1, Anchor, FVector::UpVector, 0, nullptr, 0, FVector::ForwardVector, LocalCastId);
        Start(Pending, LocalCastId, nullptr, Anchor);
    }
    else
    {
        PendingRefund = 0.f;
        Start(Pending, 0, NetCast::AuthorityModel(P, GetWorld()->GetGameInstance()), Anchor);
    }
}

void UFPSSanctuaryDomainComponent::Cancel()
{
    bQueued = false;
    if (!bCommitted) return;
    if (auto* M = Model()) M->RefundUnreleasedCast(Hands() ? Hands()->TakeGesturePayment() : 0.f, TEXT("sanctuaryDomain"));
    if (GetNetMode() == NM_Client && LocalCastId)
        NetCast::Send(GetOwner(), TEXT("sanctuaryDomain"), 2, FVector::ZeroVector, FVector::UpVector, 0, nullptr, 0, FVector::ForwardVector, LocalCastId);
    bCommitted = false;
    if (auto* H = Hands()) H->CancelSpellGesture(this);
    Feedback(TEXT("施法中断"));
}

void UFPSSanctuaryDomainComponent::Start(const FSanctuaryDomainCast& Spell, uint32 CastId, UColdSteelStatusModel* OwnerModel, const FVector& Anchor)
{
    // Manual recast cleanly retires prior domain without free-triggering Blazing Finale.
    End(true, false);
    TickClock = 0.f;
    CleanseClock = 0.f;
    TickCount = 0;
    RefluxUsed = 0;
    Rewards = FSanctuaryDomainRewards();

    FSanctuaryDomainCast Live = Spell;
    if (GetOwner()->HasAuthority())
    {
        if (auto* P = Cast<APawn>(GetOwner())) StarMarrow::CaptureSpell(P, Live.StarMarrow);
        if (auto* Status = UCombatStatusFormula::GetOrAdd(GetOwner()); Status && !Status->IsImmune())
        {
            if (Live.bGrantChain) Status->AddChainSpell();
            if (Live.CastHasteStacks > 0 && Live.CastHasteDuration > 0.f)
                Status->RefreshHaste(Live.CastHasteStacks, Live.CastHasteDuration);
        }
        if (OwnerModel) OwnerModel->NotifyMagicReleased(TEXT("sanctuaryDomain"));
        RewardModel = OwnerModel;
        State.Cast = Live;
        State.CastId = CastId;
        ++State.Serial;
        State.StartedAt = Clock();
        State.AnchorLocation = Anchor;
        State.bActive = true;
        GetOwner()->ForceNetUpdate();
        // Immediate opening tick so casting feels instantly responsive.
        ExecuteDomainTick();
    }
    else
    {
        Prediction.Cast = Live;
        Prediction.CastId = CastId;
        Prediction.StartedAt = Clock();
        Prediction.AnchorLocation = Anchor;
        Prediction.bActive = true;
        bAwaiting = true;
    }

    RefreshStatus();
    if (GetNetMode() != NM_DedicatedServer)
    {
        const FVector VisualPos = SampleGroundOrigin(Live.bAnchoredInWorld ? Anchor : GetOwner()->GetActorLocation());
        BuildVisuals(Live, VisualPos);
        if (CastSound) ColdSteelSpatialAudio::PlayAtLocation(this, CastSound, VisualPos, EColdSteelAudioTier::SkillAndMagic, .80f, 1.04f);
        LastPlayedSoundSerial = State.Serial;
    }
}

bool UFPSSanctuaryDomainComponent::NetRelease(APawn* Caster, const FColdSteelNetCastRequest& Req, UColdSteelStatusModel* OwnerModel, const FSanctuaryDomainCast& Spell)
{
    if (Caster != GetOwner() || !Caster->HasAuthority() || !OwnerModel || !Req.CastId || Req.SkillId != TEXT("sanctuaryDomain")) return false;
    const FVector Anchor = Caster->GetActorLocation();
    Start(Spell, Req.CastId, OwnerModel, Anchor);
    return true;
}

void UFPSSanctuaryDomainComponent::NetCastResult(uint8 Phase, uint8 Code, uint32 CastId)
{
    if (!CastId || (CastId != LocalCastId && (!bAwaiting || CastId != Prediction.CastId))) return;
    if (Code == 0)
    {
        if (Phase == 1) ConfirmedCastId = CastId;
        if (Phase == 1 && State.bActive && State.CastId == CastId) { bAwaiting = false; PendingRefund = 0.f; }
        return;
    }
    if (Phase == 0 && bCommitted && CastId == LocalCastId) { Cancel(); Feedback(TEXT("施法失败")); return; }
    if (Phase == 1)
    {
        RejectedCastId = CastId;
        if (bAwaiting && Prediction.CastId == CastId)
        {
            bAwaiting = false;
            Prediction.bActive = false;
            if (auto* M = Model()) M->RefundUnreleasedCast(PendingRefund, TEXT("sanctuaryDomain"));
            PendingRefund = 0.f;
            RefreshStatus();
            VisualFadeStartAt = Clock();
            Feedback(TEXT("施法失败"));
        }
    }
}

void UFPSSanctuaryDomainComponent::OnRep_State()
{
    const bool bConfirmedPrediction = bAwaiting && State.bActive && State.CastId == Prediction.CastId;
    if (bConfirmedPrediction) { bAwaiting = false; PendingRefund = 0.f; }
    RefreshStatus();
    if (GetNetMode() == NM_DedicatedServer) return;
    if (Remaining() > 0.f)
    {
        const FVector Origin = SampleGroundOrigin(DomainOrigin());
        if (bConfirmedPrediction && bVisualBuilt)
        {
            // Prediction already built visuals & played CastSound: adopt authoritative serial & align anchor cleanly without flicker/double audio!
            LastPlayedSoundSerial = State.Serial;
            if (bVisualAnchored && VisualRoot)
            {
                VisualOrigin = Origin;
                VisualRoot->SetWorldLocation(VisualOrigin);
            }
        }
        else if (!bVisualBuilt || State.Serial != LastPlayedSoundSerial)
        {
            BuildVisuals(View().Cast, Origin);
            if (CastSound && State.Serial != LastPlayedSoundSerial)
                ColdSteelSpatialAudio::PlayAtLocation(this, CastSound, Origin, EColdSteelAudioTier::SkillAndMagic, .75f, 1.04f);
            LastPlayedSoundSerial = State.Serial;
        }
    }
    else if (bVisualBuilt && VisualFadeStartAt < VisualStartedAt)
    {
        VisualFadeStartAt = Clock();
    }
}

void UFPSSanctuaryDomainComponent::OnRep_Pulse()
{
    if (PulseEvent.Serial == 0 || PulseEvent.Serial == LastPulseSerial) return;
    LastPulseSerial = PulseEvent.Serial;
    if (GetNetMode() != NM_DedicatedServer)
        HandlePulseVisual(PulseEvent.Kind, PulseEvent.Origin, PulseEvent.RadiusCM);
}

void UFPSSanctuaryDomainComponent::EmitPulse(uint8 Kind, const FVector& Origin, float RadiusCM)
{
    if (!GetOwner() || !GetOwner()->HasAuthority()) return;
    ++PulseEvent.Serial;
    PulseEvent.Kind = Kind;
    PulseEvent.Origin = Origin;
    PulseEvent.RadiusCM = RadiusCM;
    GetOwner()->ForceNetUpdate();
    if (GetNetMode() != NM_DedicatedServer)
    {
        LastPulseSerial = PulseEvent.Serial;
        HandlePulseVisual(Kind, Origin, RadiusCM);
    }
}

void UFPSSanctuaryDomainComponent::HandlePulseVisual(uint8 Kind, const FVector& Origin, float RadiusCM)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    PulseVisualAt = Clock();
    PulseVisualKind = Kind;
    PulseVisualRadiusCM = FMath::Max(180.f, RadiusCM);
    if (auto* Rig = FindVisualRig(this))
    {
        if (auto* Burst = Rig->PulseBurstComp.Get())
        {
            Burst->SetVariableFloat(TEXT("User.Radius"), PulseVisualRadiusCM);
            Burst->SetVariableFloat(TEXT("User.Kind"), float(Kind));
            Burst->ResetSystem();
            Burst->Activate(true);
        }
    }
    if (CastSound)
    {
        if (Kind == 2)
            ColdSteelSpatialAudio::PlayAtLocation(this, CastSound, Origin, EColdSteelAudioTier::SkillAndMagic, .62f, 1.24f);
        else if (Kind == 3)
            ColdSteelSpatialAudio::PlayAtLocation(this, CastSound, Origin, EColdSteelAudioTier::SkillAndMagic, .95f, .82f);
    }
}

void UFPSSanctuaryDomainComponent::GrantReflux(int32 Count)
{
    if (!GetOwner() || !GetOwner()->HasAuthority() || Count <= 0 || State.Cast.RefluxMaxTriggers <= 0) return;
    const int32 Grant = FMath::Min(Count, FMath::Max(0, State.Cast.RefluxMaxTriggers - RefluxUsed));
    if (Grant <= 0) return;
    RefluxUsed += Grant;
    if (auto* M = RewardModel.Get())
    {
        ColdSteelAuthority::FScope Scope(M);
        M->ApplySanctuaryDomainReflux(State.Cast.RefluxCooldownRefund * float(Grant), State.Cast.RefluxManaRefund * float(Grant));
    }
}

void UFPSSanctuaryDomainComponent::ExecuteDomainTick()
{
    if (!GetOwner() || !GetOwner()->HasAuthority() || !State.bActive) return;
    auto* Caster = Cast<APawn>(GetOwner());
    auto* M = RewardModel.Get();
    UWorld* World = GetWorld();
    if (!Caster || !M || !World) return;

    ++TickCount;
    const FVector Origin = DomainOrigin();
    const float Radius = State.Cast.RadiusCM;
    ColdSteelAuthority::FScope Scope(M);

    // 1. Overlap all nearby pawns & breakable world dynamics
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_Pawn);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(SanctuaryDomainTick), false, Caster);
    Query.AddIgnoredActor(Caster);
    if (AActor* Mount = Caster->GetAttachParentActor()) Query.AddIgnoredActor(Mount);

    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps, Origin, FQuat::Identity, Objects, FCollisionShape::MakeSphere(Radius), Query);

    TSet<AActor*> Seen;
    // Always evaluate caster if caster is inside their own domain
    if (!State.Cast.bAnchoredInWorld || FVector::DistSquared2D(Caster->GetActorLocation(), Origin) <= FMath::Square(Radius))
    {
        Seen.Add(Caster);
        M->ApplySanctuaryDomainHeal(Caster, Caster, State.Cast, Rewards);
    }

    for (const auto& Ov : Overlaps)
    {
        AActor* Actor = Ov.GetActor();
        if (!IsValid(Actor) || Actor == Caster || Seen.Contains(Actor)) continue;
        if (Actor == Caster->GetAttachParentActor()) continue;
        Seen.Add(Actor);

        // Friendly targets inside horizontal/spherical radius receive healing & blessings
        if (HolyLightTargets::IsFriendly(Actor))
        {
            if (HolyLightTargets::IsAlive(Actor) && FVector::DistSquared(Origin, Actor->GetActorLocation()) <= FMath::Square(Radius + 60.f))
                M->ApplySanctuaryDomainHeal(Caster, Actor, State.Cast, Rewards);
            continue;
        }

        // Breakable glass inside domain
        if (UWardBreakableGlass::IntactPane(Actor))
        {
            M->ApplySanctuaryDomainHit(Caster, Actor, Origin, State.Cast, State.Cast.TickDamage, Rewards);
            continue;
        }

        // Hostile monsters require LOS exposure so walls block domain damage
        auto* Combat = Actor->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead()) continue;
        float Dist = 0.f;
        if (!MagicOcclusion::BlastExposure(World, Caster, Actor, Origin, Radius, Query, Dist)) continue;

        bool bKilled = false;
        if (M->ApplySanctuaryDomainHit(Caster, Actor, Origin, State.Cast, State.Cast.TickDamage, Rewards, 0.f, &bKilled))
        {
            if (bKilled) GrantReflux(1);
            else if (State.Cast.EnemySlowPercent > 0.f && IsValid(Actor) && !Combat->IsDead() && !CombatControl::IsImmune(Actor))
            {
                if (auto* S = UCombatStatusFormula::GetOrAdd(Actor); S && !S->IsImmune())
                    S->AddSlow(State.Cast.EnemySlowSeconds, State.Cast.EnemySlowPercent);
            }
        }
    }

    // 2. Judgment Pulse shockwave every PulseTickPeriod ticks (e.g., every 6 ticks = 3.0s)
    if (State.Cast.PulseTickPeriod > 0 && State.Cast.PulseDamageRatio > 0.f && (TickCount % State.Cast.PulseTickPeriod) == 0)
        ExecuteJudgmentPulse();
}

void UFPSSanctuaryDomainComponent::ExecuteCleanseTick()
{
    if (!GetOwner() || !GetOwner()->HasAuthority() || !State.bActive) return;
    auto* Caster = Cast<APawn>(GetOwner());
    UWorld* World = GetWorld();
    if (!Caster || !World) return;

    const FVector Origin = DomainOrigin();
    const float Radius = State.Cast.RadiusCM;

    auto CleanseFriendly = [&](AActor* Ally)
    {
        if (!HolyLightTargets::IsFriendly(Ally) || !HolyLightTargets::IsAlive(Ally)) return;
        auto* Status = UCombatStatusFormula::GetOrAdd(Ally);
        if (!Status) return;
        const int32 Cleansed = Status->CleanseDebuffs(1);
        if (Cleansed > 0)
        {
            if (State.Cast.CleanseHealPercent > 0.f)
            {
                const float MaxHp = HolyLightTargets::MaximumHealth(Ally);
                if (MaxHp > 0.f)
                    HolyLightTargets::Heal(Ally, FMath::FloorToFloat(MaxHp * State.Cast.CleanseHealPercent));
            }
            if (State.Cast.CleanseWardReduction > 0.f && State.Cast.CleanseWardSeconds > 0.f)
                Status->AddHolyWard(FMath::Clamp(1.f - State.Cast.CleanseWardReduction, .15f, 1.f), State.Cast.CleanseWardSeconds);
            GrantReflux(1);
        }
    };

    TSet<AActor*> Seen;
    if (!State.Cast.bAnchoredInWorld || FVector::DistSquared2D(Caster->GetActorLocation(), Origin) <= FMath::Square(Radius))
    {
        Seen.Add(Caster);
        CleanseFriendly(Caster);
    }

    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_Pawn);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(SanctuaryCleanse), false, Caster);
    Query.AddIgnoredActor(Caster);
    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps, Origin, FQuat::Identity, Objects, FCollisionShape::MakeSphere(Radius), Query);
    for (const auto& Ov : Overlaps)
    {
        AActor* Ally = Ov.GetActor();
        if (!IsValid(Ally) || Seen.Contains(Ally)) continue;
        Seen.Add(Ally);
        CleanseFriendly(Ally);
    }

    EmitPulse(1, SampleGroundOrigin(Origin), Radius);
}

void UFPSSanctuaryDomainComponent::ExecuteJudgmentPulse()
{
    if (!GetOwner() || !GetOwner()->HasAuthority() || !State.bActive) return;
    auto* Caster = Cast<APawn>(GetOwner());
    auto* M = RewardModel.Get();
    UWorld* World = GetWorld();
    if (!Caster || !M || !World) return;

    const FVector Origin = DomainOrigin();
    const float Radius = State.Cast.RadiusCM;
    const float PulseDamage = FMath::Max(1.f, FMath::FloorToFloat(State.Cast.TickDamage * State.Cast.PulseDamageRatio));
    ColdSteelAuthority::FScope Scope(M);
    UWardBreakableGlass::BreakInRadius(World, Origin, Radius, Caster);

    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_Pawn);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(SanctuaryJudgmentPulse), false, Caster);
    Query.AddIgnoredActor(Caster);
    if (AActor* Mount = Caster->GetAttachParentActor()) Query.AddIgnoredActor(Mount);
    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps, Origin, FQuat::Identity, Objects, FCollisionShape::MakeSphere(Radius), Query);

    TSet<AActor*> Seen;
    for (const auto& Ov : Overlaps)
    {
        AActor* Enemy = Ov.GetActor();
        if (!IsValid(Enemy) || Enemy == Caster || Seen.Contains(Enemy) || HolyLightTargets::IsFriendly(Enemy)) continue;
        Seen.Add(Enemy);
        auto* Combat = Enemy->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead()) continue;
        float Dist = 0.f;
        if (!MagicOcclusion::BlastExposure(World, Caster, Enemy, Origin, Radius, Query, Dist)) continue;

        bool bKilled = false;
        if (M->ApplySanctuaryDomainHit(Caster, Enemy, Origin, State.Cast, PulseDamage, Rewards, State.Cast.PulseToughness, &bKilled))
        {
            if (bKilled) GrantReflux(1);
            else if (State.Cast.PulseMagicShredRatio > 0.f && IsValid(Enemy) && !Combat->IsDead())
            {
                if (auto* S = UCombatStatusFormula::GetOrAdd(Enemy); S && !S->IsImmune())
                    S->AddMagicResistanceShred(State.Cast.PulseMagicShredRatio, State.Cast.PulseMagicShredSeconds);
            }
        }
    }

    EmitPulse(2, SampleGroundOrigin(Origin), Radius);
}

void UFPSSanctuaryDomainComponent::ExecuteBlazingFinale()
{
    if (!GetOwner() || !GetOwner()->HasAuthority() || !State.Cast.bBlazingSanctuaryCore || State.Cast.FinaleDamageRatio <= 0.f) return;
    auto* Caster = Cast<APawn>(GetOwner());
    auto* M = RewardModel.Get();
    UWorld* World = GetWorld();
    if (!Caster || !M || !World) return;

    const FVector Origin = DomainOrigin();
    const float Radius = State.Cast.RadiusCM;
    const float FinaleDamage = FMath::Max(1.f, FMath::FloorToFloat(State.Cast.TickDamage * State.Cast.FinaleDamageRatio));
    ColdSteelAuthority::FScope Scope(M);
    UWardBreakableGlass::BreakInRadius(World, Origin, Radius, Caster);

    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_Pawn);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(SanctuaryBlazingFinale), false, Caster);
    Query.AddIgnoredActor(Caster);
    if (AActor* Mount = Caster->GetAttachParentActor()) Query.AddIgnoredActor(Mount);
    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps, Origin, FQuat::Identity, Objects, FCollisionShape::MakeSphere(Radius), Query);

    TSet<AActor*> Seen;
    for (const auto& Ov : Overlaps)
    {
        AActor* Enemy = Ov.GetActor();
        if (!IsValid(Enemy) || Enemy == Caster || Seen.Contains(Enemy) || HolyLightTargets::IsFriendly(Enemy)) continue;
        Seen.Add(Enemy);
        auto* Combat = Enemy->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead()) continue;
        float Dist = 0.f;
        if (!MagicOcclusion::BlastExposure(World, Caster, Enemy, Origin, Radius, Query, Dist)) continue;

        bool bKilled = false;
        if (M->ApplySanctuaryDomainHit(Caster, Enemy, Origin, State.Cast, FinaleDamage, Rewards, State.Cast.FinaleToughness, &bKilled))
        {
            if (bKilled) GrantReflux(1);
            else if (State.Cast.FinaleStunSeconds > 0.f && IsValid(Enemy) && !Combat->IsDead() && !CombatControl::IsImmune(Enemy))
            {
                Combat->ReceiveStun(Caster, State.Cast.FinaleStunSeconds, 0.f);
                if (auto* S = UCombatStatusFormula::GetOrAdd(Enemy)) S->AddStun(State.Cast.FinaleStunSeconds);
            }
        }
    }

    EmitPulse(3, SampleGroundOrigin(Origin), Radius);
}

void UFPSSanctuaryDomainComponent::End(bool bTrain, bool bAllowFinale)
{
    const bool bWasActive = State.bActive || Prediction.bActive;
    if (GetOwner() && GetOwner()->HasAuthority() && State.bActive)
    {
        if (bAllowFinale && State.Cast.bBlazingSanctuaryCore)
            ExecuteBlazingFinale();
        if (bTrain)
        {
            if (auto* M = RewardModel.Get())
            {
                ColdSteelAuthority::FScope Scope(M);
                M->FinishSanctuaryDomainCast(Rewards);
            }
        }
        State.bActive = false;
        GetOwner()->ForceNetUpdate();
    }
    if (bAwaiting) { bAwaiting = false; Prediction.bActive = false; }
    Rewards = FSanctuaryDomainRewards();
    RewardModel.Reset();
    TickClock = 0.f;
    CleanseClock = 0.f;
    TickCount = 0;
    RefluxUsed = 0;
    if (bWasActive)
    {
        RefreshStatus();
        if (bVisualBuilt && VisualFadeStartAt < VisualStartedAt)
            VisualFadeStartAt = Clock();
    }
}

void UFPSSanctuaryDomainComponent::FinishForRemoval()
{
    Cancel();
    End(true, false);
    ClearVisuals();
}

void UFPSSanctuaryDomainComponent::RefreshStatus()
{
    if (!GetOwner()) return;
    if (auto* Effects = UStatusEffectsComponent::GetOrCreate(GetOwner()))
    {
        const float Rem = Remaining();
        if (Rem > 0.f) Effects->SetTimed(TEXT("sanctuaryDomain"), Rem);
        else Effects->Remove(TEXT("sanctuaryDomain"));
    }
}

FVector UFPSSanctuaryDomainComponent::SampleGroundOrigin(const FVector& Reference) const
{
    FVector Foot = Reference;
    if (const auto* Owner = GetOwner())
    {
        if (const auto* Cap = Owner->FindComponentByClass<UCapsuleComponent>())
            Foot.Z = Reference.Z - Cap->GetScaledCapsuleHalfHeight();
    }
    if (const UWorld* W = GetWorld())
    {
        FHitResult Hit;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(SanctuaryGroundSample), false, GetOwner());
        if (GetOwner())
        {
            Q.AddIgnoredActor(GetOwner());
            if (AActor* Mount = GetOwner()->GetAttachParentActor()) Q.AddIgnoredActor(Mount);
        }
        if (W->LineTraceSingleByChannel(Hit, Reference + FVector(0, 0, 90.f), Reference - FVector(0, 0, 260.f), ECC_Visibility, Q))
            Foot.Z = Hit.ImpactPoint.Z;
    }
    return Foot;
}

void UFPSSanctuaryDomainComponent::BuildVisuals(const FSanctuaryDomainCast& Spell, const FVector& Origin)
{
    if (GetNetMode() == NM_DedicatedServer || !GetOwner()) return;
    ClearVisuals();

    auto& Rig = GetOrAddVisualRig(this);

    // Ensure dedicated /Game/Skills/SanctuaryDomain/ cooked assets are loaded (safe synchronous fallback)
    if (!PoolMaterial) PoolMaterial = LoadObject<UMaterialInterface>(nullptr, SanctuaryDomainAssets::MagicCircleDecal);
    if (!BeamMaterial) BeamMaterial = LoadObject<UMaterialInterface>(nullptr, SanctuaryDomainAssets::LightCurtain);
    if (!MoteSystem) MoteSystem = LoadObject<UNiagaraSystem>(nullptr, SanctuaryDomainAssets::AmbientMotes);
    if (!CastSound) CastSound = LoadObject<USoundBase>(nullptr, SanctuaryDomainAssets::CastSound);
    if (!Rig.FloatingHaloMat.IsValid()) Rig.FloatingHaloMat.Reset(LoadObject<UMaterialInterface>(nullptr, SanctuaryDomainAssets::FloatingHalo));
    if (!Rig.ShockwaveMat.IsValid()) Rig.ShockwaveMat.Reset(LoadObject<UMaterialInterface>(nullptr, SanctuaryDomainAssets::Shockwave));
    if (!Rig.FinaleBeamMat.IsValid()) Rig.FinaleBeamMat.Reset(LoadObject<UMaterialInterface>(nullptr, SanctuaryDomainAssets::FinaleBeam));
    if (!Rig.PulseBurstSys.IsValid()) Rig.PulseBurstSys.Reset(LoadObject<UNiagaraSystem>(nullptr, SanctuaryDomainAssets::PulseBurst));

    VisualRadiusCM = FMath::Max(180.f, Spell.RadiusCM);
    bVisualAnchored = Spell.bAnchoredInWorld;
    bVisualCitadel = Spell.bRadiantCitadelCore;
    bVisualBlazing = Spell.bBlazingSanctuaryCore;
    VisualOrigin = Origin;
    VisualStartedAt = Clock();
    VisualFadeStartAt = -1000.0;
    RingYaw = 0.f;

    const float ModeVal = bVisualBlazing ? 2.f : (bVisualCitadel ? 1.f : 0.f);
    AActor* Owner = GetOwner();

    VisualRoot = NewObject<USceneComponent>(Owner);
    VisualRoot->SetUsingAbsoluteLocation(true);
    VisualRoot->SetUsingAbsoluteRotation(true);
    VisualRoot->SetUsingAbsoluteScale(true);
    VisualRoot->RegisterComponent();
    VisualRoot->SetWorldLocationAndRotation(Origin, FRotator::ZeroRotator);

    // 1. Pixel-accurate Golden Cathedral Magic Circle Ground Decal (UE 5.8 Substrate MD_DEFERRED_DECAL)
    if (PoolMaterial)
    {
        auto* Decal = NewObject<UDecalComponent>(Owner, TEXT("SanctuaryMagicCircleDecal"));
        Decal->SetupAttachment(VisualRoot);
        Decal->SetRelativeLocation(FVector::ZeroVector);
        Decal->SetRelativeRotation(FRotator(-90.f, 0.f, 0.f));
        Decal->DecalSize = FVector(SanctuaryGroundDecalHalfHeightCM + 20.f, VisualRadiusCM * 1.04f, VisualRadiusCM * 1.04f);
        Decal->SortOrder = 2;
        Decal->SetFadeScreenSize(0.0005f);
        if (auto* MID = UMaterialInstanceDynamic::Create(PoolMaterial, Decal))
        {
            MID->SetVectorParameterValue(TEXT("Center"), FLinearColor(float(Origin.X), float(Origin.Y), float(Origin.Z), 1.f));
            MID->SetScalarParameterValue(TEXT("Radius"), VisualRadiusCM);
            MID->SetScalarParameterValue(TEXT("MaxHeightZ"), SanctuaryGroundDecalHalfHeightCM);
            MID->SetScalarParameterValue(TEXT("Progress"), 0.04f);
            MID->SetScalarParameterValue(TEXT("Fade"), 0.f);
            MID->SetScalarParameterValue(TEXT("Mode"), ModeVal);
            MID->SetScalarParameterValue(TEXT("PulseWave"), 0.f);
            MID->SetScalarParameterValue(TEXT("PulseStrength"), 0.f);
            MID->SetScalarParameterValue(TEXT("PulseKind"), 0.f);
            Decal->SetDecalMaterial(MID);
            Rig.GroundCircleMID = MID;
            PoolMID = MID;
        }
        Decal->RegisterComponent();
        Rig.GroundCircleDecal = Decal;
    }

    auto MakeDynMesh = [&](const FDynamicMesh3& Geo, UMaterialInterface* Mat, TObjectPtr<UMaterialInstanceDynamic>& OutMID)
    {
        auto* Comp = NewObject<UDynamicMeshComponent>(Owner);
        Comp->SetupAttachment(VisualRoot);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetCastShadow(false);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetReceivesDecals(false);
        Comp->SetVisibleInRayTracing(false);
        Comp->SetCanEverAffectNavigation(false);
        Comp->RegisterComponent();
        Comp->SetMesh(FDynamicMesh3(Geo));
        if (Mat)
        {
            OutMID = UMaterialInstanceDynamic::Create(Mat, Comp);
            Comp->SetMaterial(0, OutMID);
        }
        return Comp;
    };

    // 2. Elevated 3D Holographic Outer Rune Halo Ring (true vertical parallax above ground magic circle!)
    if (UMaterialInterface* HaloMat = Rig.FloatingHaloMat.Get())
    {
        RuneRings = MakeDynMesh(BuildHorizontalQuad(VisualRadiusCM * 1.02f, 20.f), HaloMat, RingsMID);
        if (RingsMID)
        {
            RingsMID->SetScalarParameterValue(TEXT("Fade"), 0.f);
            RingsMID->SetScalarParameterValue(TEXT("Mode"), ModeVal);
            RingsMID->SetScalarParameterValue(TEXT("PulseStrength"), 0.f);
        }

        // Core A (Radiant Citadel) & Core B (Blazing Sanctuary) gain an elevated upper cathedral halo crown
        if (bVisualCitadel || bVisualBlazing)
        {
            TObjectPtr<UMaterialInstanceDynamic> UpperMID;
            const float CrownZ = bVisualBlazing ? 210.f : 152.f;
            auto* UpperComp = MakeDynMesh(BuildHorizontalQuad(VisualRadiusCM * 0.96f, CrownZ), HaloMat, UpperMID);
            if (UpperMID)
            {
                UpperMID->SetScalarParameterValue(TEXT("Fade"), 0.f);
                UpperMID->SetScalarParameterValue(TEXT("Mode"), ModeVal);
                UpperMID->SetScalarParameterValue(TEXT("PulseStrength"), 0.f);
                Rig.UpperHaloMID = UpperMID;
            }
            Rig.UpperHaloMesh = UpperComp;
        }
    }

    // 3. Ascending Cathedral Sun-Shaft Light Curtain Veil
    if (BeamMaterial)
    {
        const float CurtainH = bVisualBlazing ? 265.f : (bVisualCitadel ? 225.f : 190.f);
        Curtain = MakeDynMesh(BuildCylinderShell(VisualRadiusCM * .97f, VisualRadiusCM * 1.03f, CurtainH, 64), BeamMaterial, CurtainMID);
        if (CurtainMID)
        {
            CurtainMID->SetScalarParameterValue(TEXT("Fade"), 0.f);
            CurtainMID->SetScalarParameterValue(TEXT("Mode"), ModeVal);
            CurtainMID->SetScalarParameterValue(TEXT("PulseStrength"), 0.f);
            CurtainMID->SetScalarParameterValue(TEXT("OpacityScale"), bVisualBlazing ? .34f : (bVisualCitadel ? .30f : .26f));
        }
    }

    // 4. Expanding Sacred Shockwave Ring (Cleanse / Judgment Pulse / Blazing Finale)
    if (UMaterialInterface* ShockMat = Rig.ShockwaveMat.Get())
    {
        Shockwave = MakeDynMesh(BuildCylinderShell(VisualRadiusCM * .94f, VisualRadiusCM * 1.02f, 118.f, 64), ShockMat, ShockwaveMID);
        if (ShockwaveMID)
        {
            ShockwaveMID->SetScalarParameterValue(TEXT("Fade"), 0.f);
            ShockwaveMID->SetScalarParameterValue(TEXT("WaveProgress"), 0.f);
            ShockwaveMID->SetScalarParameterValue(TEXT("PulseKind"), 2.f);
        }
        Shockwave->SetVisibility(false);
    }

    // 5. Core B Blazing Sanctuary Solar Judgment Sky-Beam
    if (UMaterialInterface* FinaleMat = Rig.FinaleBeamMat.Get())
    {
        FinaleColumn = MakeDynMesh(BuildCylinderShell(VisualRadiusCM * .52f, VisualRadiusCM * .30f, 1450.f, 48), FinaleMat, FinaleMID);
        if (FinaleMID)
        {
            FinaleMID->SetScalarParameterValue(TEXT("Fade"), 0.f);
            FinaleMID->SetScalarParameterValue(TEXT("EffectAge"), 0.f);
        }
        FinaleColumn->SetVisibility(false);
    }

    // 6. Multi-Layer Floating Golden Particles (4-emitter Interior + Perimeter Spiral + Bokeh + 4-Pt Star Glints)
    if (MoteSystem)
    {
        Motes = NewObject<UNiagaraComponent>(Owner);
        Motes->SetupAttachment(VisualRoot);
        Motes->SetAutoActivate(false);
        Motes->SetCastShadow(false);
        Motes->RegisterComponent();
        Motes->SetAsset(MoteSystem);
        Motes->SetVariableFloat(TEXT("User.Radius"), VisualRadiusCM);
        Motes->SetVariableFloat(TEXT("User.Fade"), 0.55f);
        Motes->SetVariableFloat(TEXT("User.PulseBoost"), 0.45f);
        Motes->SetVariableFloat(TEXT("User.Mode"), ModeVal);
        Motes->Activate(true);
    }

    // 7. One-Shot Radial Wave & Ascension Star Plume Burst (fires gentle golden shimmer on cast, plus Cleanse / Judgment / Finale)
    if (UNiagaraSystem* BurstSys = Rig.PulseBurstSys.Get())
    {
        auto* BurstComp = NewObject<UNiagaraComponent>(Owner);
        BurstComp->SetupAttachment(VisualRoot);
        BurstComp->SetAutoActivate(false);
        BurstComp->SetCastShadow(false);
        BurstComp->RegisterComponent();
        BurstComp->SetAsset(BurstSys);
        BurstComp->SetVariableFloat(TEXT("User.Radius"), VisualRadiusCM);
        BurstComp->SetVariableFloat(TEXT("User.Kind"), bVisualBlazing ? 2.f : 1.f);
        BurstComp->Activate(true);
        Rig.PulseBurstComp = BurstComp;
    }

    // 8. Dual-Zone Unshadowed Sacred Lighting (100% ue5-lighting-workflow compliant: Unitless, k=6.5/7.5, InvExp=0.72/0.74, bCastShadows=false)
    const FLinearColor MainLightCol = bVisualBlazing ? FLinearColor(1.f, .62f, .18f)
        : bVisualCitadel ? FLinearColor(1.f, .88f, .52f)
        : FLinearColor(1.f, .76f, .28f);
    const FLinearColor BounceLightCol = bVisualBlazing ? FLinearColor(1.f, .54f, .12f)
        : bVisualCitadel ? FLinearColor(1.f, .84f, .44f)
        : FLinearColor(1.f, .70f, .22f);

    DomainLight = NewObject<UPointLightComponent>(Owner);
    DomainLight->SetupAttachment(VisualRoot);
    DomainLight->SetIntensityUnits(ELightUnits::Unitless);
    DomainLight->bUseInverseSquaredFalloff = false;
    DomainLight->SetLightFalloffExponent(6.5f);
    DomainLight->SetCastShadows(false);
    DomainLight->SetCastVolumetricShadow(false);
    DomainLight->SetVolumetricScatteringIntensity(0.f);
    DomainLight->SetLightColor(MainLightCol);
    DomainLight->SetAttenuationRadius(FMath::Clamp(VisualRadiusCM * 1.45f, 520.f, 840.f));
    DomainLight->SetSourceRadius(48.f);
    DomainLight->SetSoftSourceRadius(85.f);
    DomainLight->SpecularScale = 0.22f;
    DomainLight->InverseExposureBlend = 0.72f;
    DomainLight->MaxDrawDistance = 4200.f;
    DomainLight->MaxDistanceFadeRange = 800.f;
    DomainLight->SetRelativeLocation(FVector(0.f, 0.f, 135.f));
    DomainLight->SetIntensity(0.f);
    DomainLight->RegisterComponent();

    auto* Bounce = NewObject<UPointLightComponent>(Owner);
    Bounce->SetupAttachment(VisualRoot);
    Bounce->SetIntensityUnits(ELightUnits::Unitless);
    Bounce->bUseInverseSquaredFalloff = false;
    Bounce->SetLightFalloffExponent(7.5f);
    Bounce->SetCastShadows(false);
    Bounce->SetCastVolumetricShadow(false);
    Bounce->SetVolumetricScatteringIntensity(0.f);
    Bounce->SetLightColor(BounceLightCol);
    Bounce->SetAttenuationRadius(FMath::Clamp(VisualRadiusCM * 1.08f, 400.f, 680.f));
    Bounce->SetSourceRadius(36.f);
    Bounce->SetSoftSourceRadius(64.f);
    Bounce->SpecularScale = 0.18f;
    Bounce->InverseExposureBlend = 0.74f;
    Bounce->MaxDrawDistance = 3200.f;
    Bounce->MaxDistanceFadeRange = 650.f;
    Bounce->SetRelativeLocation(FVector(0.f, 0.f, 36.f));
    Bounce->SetIntensity(0.f);
    Bounce->RegisterComponent();
    Rig.GroundBounceLight = Bounce;

    bVisualBuilt = true;
}

void UFPSSanctuaryDomainComponent::UpdateVisuals(float Delta)
{
    if (GetNetMode() == NM_DedicatedServer || !bVisualBuilt || !VisualRoot) return;
    const double Now = Clock();
    const float Age = float(FMath::Max(0.0, Now - VisualStartedAt));
    const bool bActiveNow = Remaining() > 0.f;
    if (!bActiveNow && VisualFadeStartAt < VisualStartedAt)
        VisualFadeStartAt = Now;

    auto* Rig = FindVisualRig(this);

    if (!bVisualAnchored && bActiveNow && GetOwner())
    {
        const FVector OwnerPos = GetOwner()->GetActorLocation();
        FVector TargetPos = VisualOrigin;
        if (Rig)
        {
            const bool bMovedFar = !Rig->bHasCachedGround
                || FVector::DistSquared2D(OwnerPos, Rig->LastSampledOwnerPos) >= FMath::Square(8.f)
                || FMath::Abs(OwnerPos.Z - Rig->LastSampledOwnerPos.Z) >= 4.f
                || (Now - Rig->LastGroundSampleAt) >= 0.12;
            if (bMovedFar)
            {
                Rig->LastSampledOwnerPos = OwnerPos;
                Rig->LastSampledGroundPos = SampleGroundOrigin(OwnerPos);
                Rig->LastGroundSampleAt = Now;
                Rig->bHasCachedGround = true;
            }
            TargetPos = Rig->LastSampledGroundPos;
        }
        else
        {
            TargetPos = SampleGroundOrigin(OwnerPos);
        }
        VisualOrigin = FMath::VInterpTo(VisualOrigin, TargetPos, FMath::Max(Delta, .016f), 14.f);
        VisualRoot->SetWorldLocation(VisualOrigin);
    }

    const float FadeIn = FMath::SmoothStep(0.f, SanctuaryFadeInSeconds, Age);
    float FadeOut = 1.f;
    if (VisualFadeStartAt >= VisualStartedAt)
    {
        const float OutAge = float(FMath::Max(0.0, Now - VisualFadeStartAt));
        FadeOut = 1.f - FMath::SmoothStep(0.f, SanctuaryFadeOutSeconds, OutAge);
        const bool bPulsePlaying = (Now - PulseVisualAt) < 1.15;
        if (OutAge >= SanctuaryFadeOutSeconds && !bPulsePlaying)
        {
            ClearVisuals();
            return;
        }
    }
    const float Fade = FadeIn * FadeOut;
    const float Breath = .92f + .08f * FMath::Sin(Age * 2.8f);
    const float RevealProg = FMath::Clamp(Age / .48f, .02f, 1.f);
    const float ModeVal = bVisualBlazing ? 2.f : (bVisualCitadel ? 1.f : 0.f);

    // Unified pulse wave & flare across Cleanse (1), JudgmentPulse (2), BlazingFinale (3)
    // Keep routine 2s Cleanse (Kind 1) as a calm, silky ripple without harsh strobe flashing.
    const float PulseAge = float(Now - PulseVisualAt);
    const float WaveDur = PulseVisualKind == 3 ? .85f : (PulseVisualKind == 2 ? .65f : .82f);
    float WaveT = 0.f;
    float PulseFlare = 0.f;
    if (PulseVisualKind > 0 && PulseAge >= 0.f && PulseAge < WaveDur)
    {
        WaveT = PulseAge / WaveDur;
        const float Peak = PulseVisualKind == 3 ? 1.85f : (PulseVisualKind == 2 ? 1.15f : 0.34f);
        PulseFlare = FMath::Sin(FMath::Clamp(WaveT, 0.f, 1.f) * PI) * Peak;
    }

    // 1. Ground Golden Magic Circle Decal
    if (Rig && Rig->GroundCircleMID.IsValid())
    {
        auto* MID = Rig->GroundCircleMID.Get();
        MID->SetVectorParameterValue(TEXT("Center"), FLinearColor(float(VisualOrigin.X), float(VisualOrigin.Y), float(VisualOrigin.Z), 1.f));
        MID->SetScalarParameterValue(TEXT("Radius"), VisualRadiusCM);
        MID->SetScalarParameterValue(TEXT("Progress"), RevealProg);
        MID->SetScalarParameterValue(TEXT("Fade"), Fade);
        MID->SetScalarParameterValue(TEXT("Mode"), ModeVal);
        MID->SetScalarParameterValue(TEXT("PulseWave"), WaveT);
        MID->SetScalarParameterValue(TEXT("PulseStrength"), PulseFlare);
        MID->SetScalarParameterValue(TEXT("PulseKind"), float(PulseVisualKind));
    }

    // 2. Elevated 3D Holographic Rune Halo & Optional Upper Cathedral Crown
    if (RuneRings && RingsMID)
    {
        const float BobZ = FMath::Sin(Age * 2.2f) * 4.5f;
        RuneRings->SetRelativeLocation(FVector(0.f, 0.f, BobZ));
        RingsMID->SetScalarParameterValue(TEXT("Fade"), Fade * Breath);
        RingsMID->SetScalarParameterValue(TEXT("Mode"), ModeVal);
        RingsMID->SetScalarParameterValue(TEXT("PulseStrength"), PulseFlare);
    }
    if (Rig && Rig->UpperHaloMesh.IsValid() && Rig->UpperHaloMID.IsValid())
    {
        const float BobUpper = FMath::Cos(Age * 1.85f) * 6.0f;
        Rig->UpperHaloMesh->SetRelativeLocation(FVector(0.f, 0.f, BobUpper));
        Rig->UpperHaloMID->SetScalarParameterValue(TEXT("Fade"), Fade * Breath * 0.56f);
        Rig->UpperHaloMID->SetScalarParameterValue(TEXT("Mode"), ModeVal);
        Rig->UpperHaloMID->SetScalarParameterValue(TEXT("PulseStrength"), PulseFlare * 0.85f);
    }

    // 3. Ascending Cathedral Light Curtain
    if (CurtainMID)
    {
        CurtainMID->SetScalarParameterValue(TEXT("Fade"), Fade * Breath);
        CurtainMID->SetScalarParameterValue(TEXT("Mode"), ModeVal);
        CurtainMID->SetScalarParameterValue(TEXT("PulseStrength"), PulseFlare);
    }

    // 4. Multi-Layer Floating Golden Particles
    if (Motes)
    {
        const float MoteFade = bActiveNow ? FMath::Max(Fade, 0.40f) : 0.f;
        Motes->SetVariableFloat(TEXT("User.Radius"), VisualRadiusCM);
        Motes->SetVariableFloat(TEXT("User.Fade"), MoteFade);
        Motes->SetVariableFloat(TEXT("User.PulseBoost"), PulseFlare);
        Motes->SetVariableFloat(TEXT("User.Mode"), ModeVal);
    }

    // 5. Dual-Zone Unshadowed Sacred Lighting (Unitless + InvExp 0.72/0.74 -> zero blowout day & night)
    if (DomainLight)
    {
        const float BaseI = bVisualBlazing ? 4.35f : (bVisualCitadel ? 3.85f : 3.45f);
        const float LightBoost = (PulseVisualKind == 1) ? (PulseFlare * .18f) : (PulseFlare * .34f);
        const float LightI = FMath::Min(6.4f, BaseI * Fade * Breath * (1.f + LightBoost));
        DomainLight->SetIntensity(LightI);
    }
    if (Rig && Rig->GroundBounceLight.IsValid())
    {
        const float BounceBase = bVisualBlazing ? 2.45f : (bVisualCitadel ? 2.15f : 1.90f);
        const float BounceBoost = (PulseVisualKind == 1) ? (PulseFlare * .16f) : (PulseFlare * .30f);
        const float BounceI = FMath::Min(4.2f, BounceBase * Fade * Breath * (1.f + BounceBoost));
        Rig->GroundBounceLight->SetIntensity(BounceI);
    }

    // 6. Expanding Sacred Shockwave Ring (reserved for Judgment Pulse & Blazing Finale so routine 2s Cleanse never strobes)
    if (Shockwave && ShockwaveMID)
    {
        if (PulseVisualKind >= 2 && PulseAge >= 0.f && PulseAge < WaveDur)
        {
            const float EaseT = FMath::InterpEaseOut(0.f, 1.f, WaveT, 2.f);
            const float Scale = FMath::Lerp(.16f, PulseVisualKind == 3 ? 1.22f : 1.08f, EaseT);
            const float Alpha = (1.f - WaveT) * (PulseVisualKind == 3 ? .95f : .72f);
            Shockwave->SetVisibility(true);
            Shockwave->SetRelativeScale3D(FVector(Scale, Scale, PulseVisualKind == 3 ? 1.85f : 1.0f));
            ShockwaveMID->SetScalarParameterValue(TEXT("Fade"), Alpha);
            ShockwaveMID->SetScalarParameterValue(TEXT("WaveProgress"), WaveT);
            ShockwaveMID->SetScalarParameterValue(TEXT("PulseKind"), float(PulseVisualKind));
        }
        else
        {
            Shockwave->SetVisibility(false);
        }
    }

    // 7. Core B Blazing Sanctuary Solar Judgment Sky-Beam
    if (FinaleColumn && FinaleMID)
    {
        constexpr float FinaleDur = .95f;
        if (PulseVisualKind == 3 && PulseAge >= 0.f && PulseAge < FinaleDur)
        {
            const float T = PulseAge / FinaleDur;
            const float Alpha = FMath::Sin(FMath::Min(1.f, T / .18f) * (PI * .5f)) * FMath::Pow(1.f - T, 1.25f);
            const float RadScale = FMath::Lerp(.62f, 1.28f, T);
            FinaleColumn->SetVisibility(true);
            FinaleColumn->SetRelativeScale3D(FVector(RadScale, RadScale, 1.f));
            FinaleMID->SetScalarParameterValue(TEXT("Fade"), Alpha);
            FinaleMID->SetScalarParameterValue(TEXT("EffectAge"), Age);
        }
        else
        {
            FinaleColumn->SetVisibility(false);
        }
    }
}

void UFPSSanctuaryDomainComponent::ClearVisuals()
{
    // Destroy only transient scene components; keep preloaded TStrongObjectPtr asset refs alive across casts!
    if (auto* Rig = FindVisualRig(this))
    {
        Rig->DestroyTransientComponents();
    }
    auto Kill = [](auto& Ptr)
    {
        if (Ptr)
        {
            Ptr->DestroyComponent();
            Ptr = nullptr;
        }
    };
    Kill(Motes);
    Kill(MoteSpline);
    Kill(DomainLight);
    Kill(FinaleColumn);
    Kill(Shockwave);
    Kill(Curtain);
    Kill(RuneRings);
    Kill(GroundPool);
    Kill(VisualRoot);
    PoolMID = RingsMID = CurtainMID = ShockwaveMID = FinaleMID = nullptr;
    bVisualBuilt = false;
}

void UFPSSanctuaryDomainComponent::TickComponent(float Delta, ELevelTick Type, FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta, Type, Tick);
    ServiceQueue();

    if (GetOwner() && GetOwner()->HasAuthority() && State.bActive)
    {
        if (const auto* Health = GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
        {
            End(true, false);
        }
        else if (Remaining() <= 0.f)
        {
            End(true, true);
        }
        else
        {
            TickClock += Delta;
            const float Period = FMath::Max(.15f, State.Cast.TickSeconds);
            while (TickClock >= Period && State.bActive)
            {
                TickClock -= Period;
                ExecuteDomainTick();
            }
            CleanseClock += Delta;
            const float CleansePeriod = FMath::Max(.5f, State.Cast.CleanseIntervalSeconds);
            while (CleanseClock >= CleansePeriod && State.bActive)
            {
                CleanseClock -= CleansePeriod;
                ExecuteCleanseTick();
            }
        }
    }
    else if (bAwaiting && Prediction.bActive && Remaining() <= 0.f)
    {
        bAwaiting = false;
        Prediction.bActive = false;
        RefreshStatus();
    }

    UpdateVisuals(Delta);
}

void UFPSSanctuaryDomainComponent::EndPlay(EEndPlayReason::Type Reason)
{
    FinishForRemoval();
    RemoveVisualRig(this);
    Super::EndPlay(Reason);
}

void UFPSSanctuaryDomainComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UFPSSanctuaryDomainComponent, State);
    DOREPLIFETIME(UFPSSanctuaryDomainComponent, PulseEvent);
}
