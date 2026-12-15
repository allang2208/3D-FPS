#include "M16DawnVerdictComponent.h"
#include "M16DawnVerdict.h"
#include "GunsmithSystem.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Dungeons/WardBreakableGlass.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Props/FPSPracticeTarget.h"
#include "../Skills/ColdSteelSpellFeedback.h"
#include "../Skills/HolyLightDamage.h"
#include "../Skills/HolyLightTargets.h"
#include "../Skills/MagicOcclusion.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/StatusEffectsComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"

namespace
{
    const FName SlotDawnCrystal(TEXT("M_M16Dawn_Crystal"));
    const FName SlotDawnEmissive(TEXT("M_M16Dawn_Emissive"));

    const FName ParamDawnReadyGlow(TEXT("DawnReadyGlow"));
    const FName ParamDawnCooldownDim(TEXT("DawnCooldownDim"));
    const FName ParamDawnSurge(TEXT("DawnSurge"));
    const FName ParamAdsDim(TEXT("AdsDim"));
    const FName ParamReadyIntensity(TEXT("ReadyIntensity"));

    const FName ParamWaveProgress(TEXT("WaveProgress"));
    const FName ParamShockProgress(TEXT("ShockProgress"));
    const FName ParamHealProgress(TEXT("HealProgress"));
    const FName ParamFade(TEXT("Fade"));
    const FName ParamDissolve(TEXT("Dissolve"));

    const FName SocketWeaponRoot(TEXT("WPN_root"));
    const FName TagTransientFX(TEXT("WeaponTransientFX"));

    constexpr float Vent3PCullDistCM = 2200.f;
    constexpr float WaveVFXCullDistCM = 6500.f;
    constexpr float WaveVFXDurationSec = 1.42f;
    constexpr float HealHaloDurationSec = 0.92f;
    constexpr int32 MaxRecentBursts = 10;

    bool IsDedicatedServerComp(const UActorComponent* Comp)
    {
        return !Comp || Comp->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer();
    }

    UMaterialInstanceDynamic* EnsureSlotMID(USkeletalMeshComponent* Mesh, const FName& SlotName, TObjectPtr<UMaterialInstanceDynamic>& SlotCache)
    {
        if (!IsValid(Mesh))
            return nullptr;
        const int32 MatIdx = Mesh->GetMaterialIndex(SlotName);
        if (MatIdx == INDEX_NONE)
            return nullptr;
        UMaterialInterface* Current = Mesh->GetMaterial(MatIdx);
        if (IsValid(SlotCache) && Current == SlotCache)
            return SlotCache;
        if (auto* Existing = Cast<UMaterialInstanceDynamic>(Current))
        {
            SlotCache = Existing;
            return Existing;
        }
        SlotCache = Mesh->CreateDynamicMaterialInstance(MatIdx, Current);
        return SlotCache;
    }

    UStaticMeshComponent* SpawnTransientVFXMesh(
        AActor* Owner,
        USceneComponent* Parent,
        UStaticMesh* Mesh,
        UMaterialInterface* Mat,
        UMaterialInstanceDynamic*& OutMID,
        float CullDistCM)
    {
        if (!Owner || !Parent || !Mesh)
            return nullptr;
        auto* Comp = NewObject<UStaticMeshComponent>(Owner);
        Comp->ComponentTags.Add(TagTransientFX);
        Comp->SetupAttachment(Parent);
        Comp->SetStaticMesh(Mesh);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetCastShadow(false);
        Comp->bReceivesDecals = false;
        Comp->bVisibleInRayTracing = false;
        Comp->bAffectDynamicIndirectLighting = false;
        Comp->bAffectDistanceFieldLighting = false;
        Comp->SetCanEverAffectNavigation(false);
        Comp->SetCullDistance(CullDistCM);
        if (Mat)
        {
            OutMID = UMaterialInstanceDynamic::Create(Mat, Comp);
            Comp->SetMaterial(0, OutMID);
        }
        Comp->RegisterComponent();
        return Comp;
    }

    float EaseOutCubic(float X)
    {
        const float T = 1.f - FMath::Clamp(X, 0.f, 1.f);
        return 1.f - T * T * T;
    }
}

void FM16DawnActiveWaveVFX::DestroyAll()
{
    auto Kill = [](auto& WeakComp)
    {
        if (auto* Comp = WeakComp.Get())
        {
            Comp->DestroyComponent();
        }
        WeakComp.Reset();
    };
    for (FM16DawnHealHaloRig& Halo : HealHalos)
    {
        Kill(Halo.HaloMesh);
        Halo.HaloMID.Reset();
    }
    HealHalos.Reset();
    Kill(FlashLight);
    Kill(PulseBurstComp);
    Kill(MotesComp);
    Kill(CurtainMesh);
    Kill(SigilMesh);
    Kill(DomeMesh);
    Kill(ShockRingMesh);
    Kill(CoreMesh);
    Kill(RootComp);
    CoreMID.Reset();
    ShockRingMID.Reset();
    DomeMID.Reset();
    SigilMID.Reset();
    CurtainMID.Reset();
}

UM16DawnVerdictComponent::UM16DawnVerdictComponent()
{
    SetIsReplicatedByDefault(true);
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void UM16DawnVerdictComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UM16DawnVerdictComponent, State);
}

double UM16DawnVerdictComponent::ServerClock() const
{
    const UWorld* W = GetWorld();
    const AGameStateBase* GS = W ? W->GetGameState() : nullptr;
    return GS ? GS->GetServerWorldTimeSeconds() : (W ? W->GetTimeSeconds() : 0.0);
}

const UColdSteelStatusModel* UM16DawnVerdictComponent::ResolveModel() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return Profile.Get();
    if (Char->HasAuthority())
    {
        if (const UColdSteelStatusModel* Auth = ColdSteelAuthority::ForPawn(Char))
            return Auth;
        if (const UColdSteelStatusModel* Shadow = Char->GetNetShadowProfile())
            return Shadow;
    }
    if (Profile.IsValid())
        return Profile.Get();
    if (Char->IsLocallyControlled() && Char->GetGameInstance())
        return Char->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    return nullptr;
}

bool UM16DawnVerdictComponent::NoAbilityCooldown() const
{
    const UColdSteelStatusModel* Model = ResolveModel();
    return Model && Model->HasNoAbilityCooldown();
}

bool UM16DawnVerdictComponent::IsEquippedOnAuthority(FString* OutInstance) const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return false;
    if (const auto* Health = Char->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
        return false;
    const UColdSteelStatusModel* AuthModel = ResolveModel();
    if (!AuthModel || AuthModel->ActiveProductionTool())
        return false;
    const FColdSteelItem* Item = AuthModel->ActiveFirearm();
    const UGunsmithSystem* Gunsmith = Char->GetGameInstance()
        ? Char->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
    if (!Item || !M16DawnVerdict::InstalledOnItem(*Item, Gunsmith))
        return false;
    if (OutInstance)
        *OutInstance = Item->InstanceId;
    return true;
}

bool UM16DawnVerdictComponent::IsEquipped() const
{
    if (const auto* Char = Cast<AFPSGAMECharacter>(GetOwner()))
    {
        if (Char->HasAuthority())
            return IsEquippedOnAuthority();
        if (Char->IsLocallyControlled())
            return Profile.IsValid() ? bLocalEquipped : State.bEquipped;
    }
    return State.bEquipped;
}

float UM16DawnVerdictComponent::StackDecayRemainingSeconds() const
{
    if (State.Stacks == 0 || State.DecayEndServerTime <= 0.0)
        return 0.f;
    return static_cast<float>(FMath::Max(0.0, State.DecayEndServerTime - ServerClock()));
}

float UM16DawnVerdictComponent::WaveCooldownRemainingSeconds() const
{
    if (NoAbilityCooldown() || State.WaveCooldownEndServerTime <= 0.0)
        return 0.f;
    return static_cast<float>(FMath::Max(0.0, State.WaveCooldownEndServerTime - ServerClock()));
}

bool UM16DawnVerdictComponent::IsWaveReady() const
{
    return IsEquipped()
        && State.Stacks >= M16DawnVerdict::MaxCadenceStacks
        && !IsWaveCooldownActive();
}

float UM16DawnVerdictComponent::GetCritDamageBonus() const
{
    if (!IsEquipped() || State.Stacks == 0)
        return 0.f;
    return static_cast<float>(FMath::Min<int32>(State.Stacks, M16DawnVerdict::MaxCadenceStacks))
        * M16DawnVerdict::CritDamageBonusPerStack;
}

float UM16DawnVerdictComponent::GetBurstDelayMultiplier() const
{
    if (!IsEquipped() || State.Stacks == 0)
        return 1.f;
    const float Reduction = static_cast<float>(FMath::Min<int32>(State.Stacks, M16DawnVerdict::MaxCadenceStacks))
        * M16DawnVerdict::BurstDelayReductionPerStack;
    return FMath::Clamp(1.f - Reduction, 0.25f, 1.f);
}

const UM16DawnVerdictComponent* UM16DawnVerdictComponent::FromActor(const AActor* Actor)
{
    return IsValid(Actor) ? Actor->FindComponentByClass<UM16DawnVerdictComponent>() : nullptr;
}

