#include "VillageElfMage.h"
#include "VillageElfMageAnimInstance.h"
#include "VillageResidentDetail.h"
#include "../Characters/FPSBodyStaffGrip.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Skills/DragonBreathAudioAssets.h"
#include "../Skills/FlameArmorAssets.h"
#include "../Skills/FPSFireTornado.h"
#include "../UI/ResidentHighlightSubsystem.h"
#include "../Weapons/Staff/StaffGripPose.h"

#include "Animation/AnimSequence.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"

namespace ElfMageAssets
{
    const FSoftObjectPath Mesh(TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/SK_ElfMage.SK_ElfMage"));
    const FSoftObjectPath Idle(TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/A_ElfMage_Idle.A_ElfMage_Idle"));

    // Synchronized Player Kaitlin 3P locomotion & natural heroic right-arm Staff Carry/Cast clips
    // (layered onto full-body Idle/Walk/Jog via UVillageElfMageAnimInstance::AnchorStaffArm + StaffGripPose fingers!)
    const FSoftObjectPath Walk(TEXT("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_9ba69c6234_J_MF_Unarmed_Walk_Fwd.K_9ba69c6234_J_MF_Unarmed_Walk_Fwd"));
    const FSoftObjectPath Jog(TEXT("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_56354b1277_J_MF_Unarmed_Jog_Fwd.K_56354b1277_J_MF_Unarmed_Jog_Fwd"));
    const FSoftObjectPath StaffCarry(TEXT("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_68840330ab_J_StaffClearance_Carry.K_68840330ab_J_StaffClearance_Carry"));
    const FSoftObjectPath CastGatherFast(TEXT("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_b1ec747040_J_StaffClearance_CastGather.K_b1ec747040_J_StaffClearance_CastGather"));
    const FSoftObjectPath CastReleaseFast(TEXT("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_2e8ab65a04_J_StaffClearance_CastRelease.K_2e8ab65a04_J_StaffClearance_CastRelease"));
    const FSoftObjectPath CastGatherHeavy(TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/A_ElfMage_CastGatherHeavy.A_ElfMage_CastGatherHeavy"));
    const FSoftObjectPath CastReleaseHeavy(TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/A_ElfMage_CastReleaseHeavy.A_ElfMage_CastReleaseHeavy"));

    // Masterwork Archmage Fire Staff modular parts (staff-gunsmith.json)
    const FSoftObjectPath StaffBody(TEXT("/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_Body.SM_Staff_Body"));
    const FSoftObjectPath StaffParts[] = {
        FSoftObjectPath(TEXT("/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_head_crystal_magma_core.SM_Staff_head_crystal_magma_core")),
        FSoftObjectPath(TEXT("/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_crown_heat_crown.SM_Staff_crown_heat_crown")),
        FSoftObjectPath(TEXT("/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_shaft_rune_crit_rune.SM_Staff_shaft_rune_crit_rune")),
        FSoftObjectPath(TEXT("/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_grip_lining_sandalwood_grip.SM_Staff_grip_lining_sandalwood_grip")),
        FSoftObjectPath(TEXT("/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_tail_charm_flame_pendant.SM_Staff_tail_charm_flame_pendant")),
        FSoftObjectPath(TEXT("/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_mana_line_chain_mana.SM_Staff_mana_line_chain_mana")),
    };
    const FSoftObjectPath StaffGripArms(StaffGripPose::ArmsMeshPath);

    // Fire Spell Presentation Assets
    const FSoftObjectPath FireballCore(TEXT("/Game/Skills/Fireball/NS_FireballSlowBurnCore.NS_FireballSlowBurnCore"));
    const FSoftObjectPath FireballTrail(TEXT("/Game/Skills/Fireball/NS_FireballVelocityTrail.NS_FireballVelocityTrail"));
    const FSoftObjectPath FireballImpact(TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/NS_FireballImpactRealistic.NS_FireballImpactRealistic"));
    const FSoftObjectPath FireballWave(TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/M_FireballHeatShockwave.M_FireballHeatShockwave"));
    const FSoftObjectPath FireballImpactSfx(TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/S_FireballImpactLayered.S_FireballImpactLayered"));
    const FSoftObjectPath FireCastSfx(TEXT("/Game/Skills/FireMagic20260921/S_FireMagicCast.S_FireMagicCast"));
    const FSoftObjectPath FireSparks(TEXT("/Game/Skills/FireMagic20260921/NS_FireMagicSparks.NS_FireMagicSparks"));
    const FSoftObjectPath ArmorBody(FlameArmorAssets::Body);
    const FSoftObjectPath ArmorWeapon(FlameArmorAssets::Weapon);
    const FSoftObjectPath DragonVolume(TEXT("/Game/Skills/DragonBreath20261013/Range2x20261019/NS_DragonVolume.NS_DragonVolume"));
    const FSoftObjectPath DragonStart(DragonBreathAudio::Start);
    const FSoftObjectPath DragonLoop(DragonBreathAudio::Loop);
    const FSoftObjectPath DragonStop(DragonBreathAudio::Stop);

    bool IsHostileDamageSource(const AActor* Source)
    {
        return IsValid(Source)
            && (Source->ActorHasTag(TEXT("Enemy")) || Source->FindComponentByClass<UMonsterCombatComponent>())
            && !Source->ActorHasTag(TEXT("Friendly"))
            && !Source->ActorHasTag(TEXT("Wildlife"));
    }
}

FTransform AVillageElfMage::GetStandingTransform(const AActor& MagicShopSite)
{
    // Exact R7/R8-audited 2F Executive Office standing station behind North-wall desk: (82, 106, 370) cm feet, Yaw +100 deg.
    return FTransform(FRotator(0., 100., 0.), FVector(82., 106., 370. + CapsuleHalfHeight)) * MagicShopSite.GetActorTransform();
}

AVillageElfMage::AVillageElfMage()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = true;
    bReplicates = true;
    SetReplicateMovement(true);
    SetNetUpdateFrequency(2.f);
    SetNetCullDistanceSquared(FMath::Square(24000.f));
    SetCanBeDamaged(true);
    AutoPossessAI = EAutoPossessAI::Disabled;
    bUseControllerRotationYaw = false;
    Tags.Append({TEXT("NPC"), TEXT("Friendly"), TEXT("VillageElfMage")});

    const auto Derived = CoreCombatFormula::Player(ElfMageProfile::BaseAttributes, ElfMageProfile::ArchmageLevel);
    MaxHealth = static_cast<float>(Derived.MaxHp);
    Health = MaxHealth;

    UCapsuleComponent* Cap = GetCapsuleComponent();
    Cap->InitCapsuleSize(CapsuleRadius, CapsuleHalfHeight);
    Cap->SetCollisionObjectType(ECC_Pawn);
    Cap->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Cap->SetCollisionResponseToAllChannels(ECR_Ignore);
    Cap->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
    Cap->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
    Cap->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
    Cap->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    Cap->SetGenerateOverlapEvents(false);
    Cap->SetCanEverAffectNavigation(false);

    USkeletalMeshComponent* BodyMesh = GetMesh();
    BodyMesh->SetRelativeLocation(FVector(0., 0., -CapsuleHalfHeight));
    BodyMesh->SetRelativeRotation(FRotator(0., FResidentConversationFacing::RestYaw, 0.));
    BodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BodyMesh->SetGenerateOverlapEvents(false);
    BodyMesh->SetCanEverAffectNavigation(false);

    if (UCharacterMovementComponent* Move = GetCharacterMovement())
    {
        Move->SetMovementMode(MOVE_None);
        Move->GravityScale = 0.f;
        Move->bRunPhysicsWithNoController = false;
        Move->MaxWalkSpeed = ElfMageProfile::JogSpeedCM;
    }
}

void AVillageElfMage::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AVillageElfMage, bCaptive);
    DOREPLIFETIME(AVillageElfMage, bRescueFadingOut);
    DOREPLIFETIME(AVillageElfMage, Health);
    DOREPLIFETIME(AVillageElfMage, MaxHealth);
    DOREPLIFETIME(AVillageElfMage, DefenseState);
    DOREPLIFETIME(AVillageElfMage, ActiveSpell);
    DOREPLIFETIME(AVillageElfMage, DefenseStateStartedAt);
    DOREPLIFETIME(AVillageElfMage, DefenseStateDuration);
    DOREPLIFETIME(AVillageElfMage, RepMoveSpeed);
    DOREPLIFETIME(AVillageElfMage, RepAimPitchDeg);
    DOREPLIFETIME(AVillageElfMage, bFlameArmorActive);
    DOREPLIFETIME(AVillageElfMage, bDragonBreathActive);
    DOREPLIFETIME(AVillageElfMage, DragonAimRotation);
}

bool AVillageElfMage::IsCastingSpell() const
{
    return DefenseState == EElfMageDefenseState::CastGatherFast
        || DefenseState == EElfMageDefenseState::CastReleaseFast
        || DefenseState == EElfMageDefenseState::CastGatherHeavy
        || DefenseState == EElfMageDefenseState::CastReleaseHeavy
        || DefenseState == EElfMageDefenseState::ChannelDragonBreath;
}

FVector AVillageElfMage::GetPawnViewLocation() const
{
    return GetActorLocation() + FVector(0., 0., 56.);
}

FRotator AVillageElfMage::GetBaseAimRotation() const
{
    if (bDragonBreathActive || DefenseState == EElfMageDefenseState::ChannelDragonBreath)
    {
        return DragonAimRotation;
    }
    return GetActorRotation();
}

float AVillageElfMage::TakeDamage(float Amount, const FDamageEvent& Event, AController* InstigatorController, AActor* Causer)
{
    if (!HasAuthority() || bCaptive || bRescueFadingOut || !(Amount > 0.f)) return 0.f;
    const AActor* InstigatorPawn = InstigatorController ? InstigatorController->GetPawn() : nullptr;
    const bool bFromMonster = ElfMageAssets::IsHostileDamageSource(InstigatorPawn)
        || ElfMageAssets::IsHostileDamageSource(Causer)
        || (Causer && (ElfMageAssets::IsHostileDamageSource(Causer->GetInstigator()) || ElfMageAssets::IsHostileDamageSource(Causer->GetOwner())));
    if (!bFromMonster) return 0.f;

    const auto Derived = CoreCombatFormula::Player(ElfMageProfile::BaseAttributes, ElfMageProfile::ArchmageLevel);
    const UDamageType* DmgType = Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr;
    const bool bMagic = CombatFormulaRuntime::IsMagic(DmgType);
    float Mitigated = static_cast<float>(CoreCombatFormula::Defense(Amount, bMagic ? Derived.Mdef : Derived.Def, bMagic));
    if (bFlameArmorActive)
    {
        Mitigated *= (1.f - ElfMageProfile::FlameArmorDamageReduction);
    }
    const float Applied = FMath::Min(Health, FMath::Max(1.f, FMath::FloorToFloat(Mitigated)));
    Health = FMath::Max(0.f, Health - Applied);

    // Emergency Flame Armor reaction when damaged on the balcony
    if (Health > 0.f && Health < MaxHealth * 0.75f && !bFlameArmorActive && GetWorld())
    {
        const double Now = GetWorld()->GetTimeSeconds();
        if (Now >= NextFlameArmorAt)
        {
            ActivateFlameArmor(Now);
        }
    }
    // If somehow overwhelmed by ranged monsters, trigger safe retreat back inside to recover rather than permanently bricking the shop
    if (Health <= 0.f && GetWorld())
    {
        Health = 1.f;
        RecoverUntil = GetWorld()->GetTimeSeconds() + ElfMageProfile::RetreatRecoverySeconds;
        EndDragonBreathChannel();
        if (DefenseState != EElfMageDefenseState::AtDesk && DefenseState != EElfMageDefenseState::ReturningToDesk)
        {
            StartReturnToDesk();
        }
    }
    ForceNetUpdate();
    return Applied;
}

void AVillageElfMage::BeginRescueFadeOut(float DurationSec)
{
    if (bRescueFadingOut) return;
    bRescueFadingOut = true;
    RescueFade.Start(*this, GetMesh(), DurationSec);
    UpdateTickAndNetCadence();
    if (HasAuthority())
    {
        ForceNetUpdate();
        SetLifeSpan(FMath::Max(0.4f, DurationSec) + 0.35f);
    }
}

void AVillageElfMage::OnRep_RescueFadingOut()
{
    if (bRescueFadingOut)
    {
        RescueFade.Start(*this, GetMesh(), 1.85f);
        UpdateTickAndNetCadence();
    }
}

void AVillageElfMage::OnRep_DefenseState()
{
    UpdateTickAndNetCadence();
    RefreshDefensePresentation();
}

void AVillageElfMage::OnRep_FlameArmor()
{
    UpdateTickAndNetCadence();
    SyncFlameArmorVisuals(0.f);
}

void AVillageElfMage::OnRep_DragonBreath()
{
    UpdateTickAndNetCadence();
    SyncDragonBreathVisuals(0.f);
}

void AVillageElfMage::OnRep_ReplicatedMovement()
{
    if (HasAuthority())
    {
        Super::OnRep_ReplicatedMovement();
        return;
    }
    const FRepMovement& Rep = GetReplicatedMovement();
    ClientRepTargetLoc = Rep.Location;
    ClientRepTargetRot = Rep.Rotation;
    if (!bHasClientRepTarget || FVector::DistSquared(GetActorLocation(), ClientRepTargetLoc) > FMath::Square(450.0))
    {
        SetActorLocationAndRotation(ClientRepTargetLoc, ClientRepTargetRot);
        bHasClientRepTarget = true;
    }
    UpdateTickAndNetCadence();
}

void AVillageElfMage::UpdateTickAndNetCadence()
{
    const bool bActive = IsDefending() || bRescueFadingOut || bFlameArmorActive || bDragonBreathActive;
    if (HasAuthority())
    {
        const float DesiredNetHz = bActive ? 12.f : 2.f;
        if (!FMath::IsNearlyEqual(GetNetUpdateFrequency(), DesiredNetHz, 0.1f))
        {
            SetNetUpdateFrequency(DesiredNetHz);
        }
        const float DesiredTick = bActive ? 0.f : (bCaptive ? 0.5f : 0.25f);
        if (!FMath::IsNearlyEqual(GetActorTickInterval(), DesiredTick, 0.01f))
        {
            SetActorTickInterval(DesiredTick);
        }
    }
    else
    {
        const bool bNeedsSmooth = bHasClientRepTarget
            && (FVector::DistSquared(GetActorLocation(), ClientRepTargetLoc) > 1.0
                || !GetActorRotation().Equals(ClientRepTargetRot, 0.35f));
        const float DesiredTick = (bActive || bNeedsSmooth) ? 0.f : 0.25f;
        if (!FMath::IsNearlyEqual(GetActorTickInterval(), DesiredTick, 0.01f))
        {
            SetActorTickInterval(DesiredTick);
        }
    }
}

void AVillageElfMage::ReleaseAppearance()
{
    bAppearanceReady = false;
    bUsingDefenseAnim = false;
    RescueFade.ResetMIDs();
    if (StaffRoot)
    {
        StaffRoot->SetVisibility(false, true);
    }
    CleanupSpellVisuals();
}

void AVillageElfMage::SetCaptiveMode(bool bInCaptive)
{
    bCaptive = bInCaptive;
    OnRep_Captive();
    if (HasAuthority())
    {
        ForceNetUpdate();
    }
}

void AVillageElfMage::OnRep_Captive()
{
    if (bCaptive)
    {
        Tags.AddUnique(TEXT("WitchHut.Captive"));
        SetCanBeDamaged(false);
        if (StaffRoot)
        {
            StaffRoot->SetVisibility(false, true);
        }
        CleanupSpellVisuals();
    }
    else
    {
        Tags.Remove(TEXT("WitchHut.Captive"));
        SetCanBeDamaged(true);
        if (HasActorBegunPlay() && !bDefenseAssetsReady && !DefenseAssetHandle.IsValid())
        {
            ResolveShopContext();
            RequestDefenseAssets();
        }
    }
    UpdateTickAndNetCadence();
}

void AVillageElfMage::BeginPlay()
{
    Super::BeginPlay();
    if (bCaptive)
    {
        Tags.AddUnique(TEXT("WitchHut.Captive"));
        SetCanBeDamaged(false);
    }
    else
    {
        UResidentHighlightSubsystem::RegisterShopkeeper(*this);
        ResolveShopContext();
        RequestDefenseAssets();
    }
    if (GetNetMode() != NM_DedicatedServer)
    {
        UVillageResidentDetail::Attach(*this,
            TArray<FSoftObjectPath>{ElfMageAssets::Mesh, ElfMageAssets::Idle},
            FStreamableDelegate::CreateUObject(this, &AVillageElfMage::ApplyAppearance), {GetMesh()},
            FSimpleDelegate::CreateUObject(this, &AVillageElfMage::ReleaseAppearance));
    }
    UpdateTickAndNetCadence();
}

void AVillageElfMage::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    CleanupSpellVisuals();
    if (DefenseAssetHandle)
    {
        DefenseAssetHandle->CancelHandle();
        DefenseAssetHandle.Reset();
    }
    Super::EndPlay(EndPlayReason);
}

void AVillageElfMage::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (bRescueFadingOut)
    {
        RescueFade.Tick(*this, GetMesh(), DeltaSeconds);
        return;
    }
    if (bCaptive) return;

    if (HasAuthority())
    {
        TickAuthorityDefense(DeltaSeconds);
    }
    else if (bHasClientRepTarget)
    {
        const FVector CurLoc = GetActorLocation();
        const FRotator CurRot = GetActorRotation();
        if (FVector::DistSquared(CurLoc, ClientRepTargetLoc) > 0.25 || !CurRot.Equals(ClientRepTargetRot, 0.2f))
        {
            SetActorLocationAndRotation(
                FMath::VInterpTo(CurLoc, ClientRepTargetLoc, DeltaSeconds, 14.f),
                FMath::RInterpTo(CurRot, ClientRepTargetRot, DeltaSeconds, 14.f));
        }
        else if (!IsDefending() && !bFlameArmorActive && !bDragonBreathActive)
        {
            UpdateTickAndNetCadence();
        }
    }
    if (GetNetMode() != NM_DedicatedServer)
    {
        if (bUsingDefenseAnim && bAppearanceReady)
        {
            UpdateAnimInstanceMotion(DeltaSeconds, false);
        }
        SyncFlameArmorVisuals(DeltaSeconds);
        SyncDragonBreathVisuals(DeltaSeconds);
    }
}

void AVillageElfMage::ApplyAppearance()
{
    auto* SkelMesh = Cast<USkeletalMesh>(ElfMageAssets::Mesh.ResolveObject());
    auto* IdleAnim = Cast<UAnimSequence>(ElfMageAssets::Idle.ResolveObject());
    if (!SkelMesh || !IdleAnim)
    {
        UE_LOG(LogTemp, Error, TEXT("VillageElfMage could not load mesh or idle (mesh=%d idle=%d)"), SkelMesh != nullptr, IdleAnim != nullptr);
        return;
    }
    ClipIdle = IdleAnim;
    GetMesh()->SetSkeletalMeshAsset(SkelMesh);
    bAppearanceReady = true;
    EnsureFireStaffAttached();
    RefreshDefensePresentation();
}

void AVillageElfMage::RequestDefenseAssets()
{
    if (DefenseAssetHandle.IsValid() || bDefenseAssetsReady) return;
    if (GetNetMode() == NM_DedicatedServer)
    {
        // Dedicated Server executes authoritative damage/trajectories with zero visual/audio asset loads.
        bDefenseAssetsReady = true;
        return;
    }
    TArray<FSoftObjectPath> Paths;
    Paths.AddUnique(ElfMageAssets::FireballCore);
    Paths.AddUnique(ElfMageAssets::FireballTrail);
    Paths.AddUnique(ElfMageAssets::FireballImpact);
    Paths.AddUnique(ElfMageAssets::FireballWave);
    Paths.AddUnique(ElfMageAssets::FireballImpactSfx);
    const TCHAR* const* TornadoPaths = AFPSFireTornado::AssetPaths();
    for (int32 I = 0; I < AFPSFireTornado::AssetCount; ++I)
    {
        if (TornadoPaths && TornadoPaths[I]) Paths.AddUnique(FSoftObjectPath(TornadoPaths[I]));
    }
    Paths.AddUnique(ElfMageAssets::FireCastSfx);
    Paths.AddUnique(ElfMageAssets::FireSparks);
    Paths.AddUnique(ElfMageAssets::Walk);
    Paths.AddUnique(ElfMageAssets::Jog);
    Paths.AddUnique(ElfMageAssets::StaffCarry);
    Paths.AddUnique(ElfMageAssets::CastGatherFast);
    Paths.AddUnique(ElfMageAssets::CastReleaseFast);
    Paths.AddUnique(ElfMageAssets::CastGatherHeavy);
    Paths.AddUnique(ElfMageAssets::CastReleaseHeavy);
    Paths.AddUnique(ElfMageAssets::StaffBody);
    for (const FSoftObjectPath& PartPath : ElfMageAssets::StaffParts) Paths.AddUnique(PartPath);
    Paths.AddUnique(ElfMageAssets::StaffGripArms);
    Paths.AddUnique(ElfMageAssets::ArmorBody);
    Paths.AddUnique(ElfMageAssets::ArmorWeapon);
    Paths.AddUnique(ElfMageAssets::DragonVolume);
    Paths.AddUnique(ElfMageAssets::DragonStart);
    Paths.AddUnique(ElfMageAssets::DragonLoop);
    Paths.AddUnique(ElfMageAssets::DragonStop);

    DefenseAssetHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        Paths, FStreamableDelegate::CreateUObject(this, &AVillageElfMage::OnDefenseAssetsLoaded));
}

void AVillageElfMage::OnDefenseAssetsLoaded()
{
    bDefenseAssetsReady = true;
    FireballCoreFX = Cast<UNiagaraSystem>(ElfMageAssets::FireballCore.ResolveObject());
    FireballTrailFX = Cast<UNiagaraSystem>(ElfMageAssets::FireballTrail.ResolveObject());
    FireballImpactFX = Cast<UNiagaraSystem>(ElfMageAssets::FireballImpact.ResolveObject());
    FireballWaveMat = Cast<UMaterialInterface>(ElfMageAssets::FireballWave.ResolveObject());
    FireballImpactSound = Cast<USoundBase>(ElfMageAssets::FireballImpactSfx.ResolveObject());

    FireTornadoAssets.Reset();
    const TCHAR* const* TornadoPaths = AFPSFireTornado::AssetPaths();
    for (int32 I = 0; I < AFPSFireTornado::AssetCount; ++I)
    {
        FireTornadoAssets.Add(TornadoPaths && TornadoPaths[I] ? FSoftObjectPath(TornadoPaths[I]).ResolveObject() : nullptr);
    }

    if (GetNetMode() != NM_DedicatedServer)
    {
        FireCastSound = Cast<USoundBase>(ElfMageAssets::FireCastSfx.ResolveObject());
        FireSparksFX = Cast<UNiagaraSystem>(ElfMageAssets::FireSparks.ResolveObject());
        ClipWalk = Cast<UAnimSequence>(ElfMageAssets::Walk.ResolveObject());
        ClipJog = Cast<UAnimSequence>(ElfMageAssets::Jog.ResolveObject());
        ClipStaffCarry = Cast<UAnimSequence>(ElfMageAssets::StaffCarry.ResolveObject());
        ClipCastGatherFast = Cast<UAnimSequence>(ElfMageAssets::CastGatherFast.ResolveObject());
        ClipCastReleaseFast = Cast<UAnimSequence>(ElfMageAssets::CastReleaseFast.ResolveObject());
        ClipCastGatherHeavy = Cast<UAnimSequence>(ElfMageAssets::CastGatherHeavy.ResolveObject());
        ClipCastReleaseHeavy = Cast<UAnimSequence>(ElfMageAssets::CastReleaseHeavy.ResolveObject());
        FlameArmorBodyFX = Cast<UNiagaraSystem>(ElfMageAssets::ArmorBody.ResolveObject());
        FlameArmorWeaponFX = Cast<UNiagaraSystem>(ElfMageAssets::ArmorWeapon.ResolveObject());
        DragonVolumeFX = Cast<UNiagaraSystem>(ElfMageAssets::DragonVolume.ResolveObject());
        DragonStartSfx = Cast<USoundBase>(ElfMageAssets::DragonStart.ResolveObject());
        DragonLoopSfx = Cast<USoundBase>(ElfMageAssets::DragonLoop.ResolveObject());
        DragonStopSfx = Cast<USoundBase>(ElfMageAssets::DragonStop.ResolveObject());

        EnsureFireStaffAttached();
        RefreshDefensePresentation();
        SyncFlameArmorVisuals(0.f);
        SyncDragonBreathVisuals(0.f);
    }
}

void AVillageElfMage::EnsureFireStaffAttached()
{
    if (GetNetMode() == NM_DedicatedServer || bCaptive || StaffRoot) return;
    USkeletalMeshComponent* BodyMesh = GetMesh();
    if (!BodyMesh || !BodyMesh->GetSkeletalMeshAsset()) return;
    auto* BodyStatic = Cast<UStaticMesh>(ElfMageAssets::StaffBody.ResolveObject());
    if (!BodyStatic) return;

    StaffRoot = NewObject<UStaticMeshComponent>(this, TEXT("ArchmageFireStaff"));
    StaffRoot->SetStaticMesh(BodyStatic);
    StaffRoot->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    StaffRoot->SetGenerateOverlapEvents(false);
    StaffRoot->SetCanEverAffectNavigation(false);
    StaffRoot->SetCastShadow(true);
    StaffRoot->SetupAttachment(BodyMesh, TEXT("hand_r"));

    // Compute exact player-authored hand_r staff mount AND curled 5-finger grasp via StaffGripPose + FPSBodyStaffGrip!
    FTransform StaffRelTransform(FRotator(0., 0., -90.), -StaffGripPose::HoldPoint());
    if (auto* ArmsMesh = Cast<USkeletalMesh>(ElfMageAssets::StaffGripArms.ResolveObject()))
    {
        const auto& SrcRef = ArmsMesh->GetRefSkeleton();
        TArray<FTransform> Bind = SrcRef.GetRefBonePose();
        for (int32 I = 0; I < Bind.Num(); ++I)
        {
            if (SrcRef.GetParentIndex(I) >= 0) Bind[I] = Bind[I] * Bind[SrcRef.GetParentIndex(I)];
        }
        const auto& Hold = StaffGripPose::Get(ArmsMesh, Bind, 0);
        TArray<FTransform> SourceCS = Hold.Local[0];
        for (int32 I = 0; I < SourceCS.Num(); ++I)
        {
            if (SrcRef.GetParentIndex(I) >= 0) SourceCS[I] = SourceCS[I] * SourceCS[SrcRef.GetParentIndex(I)];
        }
        FFPSBodyGripRig Grip;
        Grip.Initialize(SrcRef, BodyMesh->GetSkeletalMeshAsset()->GetRefSkeleton(), TEXT("hand_r"), TEXT("hand_r"));
        if (Grip.IsValid())
        {
            FPSBodyStaffGrip::AdaptMount(Grip, 0);
            StaffRelTransform = FTransform(-StaffGripPose::HoldPoint()) * Hold.HandInGrip.Inverse() * Grip.Mount;
            CachedStaffFingerLocals.Reset();
            if (!FPSBodyStaffGrip::Transfer(Grip, SrcRef, SourceCS, CachedStaffFingerLocals, 0))
            {
                Grip.Transfer(SourceCS, CachedStaffFingerLocals);
            }
        }
    }
    StaffRoot->SetRelativeTransform(StaffRelTransform);
    AddInstanceComponent(StaffRoot);
    StaffRoot->RegisterComponent();

    StaffParts.Reset();
    for (int32 I = 0; I < UE_ARRAY_COUNT(ElfMageAssets::StaffParts); ++I)
    {
        auto* PartMesh = Cast<UStaticMesh>(ElfMageAssets::StaffParts[I].ResolveObject());
        if (!PartMesh) continue;
        auto* Comp = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("ArchmageStaffPart_%d"), I));
        Comp->SetStaticMesh(PartMesh);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetCanEverAffectNavigation(false);
        Comp->SetCastShadow(true);
        Comp->SetupAttachment(StaffRoot);
        AddInstanceComponent(Comp);
        Comp->RegisterComponent();
        StaffParts.Add(Comp);
    }

    const bool bShowStaff = IsDefending();
    StaffRoot->SetVisibility(bShowStaff, true);
}

