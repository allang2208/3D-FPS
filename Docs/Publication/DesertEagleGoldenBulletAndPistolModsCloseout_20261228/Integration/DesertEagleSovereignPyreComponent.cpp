#include "DesertEagleSovereignPyreComponent.h"
#include "DesertEagleSovereignPyre.h"
#include "DesertEagleAssets.h"
#include "GunsmithSystem.h"
#include "FPSMeleeLightningComponent.h"
#include "PistolDualWieldComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Props/FPSPracticeTarget.h"
#include "../UI/ColdSteelDamageNumberSubsystem.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/StatusEffectsComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SkinnedMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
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

namespace
{
    thread_local bool GInsideDE50GoldenDetonation = false;

    const FName TagGoldenVFX(TEXT("DE50GoldenBulletVFX"));
    const FName TagWeaponTransientFX(TEXT("WeaponTransientFX"));
    constexpr float GoldenVFXCullDistCM = 7500.f;

    bool IsDedicatedServerPyre(const UActorComponent* Comp)
    {
        if (!Comp || Comp->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
            return true;
        const UWorld* W = Comp->GetWorld();
        const UGameInstance* GI = W ? W->GetGameInstance() : nullptr;
        return GI && GI->IsDedicatedServerInstance();
    }

    bool ResolveLocalCameraLocation(const UWorld* World, FVector& OutLoc)
    {
        if (!World)
            return false;
        for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
        {
            const APlayerController* PC = It->Get();
            if (PC && PC->IsLocalController() && PC->PlayerCameraManager)
            {
                OutLoc = PC->PlayerCameraManager->GetCameraLocation();
                return true;
            }
        }
        return false;
    }

    float EaseOutCubic(float X)
    {
        const float T = 1.f - FMath::Clamp(X, 0.f, 1.f);
        return 1.f - T * T * T;
    }

    int32 FindPyreCoreSlot(const USkinnedMeshComponent* Mesh)
    {
        const USkeletalMesh* Skel = Mesh ? Cast<USkeletalMesh>(Mesh->GetSkinnedAsset()) : nullptr;
        if (!Skel)
            return INDEX_NONE;
        const FName Target(DesertEagleSovereignPyre::CoreSlotName);
        const TArray<FSkeletalMaterial>& Mats = Skel->GetMaterials();
        for (int32 i = 0; i < Mats.Num(); ++i)
        {
            if (Mats[i].MaterialSlotName == Target)
                return i;
        }
        return INDEX_NONE;
    }

    UMaterialInstanceDynamic* EnsureCoreMID(USkinnedMeshComponent* Mesh, int32 SlotIdx)
    {
        if (!IsValid(Mesh) || SlotIdx == INDEX_NONE)
            return nullptr;
        UMaterialInterface* Cur = Mesh->GetMaterial(SlotIdx);
        if (auto* Existing = Cast<UMaterialInstanceDynamic>(Cur))
            return Existing;
        return Mesh->CreateDynamicMaterialInstance(SlotIdx, Cur);
    }

    UStaticMeshComponent* SpawnGoldenVFXMesh(
        AActor* Owner,
        USceneComponent* Parent,
        UStaticMesh* Mesh,
        UMaterialInterface* Mat,
        UMaterialInstanceDynamic*& OutMID,
        int32 SortPriority = 0)
    {
        if (!Owner || !Mesh)
            return nullptr;
        auto* Comp = NewObject<UStaticMeshComponent>(Owner);
        Comp->ComponentTags.Add(TagGoldenVFX);
        Comp->ComponentTags.Add(TagWeaponTransientFX);
        Comp->bUseAttachParentBound = false;
        if (Parent)
            Comp->SetupAttachment(Parent);
        else if (Owner->GetRootComponent())
            Comp->SetupAttachment(Owner->GetRootComponent());
        Comp->SetStaticMesh(Mesh);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetCastShadow(false);
        Comp->bReceivesDecals = false;
        Comp->bVisibleInRayTracing = false;
        Comp->bAffectDynamicIndirectLighting = false;
        Comp->bAffectDistanceFieldLighting = false;
        Comp->SetCanEverAffectNavigation(false);
        Comp->SetCullDistance(GoldenVFXCullDistCM);
        if (SortPriority != 0)
            Comp->SetTranslucentSortPriority(SortPriority);
        if (Mat)
        {
            OutMID = UMaterialInstanceDynamic::Create(Mat, Comp);
            Comp->SetMaterial(0, OutMID);
        }
        Comp->RegisterComponent();
        return Comp;
    }

    FVector TraceGroundPoint(const UWorld* World, const AActor* IgnoreA, const AActor* IgnoreB, const FVector& Start)
    {
        if (!World)
            return Start;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(DE50GoldenGround), false, IgnoreA);
        if (IgnoreB)
            Q.AddIgnoredActor(IgnoreB);
        FCollisionObjectQueryParams Objs;
        Objs.AddObjectTypesToQuery(ECC_WorldStatic);
        Objs.AddObjectTypesToQuery(ECC_WorldDynamic);
        FHitResult Hit;
        if (World->LineTraceSingleByObjectType(Hit, Start + FVector(0.f, 0.f, 45.f), Start - FVector(0.f, 0.f, 420.f), Objs, Q))
            return Hit.ImpactPoint;
        if (IgnoreA)
        {
            if (const auto* Cap = IgnoreA->FindComponentByClass<UCapsuleComponent>())
                return IgnoreA->GetActorLocation() - FVector(0.f, 0.f, Cap->GetScaledCapsuleHalfHeight());
            FVector Org, Ext;
            IgnoreA->GetActorBounds(true, Org, Ext);
            return FVector(Start.X, Start.Y, Org.Z - Ext.Z);
        }
        return Start;
    }
}

// ============================================================================
//  UDesertEagleGoldenBulletMark (Target-owned embedded Golden Bullet tracker)
// ============================================================================

UDesertEagleGoldenBulletMark::UDesertEagleGoldenBulletMark()
{
    SetIsReplicatedByDefault(true);
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void UDesertEagleGoldenBulletMark::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UDesertEagleGoldenBulletMark, Rep);
}

double UDesertEagleGoldenBulletMark::ServerClock() const
{
    const UWorld* W = GetWorld();
    const AGameStateBase* GS = W ? W->GetGameState() : nullptr;
    return GS ? GS->GetServerWorldTimeSeconds() : (W ? W->GetTimeSeconds() : 0.0);
}

bool UDesertEagleGoldenBulletMark::IsTargetDead(const AActor* Target)
{
    if (!IsValid(Target) || Target->IsActorBeingDestroyed())
        return true;
    if (const auto* Monster = Target->FindComponentByClass<UMonsterCombatComponent>())
        return Monster->IsDead();
    if (const auto* Health = Target->FindComponentByClass<UFPSCombatHealthComponent>())
        return Health->IsDead();
    return false;
}

bool UDesertEagleGoldenBulletMark::CanMarkTarget(AActor* Target, AActor* Shooter)
{
    if (!IsValid(Target) || !Target->HasAuthority() || Target->IsActorBeingDestroyed() || !Target->CanBeDamaged())
        return false;
    if (Target == Shooter)
        return false;
    if (RangedAttackQuery::IsFriendlyUnit(Shooter, Target))
        return false;
    if (Target->IsA<AFPSPracticeTarget>())
        return true;
    if (const auto* Monster = Target->FindComponentByClass<UMonsterCombatComponent>())
        return !Monster->IsDead();
    if (const auto* Health = Target->FindComponentByClass<UFPSCombatHealthComponent>())
        return !Health->IsDead() && !Health->IsDialogueInvulnerable() && UFPSMeleeLightningComponent::IsEnemy(Target, Shooter);
    return false;
}

UDesertEagleGoldenBulletMark* UDesertEagleGoldenBulletMark::FindOrCreateOn(AActor* Target)
{
    if (!IsValid(Target))
        return nullptr;
    if (auto* Existing = Target->FindComponentByClass<UDesertEagleGoldenBulletMark>())
        return Existing;
    auto* Comp = NewObject<UDesertEagleGoldenBulletMark>(Target);
    Target->AddInstanceComponent(Comp);
    Comp->RegisterComponent();
    return Comp;
}

FVector UDesertEagleGoldenBulletMark::ResolveGroundBelow(const FVector& WorldPoint) const
{
    return TraceGroundPoint(GetWorld(), GetOwner(), nullptr, WorldPoint);
}

void UDesertEagleGoldenBulletMark::EmbedAuthority(
    AFPSGAMECharacter* Shooter,
    UDesertEagleSovereignPyreComponent* SourcePyre,
    const FString& WeaponInstance,
    uint32 FireSequence,
    const FVector& WorldImpactPoint,
    float BaseBulletDamage)
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority() || !Shooter || !SourcePyre || BaseBulletDamage <= 0.f)
        return;

    // Avoid duplicate embed from the exact same projectile fire sequence on the same target
    for (const FServerEntry& Existing : ServerMarks)
    {
        if (Existing.SourcePyre.Get() == SourcePyre && Existing.FireSequence == FireSequence && FireSequence != 0)
            return;
    }

    // If this same shooter + Desert Eagle instance already embedded a Golden Bullet here,
    // settle & detonate the previous bullet FIRST so zero damage/interest is ever lost!
    TArray<FServerEntry> SettledPrevious;
    for (int32 I = ServerMarks.Num() - 1; I >= 0; --I)
    {
        if (ServerMarks[I].SourcePyre.Get() == SourcePyre && ServerMarks[I].WeaponInstance == WeaponInstance)
        {
            SettledPrevious.Add(ServerMarks[I]);
            ServerMarks.RemoveAt(I);
        }
    }
    for (const FServerEntry& Previous : SettledPrevious)
        DetonateEntryAuthority(Previous, true);

    // If settling the previous bullet killed this target, emit celebratory burst and bail cleanly
    if (IsTargetDead(Owner))
    {
        SyncRepFromServerMarks();
        NotifyAllShootersSummary(&SettledPrevious);
        return;
    }

    if (!bBoundTakeDamage)
    {
        Owner->OnTakeAnyDamage.AddDynamic(this, &UDesertEagleGoldenBulletMark::OnOwnerTakeAnyDamage);
        bBoundTakeDamage = true;
    }

    const double Now = ServerClock();
    FServerEntry Entry;
    Entry.Shooter = Shooter;
    Entry.SourcePyre = SourcePyre;
    Entry.WeaponInstance = WeaponInstance;
    Entry.FireSequence = FireSequence;
    Entry.BaseBulletDamage = FMath::Max(1.f, BaseBulletDamage);
    Entry.InterestHits = 0;
    Entry.EmbeddedAt = Now;
    Entry.ExpiresAt = Now + double(DesertEagleSovereignPyre::GoldenMarkDurationSeconds);
    Entry.EmbedFrame = GFrameCounter;
    Entry.LocalEmbedPoint = !WorldImpactPoint.IsNearlyZero()
        ? Owner->GetActorTransform().InverseTransformPosition(WorldImpactPoint)
        : FVector(0.f, 0.f, 40.f);

    ServerMarks.Add(MoveTemp(Entry));
    ++Rep.TickSerial;
    SyncRepFromServerMarks();
    NotifyAllShootersSummary();
    RefreshTickState();
}