float UM16DawnVerdictComponent::CritDamageBonusFor(const AActor* Actor)
{
    const auto* Comp = FromActor(Actor);
    return Comp ? Comp->GetCritDamageBonus() : 0.f;
}

float UM16DawnVerdictComponent::BurstDelayMultiplierFor(const AActor* Actor)
{
    const auto* Comp = FromActor(Actor);
    return Comp ? Comp->GetBurstDelayMultiplier() : 1.f;
}

void UM16DawnVerdictComponent::Configure(const UColdSteelStatusModel* InProfile)
{
    Profile = InProfile;
    const FColdSteelItem* Item = InProfile && !InProfile->ActiveProductionTool() ? InProfile->ActiveFirearm() : nullptr;
    const UGunsmithSystem* Gunsmith = InProfile && InProfile->GetGameInstance()
        ? InProfile->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
    const bool bNowEquipped = Item && M16DawnVerdict::InstalledOnItem(*Item, Gunsmith);
    const FString NowInstance = bNowEquipped ? Item->InstanceId : FString();

    if (GetOwner() && GetOwner()->HasAuthority())
    {
        bool bDirty = false;
        if (State.bEquipped != bNowEquipped)
        {
            State.bEquipped = bNowEquipped;
            bDirty = true;
        }
        if (State.EquippedInstance != NowInstance)
        {
            State.EquippedInstance = NowInstance;
            bDirty = true;
        }

        // Switching away or swapping to another rifle instance resets active Sacred Cadence stacks & pending bursts,
        // while keeping any active 10 s internal cooldown so weapon-swapping cannot bypass CD!
        const bool bChangedRifle = !bNowEquipped
            || (!State.StackOwnerInstance.IsEmpty() && State.StackOwnerInstance != NowInstance);
        if (bChangedRifle)
        {
            RecentBursts.Reset();
            if (State.Stacks != 0 || State.DecayEndServerTime > 0.0)
            {
                State.Stacks = 0;
                State.DecayEndServerTime = 0.0;
                if (UWorld* W = GetWorld())
                    W->GetTimerManager().ClearTimer(DecayTimerHandle);
                bDirty = true;
            }
            if (State.StackOwnerInstance != NowInstance)
            {
                State.StackOwnerInstance = NowInstance;
                bDirty = true;
            }
        }
        else if (State.StackOwnerInstance.IsEmpty())
        {
            State.StackOwnerInstance = NowInstance;
            bDirty = true;
        }

        if (bDirty)
        {
            ++State.Revision;
            GetOwner()->ForceNetUpdate();
            OnStateChangedLocal();
        }
    }

    if (IsDedicatedServerComp(this))
    {
        SetComponentTickEnabled(false);
        return;
    }

    if (bNowEquipped != bLocalEquipped)
    {
        bLocalEquipped = bNowEquipped;
        ShotSurge = 0.f;
        FirstPersonMIDs = FM16DawnMeshMIDSet();
        ThirdPersonMIDs.Reset();
        CachedWorldMeshes.Reset();
        bWorldMeshesDirty = true;
        if (!bLocalEquipped)
        {
            HideVentRadiance();
            bWasReadyClient = false;
        }
    }

    if (bLocalEquipped)
    {
        EnsureClientAssetsLoaded();
        WakePresentationTick();
    }
    else if (ActiveWaves.IsEmpty())
    {
        RefreshCachedWorldMeshes();
        if (CachedWorldMeshes.IsEmpty())
            SetComponentTickEnabled(false);
    }
}

void UM16DawnVerdictComponent::NotifyBurstStarted(uint32 FirstShotSequence, uint8 BurstCount)
{
    if (FirstShotSequence == 0 || BurstCount < M16DawnVerdict::RequiredBurstHits)
        return;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
        return;
    if (Char->HasAuthority())
    {
        RecordBurstStartAuthority(FirstShotSequence, BurstCount);
    }
    else if (Char->IsLocallyControlled())
    {
        ServerNotifyBurstStart(FirstShotSequence, BurstCount);
    }
}

void UM16DawnVerdictComponent::ServerNotifyBurstStart_Implementation(uint32 FirstShotSequence, uint8 BurstCount)
{
    if (FirstShotSequence == 0 || BurstCount < M16DawnVerdict::RequiredBurstHits || BurstCount > 6)
        return;
    RecordBurstStartAuthority(FirstShotSequence, BurstCount);
}

void UM16DawnVerdictComponent::RecordBurstStartAuthority(uint32 FirstShotSequence, uint8 BurstCount)
{
    if (!GetOwner() || !GetOwner()->HasAuthority() || !IsEquippedOnAuthority())
        return;
    const double Now = ServerClock();
    // Prune stale bursts older than 8 s (max bullet flight time is <0.6 s)
    RecentBursts.RemoveAll([Now](const FM16DawnBurstWindow& B) { return (Now - B.CreatedAt) > 8.0; });
    for (const FM16DawnBurstWindow& Existing : RecentBursts)
    {
        if (Existing.FirstSequence == FirstShotSequence)
            return;
    }
    if (RecentBursts.Num() >= MaxRecentBursts)
        RecentBursts.RemoveAt(0);
    FM16DawnBurstWindow Win;
    Win.FirstSequence = FirstShotSequence;
    Win.ExpectedCount = FMath::Max<uint8>(BurstCount, M16DawnVerdict::RequiredBurstHits);
    Win.CreatedAt = Now;
    RecentBursts.Add(MoveTemp(Win));
}

void UM16DawnVerdictComponent::NotifyShot()
{
    if (IsDedicatedServerComp(this))
        return;
    ShotSurge = FMath::Min(1.f, ShotSurge + 0.34f);
    WakePresentationTick();
}

void UM16DawnVerdictComponent::NotifyBulletHitAuthority(
    uint32 FireSequence,
    const FVector& ImpactLocation,
    AActor* HitActor,
    UColdSteelStatusModel* AuthorityModel)
{
    auto* Shooter = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Shooter || !Shooter->HasAuthority() || !IsEquippedOnAuthority() || !IsValid(HitActor))
        return;

    // Only real combat enemies (non-friendly monsters) or shooting-range practice targets build Sacred Cadence!
    const bool bPracticeTarget = HitActor->IsA<AFPSPracticeTarget>();
    const bool bHostileMonster = !bPracticeTarget
        && !HolyLightTargets::IsFriendly(HitActor)
        && HitActor->FindComponentByClass<UMonsterCombatComponent>() != nullptr;
    if (!bPracticeTarget && !bHostileMonster)
        return;

    const double Now = ServerClock();
    RecentBursts.RemoveAll([Now](const FM16DawnBurstWindow& B) { return (Now - B.CreatedAt) > 8.0; });

    FM16DawnBurstWindow* MatchingBurst = nullptr;
    if (FireSequence > 0)
    {
        for (int32 I = RecentBursts.Num() - 1; I >= 0; --I)
        {
            FM16DawnBurstWindow& B = RecentBursts[I];
            if (FireSequence >= B.FirstSequence && FireSequence < B.FirstSequence + B.ExpectedCount)
            {
                MatchingBurst = &B;
                break;
            }
        }
        // Defensive fallback for remote clients if a hit packet somehow arrives before ServerNotifyBurstStart
        if (!MatchingBurst)
        {
            if (RecentBursts.Num() >= MaxRecentBursts)
                RecentBursts.RemoveAt(0);
            FM16DawnBurstWindow Fallback;
            Fallback.FirstSequence = FireSequence;
            Fallback.ExpectedCount = M16DawnVerdict::RequiredBurstHits;
            Fallback.CreatedAt = Now;
            MatchingBurst = &RecentBursts.Add_GetRef(MoveTemp(Fallback));
        }
    }
    else
    {
        return;
    }

    if (!MatchingBurst || MatchingBurst->bResolved)
        return;
    if (MatchingBurst->HitSequences.Contains(FireSequence))
        return; // Deduplicate piercing / multi-component hits from the same bullet!

    MatchingBurst->HitSequences.Add(FireSequence);
    if (MatchingBurst->HitSequences.Num() < M16DawnVerdict::RequiredBurstHits)
        return;

    // Complete 3-round burst hit confirmed!
    MatchingBurst->bResolved = true;

    const bool bAlreadyMaxStacks = (State.Stacks >= M16DawnVerdict::MaxCadenceStacks);
    const bool bWaveOffCooldown = NoAbilityCooldown() || !IsWaveCooldownActive();

    if (bAlreadyMaxStacks && bWaveOffCooldown)
    {
        // Trigger 3.5 m Radiant Purification Wave! Zero mana cost, starts 10 s internal CD, refreshes 5 s stack decay.
        UColdSteelStatusModel* Model = AuthorityModel;
        if (!Model)
            Model = ColdSteelAuthority::ForPawn(Shooter);
        if (!Model && Shooter->IsLocallyControlled() && Shooter->GetGameInstance())
            Model = Shooter->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();

        State.WaveCooldownEndServerTime = NoAbilityCooldown()
            ? 0.0
            : (Now + static_cast<double>(M16DawnVerdict::WaveCooldownSeconds));
        State.DecayEndServerTime = Now + static_cast<double>(M16DawnVerdict::StackDecaySeconds);
        ScheduleDecayTimerAuthority(M16DawnVerdict::StackDecaySeconds);
        if (!NoAbilityCooldown())
            ScheduleCooldownTimerAuthority(M16DawnVerdict::WaveCooldownSeconds);

        ++State.Revision;
        Shooter->ForceNetUpdate();
        OnStateChangedLocal();

        DetonatePurificationWaveAuthority(ImpactLocation, HitActor, Model);
    }
    else
    {
        // Grant +1 stack (max 5) and refresh the 5.0 s single-layer decay timer!
        if (State.Stacks < M16DawnVerdict::MaxCadenceStacks)
            ++State.Stacks;
        State.DecayEndServerTime = Now + static_cast<double>(M16DawnVerdict::StackDecaySeconds);
        ScheduleDecayTimerAuthority(M16DawnVerdict::StackDecaySeconds);

        ++State.Revision;
        Shooter->ForceNetUpdate();
        OnStateChangedLocal();
    }
}