FVector AVillageElfMage::GetStaffCrystalTipWorld() const
{
    if (StaffRoot && StaffRoot->IsVisible())
    {
        // Staff head crystal sits ~78 cm above local origin on SM_Staff_Body
        return StaffRoot->GetComponentTransform().TransformPosition(FVector(0., 0., 78.));
    }
    // Dedicated-server fallback matching the exact animated forward-raised crystal tip over the 103 cm balcony rail!
    const FRotator PitchRot(FMath::Clamp(RepAimPitchDeg, -38.f, 22.f), GetActorRotation().Yaw, 0.f);
    return GetActorLocation() + FVector(0., 0., 68.) + PitchRot.Vector() * 58.f + GetActorRightVector() * 24.f;
}

void AVillageElfMage::RefreshDefensePresentation(bool bForceSnap)
{
    if (GetNetMode() == NM_DedicatedServer || !bAppearanceReady) return;
    USkeletalMeshComponent* BodyMesh = GetMesh();
    if (!BodyMesh || !BodyMesh->GetSkeletalMeshAsset()) return;

    EnsureFireStaffAttached();
    const bool bShowStaff = IsDefending() && !bRescueFadingOut;
    if (StaffRoot)
    {
        StaffRoot->SetVisibility(bShowStaff, true);
    }

    if (DefenseState == EElfMageDefenseState::AtDesk || bCaptive)
    {
        bUsingDefenseAnim = false;
        if (ClipIdle)
        {
            float Phase = 0.f;
            if (const auto* State = GetWorld() ? GetWorld()->GetGameState() : nullptr; State && ClipIdle->GetPlayLength() > 0.f)
            {
                Phase = FMath::Fmod(State->GetServerWorldTimeSeconds(), double(ClipIdle->GetPlayLength()));
            }
            BodyMesh->SetRelativeRotation(FRotator(0., FResidentConversationFacing::RestYaw, 0.));
            Facing.StartIdle(*BodyMesh, *ClipIdle, Phase);
        }
        return;
    }

    // Switch smoothly into dedicated C++ UVillageElfMageAnimInstance (mirrors Player 3P staff carry + cast + curled fingers!)
    const bool bJustSwitched = !bUsingDefenseAnim || !Cast<UVillageElfMageAnimInstance>(BodyMesh->GetAnimInstance());
    if (bJustSwitched)
    {
        BodyMesh->SetRelativeRotation(FRotator(0., FResidentConversationFacing::RestYaw, 0.));
        BodyMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
        BodyMesh->SetAnimInstanceClass(UVillageElfMageAnimInstance::StaticClass());
        bUsingDefenseAnim = true;
    }

    if (auto* Anim = Cast<UVillageElfMageAnimInstance>(BodyMesh->GetAnimInstance()))
    {
        Anim->SetClips(ClipIdle, ClipWalk, ClipJog, ClipStaffCarry,
            ClipCastGatherFast, ClipCastReleaseFast, ClipCastGatherHeavy, ClipCastReleaseHeavy);
        if (!CachedStaffFingerLocals.IsEmpty())
        {
            Anim->SetStaffFingerPose(CachedStaffFingerLocals);
        }
    }
    UpdateAnimInstanceMotion(0.f, bJustSwitched || bForceSnap);
}