void UDesertEagleGoldenBulletMark::OnOwnerTakeAnyDamage(
    AActor* DamagedActor, float Damage, const UDamageType* DamageType,
    AController* InstigatedBy, AActor* DamageCauser)
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority() || GInsideDE50GoldenDetonation || ServerMarks.IsEmpty() || Damage <= 0.f)
        return;

    bool bAddedAny = false;
    for (FServerEntry& Entry : ServerMarks)
    {
        // Exclude exact embedding frame so the Golden Bullet's own impact never adds self-interest
        if (Entry.EmbedFrame == GFrameCounter)
            continue;
        if (Entry.InterestHits < uint16(DesertEagleSovereignPyre::MaxInterestHits))
        {
            ++Entry.InterestHits;
            bAddedAny = true;
        }
    }

    // If this incoming attack killed the marked target, burst all embedded Golden Bullets visually right away!
    if (IsTargetDead(Owner))
    {
        TArray<FServerEntry> Pending = MoveTemp(ServerMarks);
        ServerMarks.Reset();
        SyncRepFromServerMarks();
        for (const FServerEntry& Entry : Pending)
        {
            DetonateEntryAuthority(Entry, false);
        }
        NotifyAllShootersSummary(&Pending);
        RefreshTickState();
        return;
    }

    if (bAddedAny)
    {
        ++Rep.TickSerial;
        SyncRepFromServerMarks();
        NotifyAllShootersSummary();
    }
}

void UDesertEagleGoldenBulletMark::SettleByShooterReloadAuthority(
    UDesertEagleSovereignPyreComponent* SourcePyre, const FString& WeaponInstance)
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority() || !SourcePyre || ServerMarks.IsEmpty())
        return;

    TArray<FServerEntry> ToDetonate;
    for (int32 I = ServerMarks.Num() - 1; I >= 0; --I)
    {
        if (ServerMarks[I].SourcePyre.Get() == SourcePyre
            && (WeaponInstance.IsEmpty() || ServerMarks[I].WeaponInstance == WeaponInstance))
        {
            ToDetonate.Add(ServerMarks[I]);
            ServerMarks.RemoveAt(I);
        }
    }
    if (ToDetonate.IsEmpty())
        return;

    SyncRepFromServerMarks();
    for (const FServerEntry& Entry : ToDetonate)
    {
        DetonateEntryAuthority(Entry, !IsTargetDead(Owner));
    }
    NotifyAllShootersSummary(&ToDetonate);
    RefreshTickState();
}

void UDesertEagleGoldenBulletMark::GatherShooterSummary(
    const UDesertEagleSovereignPyreComponent* SourcePyre,
    int32& OutCount, uint16& OutBestHits, double& OutEarliestExpire) const
{
    if (!SourcePyre)
        return;
    for (const FServerEntry& Entry : ServerMarks)
    {
        if (Entry.SourcePyre.Get() == SourcePyre)
        {
            ++OutCount;
            OutBestHits = FMath::Max(OutBestHits, Entry.InterestHits);
            if (OutEarliestExpire <= 0.0 || Entry.ExpiresAt < OutEarliestExpire)
                OutEarliestExpire = Entry.ExpiresAt;
        }
    }
}

void UDesertEagleGoldenBulletMark::DetonateEntryAuthority(const FServerEntry& Entry, bool bApplyDamage)
{
    AActor* Target = GetOwner();
    if (!IsValid(Target) || !Target->HasAuthority())
        return;

    const FVector ImpactWorld = Target->GetActorTransform().TransformPosition(Entry.LocalEmbedPoint);
    const FVector GroundWorld = ResolveGroundBelow(Target->GetActorLocation());
    const float Mult = DesertEagleSovereignPyre::InterestMultiplier(int32(Entry.InterestHits));
    const float RawTrueDamage = FMath::Max(1.f, FMath::RoundToFloat(Entry.BaseBulletDamage * Mult));

    float Applied = 0.f;
    bool bKilled = false;

    if (bApplyDamage && !IsTargetDead(Target))
    {
        AFPSGAMECharacter* ShooterPawn = Entry.Shooter.Get();
        AController* ShooterCtrl = ShooterPawn ? ShooterPawn->GetController() : nullptr;
        UColdSteelStatusModel* ShooterModel = ShooterPawn ? ColdSteelAuthority::ForPawn(ShooterPawn) : nullptr;

        TGuardValue<bool> ReentrancyGuard(GInsideDE50GoldenDetonation, true);

        if (auto* PlayerHealth = Target->FindComponentByClass<UFPSCombatHealthComponent>())
        {
            // PvP player target: bypasses armor, Holy Aegis, Shield Slam Aegis, and Frost Shield
            Applied = PlayerHealth->ApplyTrueDamage(RawTrueDamage, ShooterPawn);
            bKilled = PlayerHealth->IsDead();
        }
        else
        {
            // Monster / Boss / Practice Target: pure armor- & resistance-bypassing True Damage
            // Setting bDamageAlreadyMitigated=true also guarantees StarMarrow sword swaps cannot
            // convert this True Damage into MDEF-mitigated magic damage.
            CombatFormulaRuntime::WeaponHit Receipt;
            Receipt.Target = Target;
            Receipt.Incoming = FWeaponDamageParts{double(RawTrueDamage), 0.0, 0.0, 0.0};
            Receipt.bDamageAlreadyMitigated = true;

            TGuardValue<CombatFormulaRuntime::WeaponHit*> HitScope(CombatFormulaRuntime::ActiveWeaponHit, &Receipt);
            if (ShooterModel)
            {
                ColdSteelAuthority::FScope Authority(ShooterModel);
                Applied = UGameplayStatics::ApplyDamage(
                    Target, RawTrueDamage, ShooterCtrl, ShooterPawn, UCombatDirectDamage::StaticClass());
            }
            else
            {
                Applied = UGameplayStatics::ApplyDamage(
                    Target, RawTrueDamage, ShooterCtrl, ShooterPawn, UCombatDirectDamage::StaticClass());
            }
            if (Target->IsA<AFPSPracticeTarget>() && Applied <= 0.f)
                Applied = RawTrueDamage;
            bKilled = IsTargetDead(Target);
        }
    }

    if (UDesertEagleSovereignPyreComponent* SourcePyre = Entry.SourcePyre.Get())
    {
        SourcePyre->BroadcastDetonationAuthority(
            Target, ImpactWorld, GroundWorld,
            bApplyDamage ? FMath::Max(Applied, 0.f) : 0.f,
            Entry.InterestHits, bKilled);
        // Weapon-Swap Combo Passive: automatically refill this Desert Eagle directly to max
        // capacity and skip reload animation (works seamlessly while held OR stowed in Set 1/2).
        SourcePyre->RefillDesertEagleToMaxAuthority(Entry.WeaponInstance);
    }
}

void UDesertEagleGoldenBulletMark::SyncRepFromServerMarks()
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority())
        return;

    Rep.ActiveCount = uint8(FMath::Min(ServerMarks.Num(), 255));
    uint16 BestHits = 0;
    double Earliest = 0.0;
    FVector LatestLocal = FVector::ZeroVector;
    for (const FServerEntry& Entry : ServerMarks)
    {
        BestHits = FMath::Max(BestHits, Entry.InterestHits);
        if (Earliest <= 0.0 || Entry.ExpiresAt < Earliest)
            Earliest = Entry.ExpiresAt;
        LatestLocal = Entry.LocalEmbedPoint;
    }
    Rep.MaxInterestHits = BestHits;
    Rep.EarliestExpiresAt = Earliest;
    Rep.LocalEmbedOffset = LatestLocal;

    Owner->ForceNetUpdate();
    OnRep_Mark();
}

void UDesertEagleGoldenBulletMark::NotifyAllShootersSummary(const TArray<FServerEntry>* ExtraEntries)
{
    TSet<UDesertEagleSovereignPyreComponent*> UniqueShooters;
    for (const FServerEntry& Entry : ServerMarks)
    {
        if (auto* Pyre = Entry.SourcePyre.Get())
            UniqueShooters.Add(Pyre);
    }
    if (ExtraEntries)
    {
        for (const FServerEntry& Entry : *ExtraEntries)
        {
            if (auto* Pyre = Entry.SourcePyre.Get())
                UniqueShooters.Add(Pyre);
        }
    }
    for (UDesertEagleSovereignPyreComponent* Pyre : UniqueShooters)
        Pyre->SyncActiveMarksSummaryAuthority();
}

void UDesertEagleGoldenBulletMark::OnRep_Mark()
{
    UpdateEnemyStatusBadge();
    if (IsDedicatedServerPyre(this))
    {
        RefreshTickState();
        return;
    }

    if (Rep.ActiveCount > 0)
    {
        EnsureClientVisuals();
        if (Rep.TickSerial != LastObservedTickSerial)
        {
            const bool bIsInterestTick = (LastObservedTickSerial != 0 && Rep.MaxInterestHits > 0);
            LastObservedTickSerial = Rep.TickSerial;
            CrosshairPop = 1.0f;

            // Crisp dark iron-anvil tick on interest stacks (throttled >= 0.14 s, 3D attenuated, zero cartoon chime)
            const float NowVis = GetWorld() ? float(GetWorld()->GetTimeSeconds()) : 0.f;
            if (bIsInterestTick && (NowVis - LastInterestChimeTime) >= 0.14f)
            {
                LastInterestChimeTime = NowVis;
                if (!CachedChimeSound)
                    CachedChimeSound = LoadObject<USoundBase>(nullptr, DesertEagleSovereignPyre::TickSound3PPath);
                if (!CachedChimeAtten)
                    CachedChimeAtten = LoadObject<USoundAttenuation>(nullptr, DesertEagleSovereignPyre::EmbedAttenPath);
                if (CachedChimeSound)
                {
                    const float Pitch = FMath::Clamp(0.95f + float(Rep.MaxInterestHits) * 0.02f, 0.95f, 1.28f);
                    UGameplayStatics::PlaySoundAtLocation(
                        this, CachedChimeSound, GetOwner()->GetActorLocation(), FRotator::ZeroRotator,
                        0.38f, Pitch, 0.f, CachedChimeAtten);
                }
            }
        }
    }
    else
    {
        LastObservedTickSerial = 0;
        DestroyClientVisuals();
    }
    RefreshTickState();
}

void UDesertEagleGoldenBulletMark::UpdateEnemyStatusBadge()
{
    AActor* Owner = GetOwner();
    if (!IsValid(Owner))
        return;
    static const FName StatusType(DesertEagleSovereignPyre::StatusGoldenMark);
    const float Rem = float(FMath::Max(0.0, Rep.EarliestExpiresAt - ServerClock()));
    if (Rep.ActiveCount > 0 && Rem > 0.f)
    {
        UStatusEffectsComponent::GetOrCreate(Owner)->SetTimed(StatusType, Rem, FMath::Max<int32>(1, int32(Rep.MaxInterestHits)));
    }
    else if (auto* Status = Owner->FindComponentByClass<UStatusEffectsComponent>())
    {
        Status->Remove(StatusType);
    }
}