void UM16DawnVerdictComponent::DetonatePurificationWaveAuthority(
    const FVector& ImpactLocation,
    AActor* PrimaryHitActor,
    UColdSteelStatusModel* AuthorityModel)
{
    auto* Shooter = Cast<AFPSGAMECharacter>(GetOwner());
    UWorld* World = GetWorld();
    if (!Shooter || !Shooter->HasAuthority() || !World)
        return;

    const FVector Center = ImpactLocation.IsNearlyZero() && IsValid(PrimaryHitActor)
        ? PrimaryHitActor->GetActorLocation()
        : ImpactLocation;
    const FVector GroundPos = SampleGroundPoint(Center, PrimaryHitActor);
    const float Radius = M16DawnVerdict::WaveRadiusCM;

    // 1. Compute Magic Damage scaling with INT (primary) and WIS/SPI (secondary) + MATK + weapon enhancement (+8%/lv) + 15% innate magic pen
    double Matk = 0.0, IntVal = 0.0, WisVal = 0.0;
    double CritChance = 2.0, CritDamageBonus = 0.5, MagicDamageBonus = 0.0, MagicPen = M16DawnVerdict::WaveInnateMagicPen;
    double EnhanceScale = 1.0;
    if (AuthorityModel)
    {
        Matk = AuthorityModel->Derived(TEXT("matk"));
        IntVal = AuthorityModel->Attribute(TEXT("int"));
        WisVal = AuthorityModel->Attribute(TEXT("wis"));
        CritChance = AuthorityModel->Derived(TEXT("crit"));
        CritDamageBonus = AuthorityModel->CriticalStrikeEffect().CriticalDamageBonus;
        MagicDamageBonus = AuthorityModel->SetEffect(TEXT("magicDamage"));
        if (const FColdSteelItem* Item = AuthorityModel->ActiveFirearm())
        {
            const double EnhLevel = FMath::Clamp(ColdSteelInventory::Number(*Item, TEXT("enhanceLevel"), 0.0), 0.0, 15.0);
            EnhanceScale = 1.0 + EnhLevel * M16DawnVerdict::WaveEnhanceScalePerLevel;
            if (auto* Enh = Shooter->GetGameInstance() ? Shooter->GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>() : nullptr)
            {
                MagicPen = FMath::Clamp(
                    M16DawnVerdict::WaveInnateMagicPen
                    + Enh->CraftEffect(*Item, TEXT("magicPenetrationPercent"))
                    + Enh->Effect(*Item, TEXT("magicPenetrationPercent")),
                    0.0, 0.95);
            }
        }
    }

    const float BaseMagicDamage = FMath::Max(1.f, FMath::FloorToFloat(static_cast<float>(
        (M16DawnVerdict::WaveBaseFlatDamage
        + Matk * M16DawnVerdict::WaveMatkScale
        + IntVal * M16DawnVerdict::WaveIntScale
        + WisVal * M16DawnVerdict::WaveWisScale) * EnhanceScale)));

    ColdSteelAuthority::FScope AuthScope(AuthorityModel);
    UWardBreakableGlass::BreakInRadius(World, Center, Radius, Shooter);

    // 2. Overlap hostile enemies & friendly units within exact 3.5 m (350 cm) sphere
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_Pawn);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(M16DawnPurificationWave), false, Shooter);
    Query.AddIgnoredActor(Shooter);
    if (AActor* Mount = Shooter->GetAttachParentActor())
        Query.AddIgnoredActor(Mount);

    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps, Center, FQuat::Identity, Objects, FCollisionShape::MakeSphere(Radius), Query);

    TSet<AActor*> SeenEnemies;
    TArray<AActor*> FriendlyCandidates;
    TSet<AActor*> SeenFriendlies;

    // Explicitly include Shooter if standing within 3.5 m of the wave detonation
    if (HolyLightTargets::IsAlive(Shooter) && FVector::DistSquared(Center, Shooter->GetActorLocation()) <= FMath::Square(Radius + 45.f))
    {
        SeenFriendlies.Add(Shooter);
        FriendlyCandidates.Add(Shooter);
    }

    auto TryDamageMonster = [&](AActor* Enemy, bool bSkipOcclusion) -> float
    {
        if (!IsValid(Enemy) || Enemy == Shooter || SeenEnemies.Contains(Enemy) || HolyLightTargets::IsFriendly(Enemy))
            return 0.f;
        SeenEnemies.Add(Enemy);
        auto* Combat = Enemy->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead())
            return 0.f;
        if (!bSkipOcclusion)
        {
            float Dist = 0.f;
            if (!MagicOcclusion::BlastExposure(World, Shooter, Enemy, Center, Radius, Query, Dist))
                return 0.f;
        }
        bool bCritical = false;
        const CombatFormulaRuntime::MagicHit MagicCtx{ CritChance, CritDamageBonus, MagicPen, MagicDamageBonus, &bCritical, false };
        TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit, &MagicCtx);

        const FVector VictimPos = Enemy->GetActorLocation();
        const FVector Dir = (VictimPos - Center).GetSafeNormal();
        FHitResult Hit(Enemy, Cast<UPrimitiveComponent>(Enemy->GetRootComponent()), VictimPos, -Dir);
        Hit.TraceStart = Center;
        Hit.TraceEnd = VictimPos;

        const float Applied = UGameplayStatics::ApplyPointDamage(
            Enemy, BaseMagicDamage, Dir, Hit, Shooter->GetController(), Shooter, UHolyLightDamage::StaticClass());
        if (Applied > 0.f)
            ColdSteelSpellFeedback::NotifyHit(Shooter, Enemy, Applied, *Combat, bCritical, true, EStaffSpellElement::Light);
        return Applied;
    };

    float PeakWaveDamage = 0.f;

    // Ensure directly struck hostile target is evaluated first even on tight cover corners
    if (IsValid(PrimaryHitActor) && PrimaryHitActor->FindComponentByClass<UMonsterCombatComponent>())
    {
        PeakWaveDamage = FMath::Max(PeakWaveDamage, TryDamageMonster(PrimaryHitActor, true));
    }

    for (const FOverlapResult& Ov : Overlaps)
    {
        AActor* Actor = Ov.GetActor();
        if (!IsValid(Actor) || Actor == Shooter->GetAttachParentActor())
            continue;

        if (HolyLightTargets::IsFriendly(Actor))
        {
            if (!SeenFriendlies.Contains(Actor) && HolyLightTargets::IsAlive(Actor)
                && FVector::DistSquared(Center, Actor->GetActorLocation()) <= FMath::Square(Radius + 55.f))
            {
                SeenFriendlies.Add(Actor);
                FriendlyCandidates.Add(Actor);
            }
            continue;
        }

        if (UWardBreakableGlass::IntactPane(Actor))
        {
            if (auto* Pane = UWardBreakableGlass::IntactPane(Actor))
                Pane->BreakAt(Pane->GetComponentLocation(), Pane->GetComponentLocation() - Center);
            continue;
        }

        PeakWaveDamage = FMath::Max(PeakWaveDamage, TryDamageMonster(Actor, false));
    }

    // Also hit shooting-range AFPSPracticeTarget actors within 3.5 m so training range validates damage & healing!
    for (TActorIterator<AFPSPracticeTarget> It(World); It; ++It)
    {
        AFPSPracticeTarget* Target = *It;
        if (!IsValid(Target))
            continue;
        const FVector TargetCenter = Target->GetActorLocation() + FVector(0.f, 0.f, 120.f);
        if (FVector::DistSquared(Center, TargetCenter) > FMath::Square(Radius + 60.f)
            && FVector::DistSquared(Center, Target->GetActorLocation()) > FMath::Square(Radius + 60.f))
        {
            continue;
        }
        const bool bTargetCrit = (FMath::FRand() * 100.0) < FMath::Clamp(CritChance, 0.0, 100.0);
        const float TargetDamage = FMath::Max(1.f, FMath::FloorToFloat(static_cast<float>(
            double(BaseMagicDamage) * (1.0 + MagicDamageBonus) * (bTargetCrit ? (1.0 + CritDamageBonus) : 1.0))));
        const FVector Dir = (TargetCenter - Center).GetSafeNormal();
        FHitResult Hit(Target, Cast<UPrimitiveComponent>(Target->GetRootComponent()), TargetCenter, -Dir);
        Hit.TraceStart = Center;
        Hit.TraceEnd = TargetCenter;
        UGameplayStatics::ApplyPointDamage(
            Target, TargetDamage, Dir, Hit, Shooter->GetController(), Shooter, UHolyLightDamage::StaticClass());
        PeakWaveDamage = FMath::Max(PeakWaveDamage, TargetDamage);
    }

    // 3. Heal ALL living friendly units within 3.5 m for 25% of the wave's magic damage!
    const float ReferenceDamage = (PeakWaveDamage > 0.f)
        ? PeakWaveDamage
        : FMath::Max(1.f, FMath::FloorToFloat(static_cast<float>(double(BaseMagicDamage) * (1.0 + MagicDamageBonus))));
    const float HealAmount = FMath::Max(1.f, FMath::FloorToFloat(ReferenceDamage * M16DawnVerdict::WaveHealRatio));

    TArray<FVector_NetQuantize> HealedAllyLocations;
    HealedAllyLocations.Reserve(FMath::Min(FriendlyCandidates.Num(), 16));
    for (AActor* Ally : FriendlyCandidates)
    {
        if (!IsValid(Ally) || !HolyLightTargets::IsAlive(Ally))
            continue;
        const float ActualHealed = HolyLightTargets::Heal(Ally, HealAmount);
        if (ActualHealed > 0.f)
        {
            Ally->ForceNetUpdate();
        }
        // Spawn ascending sanctuary heal halo on every friendly unit bathed in the 3.5 m purification wave!
        if (HealedAllyLocations.Num() < 16)
        {
            HealedAllyLocations.Add(SampleGroundPoint(Ally->GetActorLocation(), Ally));
        }
    }

    // 4. Replicate 7-layer AAA Purification Wave VFX + Audio to all nearby clients (zero DS visuals)
    MulticastSpawnPurificationWave(Center, GroundPos, HealedAllyLocations);
}