void AVillageElfMage::UpdateAnimInstanceMotion(float /*DeltaSeconds*/, bool bSnapImmediate)
{
    USkeletalMeshComponent* BodyMesh = GetMesh();
    if (!BodyMesh) return;
    auto* Anim = Cast<UVillageElfMageAnimInstance>(BodyMesh->GetAnimInstance());
    if (!Anim) return;

    float Elapsed = 0.f;
    float DeskPhase = 0.f;
    if (GetWorld())
    {
        const double Now = GetWorld()->GetGameState()
            ? GetWorld()->GetGameState()->GetServerWorldTimeSeconds()
            : GetWorld()->GetTimeSeconds();
        Elapsed = FMath::Max(0.f, static_cast<float>(Now - DefenseStateStartedAt));
        if (ClipIdle && ClipIdle->GetPlayLength() > 0.f)
        {
            DeskPhase = FMath::Fmod(Now, double(ClipIdle->GetPlayLength()));
        }
    }

    const bool bShowStaff = IsDefending() && !bRescueFadingOut;
    Anim->SetDefenseMotion(
        DefenseState,
        bShowStaff,
        RepMoveSpeed,
        RepAimPitchDeg,
        Elapsed,
        FMath::Max(0.10f, DefenseStateDuration),
        DeskPhase,
        bSnapImmediate);
}

bool AVillageElfMage::CanServe(const APawn* Pawn) const
{
    if (IsDefending()) return false;
    return ResidentConversation::CanReach(Pawn, this);
}

void AVillageElfMage::SetLocalConversation(APlayerController* Player)
{
    if (IsDefending())
    {
        Facing.SetLocalPlayer(nullptr);
        return;
    }
    Facing.SetLocalPlayer(Player);
}