void UDesertEagleGoldenBulletMark::EnsureClientVisuals()
{
    if (IsDedicatedServerPyre(this) || !IsValid(GetOwner()) || !GetWorld())
        return;

    AActor* Owner = GetOwner();

    // 1. Overhead Royal Gold Targeting Crosshair
    if (!CrosshairMesh.IsValid())
    {
        UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, DesertEagleSovereignPyre::CrosshairMeshPath);
        UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, DesertEagleSovereignPyre::CrosshairMatPath);
        UMaterialInstanceDynamic* MID = nullptr;
        if (auto* Comp = SpawnGoldenVFXMesh(Owner, nullptr, Mesh, Mat, MID, 4))
        {
            Comp->SetUsingAbsoluteLocation(true);
            Comp->SetUsingAbsoluteRotation(true);
            Comp->SetUsingAbsoluteScale(true);
            CrosshairMesh = Comp;
            CrosshairMID = MID;
        }
    }

    // 2. Embedded Golden Bullet Radiant Core pinned to body hit spot
    if (!EmbedCoreMesh.IsValid())
    {
        UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, DesertEagleSovereignPyre::CoreMeshPath);
        UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, DesertEagleSovereignPyre::CoreMatPath);
        UMaterialInstanceDynamic* MID = nullptr;
        if (auto* Comp = SpawnGoldenVFXMesh(Owner, nullptr, Mesh, Mat, MID, 3))
        {
            Comp->SetUsingAbsoluteLocation(true);
            Comp->SetUsingAbsoluteRotation(true);
            Comp->SetUsingAbsoluteScale(true);
            EmbedCoreMesh = Comp;
            EmbedCoreMID = MID;
        }
    }

    // 3. Continuous Floating Golden Particles (28 orbiting 3D golden diamond motes in 1 draw call!)
    if (!FloatingMotesISM.IsValid())
    {
        UStaticMesh* SparkMesh = LoadObject<UStaticMesh>(nullptr, DesertEagleSovereignPyre::SparkMeshPath);
        UMaterialInterface* SparkMat = LoadObject<UMaterialInterface>(nullptr, DesertEagleSovereignPyre::SparkMatPath);
        if (SparkMesh && SparkMat)
        {
            auto* ISM = NewObject<UInstancedStaticMeshComponent>(Owner);
            ISM->ComponentTags.Add(TagGoldenVFX);
            ISM->ComponentTags.Add(TagWeaponTransientFX);
            ISM->bUseAttachParentBound = false;
            ISM->SetupAttachment(Owner->GetRootComponent());
            ISM->SetUsingAbsoluteLocation(true);
            ISM->SetUsingAbsoluteRotation(true);
            ISM->SetUsingAbsoluteScale(true);
            ISM->SetStaticMesh(SparkMesh);
            ISM->SetMaterial(0, SparkMat);
            ISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            ISM->SetGenerateOverlapEvents(false);
            ISM->SetCastShadow(false);
            ISM->bReceivesDecals = false;
            ISM->bVisibleInRayTracing = false;
            ISM->bAffectDynamicIndirectLighting = false;
            ISM->bAffectDistanceFieldLighting = false;
            ISM->SetCanEverAffectNavigation(false);
            ISM->SetCullDistance(GoldenVFXCullDistCM);
            ISM->SetNumCustomDataFloats(2);
            ISM->RegisterComponent();
            FloatingMotesISM = ISM;

            MoteSeeds.Reset(DesertEagleSovereignPyre::FloatingMoteCount);
            FRandomStream Rng(GetTypeHash(Owner->GetFName()) ^ 0x50AE777u);
            for (int32 I = 0; I < DesertEagleSovereignPyre::FloatingMoteCount; ++I)
            {
                FMoteSeed S;
                S.BaseAngle = (float(I) / float(DesertEagleSovereignPyre::FloatingMoteCount)) * 2.f * PI + Rng.FRandRange(-0.18f, 0.18f);
                S.Radius = Rng.FRandRange(30.f, 76.f);
                S.Speed = Rng.FRandRange(0.55f, 1.35f) * (I % 2 == 0 ? 1.f : -1.f);
                S.Phase = Rng.FRand();
                S.HeightSpan = Rng.FRandRange(135.f, 225.f);
                S.Scale = Rng.FRandRange(0.24f, 0.52f);
                S.Hot = Rng.FRandRange(0.35f, 1.0f);
                MoteSeeds.Add(S);
                ISM->AddInstance(FTransform::Identity, true);
            }
        }
    }

    // 4. Layered Niagara Floating Golden Motes (organic rising golden stardust)
    if (!AmbientMotesNiagara.IsValid())
    {
        if (UNiagaraSystem* MotesSys = LoadObject<UNiagaraSystem>(nullptr, DesertEagleSovereignPyre::MotesNiagaraPath))
        {
            auto* NC = NewObject<UNiagaraComponent>(Owner);
            NC->ComponentTags.Add(TagGoldenVFX);
            NC->ComponentTags.Add(TagWeaponTransientFX);
            NC->bUseAttachParentBound = false;
            NC->SetupAttachment(Owner->GetRootComponent());
            NC->SetAutoActivate(false);
            NC->SetCastShadow(false);
            NC->bReceivesDecals = false;
            NC->SetVisibleInRayTracing(false);
            NC->SetAffectDistanceFieldLighting(false);
            NC->SetAffectDynamicIndirectLighting(false);
            NC->SetCanEverAffectNavigation(false);
            NC->SetCullDistance(GoldenVFXCullDistCM);
            NC->RegisterComponent();
            NC->SetAsset(MotesSys);
            NC->SetVariableBool(TEXT("User._AdaptTerrain"), false);
            NC->SetVariableBool(TEXT("User.AddDetail"), true);
            NC->SetVariableBool(TEXT("User.DecalON"), false);
            NC->SetVariableBool(TEXT("User.LightON"), false);
            NC->SetVariableFloat(TEXT("User.Progress"), 1.0f);
            NC->SetVariableFloat(TEXT("User._Brightness"), 16.0f);
            NC->SetVariableFloat(TEXT("User._Size"), 0.85f);
            NC->SetVariableFloat(TEXT("User.Extent"), 8.0f);
            NC->SetVariableFloat(TEXT("User.Tall"), 0.72f);
            NC->Activate(true);
            AmbientMotesNiagara = NC;
        }
    }

    // 5. Subtle Unshadowed Warm Golden Shimmer Light (ue5-lighting-workflow compliant)
    if (!MarkRimLight.IsValid())
    {
        auto* Light = NewObject<UPointLightComponent>(Owner);
        Light->ComponentTags.Add(TagGoldenVFX);
        Light->ComponentTags.Add(TagWeaponTransientFX);
        Light->SetupAttachment(Owner->GetRootComponent());
        Light->SetRelativeLocation(FVector(0.f, 0.f, 65.f));
        Light->SetIntensityUnits(ELightUnits::Unitless);
        Light->bUseInverseSquaredFalloff = false;
        Light->SetLightFalloffExponent(7.0f);
        Light->SetCastShadows(false);
        Light->SetCastVolumetricShadow(false);
        Light->SetVolumetricScatteringIntensity(0.f);
        Light->SetLightColor(FLinearColor(1.0f, 0.72f, 0.16f));
        Light->SetAttenuationRadius(210.f);
        Light->SetSourceRadius(18.f);
        Light->SpecularScale = 0.25f;
        Light->InverseExposureBlend = 0.72f;
        Light->MaxDrawDistance = 3600.f;
        Light->SetIntensity(45.f);
        Light->RegisterComponent();
        MarkRimLight = Light;
    }
}

void UDesertEagleGoldenBulletMark::DestroyClientVisuals()
{
    auto Kill = [](auto& WeakComp)
    {
        if (auto* C = WeakComp.Get(); IsValid(C))
            C->DestroyComponent();
        WeakComp.Reset();
    };
    Kill(CrosshairMesh);
    CrosshairMID.Reset();
    Kill(EmbedCoreMesh);
    EmbedCoreMID.Reset();
    Kill(FloatingMotesISM);
    MoteSeeds.Reset();
    Kill(AmbientMotesNiagara);
    Kill(MarkRimLight);
}

void UDesertEagleGoldenBulletMark::TickClientVisuals(float DeltaTime)
{
    if (IsDedicatedServerPyre(this) || Rep.ActiveCount == 0 || !IsValid(GetOwner()))
        return;

    VisualTime += DeltaTime;
    CrosshairPop = FMath::Max(0.f, CrosshairPop - DeltaTime * 3.8f);

    AActor* Owner = GetOwner();
    const float InterestLevel = FMath::Clamp(float(Rep.MaxInterestHits) / 15.f, 0.f, 1.f);
    const float RemSec = float(FMath::Max(0.0, Rep.EarliestExpiresAt - ServerClock()));
    // Urgent rapid pulse in the final 1.2 s right before auto-detonation!
    const float ImminentPulse = RemSec < 1.2f ? (0.5f + 0.5f * FMath::Sin(VisualTime * 22.f)) : 0.f;

    // 1. Update Overhead Royal Gold Crosshair
    if (auto* Cross = CrosshairMesh.Get(); IsValid(Cross))
    {
        const FVector TopAnchor = UColdSteelDamageNumberSubsystem::TargetTopAnchor(Owner);
        const float BobZ = 3.8f * FMath::Sin(VisualTime * 3.4f);
        const FVector CrossLoc = TopAnchor + FVector(0.f, 0.f, 28.f + BobZ);

        FVector ToCam = FVector::ForwardVector;
        FVector CamLoc = FVector::ZeroVector;
        if (ResolveLocalCameraLocation(GetWorld(), CamLoc))
            ToCam = (CamLoc - CrossLoc).GetSafeNormal(SMALL_NUMBER, FVector::ForwardVector);
        const float SpinDeg = VisualTime * (22.f + InterestLevel * 40.f + ImminentPulse * 35.f);
        const FQuat BillQuat = FRotationMatrix::MakeFromX(ToCam).ToQuat();
        const FQuat SpinQuat(FVector::ForwardVector, FMath::DegreesToRadians(SpinDeg));
        Cross->SetWorldLocationAndRotation(CrossLoc, BillQuat * SpinQuat);

        const float Scale = 0.72f + InterestLevel * 0.22f + CrosshairPop * 0.26f + ImminentPulse * 0.10f;
        Cross->SetWorldScale3D(FVector(Scale));

        if (auto* MID = CrosshairMID.Get())
        {
            MID->SetScalarParameterValue(TEXT("Fade"), 1.0f);
            MID->SetScalarParameterValue(TEXT("InterestLevel"), FMath::Max(InterestLevel, ImminentPulse * 0.85f));
            MID->SetScalarParameterValue(TEXT("PulsePop"), FMath::Max(CrosshairPop, ImminentPulse * 0.5f));
        }
    }

    // 2. Update Embedded Golden Bullet Glowing Core
    if (auto* Core = EmbedCoreMesh.Get(); IsValid(Core))
    {
        const FVector EmbedWorld = Owner->GetActorTransform().TransformPosition(FVector(Rep.LocalEmbedOffset));
        Core->SetWorldLocation(EmbedWorld);
        const float CoreScale = 0.085f + InterestLevel * 0.055f + CrosshairPop * 0.045f;
        Core->SetWorldScale3D(FVector(CoreScale));
        if (auto* MID = EmbedCoreMID.Get())
        {
            MID->SetScalarParameterValue(TEXT("CoreFade"), 1.0f);
            MID->SetScalarParameterValue(TEXT("CorePower"), 7.5f + InterestLevel * 9.0f + CrosshairPop * 8.0f);
        }
    }

    // 3. Update 28 Floating Golden Particles spiraling upward around enemy
    if (auto* ISM = FloatingMotesISM.Get(); IsValid(ISM) && MoteSeeds.Num() == ISM->GetInstanceCount())
    {
        FVector BoundsOrg, BoundsExt;
        Owner->GetActorBounds(true, BoundsOrg, BoundsExt);
        const float BaseZ = BoundsOrg.Z - BoundsExt.Z + 12.f;
        const float RadBoost = FMath::Max(1.0f, FMath::Max(BoundsExt.X, BoundsExt.Y) / 42.f);
        const float SpeedBoost = 1.0f + InterestLevel * 0.95f;

        for (int32 I = 0; I < MoteSeeds.Num(); ++I)
        {
            const FMoteSeed& S = MoteSeeds[I];
            const float U = FMath::Frac(S.Phase + VisualTime * (0.28f * SpeedBoost + 0.14f * FMath::Abs(S.Speed)));
            const float Angle = S.BaseAngle + VisualTime * S.Speed * SpeedBoost;
            const float R = S.Radius * RadBoost * (0.86f + 0.18f * FMath::Sin(U * PI * 2.f + S.BaseAngle));
            const float Z = BaseZ + U * (S.HeightSpan + BoundsExt.Z * 0.85f);
            const FVector Pos(BoundsOrg.X + FMath::Cos(Angle) * R, BoundsOrg.Y + FMath::Sin(Angle) * R, Z);

            // Compact floating golden diamond dust motes drifting smoothly upward around enemy
            const FVector Tangent(-FMath::Sin(Angle) * S.Speed * 32.f, FMath::Cos(Angle) * S.Speed * 32.f, 72.f);
            const FQuat Rot = Tangent.GetSafeNormal().ToOrientationQuat();
            const float EdgeFade = FMath::SmoothStep(0.0f, 0.16f, U) * (1.f - FMath::SmoothStep(0.76f, 1.0f, U));
            const float Sc = S.Scale * (0.85f + 0.30f * InterestLevel) * (0.65f + 0.35f * EdgeFade);
            const FTransform Xf(Rot, Pos, FVector(Sc * 0.38f, Sc * 0.82f, Sc * 0.82f));
            ISM->UpdateInstanceTransform(I, Xf, true, false, false);
            ISM->SetCustomDataValue(I, 0, EdgeFade, false);
            ISM->SetCustomDataValue(I, 1, FMath::Clamp(S.Hot + InterestLevel * 0.4f + CrosshairPop * 0.3f, 0.f, 1.f), false);
        }
        ISM->MarkRenderStateDirty();
    }

    // 4. Update Niagara & Subtle Rim Light
    if (auto* NC = AmbientMotesNiagara.Get(); IsValid(NC))
    {
        NC->SetVariableFloat(TEXT("User._Brightness"), 14.f + InterestLevel * 18.f + CrosshairPop * 10.f);
    }
    if (auto* Light = MarkRimLight.Get(); IsValid(Light))
    {
        const float Pulse = 0.85f + 0.15f * FMath::Sin(VisualTime * (4.5f + InterestLevel * 6.0f));
        Light->SetIntensity((42.f + InterestLevel * 68.f + CrosshairPop * 55.f) * Pulse);
    }
}