void UM16DawnVerdictComponent::ScheduleDecayTimerAuthority(float DelaySeconds)
{
    UWorld* W = GetWorld();
    if (!W || !GetOwner() || !GetOwner()->HasAuthority())
        return;
    W->GetTimerManager().ClearTimer(DecayTimerHandle);
    if (State.Stacks > 0 && DelaySeconds > 0.f)
    {
        W->GetTimerManager().SetTimer(
            DecayTimerHandle, this, &UM16DawnVerdictComponent::OnStackDecayTimerFired,
            DelaySeconds, false);
    }
}

void UM16DawnVerdictComponent::ScheduleCooldownTimerAuthority(float DelaySeconds)
{
    UWorld* W = GetWorld();
    if (!W || !GetOwner() || !GetOwner()->HasAuthority())
        return;
    W->GetTimerManager().ClearTimer(CooldownTimerHandle);
    if (DelaySeconds > 0.f)
    {
        W->GetTimerManager().SetTimer(
            CooldownTimerHandle, this, &UM16DawnVerdictComponent::OnWaveCooldownExpired,
            DelaySeconds + 0.02f, false);
    }
}

void UM16DawnVerdictComponent::OnStackDecayTimerFired()
{
    if (!GetOwner() || !GetOwner()->HasAuthority())
        return;
    if (State.Stacks == 0)
    {
        State.DecayEndServerTime = 0.0;
        return;
    }

    // Single-layer rolling decay: expiry decrements ONLY ONE stack, and immediately restarts 5.0 s if Stacks > 0!
    --State.Stacks;
    if (State.Stacks > 0)
    {
        State.DecayEndServerTime = ServerClock() + static_cast<double>(M16DawnVerdict::StackDecaySeconds);
        ScheduleDecayTimerAuthority(M16DawnVerdict::StackDecaySeconds);
    }
    else
    {
        State.DecayEndServerTime = 0.0;
    }

    ++State.Revision;
    GetOwner()->ForceNetUpdate();
    OnStateChangedLocal();
}

void UM16DawnVerdictComponent::OnWaveCooldownExpired()
{
    if (!GetOwner() || !GetOwner()->HasAuthority())
        return;
    State.WaveCooldownEndServerTime = 0.0;
    ++State.Revision;
    GetOwner()->ForceNetUpdate();
    OnStateChangedLocal();
}

void UM16DawnVerdictComponent::ReduceCooldownAuthority(float Seconds)
{
    if (!GetOwner() || !GetOwner()->HasAuthority() || Seconds <= 0.f || State.WaveCooldownEndServerTime <= 0.0)
        return;
    const double Now = ServerClock();
    const double Rem = State.WaveCooldownEndServerTime - Now;
    if (Rem <= 0.0)
    {
        OnWaveCooldownExpired();
        return;
    }
    const double NewRem = FMath::Max(0.0, Rem - static_cast<double>(Seconds));
    if (NewRem <= 0.01)
    {
        OnWaveCooldownExpired();
    }
    else
    {
        State.WaveCooldownEndServerTime = Now + NewRem;
        ScheduleCooldownTimerAuthority(static_cast<float>(NewRem));
        ++State.Revision;
        GetOwner()->ForceNetUpdate();
        OnStateChangedLocal();
    }
}

void UM16DawnVerdictComponent::HandleOwnerDeath()
{
    if (GetOwner() && GetOwner()->HasAuthority())
    {
        RecentBursts.Reset();
        if (UWorld* W = GetWorld())
        {
            W->GetTimerManager().ClearTimer(DecayTimerHandle);
            W->GetTimerManager().ClearTimer(CooldownTimerHandle);
        }
        if (State.Stacks != 0 || State.DecayEndServerTime > 0.0 || State.WaveCooldownEndServerTime > 0.0)
        {
            State.Stacks = 0;
            State.DecayEndServerTime = 0.0;
            State.WaveCooldownEndServerTime = 0.0;
            ++State.Revision;
            GetOwner()->ForceNetUpdate();
        }
    }
    ShotSurge = 0.f;
    bWasReadyClient = false;
    HideVentRadiance();
    OnStateChangedLocal();
}

void UM16DawnVerdictComponent::NotifyWorldWeaponChanged()
{
    if (IsDedicatedServerComp(this))
    {
        SetComponentTickEnabled(false);
        return;
    }
    FirstPersonMIDs = FM16DawnMeshMIDSet();
    ThirdPersonMIDs.Reset();
    CachedWorldMeshes.Reset();
    bWorldMeshesDirty = true;
    RefreshCachedWorldMeshes();

    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bLocal1P = Char && Char->IsLocallyControlled() && M16DawnVerdict::InstalledOn(Char->AKMViewmodel);
    if (bLocal1P || bLocalEquipped || !CachedWorldMeshes.IsEmpty() || !ActiveWaves.IsEmpty())
    {
        EnsureClientAssetsLoaded();
        WakePresentationTick();
    }
    else
    {
        HideVentRadiance();
        SetComponentTickEnabled(false);
    }
}

void UM16DawnVerdictComponent::OnRep_State()
{
    const bool bFirstRep = !bReceivedInitialState;
    bReceivedInitialState = true;
    if (bFirstRep)
        bWasReadyClient = IsWaveReady();
    OnStateChangedLocal();
}

void UM16DawnVerdictComponent::OnStateChangedLocal()
{
    if (IsDedicatedServerComp(this))
        return;

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bReadyNow = IsWaveReady();
    if (Char && Char->IsLocallyControlled())
    {
        UStatusEffectsComponent::Notify(Char);
        if (bReadyNow && !bWasReadyClient)
        {
            EnsureClientAssetsLoaded();
            if (ReadyChimeSound)
                UGameplayStatics::PlaySound2D(this, ReadyChimeSound, 0.72f, 1.0f);
        }
    }
    bWasReadyClient = bReadyNow;
    WakePresentationTick();
}

void UM16DawnVerdictComponent::WakePresentationTick()
{
    if (IsDedicatedServerComp(this))
    {
        SetComponentTickEnabled(false);
        return;
    }
    SetComponentTickInterval(0.f);
    SetComponentTickEnabled(true);
}

void UM16DawnVerdictComponent::EnsureClientAssetsLoaded()
{
    if (IsDedicatedServerComp(this) || bAssetsPreloaded)
        return;
    bAssetsPreloaded = true;

    auto LoadSM  = [](const TCHAR* P) { return LoadObject<UStaticMesh>(nullptr, P); };
    auto LoadMat = [](const TCHAR* P) { return LoadObject<UMaterialInterface>(nullptr, P); };
    auto LoadSnd = [](const TCHAR* P) { return LoadObject<USoundBase>(nullptr, P); };

    WaveDomeMesh      = LoadSM(M16DawnVerdict::WaveDomeMeshPath);
    WaveSigilMesh     = LoadSM(M16DawnVerdict::WaveSigilMeshPath);
    WaveShockRingMesh = LoadSM(M16DawnVerdict::WaveShockRingMeshPath);
    WaveCurtainMesh   = LoadSM(M16DawnVerdict::WaveCurtainMeshPath);
    WaveCoreMesh      = LoadSM(M16DawnVerdict::WaveCoreMeshPath);
    HealHaloMesh      = LoadSM(M16DawnVerdict::HealHaloMeshPath);
    VentRadianceMesh  = LoadSM(M16DawnVerdict::VentRadianceMeshPath);

    WaveDomeMat      = LoadMat(M16DawnVerdict::WaveDomeMatPath);
    WaveSigilMat     = LoadMat(M16DawnVerdict::WaveSigilMatPath);
    WaveShockRingMat = LoadMat(M16DawnVerdict::WaveShockRingMatPath);
    WaveCurtainMat   = LoadMat(M16DawnVerdict::WaveCurtainMatPath);
    WaveCoreMat      = LoadMat(M16DawnVerdict::WaveCoreMatPath);
    HealHaloMat      = LoadMat(M16DawnVerdict::HealHaloMatPath);
    VentRadianceMat  = LoadMat(M16DawnVerdict::VentRadianceMatPath);

    WavePulseNiagara = LoadObject<UNiagaraSystem>(nullptr, M16DawnVerdict::WavePulseNiagaraPath);
    WaveMotesNiagara = LoadObject<UNiagaraSystem>(nullptr, M16DawnVerdict::WaveMotesNiagaraPath);

    WaveSound2D     = LoadSnd(M16DawnVerdict::WaveSound2DPath);
    WaveSound3D     = LoadSnd(M16DawnVerdict::WaveSound3DPath);
    ReadyChimeSound = LoadSnd(M16DawnVerdict::ReadyChimeSoundPath);
    AllyHealSound2D = LoadSnd(M16DawnVerdict::AllyHealSound2DPath);
    AllyHealSound3D = LoadSnd(M16DawnVerdict::AllyHealSound3DPath);
    WaveAttenuation = LoadObject<USoundAttenuation>(nullptr, M16DawnVerdict::WaveAttenuationPath);
}