void UDesertEagleGoldenBulletMark::RefreshTickState()
{
    const bool bServerActive = GetOwner() && GetOwner()->HasAuthority() && !ServerMarks.IsEmpty();
    const bool bClientActive = !IsDedicatedServerPyre(this) && Rep.ActiveCount > 0;
    SetComponentTickEnabled(bServerActive || bClientActive);
}

void UDesertEagleGoldenBulletMark::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

    if (AActor* Owner = GetOwner(); Owner && Owner->HasAuthority() && !ServerMarks.IsEmpty())
    {
        const double Now = ServerClock();
        const bool bDead = IsTargetDead(Owner);
        TArray<FServerEntry> Expired;
        for (int32 I = ServerMarks.Num() - 1; I >= 0; --I)
        {
            if (bDead || Now >= ServerMarks[I].ExpiresAt)
            {
                Expired.Add(ServerMarks[I]);
                ServerMarks.RemoveAt(I);
            }
        }
        if (!Expired.IsEmpty())
        {
            SyncRepFromServerMarks();
            for (const FServerEntry& Entry : Expired)
                DetonateEntryAuthority(Entry, !bDead);
            NotifyAllShootersSummary(&Expired);
        }
    }

    TickClientVisuals(DeltaTime);
    RefreshTickState();
}

void UDesertEagleGoldenBulletMark::EndPlay(const EEndPlayReason::Type Reason)
{
    if (bBoundTakeDamage && IsValid(GetOwner()))
    {
        GetOwner()->OnTakeAnyDamage.RemoveDynamic(this, &UDesertEagleGoldenBulletMark::OnOwnerTakeAnyDamage);
        bBoundTakeDamage = false;
    }
    TArray<FServerEntry> Pending;
    if (GetOwner() && GetOwner()->HasAuthority() && !ServerMarks.IsEmpty())
        Pending = MoveTemp(ServerMarks);
    ServerMarks.Reset();
    if (!Pending.IsEmpty())
        NotifyAllShootersSummary(&Pending);
    DestroyClientVisuals();
    Super::EndPlay(Reason);
}

// ============================================================================
//  UDesertEagleSovereignPyreComponent (Player-owned controller & Detonation VFX)
// ============================================================================

void UDesertEagleSovereignPyreComponent::FGoldenDetonationVFX::DestroyAll()
{
    auto Kill = [](auto& WeakComp)
    {
        if (auto* C = WeakComp.Get(); IsValid(C))
            C->DestroyComponent();
        WeakComp.Reset();
    };
    Kill(FlashLight);
    Kill(BurstNiagaraComp);
    Kill(BurstSparksISM);
    Kill(AirRingMesh);
    Kill(GroundRingMesh);
    Kill(CoreOrbMesh);
    Kill(InnerPillarMesh);
    Kill(OuterPillarMesh);
    Kill(RootComp);
    OuterPillarMID.Reset();
    InnerPillarMID.Reset();
    CoreOrbMID.Reset();
    GroundRingMID.Reset();
    AirRingMID.Reset();
    Sparks.Reset();
}

UDesertEagleSovereignPyreComponent::UDesertEagleSovereignPyreComponent()
{
    SetIsReplicatedByDefault(true);
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void UDesertEagleSovereignPyreComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UDesertEagleSovereignPyreComponent, HudState);
}

double UDesertEagleSovereignPyreComponent::ServerClock() const
{
    const UWorld* W = GetWorld();
    const AGameStateBase* GS = W ? W->GetGameState() : nullptr;
    return GS ? GS->GetServerWorldTimeSeconds() : (W ? W->GetTimeSeconds() : 0.0);
}

const UColdSteelStatusModel* UDesertEagleSovereignPyreComponent::ResolveModel() const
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

FVector UDesertEagleSovereignPyreComponent::ResolveGroundBelow(const FVector& WorldPoint) const
{
    return TraceGroundPoint(GetWorld(), GetOwner(), nullptr, WorldPoint);
}

void UDesertEagleSovereignPyreComponent::Configure(const UColdSteelStatusModel* InProfile)
{
    if (InProfile)
        Profile = InProfile;
    bCoreMidsDirty = true;
    UpdateCoreMIDs();
    NotifyStatusTilesIfChanged(true);
    RefreshTickState();
}

void UDesertEagleSovereignPyreComponent::NotifyWorldWeaponChanged()
{
    bCoreMidsDirty = true;
    UpdateCoreMIDs();
    NotifyStatusTilesIfChanged(false);
    RefreshTickState();
}

void UDesertEagleSovereignPyreComponent::HandleOwnerDeath()
{
    // Already-embedded Golden Bullets remain inside enemies until their 6 s timer completes
    // so teammates can finish pumping interest into them! Just refresh local presentation.
    GoldenHoldEmptyUntil = -10.0;
    bCoreMidsDirty = true;
    UpdateCoreMIDs();
    RefreshTickState();
}

void UDesertEagleSovereignPyreComponent::EmbedGoldenBulletAuthority(
    const FString& WeaponInstance,
    uint32 FireSequence,
    AActor* Target,
    const FVector& ImpactPoint,
    float BaseBulletDamage,
    bool bAlreadyKilledTarget)
{
    AActor* Owner = GetOwner();
    auto* Shooter = Cast<AFPSGAMECharacter>(Owner);
    if (!Shooter || !Shooter->HasAuthority() || !IsValid(Target))
        return;

    const FVector ImpactLoc = !ImpactPoint.IsNearlyZero() ? ImpactPoint : Target->GetActorLocation();

    // If the Golden Bullet itself already killed the target on impact, fire a dramatic golden detonation burst
    // AND trigger the post-settlement auto-refill passive immediately!
    if (bAlreadyKilledTarget || UDesertEagleGoldenBulletMark::IsTargetDead(Target))
    {
        if (!RangedAttackQuery::IsFriendlyUnit(Shooter, Target))
        {
            const FVector GroundLoc = TraceGroundPoint(GetWorld(), Target, Shooter, Target->GetActorLocation());
            MulticastGoldenDetonation(ImpactLoc, GroundLoc, 0);
            RefillDesertEagleToMaxAuthority(WeaponInstance);
        }
        return;
    }

    if (!UDesertEagleGoldenBulletMark::CanMarkTarget(Target, Shooter))
        return;

    UDesertEagleGoldenBulletMark* Mark = UDesertEagleGoldenBulletMark::FindOrCreateOn(Target);
    if (!Mark)
        return;

    Mark->EmbedAuthority(Shooter, this, WeaponInstance, FireSequence, ImpactLoc, BaseBulletDamage);
    if (!ActiveTargetMarks.Contains(Mark))
        ActiveTargetMarks.Add(Mark);

    MulticastEmbedCue(ImpactLoc);
    SyncActiveMarksSummaryAuthority();
    UpdateCoreMIDs();
    RefreshTickState();
}

void UDesertEagleSovereignPyreComponent::NotifyDesertEagleReloadCompletedAuthority(const FString& WeaponInstance)
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority())
        return;

    if (ActiveTargetMarks.IsEmpty())
    {
        UpdateCoreMIDs();
        return;
    }

    // Snapshot array before settling because detonation callbacks prune/update ActiveTargetMarks
    TArray<TWeakObjectPtr<UDesertEagleGoldenBulletMark>> Snapshot = ActiveTargetMarks;
    for (const TWeakObjectPtr<UDesertEagleGoldenBulletMark>& WeakMark : Snapshot)
    {
        if (UDesertEagleGoldenBulletMark* Mark = WeakMark.Get(); IsValid(Mark))
        {
            Mark->SettleByShooterReloadAuthority(this, WeaponInstance);
        }
    }

    SyncActiveMarksSummaryAuthority();
    UpdateCoreMIDs();
    RefreshTickState();
}

void UDesertEagleSovereignPyreComponent::SyncActiveMarksSummaryAuthority()
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority())
        return;

    int32 Count = 0;
    uint16 BestHits = 0;
    double Earliest = 0.0;
    for (int32 I = ActiveTargetMarks.Num() - 1; I >= 0; --I)
    {
        UDesertEagleGoldenBulletMark* Mark = ActiveTargetMarks[I].Get();
        if (!IsValid(Mark) || !Mark->HasActiveServerMarks())
        {
            ActiveTargetMarks.RemoveAtSwap(I);
            continue;
        }
        int32 C = 0;
        uint16 B = 0;
        double E = 0.0;
        Mark->GatherShooterSummary(this, C, B, E);
        if (C <= 0)
        {
            ActiveTargetMarks.RemoveAtSwap(I);
            continue;
        }
        Count += C;
        BestHits = FMath::Max(BestHits, B);
        if (Earliest <= 0.0 || (E > 0.0 && E < Earliest))
            Earliest = E;
    }

    const uint8 NextCount = uint8(FMath::Min(Count, 255));
    if (HudState.ActiveMarksCount != NextCount || HudState.HighestInterestHits != BestHits
        || FMath::Abs(HudState.EarliestExpiresAt - Earliest) > 0.05)
    {
        HudState.ActiveMarksCount = NextCount;
        HudState.HighestInterestHits = BestHits;
        HudState.EarliestExpiresAt = Earliest;
        ++HudState.Revision;
        Owner->ForceNetUpdate();
        OnRep_HudState();
    }
}

void UDesertEagleSovereignPyreComponent::BroadcastDetonationAuthority(
    AActor* Target,
    const FVector& ImpactPoint,
    const FVector& GroundPoint,
    float TrueDamage,
    uint16 InterestHits,
    bool bKilled)
{
    if (!GetOwner() || !GetOwner()->HasAuthority())
        return;

    MulticastGoldenDetonation(ImpactPoint, GroundPoint, InterestHits);

    if (TrueDamage > 0.f || bKilled)
    {
        ClientGoldenDetonationNumber(Target, ImpactPoint, TrueDamage, InterestHits, bKilled);
    }
}

void UDesertEagleSovereignPyreComponent::RefillDesertEagleToMaxAuthority(const FString& WeaponInstance)
{
    auto* Shooter = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Shooter || !Shooter->HasAuthority() || WeaponInstance.IsEmpty())
        return;

    int32 NewMag = 0;
    int32 NewVirtual = 0;
    int32 MaxCapacity = 0;
    bool bRefilled = false;

    if (Shooter->IsLocallyControlled())
    {
        if (auto* Model = Shooter->GetGameInstance() ? Shooter->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
            bRefilled = Model->RefillDesertEagleGoldenBullet(Shooter, WeaponInstance, NewMag, NewVirtual, MaxCapacity);
        if (bRefilled)
            OnGoldenBulletAutoRefillLocal(WeaponInstance, NewMag, NewVirtual, MaxCapacity);
    }
    else if (auto* PS = Shooter->GetPlayerState<AColdSteelPlayerState>())
    {
        bRefilled = PS->RefillDesertEagleGoldenBulletAuthority(Shooter, WeaponInstance, NewMag, NewVirtual, MaxCapacity);
        if (bRefilled)
            ClientOnGoldenBulletAutoRefill(WeaponInstance, NewMag, NewVirtual, MaxCapacity);
    }
}

void UDesertEagleSovereignPyreComponent::ClientOnGoldenBulletAutoRefill_Implementation(
    const FString& WeaponInstance, int32 NewMag, int32 NewVirtual, int32 MaxCapacity)
{
    OnGoldenBulletAutoRefillLocal(WeaponInstance, NewMag, NewVirtual, MaxCapacity);
}

void UDesertEagleSovereignPyreComponent::OnGoldenBulletAutoRefillLocal(
    const FString& WeaponInstance, int32 NewMag, int32 NewVirtual, int32 MaxCapacity)
{
    if (IsDedicatedServerPyre(this))
        return;
    auto* Shooter = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Shooter || !Shooter->IsLocallyControlled())
        return;

    // On remote clients, mirror the authoritative refill immediately into local model & active weapon
    // (works whether the Desert Eagle is currently held OR stowed in the inactive weapon set).
    if (GetNetMode() == NM_Client)
    {
        if (auto* Model = Shooter->GetGameInstance() ? Shooter->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
            Model->ApplyDesertEagleGoldenRefillClient(Shooter, WeaponInstance, NewMag, NewVirtual);
    }

    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
    AutoRefillHintUntil = Now + double(DesertEagleSovereignPyre::AutoRefillHudHintSeconds);
    GoldenHoldEmptyUntil = -10.0;
    CachedRefillMag = NewMag;
    CachedRefillCap = MaxCapacity;

    EnsureClientAssetsLoaded();
    if (RefillMechSoundAsset)
        UGameplayStatics::PlaySound2D(this, RefillMechSoundAsset, 0.82f, 1.06f);
    if (TickSound3DAsset)
        UGameplayStatics::PlaySound2D(this, TickSound3DAsset, 0.36f, 1.12f);

    UpdateCoreMIDs();
    NotifyStatusTilesIfChanged(true);
    RefreshTickState();
}

float UDesertEagleSovereignPyreComponent::AutoRefillHintRemainingSeconds() const
{
    const UWorld* W = GetWorld();
    if (!W || AutoRefillHintUntil <= 0.0)
        return 0.f;
    return float(FMath::Max(0.0, AutoRefillHintUntil - W->GetTimeSeconds()));
}

void UDesertEagleSovereignPyreComponent::ClientGoldenDetonationNumber_Implementation(
    AActor* Target, FVector_NetQuantize WorldPoint, float TrueDamage, uint16 InterestHits, bool bKilled)
{
    if (IsDedicatedServerPyre(this))
        return;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    auto* PC = Char ? Cast<APlayerController>(Char->GetController()) : nullptr;
    if (!PC || !PC->IsLocalController() || (TrueDamage <= 0.f && !bKilled))
        return;

    if (auto* Numbers = GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelDamageNumberSubsystem>())
    {
        const FVector Anchor = IsValid(Target)
            ? UColdSteelDamageNumberSubsystem::TargetTopAnchor(Target)
            : FVector(WorldPoint) + FVector(0.f, 0.f, 65.f);
        Numbers->PushDamageNumber(Target, PC, Anchor, TrueDamage, true, bKilled, true, IsValid(Target), 0.f);
    }
}

void UDesertEagleSovereignPyreComponent::MulticastEmbedCue_Implementation(FVector_NetQuantize WorldPoint)
{
    if (IsDedicatedServerPyre(this))
        return;
    EnsureClientAssetsLoaded();
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (Char && Char->IsLocallyControlled())
    {
        if (EmbedSoundAsset)
            UGameplayStatics::PlaySound2D(this, EmbedSoundAsset, 0.95f, 1.0f);
    }
    else if (USoundBase* RemoteEmbed = EmbedSound3DAsset ? EmbedSound3DAsset.Get() : EmbedSoundAsset.Get())
    {
        UGameplayStatics::PlaySoundAtLocation(
            this, RemoteEmbed, FVector(WorldPoint), FRotator::ZeroRotator,
            0.92f, 1.0f, 0.f, EmbedAttenAsset ? EmbedAttenAsset.Get() : DetonateAttenAsset.Get());
    }
}

void UDesertEagleSovereignPyreComponent::NotifyGoldenBulletLaunch(const FVector& StartLoc, const FVector& EndLoc)
{
    if (const UWorld* W = GetWorld())
        GoldenHoldEmptyUntil = W->GetTimeSeconds() + 0.85;
    if (GetOwner() && GetOwner()->HasAuthority())
        MulticastGoldenWake(StartLoc, EndLoc);
    else if (!IsDedicatedServerPyre(this))
        SpawnWakeLocal(StartLoc, EndLoc);
    RefreshTickState();
}

bool UDesertEagleSovereignPyreComponent::ShouldDeferEmptyAutoReload() const
{
    if (HudState.ActiveMarksCount > 0)
        return true;
    const UWorld* W = GetWorld();
    return W && GoldenHoldEmptyUntil > 0.0 && W->GetTimeSeconds() < GoldenHoldEmptyUntil;
}

void UDesertEagleSovereignPyreComponent::MulticastGoldenWake_Implementation(FVector_NetQuantize StartLoc, FVector_NetQuantize EndLoc)
{
    if (IsDedicatedServerPyre(this))
        return;
    SpawnWakeLocal(FVector(StartLoc), FVector(EndLoc));
}

void UDesertEagleSovereignPyreComponent::MulticastGoldenDetonation_Implementation(
    FVector_NetQuantize ImpactPoint, FVector_NetQuantize GroundPoint, uint16 InterestHits)
{
    if (IsDedicatedServerPyre(this))
        return;
    SpawnDetonationVFXLocal(FVector(ImpactPoint), FVector(GroundPoint), InterestHits);
}

bool UDesertEagleSovereignPyreComponent::IsLastRoundChamberedLocal() const
{
    const auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    const UColdSteelStatusModel* Model = ResolveModel();
    const UGunsmithSystem* Gunsmith = (Char && Char->GetGameInstance())
        ? Char->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;
    if (!Char || !Model || !Gunsmith || Model->ActiveProductionTool())
        return false;

    if (Char->DualPistols && Char->DualPistols->IsActive())
    {
        for (int32 Side = 0; Side < 2; ++Side)
        {
            const auto& H = Char->DualPistols->Hand(Side);
            if (!H.Item.InstanceId.IsEmpty()
                && DesertEagleSovereignPyre::InstalledOnItem(H.Item, Gunsmith)
                && H.Rounds == 1)
            {
                return true;
            }
        }
        return false;
    }

    const FColdSteelItem* Main = Model->Equipped();
    if (Main && DesertEagleSovereignPyre::InstalledOnItem(*Main, Gunsmith))
    {
        return Char->GetMagazineAmmo() == 1;
    }
    return false;
}

float UDesertEagleSovereignPyreComponent::EarliestMarkRemainingSeconds() const
{
    if (HudState.ActiveMarksCount == 0 || HudState.EarliestExpiresAt <= 0.0)
        return 0.f;
    return float(FMath::Max(0.0, HudState.EarliestExpiresAt - ServerClock()));
}

void UDesertEagleSovereignPyreComponent::OnRep_HudState()
{
    UpdateCoreMIDs();
    NotifyStatusTilesIfChanged(false);
    RefreshTickState();
}

void UDesertEagleSovereignPyreComponent::NotifyStatusTilesIfChanged(bool bForce)
{
    if (IsDedicatedServerPyre(this))
        return;
    auto* Char = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Char || !Char->IsLocallyControlled())
        return;
    const bool bReady = IsLastRoundChamberedLocal();
    const bool bRefilled = AutoRefillHintRemainingSeconds() > 0.f;
    if (bForce || bReady != bLastNotifiedReady
        || bRefilled != bLastNotifiedRefilled
        || HudState.ActiveMarksCount != LastNotifiedMarks
        || HudState.HighestInterestHits != LastNotifiedHits)
    {
        bLastNotifiedReady = bReady;
        bLastNotifiedRefilled = bRefilled;
        LastNotifiedMarks = HudState.ActiveMarksCount;
        LastNotifiedHits = HudState.HighestInterestHits;
        UStatusEffectsComponent::Notify(Char);
    }
}

void UDesertEagleSovereignPyreComponent::EnsureClientAssetsLoaded()
{
    if (IsDedicatedServerPyre(this))
        return;
    if (!PillarMeshAsset)     PillarMeshAsset     = LoadObject<UStaticMesh>(nullptr, DesertEagleSovereignPyre::PillarMeshPath);
    if (!ShockRingMeshAsset)  ShockRingMeshAsset  = LoadObject<UStaticMesh>(nullptr, DesertEagleSovereignPyre::ShockRingMeshPath);
    if (!CoreMeshAsset)       CoreMeshAsset       = LoadObject<UStaticMesh>(nullptr, DesertEagleSovereignPyre::CoreMeshPath);
    if (!SparkMeshAsset)      SparkMeshAsset      = LoadObject<UStaticMesh>(nullptr, DesertEagleSovereignPyre::SparkMeshPath);
    if (!PillarMatAsset)      PillarMatAsset      = LoadObject<UMaterialInterface>(nullptr, DesertEagleSovereignPyre::PillarMatPath);
    if (!ShockRingMatAsset)   ShockRingMatAsset   = LoadObject<UMaterialInterface>(nullptr, DesertEagleSovereignPyre::ShockRingMatPath);
    if (!CoreMatAsset)        CoreMatAsset        = LoadObject<UMaterialInterface>(nullptr, DesertEagleSovereignPyre::CoreMatPath);
    if (!SparkMatAsset)       SparkMatAsset       = LoadObject<UMaterialInterface>(nullptr, DesertEagleSovereignPyre::SparkMatPath);
    if (!BurstNiagaraAsset)   BurstNiagaraAsset   = LoadObject<UNiagaraSystem>(nullptr, DesertEagleSovereignPyre::BurstNiagaraPath);
    if (!EmbedSoundAsset)     EmbedSoundAsset     = LoadObject<USoundBase>(nullptr, DesertEagleSovereignPyre::EmbedSound1PPath);
    if (!EmbedSound3DAsset)   EmbedSound3DAsset   = LoadObject<USoundBase>(nullptr, DesertEagleSovereignPyre::EmbedSound3PPath);
    if (!EmbedAttenAsset)     EmbedAttenAsset     = LoadObject<USoundAttenuation>(nullptr, DesertEagleSovereignPyre::EmbedAttenPath);
    if (!TickSound3DAsset)    TickSound3DAsset    = LoadObject<USoundBase>(nullptr, DesertEagleSovereignPyre::TickSound3PPath);
    if (!DetonateSound2DAsset)DetonateSound2DAsset= LoadObject<USoundBase>(nullptr, DesertEagleSovereignPyre::DetonateSound2DPath);
    if (!DetonateSound3DAsset)DetonateSound3DAsset= LoadObject<USoundBase>(nullptr, DesertEagleSovereignPyre::DetonateSound3DPath);
    if (!DetonateAttenAsset)  DetonateAttenAsset  = LoadObject<USoundAttenuation>(nullptr, DesertEagleSovereignPyre::DetonateAttenPath);
    if (!RefillMechSoundAsset)RefillMechSoundAsset= LoadObject<USoundBase>(nullptr, DesertEagleSovereignPyre::RefillMechSoundPath);
}