void UM16DawnVerdictComponent::RefreshCachedWorldMeshes()
{
    CachedWorldMeshes.Reset();
    bWorldMeshesDirty = false;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->GetRootComponent())
        return;
    TArray<USceneComponent*> Children;
    Char->GetRootComponent()->GetChildrenComponents(true, Children);
    for (USceneComponent* Child : Children)
    {
        auto* Skel = Cast<USkeletalMeshComponent>(Child);
        if (Skel && Skel != Char->AKMViewmodel && M16DawnVerdict::InstalledOn(Skel))
            CachedWorldMeshes.Add(Skel);
    }
    if (const UWorld* W = GetWorld())
        NextWorldMeshScanTime = static_cast<float>(W->GetTimeSeconds()) + 1.0f;
}

void UM16DawnVerdictComponent::PushParametersToMesh(
    USkeletalMeshComponent* Mesh,
    FM16DawnMeshMIDSet& Cache,
    float ReadyGlow,
    float CooldownDim,
    float Surge,
    float AdsDim)
{
    if (!IsValid(Mesh) || !M16DawnVerdict::InstalledOn(Mesh))
        return;

    const bool bCacheDetached = (Cache.Mesh.Get() != Mesh) || !IsValid(Cache.Crystal) || !IsValid(Cache.Emissive);
    if (bCacheDetached)
    {
        Cache = FM16DawnMeshMIDSet();
        Cache.Mesh = Mesh;
    }

    UMaterialInstanceDynamic* CrystalMID = EnsureSlotMID(Mesh, SlotDawnCrystal, Cache.Crystal);
    UMaterialInstanceDynamic* EmissiveMID = EnsureSlotMID(Mesh, SlotDawnEmissive, Cache.Emissive);

    const bool bChanged = bCacheDetached
        || FMath::Abs(ReadyGlow - Cache.LastReady) > 0.004f
        || FMath::Abs(CooldownDim - Cache.LastCooldownDim) > 0.004f
        || FMath::Abs(Surge - Cache.LastSurge) > 0.004f
        || FMath::Abs(AdsDim - Cache.LastAdsDim) > 0.004f;
    if (!bChanged)
        return;

    auto ApplyTo = [&](UMaterialInstanceDynamic* MID)
    {
        if (!MID)
            return;
        MID->SetScalarParameterValue(ParamDawnReadyGlow, ReadyGlow);
        MID->SetScalarParameterValue(ParamDawnCooldownDim, CooldownDim);
        MID->SetScalarParameterValue(ParamDawnSurge, Surge);
        MID->SetScalarParameterValue(ParamAdsDim, AdsDim);
    };
    ApplyTo(CrystalMID);
    ApplyTo(EmissiveMID);

    Cache.LastReady = ReadyGlow;
    Cache.LastCooldownDim = CooldownDim;
    Cache.LastSurge = Surge;
    Cache.LastAdsDim = AdsDim;
}

void UM16DawnVerdictComponent::UpdateVentRadiance(
    USkeletalMeshComponent* Mesh,
    TWeakObjectPtr<UStaticMeshComponent>& CompSlot,
    TObjectPtr<UMaterialInstanceDynamic>& MIDSlot,
    float& LastIntensity,
    float& LastAdsDim,
    bool bVisible,
    bool bFirstPerson,
    float ReadyIntensity,
    float AdsDim)
{
    const bool bWantVisible = bVisible && ReadyIntensity > 0.02f && IsValid(Mesh) && Mesh->IsVisible()
        && Mesh->DoesSocketExist(SocketWeaponRoot);

    UStaticMeshComponent* Comp = CompSlot.Get();
    if (!bWantVisible)
    {
        if (IsValid(Comp) && Comp->IsVisible())
            Comp->SetVisibility(false, true);
        LastIntensity = -1.f;
        LastAdsDim = -1.f;
        return;
    }

    EnsureClientAssetsLoaded();
    if (!VentRadianceMesh || !VentRadianceMat)
        return;

    bool bForcePush = false;
    if (!IsValid(Comp))
    {
        UMaterialInstanceDynamic* NewMID = nullptr;
        Comp = SpawnTransientVFXMesh(GetOwner(), Mesh, VentRadianceMesh, VentRadianceMat, NewMID, Vent3PCullDistCM);
        if (!Comp)
            return;
        Comp->AttachToComponent(Mesh, FAttachmentTransformRules::SnapToTargetNotIncludingScale, SocketWeaponRoot);
        // Compensate dynamically for WPN_root bone scale (1.0 on SK_M16_DawnVerdict_Manny vs 100.0 on some rifles)
        // so SM_M16Dawn_VentRadiance ALWAYS aligns to exact millimetre cooling vents!
        const FVector SocketScale = Mesh->GetSocketTransform(SocketWeaponRoot, RTS_Component).GetScale3D();
        const float InvS = (SocketScale.GetAbsMax() > 10.f) ? (1.f / SocketScale.GetAbsMax()) : 1.f;
        Comp->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
        Comp->SetRelativeScale3D(FVector(InvS));
        CompSlot = Comp;
        MIDSlot = NewMID;
        bForcePush = true;
    }
    else if (Comp->GetAttachParent() != Mesh)
    {
        Comp->AttachToComponent(Mesh, FAttachmentTransformRules::SnapToTargetNotIncludingScale, SocketWeaponRoot);
        const FVector SocketScale = Mesh->GetSocketTransform(SocketWeaponRoot, RTS_Component).GetScale3D();
        const float InvS = (SocketScale.GetAbsMax() > 10.f) ? (1.f / SocketScale.GetAbsMax()) : 1.f;
        Comp->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
        Comp->SetRelativeScale3D(FVector(InvS));
        bForcePush = true;
    }

    // Mirror parent rifle visibility so local third-person toggle displays 3P vent radiance properly
    const EFirstPersonPrimitiveType DesiredFPType = Mesh->FirstPersonPrimitiveType;
    if (Comp->FirstPersonPrimitiveType != DesiredFPType)
    {
        Comp->FirstPersonPrimitiveType = DesiredFPType;
        Comp->MarkRenderStateDirty();
    }
    const bool bDesiredOnlyOwnerSee = bFirstPerson ? true : Mesh->bOnlyOwnerSee;
    if (Comp->bOnlyOwnerSee != bDesiredOnlyOwnerSee)
        Comp->SetOnlyOwnerSee(bDesiredOnlyOwnerSee);
    const bool bDesiredOwnerNoSee = bFirstPerson ? false : Mesh->bOwnerNoSee;
    if (Comp->bOwnerNoSee != bDesiredOwnerNoSee)
        Comp->SetOwnerNoSee(bDesiredOwnerNoSee);
    if (!Comp->IsVisible())
    {
        Comp->SetVisibility(true, true);
        bForcePush = true;
    }

    if (MIDSlot && (bForcePush
        || FMath::Abs(ReadyIntensity - LastIntensity) > 0.004f
        || FMath::Abs(AdsDim - LastAdsDim) > 0.004f))
    {
        MIDSlot->SetScalarParameterValue(ParamReadyIntensity, ReadyIntensity);
        MIDSlot->SetScalarParameterValue(ParamAdsDim, AdsDim);
        LastIntensity = ReadyIntensity;
        LastAdsDim = AdsDim;
    }
}

void UM16DawnVerdictComponent::HideVentRadiance()
{
    if (auto* C1 = VentRadiance1P.Get(); IsValid(C1))
        C1->SetVisibility(false, true);
    if (auto* C3 = VentRadiance3P.Get(); IsValid(C3))
        C3->SetVisibility(false, true);
    LastVent1PIntensity = -1.f;
    LastVent1PAdsDim = -1.f;
    LastVent3PIntensity = -1.f;
    LastVent3PAdsDim = -1.f;
}