void UDesertEagleSovereignPyreComponent::SpawnWakeLocal(const FVector& StartLoc, const FVector& EndLoc)
{
    if (IsDedicatedServerPyre(this) || !GetOwner() || !GetWorld())
        return;

    const FVector Delta = EndLoc - StartLoc;
    const float Dist = Delta.Size();
    if (Dist < 10.f)
        return;

    UStaticMesh* WakeMesh = LoadObject<UStaticMesh>(nullptr, DesertEagleSovereignPyre::WakeMeshPath);
    UMaterialInterface* WakeMat = LoadObject<UMaterialInterface>(nullptr, DesertEagleSovereignPyre::WakeMatPath);
    if (!WakeMesh || !WakeMat)
        return;

    FWakeTrail* Chosen = nullptr;
    for (FWakeTrail& T : WakePool)
    {
        if (!T.bActive) { Chosen = &T; break; }
    }
    if (!Chosen && WakePool.Num() < 6)
    {
        Chosen = &WakePool.AddDefaulted_GetRef();
        auto* Sm = NewObject<UStaticMeshComponent>(GetOwner());
        Sm->ComponentTags.Add(TagGoldenVFX);
        Sm->ComponentTags.Add(TagWeaponTransientFX);
        Sm->bUseAttachParentBound = false;
        Sm->SetStaticMesh(WakeMesh);
        Sm->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Sm->SetGenerateOverlapEvents(false);
        Sm->SetCastShadow(false);
        Sm->bReceivesDecals = false;
        Sm->SetVisibleInRayTracing(false);
        Sm->SetAffectDistanceFieldLighting(false);
        Sm->SetAffectDynamicIndirectLighting(false);
        Sm->SetCanEverAffectNavigation(false);
        Sm->SetCullDistance(GoldenVFXCullDistCM);
        Sm->RegisterComponentWithWorld(GetWorld());
        Chosen->Comp = Sm;
        Chosen->MID = Sm->CreateDynamicMaterialInstance(0, WakeMat);
    }
    if (!Chosen)
        Chosen = &WakePool[0];

    if (auto* Sm = Chosen->Comp.Get())
    {
        const FRotator Rot = Delta.GetSafeNormal().Rotation();
        Sm->SetWorldLocationAndRotation(StartLoc, Rot);
        Sm->SetWorldScale3D(FVector(Dist / 100.f, 0.78f, 0.78f));
        Sm->SetVisibility(true);
        if (auto* Mid = Chosen->MID.Get())
        {
            Mid->SetScalarParameterValue(TEXT("TrailAge"), 0.f);
            Mid->SetScalarParameterValue(TEXT("HoldSeconds"), 0.36f);
            Mid->SetScalarParameterValue(TEXT("FadeSeconds"), 0.36f);
            Mid->SetScalarParameterValue(TEXT("TrailLengthM"), Dist / 100.f);
            Mid->SetScalarParameterValue(TEXT("WakeSeed"), FMath::FRand());
        }
        Chosen->Age = 0.f;
        Chosen->Duration = 0.72f;
        Chosen->bActive = true;
    }

    // Brief warm golden muzzle flash (ue5-lighting-workflow compliant)
    if (!MuzzleFlashLight.IsValid())
    {
        auto* Pl = NewObject<UPointLightComponent>(GetOwner());
        Pl->ComponentTags.Add(TagGoldenVFX);
        Pl->ComponentTags.Add(TagWeaponTransientFX);
        Pl->SetIntensityUnits(ELightUnits::Unitless);
        Pl->bUseInverseSquaredFalloff = false;
        Pl->SetLightFalloffExponent(7.0f);
        Pl->SetAttenuationRadius(240.f);
        Pl->SetLightColor(FLinearColor(1.0f, 0.72f, 0.18f));
        Pl->SetCastShadows(false);
        Pl->SetCastVolumetricShadow(false);
        Pl->SetVolumetricScatteringIntensity(0.f);
        Pl->MaxDrawDistance = 3600.f;
        Pl->InverseExposureBlend = 0.72f;
        Pl->RegisterComponentWithWorld(GetWorld());
        MuzzleFlashLight = Pl;
    }
    if (auto* Pl = MuzzleFlashLight.Get())
    {
        Pl->SetWorldLocation(StartLoc);
        Pl->SetIntensity(190.f);
        Pl->SetVisibility(true);
        MuzzleFlashRemaining = 0.14f;
    }

    RefreshTickState();
}

void UDesertEagleSovereignPyreComponent::SpawnDetonationVFXLocal(
    const FVector& ImpactPoint, const FVector& GroundPoint, uint16 InterestHits)
{
    UWorld* World = GetWorld();
    AActor* Owner = GetOwner();
    if (!World || !Owner || IsDedicatedServerPyre(this))
        return;

    EnsureClientAssetsLoaded();

    // Bound max simultaneous golden detonations per player to 4 for rock-solid frame time
    while (ActiveDetonations.Num() >= 4)
    {
        ActiveDetonations[0].DestroyAll();
        ActiveDetonations.RemoveAt(0);
    }

    const float InterestLevel = FMath::Clamp(float(InterestHits) / 15.f, 0.f, 1.f);
    const float PowerScale = 1.0f + InterestLevel * 0.42f;

    FGoldenDetonationVFX FX;
    FX.StartTime = World->GetTimeSeconds();
    FX.Duration = DesertEagleSovereignPyre::DetonationVFXDurationSec;
    FX.InterestLevel = InterestLevel;
    FX.ImpactLoc = ImpactPoint;
    FX.GroundLoc = GroundPoint;

    auto* Root = NewObject<USceneComponent>(Owner);
    Root->ComponentTags.Add(TagGoldenVFX);
    Root->ComponentTags.Add(TagWeaponTransientFX);
    Root->SetUsingAbsoluteLocation(true);
    Root->SetUsingAbsoluteRotation(true);
    Root->SetUsingAbsoluteScale(true);
    Root->RegisterComponent();
    Root->SetWorldLocationAndRotation(GroundPoint, FRotator::ZeroRotator);
    FX.RootComp = Root;

    // Layer 1A: Outer Fluted Sky-Piercing Royal Gold Light Pillar (14 m tall)
    {
        UMaterialInstanceDynamic* MID = nullptr;
        if (auto* Comp = SpawnGoldenVFXMesh(Owner, Root, PillarMeshAsset, PillarMatAsset, MID, 2))
        {
            Comp->SetRelativeLocation(FVector(0.f, 0.f, -8.f));
            Comp->SetRelativeScale3D(FVector(0.95f * PowerScale, 0.95f * PowerScale, 1.0f));
            if (MID)
            {
                MID->SetScalarParameterValue(TEXT("PillarFade"), 1.0f);
                MID->SetScalarParameterValue(TEXT("CoreBoost"), 0.0f);
                MID->SetScalarParameterValue(TEXT("InterestLevel"), InterestLevel);
            }
            FX.OuterPillarMesh = Comp;
            FX.OuterPillarMID = MID;
        }
    }

    // Layer 1B: Inner Blinding Platinum-Gold Verdict Pillar Core
    {
        UMaterialInstanceDynamic* MID = nullptr;
        if (auto* Comp = SpawnGoldenVFXMesh(Owner, Root, PillarMeshAsset, PillarMatAsset, MID, 3))
        {
            Comp->SetRelativeLocation(FVector(0.f, 0.f, -8.f));
            Comp->SetRelativeScale3D(FVector(0.38f * PowerScale, 0.38f * PowerScale, 1.06f));
            if (MID)
            {
                MID->SetScalarParameterValue(TEXT("PillarFade"), 1.0f);
                MID->SetScalarParameterValue(TEXT("CoreBoost"), 1.0f);
                MID->SetScalarParameterValue(TEXT("InterestLevel"), InterestLevel);
            }
            FX.InnerPillarMesh = Comp;
            FX.InnerPillarMID = MID;
        }
    }

    // Layer 2: Blazing Golden Detonation Core Orb (anchored at ImpactPoint)
    {
        UMaterialInstanceDynamic* MID = nullptr;
        if (auto* Comp = SpawnGoldenVFXMesh(Owner, Root, CoreMeshAsset, CoreMatAsset, MID, 4))
        {
            Comp->SetWorldLocation(ImpactPoint);
            Comp->SetWorldScale3D(FVector(0.26f * PowerScale));
            if (MID)
            {
                MID->SetScalarParameterValue(TEXT("CoreFade"), 1.0f);
                MID->SetScalarParameterValue(TEXT("CorePower"), 14.0f + InterestLevel * 10.f);
            }
            FX.CoreOrbMesh = Comp;
            FX.CoreOrbMID = MID;
        }
    }

    // Layer 3A: Razor Horizontal Ground Shockwave Ring
    {
        UMaterialInstanceDynamic* MID = nullptr;
        if (auto* Comp = SpawnGoldenVFXMesh(Owner, Root, ShockRingMeshAsset, ShockRingMatAsset, MID, 3))
        {
            Comp->SetRelativeLocation(FVector(0.f, 0.f, 14.f));
            Comp->SetRelativeScale3D(FVector(0.32f, 0.32f, 1.25f));
            if (MID)
            {
                MID->SetScalarParameterValue(TEXT("RingFade"), 1.0f);
                MID->SetScalarParameterValue(TEXT("InterestLevel"), InterestLevel);
            }
            FX.GroundRingMesh = Comp;
            FX.GroundRingMID = MID;
        }
    }

    // Layer 3B: Tilted Mid-Air Royal Halo Shockwave Ring at impact center
    {
        UMaterialInstanceDynamic* MID = nullptr;
        if (auto* Comp = SpawnGoldenVFXMesh(Owner, Root, ShockRingMeshAsset, ShockRingMatAsset, MID, 3))
        {
            Comp->SetWorldLocationAndRotation(ImpactPoint, FRotator(22.f, FMath::FRandRange(0.f, 360.f), -14.f));
            Comp->SetWorldScale3D(FVector(0.24f, 0.24f, 1.0f));
            if (MID)
            {
                MID->SetScalarParameterValue(TEXT("RingFade"), 1.0f);
                MID->SetScalarParameterValue(TEXT("InterestLevel"), InterestLevel);
            }
            FX.AirRingMesh = Comp;
            FX.AirRingMID = MID;
        }
    }

    // Layer 4: 72 High-Velocity 3D Scattering Golden Spark Streaks & Shards (1 ISM draw call!)
    if (SparkMeshAsset && SparkMatAsset)
    {
        auto* ISM = NewObject<UInstancedStaticMeshComponent>(Owner);
        ISM->ComponentTags.Add(TagGoldenVFX);
        ISM->ComponentTags.Add(TagWeaponTransientFX);
        ISM->bUseAttachParentBound = false;
        ISM->SetupAttachment(Root);
        ISM->SetUsingAbsoluteLocation(true);
        ISM->SetUsingAbsoluteRotation(true);
        ISM->SetUsingAbsoluteScale(true);
        ISM->SetStaticMesh(SparkMeshAsset);
        ISM->SetMaterial(0, SparkMatAsset);
        ISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        ISM->SetGenerateOverlapEvents(false);
        ISM->SetCastShadow(false);
        ISM->bReceivesDecals = false;
        ISM->bVisibleInRayTracing = false;
        ISM->bAffectDynamicIndirectLighting = false;
        ISM->bAffectDistanceFieldLighting = false;
        ISM->SetCanEverAffectNavigation(false);
        ISM->SetCullDistance(GoldenVFXCullDistCM);
        ISM->SetNumCustomDataFloats(2);
        ISM->RegisterComponent();
        FX.BurstSparksISM = ISM;

        const int32 NumSparks = DesertEagleSovereignPyre::BurstSparkCount;
        FX.Sparks.Reserve(NumSparks);
        FRandomStream Rng(uint32(FMath::RoundToInt(FX.StartTime * 1000.0)) ^ uint32(InterestHits * 97 + 13));
        for (int32 I = 0; I < NumSparks; ++I)
        {
            FBurstSpark Sp;
            // 65% wide spherical fireworks scatter + 35% royal golden fountain shooting skyward around the pillar
            const bool bFountain = (I % 3 == 0);
            const float Az = Rng.FRandRange(0.f, 2.f * PI);
            const float Elev = bFountain ? Rng.FRandRange(0.45f, 1.32f) : Rng.FRandRange(-0.22f, 0.95f);
            const float Speed = Rng.FRandRange(bFountain ? 680.f : 520.f, bFountain ? 1580.f : 1360.f) * PowerScale;
            const FVector Dir(FMath::Cos(Elev) * FMath::Cos(Az), FMath::Cos(Elev) * FMath::Sin(Az), FMath::Sin(Elev));
            Sp.Pos = ImpactPoint + Dir * Rng.FRandRange(6.f, 26.f);
            Sp.Vel = Dir * Speed;
            Sp.MaxLife = Rng.FRandRange(0.55f, 1.02f);
            Sp.Scale = Rng.FRandRange(0.55f, 1.35f) * PowerScale;
            Sp.Hot = Rng.FRandRange(0.55f, 1.0f);
            FX.Sparks.Add(Sp);

            const FTransform InitXf(Dir.ToOrientationQuat(), Sp.Pos, FVector(Sp.Scale * 2.1f, Sp.Scale * 0.65f, Sp.Scale * 0.65f));
            ISM->AddInstance(InitXf, true);
            ISM->SetCustomDataValue(I, 0, 1.0f, false);
            ISM->SetCustomDataValue(I, 1, Sp.Hot, false);
        }
        ISM->MarkRenderStateDirty();
    }

    // Layer 5: Layered UE5 Niagara Golden Star-Plume Burst
    if (BurstNiagaraAsset)
    {
        auto* NC = NewObject<UNiagaraComponent>(Owner);
        NC->ComponentTags.Add(TagGoldenVFX);
        NC->ComponentTags.Add(TagWeaponTransientFX);
        NC->bUseAttachParentBound = false;
        NC->SetupAttachment(Root);
        NC->SetWorldLocation(ImpactPoint);
        NC->SetAutoActivate(false);
        NC->SetCastShadow(false);
        NC->bReceivesDecals = false;
        NC->SetVisibleInRayTracing(false);
        NC->SetAffectDistanceFieldLighting(false);
        NC->SetAffectDynamicIndirectLighting(false);
        NC->SetCanEverAffectNavigation(false);
        NC->SetCullDistance(GoldenVFXCullDistCM);
        NC->RegisterComponent();
        NC->SetAsset(BurstNiagaraAsset);
        NC->SetVariableFloat(TEXT("User.Radius"), 260.f * PowerScale);
        NC->SetVariableFloat(TEXT("User.Kind"), 2.f);
        NC->Activate(true);
        FX.BurstNiagaraComp = NC;
    }

    // Layer 6: Unshadowed Warm Golden Detonation Flash Light (ue5-lighting-workflow compliant)
    {
        auto* Light = NewObject<UPointLightComponent>(Owner);
        Light->ComponentTags.Add(TagGoldenVFX);
        Light->ComponentTags.Add(TagWeaponTransientFX);
        Light->SetupAttachment(Root);
        Light->SetWorldLocation(ImpactPoint + FVector(0.f, 0.f, 55.f));
        Light->SetIntensityUnits(ELightUnits::Unitless);
        Light->bUseInverseSquaredFalloff = false;
        Light->SetLightFalloffExponent(7.0f);
        Light->SetCastShadows(false);
        Light->SetCastVolumetricShadow(false);
        Light->SetVolumetricScatteringIntensity(0.f);
        Light->SetLightColor(FLinearColor(1.0f, 0.76f, 0.22f));
        Light->SetAttenuationRadius(580.f);
        Light->SetSourceRadius(36.f);
        Light->SetSoftSourceRadius(72.f);
        Light->SpecularScale = 0.30f;
        Light->InverseExposureBlend = 0.72f;
        Light->MaxDrawDistance = 4800.f;
        Light->MaxDistanceFadeRange = 800.f;
        Light->SetIntensity(390.f * PowerScale);
        Light->RegisterComponent();
        FX.FlashLight = Light;
    }

    // Layer 7: Imperial Execution Two-Stage Golden Detonation Audio (pure unobstructed 0ms snap -> vacuum -> 54ms furnace boom)
    const auto* Char = Cast<AFPSGAMECharacter>(Owner);
    const bool bLocalOwner = Char && Char->IsLocallyControlled();
    const float Pitch = FMath::Clamp(0.96f + InterestLevel * 0.08f, 0.95f, 1.04f);
    if (bLocalOwner && DetonateSound2DAsset)
    {
        UGameplayStatics::PlaySound2D(this, DetonateSound2DAsset, 1.0f, Pitch);
    }
    else if (DetonateSound3DAsset)
    {
        UGameplayStatics::PlaySoundAtLocation(
            World, DetonateSound3DAsset, ImpactPoint, FRotator::ZeroRotator,
            1.0f, Pitch, 0.f, DetonateAttenAsset);
    }

    ActiveDetonations.Add(MoveTemp(FX));
    RefreshTickState();
}

void UDesertEagleSovereignPyreComponent::TickActiveDetonations(float DeltaTime, double Now)
{
    for (int32 I = ActiveDetonations.Num() - 1; I >= 0; --I)
    {
        FGoldenDetonationVFX& W = ActiveDetonations[I];
        const float Age = float(FMath::Max(0.0, Now - W.StartTime));
        if (Age >= W.Duration)
        {
            W.DestroyAll();
            ActiveDetonations.RemoveAt(I);
            continue;
        }

        const float PowerScale = 1.0f + W.InterestLevel * 0.42f;

        // 1A. Outer Golden Light Pillar (0.00 -> 0.92 s: snaps wide & tall, gradually narrows and fades skyward)
        if (auto* OutP = W.OuterPillarMesh.Get(); IsValid(OutP))
        {
            const float T = FMath::Clamp(Age / 0.92f, 0.f, 1.f);
            if (T >= 1.f)
            {
                OutP->SetVisibility(false);
            }
            else
            {
                const float RadScale = FMath::Lerp(0.75f, 1.48f, EaseOutCubic(FMath::Clamp(Age / 0.24f, 0.f, 1.f)))
                    * FMath::Lerp(1.0f, 0.55f, FMath::SmoothStep(0.32f, 0.92f, Age)) * PowerScale;
                const float HeightScale = FMath::Lerp(0.28f, 1.05f, EaseOutCubic(FMath::Clamp(Age / 0.14f, 0.f, 1.f)));
                OutP->SetRelativeScale3D(FVector(RadScale, RadScale, HeightScale));
                OutP->SetRelativeRotation(FRotator(0.f, Age * 42.f, 0.f));
                const float Fade = FMath::SmoothStep(0.f, 0.035f, Age) * (1.f - FMath::SmoothStep(0.28f, 0.92f, Age));
                if (auto* MID = W.OuterPillarMID.Get())
                    MID->SetScalarParameterValue(TEXT("PillarFade"), Fade);
            }
        }

        // 1B. Inner Platinum-Gold Verdict Pillar Core (0.00 -> 0.58 s sharp laser-crisp strike & collapse)
        if (auto* InP = W.InnerPillarMesh.Get(); IsValid(InP))
        {
            const float T = FMath::Clamp(Age / 0.58f, 0.f, 1.f);
            if (T >= 1.f)
            {
                InP->SetVisibility(false);
            }
            else
            {
                const float RadScale = FMath::Lerp(0.48f, 0.10f, EaseOutCubic(T)) * PowerScale;
                const float HeightScale = FMath::Lerp(0.45f, 1.12f, EaseOutCubic(FMath::Clamp(Age / 0.08f, 0.f, 1.f)));
                InP->SetRelativeScale3D(FVector(RadScale, RadScale, HeightScale));
                const float Fade = FMath::SmoothStep(0.f, 0.025f, Age) * (1.f - FMath::SmoothStep(0.16f, 0.58f, Age));
                if (auto* MID = W.InnerPillarMID.Get())
                    MID->SetScalarParameterValue(TEXT("PillarFade"), Fade);
            }
        }

        // 2. Blazing Core Orb (0.00 -> 0.34 s violent bloom & incandescent vanish)
        if (auto* Orb = W.CoreOrbMesh.Get(); IsValid(Orb))
        {
            const float T = FMath::Clamp(Age / 0.34f, 0.f, 1.f);
            if (T >= 1.f)
            {
                Orb->SetVisibility(false);
            }
            else
            {
                const float S = FMath::Lerp(0.20f, 1.55f, EaseOutCubic(T)) * PowerScale;
                Orb->SetWorldScale3D(FVector(S));
                const float Fade = FMath::SmoothStep(0.f, 0.03f, Age) * (1.f - FMath::SmoothStep(0.10f, 0.34f, Age));
                if (auto* MID = W.CoreOrbMID.Get())
                    MID->SetScalarParameterValue(TEXT("CoreFade"), Fade);
            }
        }

        // 3A. Ground Shockwave Ring (0.01 -> 0.48 s blasting 0.25 m -> 2.85 m)
        if (auto* GRing = W.GroundRingMesh.Get(); IsValid(GRing))
        {
            const float T = FMath::Clamp((Age - 0.01f) / 0.47f, 0.f, 1.f);
            if (Age < 0.01f || T >= 1.f)
            {
                GRing->SetVisibility(false);
            }
            else
            {
                GRing->SetVisibility(true);
                const float R = FMath::Lerp(0.25f, 2.85f, EaseOutCubic(T)) * PowerScale;
                GRing->SetRelativeScale3D(FVector(R, R, FMath::Lerp(1.25f, 0.70f, T)));
                GRing->SetRelativeRotation(FRotator(0.f, Age * 72.f, 0.f));
                const float Fade = FMath::SmoothStep(0.01f, 0.05f, Age) * (1.f - FMath::SmoothStep(0.24f, 0.48f, Age));
                if (auto* MID = W.GroundRingMID.Get())
                    MID->SetScalarParameterValue(TEXT("RingFade"), Fade);
            }
        }

        // 3B. Mid-Air Tilted Shock Halo (0.02 -> 0.40 s blasting 0.20 m -> 2.10 m)
        if (auto* ARing = W.AirRingMesh.Get(); IsValid(ARing))
        {
            const float T = FMath::Clamp((Age - 0.02f) / 0.38f, 0.f, 1.f);
            if (Age < 0.02f || T >= 1.f)
            {
                ARing->SetVisibility(false);
            }
            else
            {
                ARing->SetVisibility(true);
                const float R = FMath::Lerp(0.20f, 2.10f, EaseOutCubic(T)) * PowerScale;
                ARing->SetWorldScale3D(FVector(R, R, FMath::Lerp(1.1f, 0.6f, T)));
                const float Fade = FMath::SmoothStep(0.02f, 0.05f, Age) * (1.f - FMath::SmoothStep(0.20f, 0.40f, Age));
                if (auto* MID = W.AirRingMID.Get())
                    MID->SetScalarParameterValue(TEXT("RingFade"), Fade);
            }
        }

        // 4. 72 High-Velocity Scattering Golden Sparks (ballistic arc + drag + velocity stretch)
        if (auto* ISM = W.BurstSparksISM.Get(); IsValid(ISM) && W.Sparks.Num() == ISM->GetInstanceCount())
        {
            const float StepDt = FMath::Clamp(DeltaTime, 0.001f, 0.05f);
            const float Drag = FMath::Exp(-1.65f * StepDt);
            for (int32 SIdx = 0; SIdx < W.Sparks.Num(); ++SIdx)
            {
                FBurstSpark& Sp = W.Sparks[SIdx];
                const float LifeU = FMath::Clamp(Age / FMath::Max(0.1f, Sp.MaxLife), 0.f, 1.f);
                if (LifeU >= 1.f)
                {
                    ISM->SetCustomDataValue(SIdx, 0, 0.f, false);
                    ISM->UpdateInstanceTransform(SIdx, FTransform(FQuat::Identity, Sp.Pos, FVector::ZeroVector), true, false, false);
                    continue;
                }
                Sp.Vel *= Drag;
                Sp.Vel.Z -= 960.f * StepDt;
                Sp.Pos += Sp.Vel * StepDt;
                // Bounce sparks gracefully off the ground plane!
                if (Sp.Pos.Z < W.GroundLoc.Z + 4.f)
                {
                    Sp.Pos.Z = W.GroundLoc.Z + 4.f;
                    Sp.Vel.Z = FMath::Abs(Sp.Vel.Z) * 0.42f;
                    Sp.Vel.X *= 0.72f;
                    Sp.Vel.Y *= 0.72f;
                }
                const float Speed = Sp.Vel.Size();
                const FQuat Rot = Speed > 10.f ? (Sp.Vel / Speed).ToOrientationQuat() : FQuat::Identity;
                const float Stretch = FMath::Clamp(0.65f + Speed / 740.f, 0.65f, 2.15f);
                const float Fade = 1.f - FMath::SmoothStep(0.55f, 1.0f, LifeU);
                const float BaseS = Sp.Scale * (0.45f + 0.55f * Fade);
                const FTransform Xf(Rot, Sp.Pos, FVector(BaseS * Stretch, BaseS * 0.56f, BaseS * 0.56f));
                ISM->UpdateInstanceTransform(SIdx, Xf, true, false, false);
                ISM->SetCustomDataValue(SIdx, 0, Fade, false);
                ISM->SetCustomDataValue(SIdx, 1, FMath::Clamp(Sp.Hot * (1.f - LifeU * 0.55f), 0.f, 1.f), false);
            }
            ISM->MarkRenderStateDirty();
        }

        // 5. Unshadowed Golden Detonation Flash Light (0.00 -> 0.58 s)
        if (auto* Light = W.FlashLight.Get(); IsValid(Light))
        {
            const float LT = FMath::Clamp(Age / 0.58f, 0.f, 1.f);
            if (LT >= 1.f)
                Light->SetVisibility(false);
            else
                Light->SetIntensity(390.f * PowerScale * FMath::SmoothStep(0.f, 0.03f, Age) * FMath::Pow(1.f - LT, 1.9f));
        }
    }
}