FVector UM16DawnVerdictComponent::SampleGroundPoint(const FVector& Center, const AActor* ReferenceActor) const
{
    const UWorld* W = GetWorld();
    if (!W)
        return Center;
    // Reference Symbiotic Heart magic-circle floor probe: trace ECC_WorldStatic downward
    // and accept only walkable floor surfaces (ImpactNormal.Z >= 0.45) so walls/railings
    // never hijack the planar magic circle elevation.
    FCollisionQueryParams Params(SCENE_QUERY_STAT(M16DawnGroundSample), false, GetOwner());
    if (IsValid(ReferenceActor))
        Params.AddIgnoredActor(ReferenceActor);
    const FVector Start = Center + FVector(0.f, 0.f, 140.f);
    const FVector End = Center - FVector(0.f, 0.f, 420.f);
    TArray<FHitResult> Hits;
    if (W->LineTraceMultiByChannel(Hits, Start, End, ECC_WorldStatic, Params))
    {
        for (const FHitResult& Hit : Hits)
        {
            if (Hit.ImpactNormal.Z >= 0.45f)
                return FVector(Center.X, Center.Y, Hit.ImpactPoint.Z);
        }
    }
    if (IsValid(ReferenceActor))
    {
        const float HalfH = ReferenceActor->GetSimpleCollisionHalfHeight();
        return FVector(Center.X, Center.Y, ReferenceActor->GetActorLocation().Z - HalfH);
    }
    return Center;
}

void UM16DawnVerdictComponent::MulticastSpawnPurificationWave_Implementation(
    FVector_NetQuantize ImpactLocation,
    FVector_NetQuantize GroundLocation,
    const TArray<FVector_NetQuantize>& HealedAllyLocations)
{
    if (IsDedicatedServerComp(this))
        return;
    ShotSurge = 1.0f;
    SpawnPurificationWaveClient(FVector(ImpactLocation), FVector(GroundLocation), HealedAllyLocations);
}

void UM16DawnVerdictComponent::SpawnPurificationWaveClient(
    const FVector& ImpactLocation,
    const FVector& GroundLocation,
    const TArray<FVector_NetQuantize>& HealedAllyLocations)
{
    UWorld* World = GetWorld();
    AActor* Owner = GetOwner();
    if (!World || !Owner || IsDedicatedServerComp(this))
        return;

    EnsureClientAssetsLoaded();

    // Limit max simultaneous active waves per component to 3 for guaranteed AAA frame-time stability
    while (ActiveWaves.Num() >= 3)
    {
        ActiveWaves[0].DestroyAll();
        ActiveWaves.RemoveAt(0);
    }

    FM16DawnActiveWaveVFX Wave;
    Wave.StartTime = World->GetTimeSeconds();
    Wave.Duration = WaveVFXDurationSec;
    Wave.ImpactLocation = ImpactLocation;
    Wave.GroundLocation = GroundLocation;

    // Strictly horizontal planar root hovering +14 cm above floor (matching Symbiotic Heart
    // magic circle: Pitch=0, Roll=0, zero terrain clipping or slope tilt!).
    constexpr float PlanarHoverZ = 14.0f;
    const FVector HoverRootLoc(GroundLocation.X, GroundLocation.Y, GroundLocation.Z + PlanarHoverZ);

    auto* Root = NewObject<USceneComponent>(Owner);
    Root->ComponentTags.Add(TagTransientFX);
    Root->SetUsingAbsoluteLocation(true);
    Root->SetUsingAbsoluteRotation(true);
    Root->SetUsingAbsoluteScale(true);
    Root->RegisterComponent();
    Root->SetWorldLocationAndRotation(HoverRootLoc, FRotator::ZeroRotator);
    Wave.RootComp = Root;

    // Layer 1: 3D Impact Ignition Sunburst Crystal Core + Cathedral Starburst (anchored neatly at planar sigil heart!)
    {
        UMaterialInstanceDynamic* MID = nullptr;
        if (auto* Comp = SpawnTransientVFXMesh(Owner, Root, WaveCoreMesh, WaveCoreMat, MID, WaveVFXCullDistCM))
        {
            Comp->SetRelativeLocation(FVector(0.f, 0.f, 24.f));
            Comp->SetRelativeScale3D(FVector(0.32f));
            if (MID) MID->SetScalarParameterValue(ParamFade, 1.f);
            Wave.CoreMesh = Comp;
            Wave.CoreMID = MID;
        }
    }

    // Layer 2: Expanding 3.5 m Fresnel Golden Sacred Energy Dome + Scrolling Cathedral Voronoi Lattice
    {
        UMaterialInstanceDynamic* MID = nullptr;
        if (auto* Comp = SpawnTransientVFXMesh(Owner, Root, WaveDomeMesh, WaveDomeMat, MID, WaveVFXCullDistCM))
        {
            Comp->SetRelativeLocation(FVector::ZeroVector);
            Comp->SetRelativeScale3D(FVector(0.35f));
            if (MID)
            {
                MID->SetScalarParameterValue(ParamWaveProgress, 0.f);
                MID->SetScalarParameterValue(ParamFade, 1.f);
                MID->SetScalarParameterValue(ParamDissolve, 0.f);
            }
            Wave.DomeMesh = Comp;
            Wave.DomeMID = MID;
        }
    }

    // Layer 3: High-Velocity Razor Horizontal Shockwave Front (+2 cm above ground sigil = FloorZ + 16 cm, matching Symbiotic Heart!)
    {
        UMaterialInstanceDynamic* MID = nullptr;
        if (auto* Comp = SpawnTransientVFXMesh(Owner, Root, WaveShockRingMesh, WaveShockRingMat, MID, WaveVFXCullDistCM))
        {
            Comp->SetRelativeLocation(FVector(0.f, 0.f, 2.f));
            Comp->SetRelativeScale3D(FVector(0.28f));
            Comp->SetTranslucentSortPriority(3);
            if (MID) MID->SetScalarParameterValue(ParamFade, 1.f);
            Wave.ShockRingMesh = Comp;
            Wave.ShockRingMID = MID;
        }
    }

    // Layer 4: Counter-Rotating 2K Sacred Covenant Mandala Ground Seal (strictly horizontal plane at FloorZ + 14 cm!)
    {
        UMaterialInstanceDynamic* MID = nullptr;
        if (auto* Comp = SpawnTransientVFXMesh(Owner, Root, WaveSigilMesh, WaveSigilMat, MID, WaveVFXCullDistCM))
        {
            Comp->SetRelativeLocation(FVector::ZeroVector);
            Comp->SetRelativeScale3D(FVector(3.50f, 3.50f, 1.0f));
            Comp->SetTranslucentSortPriority(2);
            if (MID)
            {
                MID->SetScalarParameterValue(ParamShockProgress, 0.04f);
                MID->SetScalarParameterValue(ParamFade, 1.f);
                MID->SetScalarParameterValue(ParamDissolve, 0.f);
            }
            Wave.SigilMesh = Comp;
            Wave.SigilMID = MID;
        }
    }

    // Layer 5: Fluted 3.5 m Perimeter Cathedral Sun-Shaft Light Curtain Veil
    {
        UMaterialInstanceDynamic* MID = nullptr;
        if (auto* Comp = SpawnTransientVFXMesh(Owner, Root, WaveCurtainMesh, WaveCurtainMat, MID, WaveVFXCullDistCM))
        {
            Comp->SetRelativeLocation(FVector(0.f, 0.f, 1.f));
            Comp->SetRelativeScale3D(FVector(3.50f, 3.50f, 0.35f));
            if (MID)
            {
                MID->SetScalarParameterValue(ParamFade, 0.f);
                MID->SetScalarParameterValue(ParamDissolve, 0.f);
            }
            Wave.CurtainMesh = Comp;
            Wave.CurtainMID = MID;
        }
    }

    // Layer 6A: UE 5.8 Niagara Radial Star-Plume Burst + Rising Sacred Motes
    if (WavePulseNiagara)
    {
        auto* NC = NewObject<UNiagaraComponent>(Owner);
        NC->ComponentTags.Add(TagTransientFX);
        NC->SetupAttachment(Root);
        NC->SetAutoActivate(false);
        NC->SetCastShadow(false);
        NC->SetCullDistance(WaveVFXCullDistCM);
        NC->RegisterComponent();
        NC->SetAsset(WavePulseNiagara);
        NC->SetVariableFloat(TEXT("User.Radius"), M16DawnVerdict::WaveRadiusCM);
        NC->SetVariableFloat(TEXT("User.Kind"), 2.f);
        NC->Activate(true);
        Wave.PulseBurstComp = NC;
    }
    if (WaveMotesNiagara)
    {
        auto* NC = NewObject<UNiagaraComponent>(Owner);
        NC->ComponentTags.Add(TagTransientFX);
        NC->SetupAttachment(Root);
        NC->SetAutoActivate(false);
        NC->SetCastShadow(false);
        NC->SetCullDistance(WaveVFXCullDistCM);
        NC->RegisterComponent();
        NC->SetAsset(WaveMotesNiagara);
        NC->Activate(true);
        Wave.MotesComp = NC;
    }

    // Layer 6B: Warm Golden-Emerald Ascending Sanctuary Healing Halos on every healed friendly unit!
    if (HealHaloMesh && HealHaloMat)
    {
        for (const FVector_NetQuantize& AllyGround : HealedAllyLocations)
        {
            UMaterialInstanceDynamic* MID = nullptr;
            if (auto* Comp = SpawnTransientVFXMesh(Owner, Root, HealHaloMesh, HealHaloMat, MID, WaveVFXCullDistCM))
            {
                const FVector AllyHoverLoc(AllyGround.X, AllyGround.Y, AllyGround.Z + PlanarHoverZ);
                Comp->SetWorldLocationAndRotation(AllyHoverLoc, FRotator::ZeroRotator);
                Comp->SetWorldScale3D(FVector(1.0f));
                if (MID)
                {
                    MID->SetScalarParameterValue(ParamHealProgress, 0.f);
                    MID->SetScalarParameterValue(ParamFade, 1.f);
                }
                FM16DawnHealHaloRig Rig;
                Rig.HaloMesh = Comp;
                Rig.HaloMID = MID;
                Rig.BaseLocation = AllyHoverLoc;
                Wave.HealHalos.Add(MoveTemp(Rig));
            }
        }
    }

    // Layer 7A: Unshadowed Warm Golden Detonation Flash Light (ue5-lighting-workflow compliant: Unitless, k=6.8, InvExp=0.72, CastShadows=false)
    {
        auto* Light = NewObject<UPointLightComponent>(Owner);
        Light->ComponentTags.Add(TagTransientFX);
        Light->SetupAttachment(Root);
        Light->SetRelativeLocation(FVector(0.f, 0.f, 65.f));
        Light->SetIntensityUnits(ELightUnits::Unitless);
        Light->bUseInverseSquaredFalloff = false;
        Light->SetLightFalloffExponent(6.8f);
        Light->SetCastShadows(false);
        Light->SetCastVolumetricShadow(false);
        Light->SetVolumetricScatteringIntensity(0.f);
        Light->SetLightColor(FLinearColor(1.0f, 0.74f, 0.24f));
        Light->SetAttenuationRadius(560.f);
        Light->SetSourceRadius(36.f);
        Light->SetSoftSourceRadius(72.f);
        Light->SpecularScale = 0.28f;
        Light->InverseExposureBlend = 0.72f;
        Light->MaxDrawDistance = 4200.f;
        Light->MaxDistanceFadeRange = 800.f;
        Light->SetIntensity(320.f);
        Light->RegisterComponent();
        Wave.FlashLight = Light;
    }

    // Layer 7B: Layered 48kHz/24-bit Sacred Cathedral Shockwave & Ally Heal Audio
    const auto* Char = Cast<AFPSGAMECharacter>(Owner);
    const bool bLocalOwner = Char && Char->IsLocallyControlled();
    if (bLocalOwner && WaveSound2D)
    {
        UGameplayStatics::PlaySound2D(this, WaveSound2D, 0.88f, FMath::FRandRange(0.97f, 1.03f));
    }
    else if (WaveSound3D)
    {
        UGameplayStatics::PlaySoundAtLocation(
            World, WaveSound3D, ImpactLocation, FRotator::ZeroRotator,
            0.95f, FMath::FRandRange(0.97f, 1.03f), 0.f, WaveAttenuation);
    }
    if (!HealedAllyLocations.IsEmpty())
    {
        if (bLocalOwner && AllyHealSound2D)
            UGameplayStatics::PlaySound2D(this, AllyHealSound2D, 0.65f, 1.0f);
        else if (AllyHealSound3D)
            UGameplayStatics::PlaySoundAtLocation(World, AllyHealSound3D, ImpactLocation, FRotator::ZeroRotator, 0.72f, 1.0f, 0.f, WaveAttenuation);
    }

    ActiveWaves.Add(MoveTemp(Wave));
    WakePresentationTick();
}

void UM16DawnVerdictComponent::TickActiveWaves(double Now)
{
    for (int32 I = ActiveWaves.Num() - 1; I >= 0; --I)
    {
        FM16DawnActiveWaveVFX& W = ActiveWaves[I];
        const float Age = static_cast<float>(FMath::Max(0.0, Now - W.StartTime));
        if (Age >= W.Duration)
        {
            W.DestroyAll();
            ActiveWaves.RemoveAt(I);
            continue;
        }

        // Layer 1: Ignition Sunburst Core (0.00 -> 0.36 s sharp bloom & collapse)
        if (auto* Core = W.CoreMesh.Get())
        {
            const float CoreT = FMath::Clamp(Age / 0.36f, 0.f, 1.f);
            if (CoreT >= 1.f)
            {
                Core->SetVisibility(false);
            }
            else
            {
                const float CoreScale = FMath::Lerp(0.32f, 2.05f, EaseOutCubic(CoreT));
                Core->SetWorldScale3D(FVector(CoreScale));
                Core->SetWorldRotation(FRotator(0.f, Age * 145.f, 0.f));
                const float CoreFade = FMath::SmoothStep(0.f, 0.04f, Age) * (1.f - FMath::SmoothStep(0.14f, 0.36f, Age));
                if (auto* MID = W.CoreMID.Get())
                    MID->SetScalarParameterValue(ParamFade, CoreFade);
            }
        }

        // Layer 3: Razor Horizontal Shockwave Ring (0.02 -> 0.44 s blasting 0.28 m -> 3.60 m!)
        if (auto* Ring = W.ShockRingMesh.Get())
        {
            const float RingT = FMath::Clamp((Age - 0.02f) / 0.42f, 0.f, 1.f);
            if (Age < 0.02f || RingT >= 1.f)
            {
                Ring->SetVisibility(false);
            }
            else
            {
                Ring->SetVisibility(true);
                const float R = FMath::Lerp(0.28f, 3.62f, EaseOutCubic(RingT));
                const float ZScale = FMath::Lerp(1.6f, 0.95f, RingT);
                Ring->SetRelativeScale3D(FVector(R, R, ZScale));
                Ring->SetRelativeRotation(FRotator(0.f, Age * 65.f, 0.f));
                const float RingFade = FMath::SmoothStep(0.02f, 0.06f, Age) * (1.f - FMath::SmoothStep(0.26f, 0.44f, Age));
                if (auto* MID = W.ShockRingMID.Get())
                    MID->SetScalarParameterValue(ParamFade, RingFade);
            }
        }

        // Layer 2: Expanding 3.5 m Fresnel Golden Dome (0.03 -> 0.52 s expand, hold, 0.86 -> 1.38 s ember dissolve!)
        if (auto* Dome = W.DomeMesh.Get())
        {
            const float ExpT = FMath::Clamp((Age - 0.03f) / 0.49f, 0.f, 1.f);
            const float DomeScale = FMath::Lerp(0.35f, 3.50f, EaseOutCubic(ExpT));
            Dome->SetRelativeScale3D(FVector(DomeScale));
            Dome->SetRelativeRotation(FRotator(0.f, Age * 18.f, 0.f));
            const float DomeFade = FMath::SmoothStep(0.03f, 0.12f, Age) * (1.f - FMath::SmoothStep(1.04f, 1.38f, Age));
            const float DomeDiss = FMath::Clamp((Age - 0.86f) / 0.52f, 0.f, 1.f);
            if (auto* MID = W.DomeMID.Get())
            {
                MID->SetScalarParameterValue(ParamWaveProgress, ExpT);
                MID->SetScalarParameterValue(ParamFade, DomeFade);
                MID->SetScalarParameterValue(ParamDissolve, DomeDiss);
            }
        }

        // Layer 4: Counter-Rotating 2K Covenant Ground Sigil (exact 3.50 m boundary!)
        if (auto* Sigil = W.SigilMesh.Get())
        {
            const float ShockT = EaseOutCubic(FMath::Clamp((Age - 0.02f) / 0.46f, 0.f, 1.f));
            const float SigFade = FMath::SmoothStep(0.02f, 0.09f, Age) * (1.f - FMath::SmoothStep(1.06f, 1.40f, Age));
            const float SigDiss = FMath::Clamp((Age - 0.90f) / 0.50f, 0.f, 1.f);
            if (auto* MID = W.SigilMID.Get())
            {
                MID->SetScalarParameterValue(ParamShockProgress, ShockT);
                MID->SetScalarParameterValue(ParamFade, SigFade);
                MID->SetScalarParameterValue(ParamDissolve, SigDiss);
            }
        }

        // Layer 5: Fluted 3.5 m Perimeter Cathedral Light Curtain Veil (0.12 -> 1.28 s)
        if (auto* Curt = W.CurtainMesh.Get())
        {
            const float CurtIn = EaseOutCubic(FMath::Clamp((Age - 0.12f) / 0.34f, 0.f, 1.f));
            const float CurtZ = FMath::Lerp(0.35f, 2.55f, CurtIn);
            Curt->SetRelativeScale3D(FVector(3.50f, 3.50f, CurtZ));
            const float CurtFade = FMath::SmoothStep(0.12f, 0.28f, Age) * (1.f - FMath::SmoothStep(0.92f, 1.28f, Age));
            const float CurtDiss = FMath::Clamp((Age - 0.82f) / 0.46f, 0.f, 1.f);
            if (auto* MID = W.CurtainMID.Get())
            {
                MID->SetScalarParameterValue(ParamFade, CurtFade);
                MID->SetScalarParameterValue(ParamDissolve, CurtDiss);
            }
        }

        // Layer 6B: Ascending Gold-Emerald Sanctuary Healing Halos on Healed Allies (0.04 -> 0.96 s)
        for (FM16DawnHealHaloRig& Halo : W.HealHalos)
        {
            if (auto* HComp = Halo.HaloMesh.Get())
            {
                const float HT = FMath::Clamp((Age - 0.04f) / HealHaloDurationSec, 0.f, 1.f);
                if (HT >= 1.f)
                {
                    HComp->SetVisibility(false);
                }
                else
                {
                    HComp->SetWorldRotation(FRotator(0.f, Age * 95.f, 0.f));
                    const float HFade = FMath::SmoothStep(0.04f, 0.14f, Age) * (1.f - FMath::SmoothStep(0.62f, 0.96f, Age));
                    if (auto* HMID = Halo.HaloMID.Get())
                    {
                        HMID->SetScalarParameterValue(ParamHealProgress, EaseOutCubic(HT));
                        HMID->SetScalarParameterValue(ParamFade, HFade);
                    }
                }
            }
        }

        // Layer 7A: Smooth Decay Unshadowed Golden Flash Light (0.00 -> 0.68 s)
        if (auto* Light = W.FlashLight.Get())
        {
            const float LT = FMath::Clamp(Age / 0.68f, 0.f, 1.f);
            const float Peak = FMath::SmoothStep(0.f, 0.04f, Age) * FMath::Pow(1.f - LT, 1.85f);
            Light->SetIntensity(320.f * Peak);
            if (LT >= 1.f)
                Light->SetVisibility(false);
        }
    }
}