void UDesertEagleSovereignPyreComponent::DestroyAllDetonations()
{
    for (FGoldenDetonationVFX& W : ActiveDetonations)
        W.DestroyAll();
    ActiveDetonations.Reset();
}

void UDesertEagleSovereignPyreComponent::UpdateCoreMIDs()
{
    if (IsDedicatedServerPyre(this))
        return;
    AActor* Owner = GetOwner();
    if (!Owner)
        return;

    const auto* Char = Cast<AFPSGAMECharacter>(Owner);
    const float AdsDim = (Char && Char->IsAiming()) ? 1.0f : 0.0f;

    const bool bDualActive = Char && Char->DualPistols && Char->DualPistols->IsActive();
    const bool bMarkActive = HudState.ActiveMarksCount > 0;
    const float InterestLevel = FMath::Clamp(float(HudState.HighestInterestHits) / 15.f, 0.f, 1.f);
    const float MarkPress = bMarkActive ? (0.45f + 0.55f * InterestLevel) : 0.f;
    const float MarkArmed = bMarkActive ? (0.28f + 0.55f * InterestLevel) : 0.f;

    bool bSingleLastReady = false;
    bool bRightLastReady = false;
    bool bLeftLastReady = false;
    if (bDualActive)
    {
        bRightLastReady = Char->DualPistols->Hand(0).Rounds == 1;
        bLeftLastReady  = Char->DualPistols->Hand(1).Rounds == 1;
    }
    else if (Char)
    {
        bSingleLastReady = Char->GetMagazineAmmo() == 1;
    }

    if (!bCoreMidsDirty)
    {
        for (const FCachedCoreMid& Entry : CachedCoreMids)
        {
            if (!Entry.Mesh.IsValid() || !Entry.MID.IsValid())
            {
                bCoreMidsDirty = true;
                break;
            }
        }
    }

    if (bCoreMidsDirty)
    {
        bCoreMidsDirty = false;
        CachedCoreMids.Reset();
        TInlineComponentArray<USkinnedMeshComponent*> Skels(Owner);
        for (USkinnedMeshComponent* Sk : Skels)
        {
            const USkeletalMesh* Asset = IsValid(Sk) ? Cast<USkeletalMesh>(Sk->GetSkinnedAsset()) : nullptr;
            if (!Asset)
                continue;
            const FString AssetPath = Asset->GetPathName();
            uint8 SideKind = 255;
            if (AssetPath == DesertEagleSovereignPyre::MeshPath) SideKind = 0;
            else if (AssetPath == DesertEagleSovereignPyre::DualRightMeshPath) SideKind = 1;
            else if (AssetPath == DesertEagleSovereignPyre::DualLeftMeshPath) SideKind = 2;
            else continue;

            const int32 CoreSlot = FindPyreCoreSlot(Sk);
            if (CoreSlot == INDEX_NONE)
                continue;
            UMaterialInstanceDynamic* Mid = EnsureCoreMID(Sk, CoreSlot);
            if (!Mid)
                continue;

            FCachedCoreMid Entry;
            Entry.Mesh = Sk;
            Entry.MID = Mid;
            Entry.SideKind = SideKind;
            Entry.bOnlyOwnerSee = Sk->bOnlyOwnerSee;
            CachedCoreMids.Add(Entry);
        }
    }

    for (FCachedCoreMid& Entry : CachedCoreMids)
    {
        UMaterialInstanceDynamic* Mid = Entry.MID.Get();
        if (!IsValid(Mid))
            continue;

        const bool bReadyThisGun = (Entry.SideKind == 2) ? bLeftLastReady
            : (Entry.SideKind == 1 ? bRightLastReady : bSingleLastReady);
        const float Press = bReadyThisGun ? 1.0f : MarkPress;
        const float Armed = bReadyThisGun ? 1.0f : MarkArmed;
        const float Dim   = Entry.bOnlyOwnerSee ? AdsDim : 0.0f;

        if (!FMath::IsNearlyEqual(Entry.LastPressure, Press, 1e-3f))
        {
            Mid->SetScalarParameterValue(DesertEagleSovereignPyre::ParamPressure, Press);
            Entry.LastPressure = Press;
        }
        if (!FMath::IsNearlyEqual(Entry.LastArmed, Armed, 1e-3f))
        {
            Mid->SetScalarParameterValue(DesertEagleSovereignPyre::ParamArmed, Armed);
            Entry.LastArmed = Armed;
        }
        if (!FMath::IsNearlyEqual(Entry.LastAdsDim, Dim, 1e-3f))
        {
            Mid->SetScalarParameterValue(DesertEagleSovereignPyre::ParamAdsDim, Dim);
            Entry.LastAdsDim = Dim;
        }
    }
}

void UDesertEagleSovereignPyreComponent::TickVisuals(float DeltaTime)
{
    if (IsDedicatedServerPyre(this))
        return;

    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;

    if (!ActiveDetonations.IsEmpty())
        TickActiveDetonations(DeltaTime, Now);

    for (FWakeTrail& T : WakePool)
    {
        if (!T.bActive) continue;
        T.Age += DeltaTime;
        if (T.Age >= T.Duration)
        {
            T.bActive = false;
            if (auto* Sm = T.Comp.Get()) Sm->SetVisibility(false);
        }
        else if (auto* Mid = T.MID.Get())
        {
            Mid->SetScalarParameterValue(TEXT("TrailAge"), T.Age);
        }
    }

    if (MuzzleFlashRemaining > 0.f)
    {
        MuzzleFlashRemaining = FMath::Max(0.f, MuzzleFlashRemaining - DeltaTime);
        if (auto* Pl = MuzzleFlashLight.Get())
        {
            if (MuzzleFlashRemaining <= 0.f) Pl->SetVisibility(false);
            else Pl->SetIntensity(190.f * (MuzzleFlashRemaining / 0.14f));
        }
    }

    UpdateCoreMIDs();
    const bool bTimedHud = HudState.ActiveMarksCount > 0 || AutoRefillHintRemainingSeconds() > 0.f;
    if (bTimedHud && (Now - LastHudRefreshTime) >= 0.25)
    {
        LastHudRefreshTime = Now;
        NotifyStatusTilesIfChanged(true);
    }
    else
    {
        NotifyStatusTilesIfChanged(false);
    }
}

void UDesertEagleSovereignPyreComponent::RefreshTickState()
{
    bool bNeedTick = false;
    if (!IsDedicatedServerPyre(this))
    {
        const UWorld* W = GetWorld();
        const double Now = W ? W->GetTimeSeconds() : 0.0;
        if (!ActiveDetonations.IsEmpty() || MuzzleFlashRemaining > 0.f
            || HudState.ActiveMarksCount > 0 || AutoRefillHintRemainingSeconds() > 0.f
            || (GoldenHoldEmptyUntil > 0.0 && Now < GoldenHoldEmptyUntil))
            bNeedTick = true;
        if (!bNeedTick)
        {
            for (const FWakeTrail& T : WakePool)
                if (T.bActive) { bNeedTick = true; break; }
        }
    }
    SetComponentTickEnabled(bNeedTick);
}

void UDesertEagleSovereignPyreComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    TickVisuals(DeltaTime);
    RefreshTickState();
}

void UDesertEagleSovereignPyreComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    DestroyAllDetonations();
    for (FWakeTrail& T : WakePool)
        if (auto* Sm = T.Comp.Get(); IsValid(Sm)) Sm->DestroyComponent();
    WakePool.Reset();
    if (auto* Pl = MuzzleFlashLight.Get(); IsValid(Pl)) Pl->DestroyComponent();
    MuzzleFlashLight.Reset();
    Super::EndPlay(Reason);
}