void UM16DawnVerdictComponent::DestroyAllActiveWaves()
{
    for (FM16DawnActiveWaveVFX& W : ActiveWaves)
        W.DestroyAll();
    ActiveWaves.Reset();
}

void UM16DawnVerdictComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

    if (IsDedicatedServerComp(this))
    {
        SetComponentTickEnabled(false);
        return;
    }

    const UWorld* World = GetWorld();
    const double Now = World ? World->GetTimeSeconds() : 0.0;

    // 1. Update any active 3.5 m Radiant Purification Wave VFX first (continues even after weapon swap!)
    if (!ActiveWaves.IsEmpty())
        TickActiveWaves(Now);

    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char)
    {
        if (ActiveWaves.IsEmpty())
            SetComponentTickEnabled(false);
        return;
    }

    CachedWorldMeshes.RemoveAll([](const TWeakObjectPtr<USkeletalMeshComponent>& M) { return !M.IsValid(); });
    if (bWorldMeshesDirty || (CachedWorldMeshes.IsEmpty() && static_cast<float>(Now) >= NextWorldMeshScanTime))
        RefreshCachedWorldMeshes();

    const bool bHas1P = Char->IsLocallyControlled() && M16DawnVerdict::InstalledOn(Char->AKMViewmodel);
    const bool bHas3P = !CachedWorldMeshes.IsEmpty();
    if (!bHas1P && !bHas3P)
    {
        HideVentRadiance();
        if (ActiveWaves.IsEmpty())
            SetComponentTickEnabled(false);
        return;
    }

    // 2. Smooth weapon vent visual states:
    //    - Ready to Trigger (5 stacks, off CD): DAZZLING RADIANT GOLD vents + 3D vent glow plumes!
    //    - On 10 s Cooldown:                    VISIBLY DIMMED dormant bronze vents, 0 plumes!
    //    - Building Stacks (0..4, off CD):      Gradually brightening golden conduit (0.18 -> 0.72)!
    const bool bOnCooldown = IsWaveCooldownActive();
    const bool bReadyNow = (State.Stacks >= M16DawnVerdict::MaxCadenceStacks) && !bOnCooldown;

    // Play client ready-chime smoothly right when cooldown timer expires on 5 stacks even before replication tick
    if (Char->IsLocallyControlled())
    {
        if (bReadyNow && !bWasReadyClient)
        {
            EnsureClientAssetsLoaded();
            if (ReadyChimeSound)
                UGameplayStatics::PlaySound2D(this, ReadyChimeSound, 0.72f, 1.0f);
            UStatusEffectsComponent::Notify(Char);
        }
        else if ((State.Stacks > 0 || bOnCooldown) && (Now - LastClientHudRefresh) >= 0.25)
        {
            LastClientHudRefresh = Now;
            UStatusEffectsComponent::Notify(Char);
        }
        bWasReadyClient = bReadyNow;
    }

    float TargetReadyGlow = 0.18f;
    if (bReadyNow)
        TargetReadyGlow = 1.0f;
    else if (State.Stacks > 0)
        TargetReadyGlow = 0.28f + 0.11f * static_cast<float>(FMath::Min<int32>(State.Stacks, 4));
    const float TargetCooldownDim = bOnCooldown ? 1.0f : 0.0f;
    const float TargetVentPlume = bReadyNow ? 1.0f : 0.0f;

    const float InterpSpeed = 8.5f;
    SmoothedReadyGlow = FMath::FInterpTo(SmoothedReadyGlow, TargetReadyGlow, DeltaTime, InterpSpeed);
    SmoothedCooldownDim = FMath::FInterpTo(SmoothedCooldownDim, TargetCooldownDim, DeltaTime, InterpSpeed);
    SmoothedVentIntensity = FMath::FInterpTo(SmoothedVentIntensity, TargetVentPlume, DeltaTime, bReadyNow ? 10.f : 14.f);
    ShotSurge = FMath::Max(0.f, ShotSurge - DeltaTime * 2.4f);

    const bool bAiming = Char->IsLocallyControlled() && Char->IsAiming();
    const float AdsDim1P = bAiming ? 0.42f : 1.0f;

    // 3. Push 1P weapon MIDs & 1P vent radiance plumes
    if (bHas1P)
    {
        PushParametersToMesh(Char->AKMViewmodel, FirstPersonMIDs, SmoothedReadyGlow, SmoothedCooldownDim, ShotSurge, AdsDim1P);
        UpdateVentRadiance(Char->AKMViewmodel, VentRadiance1P, VentRadiance1PMID,
            LastVent1PIntensity, LastVent1PAdsDim,
            true, true, SmoothedVentIntensity, bAiming ? 0.28f : 1.0f);
    }
    else if (auto* C1 = VentRadiance1P.Get(); IsValid(C1))
    {
        C1->SetVisibility(false, true);
        LastVent1PIntensity = -1.f;
        LastVent1PAdsDim = -1.f;
    }

    // 4. Push 3P weapon MIDs & distance-culled 3P vent radiance plumes
    if (bHas3P)
    {
        if (ThirdPersonMIDs.Num() != CachedWorldMeshes.Num())
            ThirdPersonMIDs.SetNum(CachedWorldMeshes.Num());

        float CamDistCM = 0.f;
        if (const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0))
            CamDistCM = FVector::Dist(Cam->GetCameraLocation(), Char->GetActorLocation());

        USkeletalMeshComponent* Primary3PMesh = nullptr;
        for (int32 I = 0; I < CachedWorldMeshes.Num(); ++I)
        {
            if (auto* Skel = CachedWorldMeshes[I].Get(); IsValid(Skel))
            {
                PushParametersToMesh(Skel, ThirdPersonMIDs[I], SmoothedReadyGlow, SmoothedCooldownDim, ShotSurge, 1.0f);
                if (!Primary3PMesh && Skel->IsVisible())
                    Primary3PMesh = Skel;
            }
        }
        const bool bShow3PVents = Primary3PMesh != nullptr && CamDistCM <= Vent3PCullDistCM;
        UpdateVentRadiance(Primary3PMesh, VentRadiance3P, VentRadiance3PMID,
            LastVent3PIntensity, LastVent3PAdsDim,
            bShow3PVents, false, SmoothedVentIntensity, 1.0f);
    }
    else if (auto* C3 = VentRadiance3P.Get(); IsValid(C3))
    {
        C3->SetVisibility(false, true);
        LastVent3PIntensity = -1.f;
        LastVent3PAdsDim = -1.f;
    }

    // 5. Throttle idle presentation tick once visual transitions have converged
    const bool bAimChanged = (bAiming != bLastAimingClient);
    bLastAimingClient = bAiming;
    const bool bConverged = ActiveWaves.IsEmpty()
        && ShotSurge <= 1e-4f
        && !bAimChanged
        && FMath::Abs(SmoothedReadyGlow - TargetReadyGlow) <= 0.004f
        && FMath::Abs(SmoothedCooldownDim - TargetCooldownDim) <= 0.004f
        && FMath::Abs(SmoothedVentIntensity - TargetVentPlume) <= 0.004f;
    const float DesiredInterval = bConverged
        ? ((bReadyNow || bOnCooldown || State.Stacks > 0) ? 0.06f : 0.20f)
        : 0.f;
    if (!FMath::IsNearlyEqual(GetComponentTickInterval(), DesiredInterval, 1e-4f))
        SetComponentTickInterval(DesiredInterval);
}

void UM16DawnVerdictComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (UWorld* W = GetWorld())
    {
        W->GetTimerManager().ClearTimer(DecayTimerHandle);
        W->GetTimerManager().ClearTimer(CooldownTimerHandle);
    }
    DestroyAllActiveWaves();
    if (auto* C1 = VentRadiance1P.Get(); IsValid(C1)) C1->DestroyComponent();
    if (auto* C3 = VentRadiance3P.Get(); IsValid(C3)) C3->DestroyComponent();
    VentRadiance1P.Reset();
    VentRadiance3P.Reset();
    Super::EndPlay(EndPlayReason);
}
