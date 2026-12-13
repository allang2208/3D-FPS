#include "../Movement/StableHorseGear.h"
#include "ColdSteelPlayerState.h"
#include "ColdSteelMapMarkerSharing.h"
#include "../Skills/ColdSteelSkillTree.h"
#include "../Weapons/PojunGrip.h"
#include "../Weapons/HighlandBreakSweep.h"
#include "../Weapons/HighlandRidgeThrust.h"
#include "../Weapons/StarMarrowComponent.h"
#include "ColdSteelPreparedHit.h"
#include "../Skills/LightningHasteSpeed.h"
#include "../Production/ProductionToolComponent.h"
#include "../Production/ConicalHammerSeat.h"
#include "../Skills/FPSElementalArrowComponent.h"
#include "../Skills/FPSMagicArrowRainComponent.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../Monsters/RootCrownRigPreview.h"
#include "../Monsters/RootCrownHitComponent.h"
#include "../Monsters/HeQueMonster.h"
#include "../Monsters/HumanoidHitVolumeData.h"
#include "../Combat/RangedAttackQuery.h"
#include "ColdSteelNetWorldSubsystem.h"
#include "ColdSteelNetSessionSubsystem.h"
#include "../Combat/ProgressiveInfectionComponent.h"
#include "ColdSteelProfileTransfer.h"
#include "Serialization/JsonSerializer.h"
#include "ColdSteelProfileMerge.h"
#include "UppercutStaminaReceipt.h"
#include "../Building/WoodworkingQuality.h"
#include "../Building/ForgingQuality.h"
#include "../Building/GunAssemblyQuality.h"
#include "../Items/FoodSpoilage.h"
#include "../UI/ColdSteelProfileRecovery.h"
#include "../Dungeons/WardBreakableGlass.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "../Monsters/BoundCongregate.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Weapons/Super90WeaponAssets.h"
#include "../Weapons/TubeShotgunAssets.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "../Skills/ColdSteelSkillTypes.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/SwordUppercutTuning.h"
#include "../Skills/SwordUppercutWeapon.h"
#include "../Skills/WhirlwindTypes.h"
#include "../Skills/MagicOcclusion.h"
#include "../Skills/FPSFireballComponent.h"
#include "../Skills/FPSFireballProjectile.h"
#include "../Skills/FPSIceSpikeComponent.h"
#include "../Skills/FPSIceSpikeVolley.h"
#include "../Skills/FPSIceWallComponent.h"
#include "../Skills/FPSBlizzardComponent.h"
#include "../Skills/FPSHolyLightComponent.h"
#include "../Skills/FPSIceArmorComponent.h"
#include "../Skills/FPSLightningHasteComponent.h"
#include "../Skills/FPSLightningComponent.h"
#include "../Skills/FPSFireMagicComponent.h"
#include "../Skills/MeteorGround.h"
#include "../Skills/FPSElectricMagicComponent.h"
#include "../Skills/IceSpikeTypes.h"
#include "../Skills/IceWallTypes.h"
#include "../Skills/BlizzardTypes.h"
#include "../Skills/HolyLightTypes.h"
#include "../Skills/LightningTypes.h"
#include "../Skills/FireMagicTypes.h"
#include "../Skills/ElectricMagicTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Weapons/WoodenTorchItem.h"
#include "../UI/ColdSteelCurrency.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../Weapons/ColdSteelEnchantmentCombat.h"
#include "../Weapons/AzureDragonReach.h"
#include "../Weapons/RuneSwordComponent.h"
#include "../Weapons/Kukri/KukriWeaponComponent.h"
#include "../Weapons/Kukri/KukriRhythm.h"
#include "../Weapons/Kukri/OffhandKukriThrust.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/Bow/BowPartReceipt.h"
#include "../Weapons/LMGStabilityGrip.h"
#include "../Weapons/JingangRuneComponent.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Weapons/Kukri/SwiftFalconHeavy.h"
#include "../Weapons/ModularSwordVisual.h"
#include "../Weapons/Unarmed/UnarmedPunchTuning.h"
#include "../Weapons/Staff/StaffQuickCombatMotion.h"
#include "../Weapons/Spellbook/SpellbookComponent.h"
#include "../Weapons/Spellbook/SpellbookFocusMana.h"
#include "../Weapons/MagicCrystalMana.h"
#include "../Weapons/Bow/BowStats.h"
#include "../Weapons/WeaponStatEvaluation.h"
#include "../Weapons/SniperSuppressorAssets.h"
#include "../Weapons/WeaponShotNoise.h"
#include "../Weapons/WeaponDamageFalloff.h"
#include "../Combat/WeaponDamageTypes.h"
#include "../Combat/MonsterToughnessTypes.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Engine/NetConnection.h"
#include "Engine/HitResult.h"
#include "CollisionQueryParams.h"
#include "Engine/ActorInstanceHandle.h"
#include "EngineUtils.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/GameState.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"


using ColdSteelProfileTransfer::SaveToBlob;
using ColdSteelProfileTransfer::BlobToSave;

void AColdSteelPlayerState::ApplyShadowToServerPawn()
{
    APlayerController* PC = Cast<APlayerController>(GetOwner());
    AFPSGAMECharacter* Character = PC ? Cast<AFPSGAMECharacter>(PC->GetPawn()) : nullptr;
    if (!Character || !ShadowModel) return;
    Character->NetShadowProfile = ShadowModel;
    // 影子档绑定服务端 pawn：TickRuntime（冷却/回复）据此承认该 pawn，
    // ApplyToPawn 内部幂等（装备比对不重复换装）。
    if(ShadowPawn.Get()!=Character||ShadowModel->RuntimePawn()!=Character)
    {
        ServerGunLedgers.Reset();RegisteredPistolShots.Reset();M24Launches.Reset();LastM24LaunchSequence=0;
        GenericLaunches.Reset();LastGenericLaunchSequence=0;GenericLaunchPawn.Reset();GenericLaunchReadyAt=0.;GenericLaunchTokenAt=0.;GenericLaunchTokens=6.f;
        GenericMeleeReceipts.Reset();GenericMeleePawn.Reset();LastGenericMeleeSequence=0;GenericMeleeReadyAt=0.;
        AuthorityShotRecoveryPawn.Reset();AuthorityShotRecoveryUntil=0.;
        StopPistolAuthority();
        ShadowModel->AttachPawn(Character);
        // An unfinished download belongs to the old pawn. Publish the new life promptly.
        PendingMirrorBlob.Reset();LastMirrorBlob.Reset();LastMirrorWithoutFoodTime.Reset();ShadowMirrorTimer=3.f;
        WoodOutgoing.Reset();bWoodDirty=bStationDirty=true;
        Super90Reload.Active=false;SendSuper90Ammo();
    }
    else Character->ApplyColdSteelProfile(ShadowModel);
    // Full guest mirrors publish profile data without the local inventory OnChanged event.
    if(auto* Body=Character->FindComponentByClass<UFPSPlayerBodyComponent>())Body->NotifyEquipmentProfileChanged();
    ShadowPawn = Character;
    InitializeStations(ShadowModel);
    UE_LOG(LogTemp, Log, TEXT("MPTEST shadow applied to server pawn: %s"), *GetNameSafe(Character));
}

bool AColdSteelPlayerState::SaveShadowToHostDisk()
{
    if (!ShadowModel || SlotName.IsEmpty() || ShadowModel->HasUnconfirmedTransactionSave()) return false;
    ShadowModel->SyncRuntime();
    UColdSteelProfileSave* Save = Cast<UColdSteelProfileSave>(
        UGameplayStatics::CreateSaveGameObject(UColdSteelProfileSave::StaticClass()));
    Save->Profile = ShadowModel->Snapshot();
    if (UGameplayStatics::SaveGameToSlot(Save, SlotName, 0))
    {
        UE_LOG(LogTemp, Warning, TEXT("MPTEST guest profile saved to host disk: %s items=%d hp=%.0f"),
            *SlotName, Save->Profile.Items.Num(), Save->Profile.Health);
        return true;
    }
    UE_LOG(LogTemp,Error,TEXT("Guest profile save failed: %s"),*SlotName);
    return false;
}

void AColdSteelPlayerState::NotifySharedDungeonReward()
{
    if (!HasAuthority() || !ShadowModel) return;
    bServerDirty = true;
    bForceOwnerMirror = true;
    ShadowMirrorTimer = FMath::Max(ShadowMirrorTimer, 2.75f);
}

void AColdSteelPlayerState::TickShadowMirror(float DeltaSeconds)
{
    if (!ShadowModel || !GetPawn() || ShadowModel->RuntimePawn()!=GetPawn()) return;
    ShadowMirrorTimer += DeltaSeconds;
    if (PendingMirrorBlob.IsEmpty())
    {
        if (ShadowMirrorTimer < 3.f) return;
        ShadowMirrorTimer = 0.f;
        auto* Save = NewObject<UColdSteelProfileSave>();
        Save->Profile = ShadowModel->Snapshot();
        const double FoodDay=Save->Profile.FoodClockDay;
        Save->Profile.FoodClockDay=0.;
        const FColdSteelFlourMillJob LiveMillJob=Save->Profile.FlourMillJob;
        Save->Profile.FlourMillJob.ElapsedGameHours=0.;
        Save->Profile.FlourMillJob.LastClockGameHours=0.;
        Save->Profile.MountRoster.ClearVolatileCondition();
        // Prediction drives the owner's clock between mirrors. Only a minute boundary
        // or another profile change needs to carry a new exact fuel checkpoint.
        for(auto& Item:Save->Profile.Items)if(Item.TorchBurnedSeconds>0.)
            Item.TorchBurnedSeconds=60.*FMath::FloorToInt(Item.TorchBurnedSeconds/60.);
        TArray<uint8> WithoutFoodTime;
        if(!SaveToBlob(Save,WithoutFoodTime)||(!bForceOwnerMirror&&WithoutFoodTime==LastMirrorWithoutFoodTime))return;
        Save->Profile.FoodClockDay=FoodDay;
        Save->Profile.FlourMillJob=LiveMillJob;
        Save->Profile.MountRoster=ShadowModel->ProfileView().MountRoster;
        const auto& LiveItems=ShadowModel->Items();
        for(int32 I=0;I<LiveItems.Num();++I)
            Save->Profile.Items[I].TorchBurnedSeconds=LiveItems[I].TorchBurnedSeconds;
        TArray<uint8> Blob;
        if (!SaveToBlob(Save, Blob) || (!bForceOwnerMirror&&(Blob == LastAppliedBlob || Blob == LastMirrorBlob))) return;
        LastMirrorWithoutFoodTime=MoveTemp(WithoutFoodTime);
        PendingMirrorBlob = MoveTemp(Blob);
        PendingMirrorPawn=GetPawn();PendingMirrorCastSequence=ProcessedCastSequence;
        PendingMirrorGunsmithSequence=ProcessedGunsmithSequence;bForceOwnerMirror=false;
        const auto* GS=GetWorld()->GetGameState();
        PendingMirrorCapturedAt=GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();
        NextMirrorChunk = 0;
        ++MirrorTransferId;
        if (!MirrorTransferId) ++MirrorTransferId;
    }

    // A replicated TArray adds per-element delta headers: even a compressed
    // 57 KB profile exceeded the engine's 64 KB bunch limit. Send bounded RPCs.
    auto* PC = Cast<APlayerController>(GetOwner());
    UNetConnection* Connection = PC ? PC->GetNetConnection() : nullptr;
    if (!Connection || !Connection->IsNetReady()) return;
    const double Now = GetWorld()->GetRealTimeSeconds();
    const double BytesPerSecond = FMath::Min(16.0 * 1024.0, double(Connection->CurrentNetSpeed) * .2);
    if (BytesPerSecond <= 0.0 || Now - LastMirrorChunkAt < (ProfileChunkSize + 256.0) / BytesPerSecond) return;
    const int32 Total = FMath::DivideAndRoundUp(PendingMirrorBlob.Num(), ProfileChunkSize);
    const int32 Start = NextMirrorChunk * ProfileChunkSize;
    TArray<uint8> Chunk;
    Chunk.Append(PendingMirrorBlob.GetData() + Start, FMath::Min(ProfileChunkSize, PendingMirrorBlob.Num() - Start));
    ClientReceiveProfileChunk(MirrorTransferId, NextMirrorChunk, Total, Chunk,PendingMirrorPawn.Get(),PendingMirrorCastSequence,PendingMirrorCapturedAt,PendingMirrorGunsmithSequence);
    LastMirrorChunkAt = Now;
    if (++NextMirrorChunk == Total)
    {
        LastMirrorBlob = MoveTemp(PendingMirrorBlob);
        PendingMirrorBlob.Reset();
    }
}

void AColdSteelPlayerState::ClientReceiveProfileChunk_Implementation(uint32 TransferId, int32 ChunkIndex,
    int32 TotalChunks, const TArray<uint8>& Chunk,APawn* SourcePawn,uint32 CastSequence,double CapturedAt,uint32 GunsmithSequence)
{
    const auto* PC = Cast<APlayerController>(GetOwner());
    if (!PC || !PC->IsLocalController() || TotalChunks <= 0 || TotalChunks > ColdSteelProfileTransfer::MaxChunks ||
        ChunkIndex < 0 || ChunkIndex >= TotalChunks || Chunk.IsEmpty() || Chunk.Num() > ProfileChunkSize) return;
    if (ChunkIndex == 0)
    {
        ReceivingMirrorId = TransferId;
        ReceivingMirrorTotal = TotalChunks;
        ReceivingMirrorPawn=SourcePawn;bMirrorReady=false;
        ReceivingMirrorCastSequence=CastSequence;ReceivingMirrorCapturedAt=CapturedAt;
        ReceivingMirrorGunsmithSequence=GunsmithSequence;
        MirrorBlob.Reset();
    }
    if (TransferId != ReceivingMirrorId || TotalChunks != ReceivingMirrorTotal || ReceivingMirrorPawn.Get()!=SourcePawn ||
        ReceivingMirrorGunsmithSequence!=GunsmithSequence||ChunkIndex * ProfileChunkSize != MirrorBlob.Num()) return;
    MirrorBlob.Append(Chunk);
    if (ChunkIndex + 1 == TotalChunks)
    {
        bMirrorReady=true;
        ReceivingMirrorTotal = 0;
        OnRep_MirrorBlob();
    }
}

void AColdSteelPlayerState::TickPublicInfo(float DeltaSeconds)
{
    if (!ShadowModel) return;
    // 展示字段（武器/等级/击杀）1Hz 足够——原来每 tick 全量 Snapshot()，
    // ~84KB 深拷贝×帧率×远端玩家数纯属浪费。
    PublicInfoTimer += DeltaSeconds;
    if (PublicInfoTimer < 1.f) return;
    PublicInfoTimer = 0.f;
    const FColdSteelItem* Eq = ShadowModel->Equipped();
    PublicInfo.ActiveWeaponDefinition = Eq ? Eq->Definition : TEXT("");
    const FColdSteelProfile P = ShadowModel->Snapshot();
    PublicInfo.Level = P.Level;
    PublicInfo.Kills = P.Kills;
}

// ============================================================================
// 客户端：档案快照分块上行（从 UColdSteelNetChannelComponent 移植，口径不变）
// ============================================================================

/** 结构判脏归一：生命体征/冷却/游戏时钟等持续漂移字段置零后再比对——
 *  否则 Snapshot 每 2s 都变，字节去重形同虚设（84KB 全量事实上仍在心跳）。 */
static void NormalizeProfileForCompare(FColdSteelProfile& P)
{
    P.Health = P.Mana = P.Stamina = P.StaminaRecoveryDelay = 0.f;
    P.bSprintExhausted = false;
    P.MountRoster.ClearVolatileCondition();
    P.FireballCooldown = P.FireballCooldownDuration = 0.f;
    P.IceSpikeCooldown = P.IceSpikeCooldownDuration = 0.f;
    P.LightningCooldown = P.LightningCooldownDuration = 0.f;
    P.HolyLightCooldown = P.HolyLightCooldownDuration = 0.f;
    P.SanctuaryDomainCooldown = P.SanctuaryDomainCooldownDuration = 0.f;
    P.WhirlwindCooldown = P.WhirlwindCooldownDuration = 0.f;
    P.SwordUppercutCooldown = P.SwordUppercutCooldownDuration = 0.f;
    P.ChainSlashCooldown = P.ChainSlashCooldownDuration = 0.f;
    P.LeapStrikeCooldown = P.LeapStrikeCooldownDuration = 0.f;
    P.ShadowStepCooldown = P.ShadowStepCooldownDuration = 0.f;
    P.ShieldSlamCooldown = P.ShieldSlamCooldownDuration = 0.f;
    P.ShieldChargeCooldown = P.ShieldChargeCooldownDuration = 0.f;
    P.ShieldThrowCooldown = P.ShieldThrowCooldownDuration = 0.f;
    P.QuickCombatCooldown = P.QuickCombatCooldownDuration = 0.f;
    P.MeteorCooldown = P.MeteorCooldownDuration = 0.f;
    P.FlameArmorCooldown = P.FlameArmorCooldownDuration = 0.f;
    P.IceArmorCooldown = P.IceArmorCooldownDuration = 0.f;
    P.LightningHasteCooldown = P.LightningHasteCooldownDuration = 0.f;
    P.DragonBreathCooldown=P.DragonBreathCooldownDuration=P.DragonBreathReservedMana=0.f;
    P.bDragonBreathReserved=false;
    P.IceWallCooldown = P.IceWallCooldownDuration = 0.f;
    P.bIceWallReserved = false;
    P.IceWallReservedMana = 0.f;
    P.IlluminationArrowCooldown = P.IlluminationArrowCooldownDuration = 0.f;
    P.MagicArrowRainCooldown = P.MagicArrowRainCooldownDuration = P.MagicArrowRainReservedMana = 0.f;
    P.bMagicArrowRainReserved = false;
    P.BlizzardCooldown = P.BlizzardCooldownDuration = P.BlizzardReservedMana = 0.f;
    P.bBlizzardReserved = false;
    P.AbsoluteZeroCooldown = P.AbsoluteZeroCooldownDuration = P.AbsoluteZeroReservedMana = 0.f;
    P.bAbsoluteZeroReserved = false;
    P.FireTornadoCooldown = P.FireTornadoCooldownDuration = P.FireTornadoReservedMana = 0.f;
    P.bFireTornadoReserved = false;
    P.ThunderJudgmentCooldown = P.ThunderJudgmentCooldownDuration = P.ThunderJudgmentReservedMana = 0.f;
    P.bThunderJudgmentReserved = false;
    P.ElectricCooldowns.Empty();
    P.ElectricCooldownDurations.Empty();
    P.ElectricReservedMana.Empty();
    P.TreeGrowthDay = 0.0;
    P.FoodClockDay = 0.0;
    for(auto& Item:P.Items)Item.TorchBurnedSeconds=0.;
    P.ForgeJob={};P.GunAssemblyJob={};P.WoodworkingJob={};P.AlchemyJob={};P.FlourMillJob={};P.EnhancementItem={};
    P.BlacksmithApprenticeshipStage=0;
    P.CarpenterApprenticeshipStage=0;
    P.ChefApprenticeshipStage=0;
    P.Infection = FInfectionState();
    P.DungeonRun = FDungeonRunState();
    // 弹药经济随每次开火/装填漂移（SyncRuntime 把 MagazineAmmo 回写进 item），
    // 归一后交 30s 兜底上行——否则持续开火期间每 2s 一次"结构"全量。
    for (auto& I : P.Items) { I.Magazine = I.Reserve = I.VirtualMagazineAmmo = 0; }
    P.AmmoPouch.Empty();
}

void AColdSteelPlayerState::AcknowledgeInventoryProfile()
{
    auto* M=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();if(!M)return;
    if(!ScratchSave)ScratchSave=NewObject<UColdSteelProfileSave>();
    ScratchSave->Profile=M->Snapshot();ConfirmedSouls=ScratchSave->Profile.Souls;ConfirmedSoulCredits=ScratchSave->Profile.ServerSoulCredits;ConfirmedSoulDebits=ScratchSave->Profile.ServerSoulDebits;
    if(!SaveToBlob(ScratchSave,LastSentBlob))return;
    NormalizeProfileForCompare(ScratchSave->Profile);if(!SaveToBlob(ScratchSave,LastSentNormBlob))return;
    bHasLastSent=true;LastUploadAt=GetWorld()->GetRealTimeSeconds();HeartbeatTimer=2.f;
    if(!bHasUploadedAppearance||M->PlayerHeadId()!=UploadedHeadId||M->PlayerHairId()!=UploadedHairId||M->PlayerFaceCustomization()!=UploadedFaceCustomization)
    {bHasLastSent=false;HeartbeatTimer=0.f;}
}
void AColdSteelPlayerState::TickUpload(float DeltaSeconds)
{
    APlayerController* PC = Cast<APlayerController>(GetOwner());
    if (!PC || !PC->IsLocalController() || !PC->GetPawn()) return;
    if(const auto* Health=PC->GetPawn()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())return;
    if(bInventoryRequestPending&&!bInventoryWaitingUpload)return;
    if(bCampfirePending&&!bCampfireWaitingUpload)return;

    // 调试豁免：双进程回归时 -MPNoHeartbeat 只传首包不重传。
    static const bool bNoHeartbeat = FParse::Param(FCommandLine::Get(), TEXT("MPNoHeartbeat"));
    if (bNoHeartbeat && bHasLastSent) { HeartbeatTimer = 60.f; }

    HeartbeatTimer -= DeltaSeconds;
    if (HeartbeatTimer <= 0.f&&!bCampfirePending&&!bInventoryRequestPending&&PendingUpload.IsEmpty())
    {
        HeartbeatTimer = 2.f;
        const UGameInstance* GI = GetGameInstance();
        if (UColdSteelStatusModel* Model = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr)
        {
            if (!ScratchSave)
            {
                ScratchSave = Cast<UColdSteelProfileSave>(
                    UGameplayStatics::CreateSaveGameObject(UColdSteelProfileSave::StaticClass()));
            }
            if(Model->RuntimePawn()!=PC->GetPawn())return;
            Model->SyncRuntime();
            ScratchSave->Profile = Model->Snapshot();
            TArray<uint8> Blob;
            if (!SaveToBlob(ScratchSave, Blob))
            {
                UE_LOG(LogTemp, Warning, TEXT("ProfileTransfer: profile exceeds compressed upload capacity"));
                return;
            }
            FColdSteelProfile NormProfile = ScratchSave->Profile;
            NormalizeProfileForCompare(NormProfile);
            ScratchSave->Profile = NormProfile;
            TArray<uint8> NormBlob;
            if (!SaveToBlob(ScratchSave, NormBlob)) return;
            ScratchSave->Profile = Model->Snapshot(); // 复位供别处复用
            const double Now = GetWorld()->GetRealTimeSeconds();
            // 两级判脏：结构字段变了立刻上行；结构没变但超 30s → 兜底把漂移的生命体征带上去。
            const bool bStructural = !bHasLastSent || LocalGunsmithSequence!=UploadedGunsmithSequence
                || NormBlob != (PendingUpload.Num() > 0 ? PendingNormBlob : LastSentNormBlob);
            const bool bVitalFlush = bHasLastSent && (Now - LastUploadAt >= VitalFlushInterval)
                && Blob != LastSentBlob;
            if ((bStructural || bVitalFlush) && PendingUpload.Num() == 0)
            {
                PendingUpload = MoveTemp(Blob);
                PendingUploadHeadId=ScratchSave->Profile.PlayerHeadId;
                PendingUploadGunsmithSequence=LocalGunsmithSequence;
                PendingUploadHairId=ScratchSave->Profile.PlayerHairId;
                PendingUploadFaceCustomization=ScratchSave->Profile.PlayerFaceCustomization;
                PendingUploadPawn=PC->GetPawn();
                PendingSuper90Revision=Super90AppliedRevision;
                PendingPistolAmmoRevision=PistolAppliedAmmoRevision;PendingPistolIntent=PistolControlSequence;
                PendingNormBlob = MoveTemp(NormBlob);
                PendingUploadId = ++UploadCounter;
                NextChunkIndex = 0;
                PendingTotalChunks = FMath::Max(1, FMath::DivideAndRoundUp(PendingUpload.Num(), ProfileChunkSize));
                UE_LOG(LogTemp, Warning, TEXT("MPTEST profile upload started: %d bytes / %d chunks (%s)"),
                    PendingUpload.Num(), PendingTotalChunks, bStructural ? TEXT("structural") : TEXT("vital-flush"));
            }
        }
    }
    // Reliable profile traffic shares the connection with unreliable ServerMove.
    // Pace by real time and negotiated bandwidth, with no catch-up burst after a stall.
    if (PendingUpload.Num() > 0)
    {
        UNetConnection* Connection = PC->GetNetConnection();
        if (!Connection || !Connection->IsNetReady()) return;
        const double Now = GetWorld()->GetRealTimeSeconds();
        const double BytesPerSecond = FMath::Min(16.0 * 1024.0, double(Connection->CurrentNetSpeed) * .2);
        if (BytesPerSecond <= 0.0 || Now - LastUploadAt < (ProfileChunkSize + 256.0) / BytesPerSecond) return;
        if (NextChunkIndex < PendingTotalChunks)
        {
            const int32 Start = NextChunkIndex * ProfileChunkSize;
            const int32 Count = FMath::Min(ProfileChunkSize, PendingUpload.Num() - Start);
            TArray<uint8> Chunk;
            Chunk.Append(PendingUpload.GetData() + Start, Count);
            ServerSubmitProfileChunk(PendingUploadId, NextChunkIndex, PendingTotalChunks, Chunk,PendingSuper90Revision,PendingUploadPawn.Get(),PendingPistolAmmoRevision,PendingPistolIntent,PendingUploadGunsmithSequence);
            ++NextChunkIndex;
            LastUploadAt = Now;
        }
        if (NextChunkIndex >= PendingTotalChunks)
        {
            LastSentBlob = MoveTemp(PendingUpload);
            LastSentNormBlob = MoveTemp(PendingNormBlob);
            UploadedHeadId=PendingUploadHeadId;UploadedHairId=PendingUploadHairId;UploadedFaceCustomization=PendingUploadFaceCustomization;bHasUploadedAppearance=true;
            UploadedGunsmithSequence=PendingUploadGunsmithSequence;
            bHasLastSent = true;
            LastUploadAt = Now;
            PendingUpload.Reset();
            DispatchCampfireAfterUpload();
            DispatchInventoryAfterUpload();
        }
    }
}

namespace
{
bool CopyFreeWeaponCustomization(FColdSteelItem& TargetItem,const FColdSteelItem& SourceItem,const UGunsmithSystem* Gunsmith,const TSet<FString>& BowSlots)
{
    if(TargetItem.InstanceId!=SourceItem.InstanceId||TargetItem.Definition!=SourceItem.Definition)return false;
    const bool Bow=Gunsmith&&Gunsmith->IsBow(TargetItem.Definition);
    if(!Bow&&!UGunsmithSystem::UsesFreePartReceipts(TargetItem.Definition))return false;
    const bool PartsOnly=TargetItem.Definition==TEXT("ue_forged_steel_greatsword")||LMGStabilityGrip::Supports(TargetItem.Definition);
    TSharedPtr<FJsonObject> Target,Source;
    if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(TargetItem.Data),Target)||!Target||
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(SourceItem.Data),Source)||!Source)return false;
    const auto CopyField=[](FJsonObject& To,const FJsonObject& From,const TCHAR* Key)
    {
        const auto Before=To.TryGetField(Key),Value=From.TryGetField(Key);
        if((!Before&&!Value)||(Before&&Value&&FJsonValue::CompareEqual(*Before,*Value)))return false;
        if(Value)To.SetField(Key,Value);else To.RemoveField(Key);
        return true;
    };
    bool Changed=false;
    if(Bow)
    {
        // Rebase only valid, free transitions on the surviving item. Paid and
        // retired parts must retain the inventory transaction that owns them.
        const TSharedPtr<FJsonObject>* Found=nullptr;
        auto To=Target->TryGetObjectField(TEXT("gunsmith_parts"),Found)?*Found:MakeShared<FJsonObject>();
        auto From=Source->TryGetObjectField(TEXT("gunsmith_parts"),Found)?*Found:MakeShared<FJsonObject>();
        for(const FString& Slot:BowSlots)
        {
            FString Before=TEXT("false"),After=TEXT("false");
            if((To->HasField(Slot)&&!To->TryGetStringField(Slot,Before))||
               (From->HasField(Slot)&&!From->TryGetStringField(Slot,After)))continue;
            if(BowPartReceipt::CanMerge(*Gunsmith,TargetItem.Definition,Slot,Before,After))
                Changed|=CopyField(*To,*From,*Slot);
        }
        if(Changed){Target->SetObjectField(TEXT("gunsmith_parts"),To);Target->SetNumberField(TEXT("gunsmith_version"),1);}
    }
    else for(const TCHAR* Key:{TEXT("gunsmith_parts"),TEXT("gunsmith_version"),TEXT("tool_enhance_level")})
    {
        if(PartsOnly&&FCString::Strcmp(Key,TEXT("tool_enhance_level"))==0)continue;
        Changed|=CopyField(*Target,*Source,Key);
    }
    if(Changed){TargetItem.Data.Reset();FJsonSerializer::Serialize(Target.ToSharedRef(),TJsonWriterFactory<TCHAR,TCondensedJsonPrintPolicy<TCHAR>>::Create(&TargetItem.Data));}
    return Changed;
}
}
void AColdSteelPlayerState::NotifyGunsmithApplied(const FString& InstanceId,const TSet<FString>& BowSlots)
{
    if(GetNetMode()!=NM_Client||InstanceId.IsEmpty())return;
    if(++LocalGunsmithSequence==0)++LocalGunsmithSequence;
    PendingGunsmithInstances.FindOrAdd(InstanceId).Append(BowSlots);HeartbeatTimer=0.f;
}
void AColdSteelPlayerState::ClientRetryProfileUpload_Implementation(int32 UploadId)
{
    // The client keeps its local inventory intent and captures it again on the new pawn.
    // Do not cancel a newer upload that already superseded the rejected one.
    if(UploadId!=PendingUploadId)return;
    PendingUpload.Reset();PendingNormBlob.Reset();bHasLastSent=false;bHasUploadedAppearance=false;HeartbeatTimer=0.f;
}

void AColdSteelPlayerState::OnRep_MirrorBlob()
{
    if(!bMirrorReady)return;
    if(!ReceivingMirrorPawn.IsValid()){bMirrorReady=false;MirrorBlob.Reset();return;}
    // The actor may arrive before possession/profile attachment. Defer until both are ready.
    if(ReceivingMirrorPawn.Get()!=GetPawn())return;
    // An inventory request can race a dungeon reward on the controller channel. Keep the
    // completed blob for Tick after its reply instead of discarding the reward inventory.
    // Campfire requests wait for this mirror themselves, so do not defer those.
    if(bInventoryRequestPending)return;
    // 仅拥有者收到：服务端权威档案回写（下行通道——原组件里预留未实现的回程）。
    APlayerController* PC = Cast<APlayerController>(GetOwner());
    if (!PC || !PC->IsLocalController()) return;
    UGameInstance* GI = GetGameInstance();
    UColdSteelStatusModel* Model = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr;
    if(!Model||Model->RuntimePawn()!=ReceivingMirrorPawn.Get())return;
    UColdSteelProfileSave* Save = MirrorBlob.Num() > 0 ? BlobToSave(MirrorBlob) : nullptr;
    bMirrorReady=false;
    if (!Save){MirrorBlob.Reset();return;}
    // A paced older mirror can finish after an immediate item receipt.
    // Never let it restore consumed items or undo a completed transaction.
    Model->SyncRuntime();
    const auto CurrentInventory=Model->Snapshot();
    if(CurrentInventory.MountRoster.Revision>Save->Profile.MountRoster.Revision)
    {
        auto NewerRoster=CurrentInventory.MountRoster;
        if(Save->Profile.CampfireInventoryRevision>=CurrentInventory.CampfireInventoryRevision)
            StableHorseGear::CopyEquipment(NewerRoster,Save->Profile.MountRoster);
        Save->Profile.MountRoster=MoveTemp(NewerRoster);
    }
    else if(Save->Profile.CampfireInventoryRevision<CurrentInventory.CampfireInventoryRevision)
        StableHorseGear::CopyEquipment(Save->Profile.MountRoster,CurrentInventory.MountRoster);
    // This personal stage has its own ordered owner receipts. A slow mirror can
    // have been captured before an acceptance or even before the final claim.
    Save->Profile.BlacksmithApprenticeshipStage=CurrentInventory.BlacksmithApprenticeshipStage;
    Save->Profile.CarpenterApprenticeshipStage=CurrentInventory.CarpenterApprenticeshipStage;
    Save->Profile.ChefApprenticeshipStage=CurrentInventory.ChefApprenticeshipStage;
    const bool bOlderInventory=Save->Profile.CampfireInventoryRevision<CurrentInventory.CampfireInventoryRevision;
    const double MirrorUppercutSpent=Save->Profile.UppercutStaminaSpent;
    const double MirrorOathRefund=Save->Profile.OathStaminaRestored;
    const double MirrorStarMarrowSpend=Save->Profile.StarMarrowManaSpent;
    const double MirrorCrystalMana=Save->Profile.MagicCrystalManaRestored;
    // The owner chooses these cosmetics. A paced mirror may have been captured
    // before the latest switch, even after its upload has finished sending.
    Save->Profile.PlayerHeadId=CurrentInventory.PlayerHeadId;
    Save->Profile.PlayerHairId=CurrentInventory.PlayerHairId;
    Save->Profile.PlayerFaceCustomization=CurrentInventory.PlayerFaceCustomization;
    Save->Profile.SavedMaleHairId=CurrentInventory.SavedMaleHairId;
    Save->Profile.SavedMaleFaceCustomization=CurrentInventory.SavedMaleFaceCustomization;
    Save->Profile.SavedFemaleHairId=CurrentInventory.SavedFemaleHairId;
    Save->Profile.SavedFemaleFaceCustomization=CurrentInventory.SavedFemaleFaceCustomization;
    // Bindings belong to the local profile, including deliberate clearing/reordering.
    Save->Profile.QuickBarVersion=CurrentInventory.QuickBarVersion;
    Save->Profile.QuickBindings=CurrentInventory.QuickBindings;
    // Skill-tree specialization ranks are owner-authored too (invest / F6 reset); every upload is
    // sanitized on the host. A mirror captured before the upload landed must not revert them.
    // LearnedSkills need no copy: ColdSteelProfileMerge::Progression unions them below.
    Save->Profile.SkillSpecs=CurrentInventory.SkillSpecs;
    Save->Profile.MagicWheelVersion=CurrentInventory.MagicWheelVersion;
    Save->Profile.MagicWheelSkills=CurrentInventory.MagicWheelSkills;
    Save->Profile.SelectedMagicSlot=CurrentInventory.SelectedMagicSlot;
    Save->Profile.Hotbar=CurrentInventory.Hotbar;Save->Profile.HotbarDefinitions=CurrentInventory.HotbarDefinitions;
    Save->Profile.bQuickCombatReserved=CurrentInventory.bQuickCombatReserved;
    Save->Profile.QuickCombatCooldown=CurrentInventory.QuickCombatCooldown;
    Save->Profile.QuickCombatCooldownDuration=CurrentInventory.QuickCombatCooldownDuration;
    // A slow full mirror is not a new owner-side shot or magazine reload.
    if(Save->Profile.CampfireInventoryRevision==CurrentInventory.CampfireInventoryRevision)
        Save->Profile.AmmoPouch=CurrentInventory.AmmoPouch;
    // A local Apply can happen while an older, same-revision mirror is in
    // flight. Protect only those customized fields until a server snapshot
    // explicitly resolves that Apply; rejected edits then roll back normally.
    TMap<FString,TSet<FString>> ResolvedGunsmithInstances;
    const auto* Gunsmith=GI->GetSubsystem<UGunsmithSystem>();
    bool bGunsmithResolvedChanged=false;
    if(ReceivingMirrorGunsmithSequence==LocalGunsmithSequence)
    {
        ResolvedGunsmithInstances=MoveTemp(PendingGunsmithInstances);
        for(const auto& Entry:ResolvedGunsmithInstances)
        {
            const auto Match=[&](const FColdSteelItem& I){return I.InstanceId==Entry.Key;};
            const auto* Local=CurrentInventory.Items.FindByPredicate(Match);
            const auto* ServerItem=Save->Profile.Items.FindByPredicate(Match);
            if(!Local||!ServerItem)continue;
            auto Compared=*Local;
            bGunsmithResolvedChanged|=CopyFreeWeaponCustomization(Compared,*ServerItem,Gunsmith,Entry.Value);
        }
    }
    else if(Save->Profile.CampfireInventoryRevision>=CurrentInventory.CampfireInventoryRevision)
        for(auto& Item:Save->Profile.Items)
        {
            const auto* Slots=PendingGunsmithInstances.Find(Item.InstanceId);if(!Slots)continue;
            const auto* Local=CurrentInventory.Items.FindByPredicate([&](const auto& E){return E.InstanceId==Item.InstanceId&&E.Definition==Item.Definition;});
            if(Local)CopyFreeWeaponCustomization(Item,*Local,Gunsmith,*Slots);
        }
    if(!bOlderInventory)
    {
        // Reconcile each instance once, including when a full backpack changes revision.
        TMap<FString,const FColdSteelItem*> LocalItems;
        LocalItems.Reserve(CurrentInventory.Items.Num());
        for(const auto& Item:CurrentInventory.Items)LocalItems.Add(Item.InstanceId,&Item);
        for(auto& I:Save->Profile.Items)
            if(const auto* Local=LocalItems.FindRef(I.InstanceId))ColdSteelProfileRecovery::LoadedAmmo(I,*Local);
        for(const auto& Item:CurrentInventory.Items)if(Item.Container.StartsWith(TEXT("NetView.")))Save->Profile.Items.Add(Item);
    }
    for(const auto& Page:CurrentInventory.StoragePages)if(Page.Key.StartsWith(TEXT("NetView.")))Save->Profile.StoragePages.Add(Page.Key,Page.Value);
    if(bOlderInventory)
    {
        Save->Profile.Items=CurrentInventory.Items;
        Save->Profile.ActiveWeaponSlot=CurrentInventory.ActiveWeaponSlot;Save->Profile.ActiveProductionTool=CurrentInventory.ActiveProductionTool;
        Save->Profile.ForgeJob=CurrentInventory.ForgeJob;Save->Profile.GunAssemblyJob=CurrentInventory.GunAssemblyJob;
        Save->Profile.WoodworkingJob=CurrentInventory.WoodworkingJob;Save->Profile.AlchemyJob=CurrentInventory.AlchemyJob;Save->Profile.FlourMillJob=CurrentInventory.FlourMillJob;Save->Profile.EnhancementItem=CurrentInventory.EnhancementItem;Save->Profile.DungeonRun=CurrentInventory.DungeonRun;
        Save->Profile.AmmoPouch=CurrentInventory.AmmoPouch;
        Save->Profile.CampfireInventoryRevision=CurrentInventory.CampfireInventoryRevision;
        Save->Profile.CampfireWorldReceipts=CurrentInventory.CampfireWorldReceipts;
        // An older mirror must not restore an event charge consumed by a later receipt.
        Save->Profile.FormulaBuffs=CurrentInventory.FormulaBuffs;
        Save->Profile.Health=CurrentInventory.Health;Save->Profile.Mana=CurrentInventory.Mana;
        Save->Profile.StarMarrowManaSpent=CurrentInventory.StarMarrowManaSpent;
        Save->Profile.MagicCrystalManaRestored=CurrentInventory.MagicCrystalManaRestored;
        Save->Profile.Stamina=CurrentInventory.Stamina;Save->Profile.Survival=CurrentInventory.Survival;
        Save->Profile.UppercutStaminaSpent=CurrentInventory.UppercutStaminaSpent;
        Save->Profile.OathStaminaRestored=CurrentInventory.OathStaminaRestored;
    }
    UppercutStaminaReceipt::Merge(Save->Profile,FMath::Max(MirrorUppercutSpent,CurrentInventory.UppercutStaminaSpent));
    Save->Profile.MergeOathStamina(FMath::Max(MirrorOathRefund,CurrentInventory.OathStaminaRestored),Model->MaxStamina());
    Save->Profile.MergeStarMarrowSpend(FMath::Max(MirrorStarMarrowSpend,CurrentInventory.StarMarrowManaSpent));
    MagicCrystalMana::Merge(Save->Profile,FMath::Max(MirrorCrystalMana,CurrentInventory.MagicCrystalManaRestored),Model->Derived(TEXT("maxMp")));
    ColdSteelProfileRecovery::StationProgress(Save->Profile,CurrentInventory);
    // A newer local cast must keep its prediction until this snapshot acknowledges it.
    if(ReceivingMirrorCastSequence==LocalCastSequence)
    {
        const auto* GS=GetWorld()->GetGameState();
        const double Now=GS?GS->GetServerWorldTimeSeconds():ReceivingMirrorCapturedAt;
        ColdSteelProfileRecovery::NetworkSpells(Save->Profile,Save->Profile,float(FMath::Max(0.,Now-ReceivingMirrorCapturedAt)));
    }
    else ColdSteelProfileRecovery::NetworkSpells(Save->Profile,CurrentInventory);
    if(bOlderInventory)
    {
        // Elemental and illumination arrows commit cooldowns through the inventory channel.
        Save->Profile.FireballCooldown=CurrentInventory.FireballCooldown;Save->Profile.FireballCooldownDuration=CurrentInventory.FireballCooldownDuration;
        Save->Profile.IceSpikeCooldown=CurrentInventory.IceSpikeCooldown;Save->Profile.IceSpikeCooldownDuration=CurrentInventory.IceSpikeCooldownDuration;
        Save->Profile.LightningCooldown=CurrentInventory.LightningCooldown;Save->Profile.LightningCooldownDuration=CurrentInventory.LightningCooldownDuration;
        Save->Profile.IlluminationArrowCooldown=CurrentInventory.IlluminationArrowCooldown;
        Save->Profile.IlluminationArrowCooldownDuration=CurrentInventory.IlluminationArrowCooldownDuration;
        Save->Profile.MagicArrowRainCooldown=CurrentInventory.MagicArrowRainCooldown;
        Save->Profile.MagicArrowRainCooldownDuration=CurrentInventory.MagicArrowRainCooldownDuration;
        Save->Profile.bMagicArrowRainReserved=CurrentInventory.bMagicArrowRainReserved;
        Save->Profile.MagicArrowRainReservedMana=CurrentInventory.MagicArrowRainReservedMana;
    }

    const auto* MartialGS=GetWorld()->GetGameState();
    const float MartialAge=MartialGS?float(FMath::Max(0.,MartialGS->GetServerWorldTimeSeconds()-ReceivingMirrorCapturedAt)):0.f;
    auto Merged=CurrentInventory;
    ColdSteelProfileRecovery::MartialCooldowns(Merged,Save->Profile,MartialAge);
    const auto& MartialState=Merged;
    Save->Profile.MartialCooldownRevision=MartialState.MartialCooldownRevision;
    Save->Profile.WhirlwindCooldown=MartialState.WhirlwindCooldown;Save->Profile.WhirlwindCooldownDuration=MartialState.WhirlwindCooldownDuration;
    Save->Profile.SwordUppercutCooldown=MartialState.SwordUppercutCooldown;Save->Profile.SwordUppercutCooldownDuration=MartialState.SwordUppercutCooldownDuration;
    Save->Profile.ChainSlashCooldown=MartialState.ChainSlashCooldown;Save->Profile.ChainSlashCooldownDuration=MartialState.ChainSlashCooldownDuration;
    Save->Profile.LeapStrikeCooldown=MartialState.LeapStrikeCooldown;Save->Profile.LeapStrikeCooldownDuration=MartialState.LeapStrikeCooldownDuration;
    Save->Profile.ShadowStepCooldown=MartialState.ShadowStepCooldown;Save->Profile.ShadowStepCooldownDuration=MartialState.ShadowStepCooldownDuration;
    Save->Profile.ShieldSlamCooldown=MartialState.ShieldSlamCooldown;Save->Profile.ShieldSlamCooldownDuration=MartialState.ShieldSlamCooldownDuration;
    Save->Profile.ShieldChargeCooldown=MartialState.ShieldChargeCooldown;Save->Profile.ShieldChargeCooldownDuration=MartialState.ShieldChargeCooldownDuration;
    Save->Profile.ShieldThrowCooldown=MartialState.ShieldThrowCooldown;Save->Profile.ShieldThrowCooldownDuration=MartialState.ShieldThrowCooldownDuration;

    if(!ColdSteelCurrency::MergeServerCredits(Merged,Save->Profile))return;
    Save->Profile.Souls=Merged.Souls;
    Save->Profile.ServerSoulCredits=Merged.ServerSoulCredits;
    Save->Profile.ServerSoulDebits=Merged.ServerSoulDebits;
    Save->Profile.SoulCurrencyVersion=Merged.SoulCurrencyVersion;
    ColdSteelProfileMerge::Progression(Save->Profile,Merged);
    ColdSteelProfileMerge::OfferingUsage(Save->Profile,Merged);

    // 冲突消解：本机在上次上行后未改 → 全量镜像；有本地变更 → 只并入服务端口径的修行字段。
    const bool bCampfireInventoryChanged=Save->Profile.CampfireInventoryRevision!=CurrentInventory.CampfireInventoryRevision;
    bool bLocalClean = false;
    if (bHasLastSent && !bOlderInventory && !bCampfireInventoryChanged && ReceivingMirrorCastSequence==LocalCastSequence
        && Save->Profile.SpellbookFocusManaLoss>=Model->SpellbookFocusManaLossTotal())
    {
        if (!ScratchSave)
        {
            ScratchSave = Cast<UColdSteelProfileSave>(
                UGameplayStatics::CreateSaveGameObject(UColdSteelProfileSave::StaticClass()));
        }
        ScratchSave->Profile = CurrentInventory;
        TArray<uint8> CurrentBlob;
        bLocalClean = SaveToBlob(ScratchSave, CurrentBlob) && CurrentBlob == LastSentBlob;
    }
    // An otherwise clean upload may already include a later cast. Preserve its balance through the partial merge.
    if (bLocalClean)
    {
        PreserveSuper90ClientAmmo(Save->Profile);
        PreservePistolClientAmmo(Save->Profile);
        Model->AdoptNetMirror(Save->Profile,true);
    }
    else
    {
        Merged.MountRoster=Save->Profile.MountRoster;
        if(!bCampfireInventoryChanged)
            for(auto& I:Merged.Items)if(ColdSteelInventory::IsWoodenTorch(I))
                if(const auto* Server=Save->Profile.Items.FindByPredicate([&](const auto& S){return S.InstanceId==I.InstanceId;}))
                    I.TorchBurnedSeconds=Server->TorchBurnedSeconds;
        // Resolve accepted/rejected customization even while unrelated local
        // health or training changes make the full-profile comparison dirty.
        for(auto& Item:Merged.Items)if(const auto* Slots=ResolvedGunsmithInstances.Find(Item.InstanceId))
            if(const auto* ServerItem=Save->Profile.Items.FindByPredicate([&](const auto& E){return E.InstanceId==Item.InstanceId;}))
                CopyFreeWeaponCustomization(Item,*ServerItem,Gunsmith,*Slots);
        if(bCampfireInventoryChanged)
        {
            Merged.Items=Save->Profile.Items;Merged.CampfireInventoryRevision=Save->Profile.CampfireInventoryRevision;
            Merged.ActiveWeaponSlot=Save->Profile.ActiveWeaponSlot;Merged.ActiveProductionTool=Save->Profile.ActiveProductionTool;
            Merged.AmmoPouch=Save->Profile.AmmoPouch;
            Merged.Mana=Save->Profile.Mana;
            Merged.CampfireWorldReceipts=Save->Profile.CampfireWorldReceipts;
        }
        Merged.FormulaBuffs=Save->Profile.FormulaBuffs;
        ColdSteelProfileRecovery::NetworkSpells(Merged,Save->Profile);
        Merged.MergeStarMarrowSpend(Save->Profile.StarMarrowManaSpent);
        MagicCrystalMana::Merge(Merged,Save->Profile.MagicCrystalManaRestored,Model->Derived(TEXT("maxMp")));
        SpellbookFocusMana::Merge(Merged,Save->Profile.SpellbookFocusManaLoss);
        UppercutStaminaReceipt::Merge(Merged,Save->Profile.UppercutStaminaSpent);
        Merged.MergeOathStamina(Save->Profile.OathStaminaRestored,Model->MaxStamina());
        if(!bOlderInventory)
        {
            Merged.ForgeJob=Save->Profile.ForgeJob;Merged.GunAssemblyJob=Save->Profile.GunAssemblyJob;Merged.WoodworkingJob=Save->Profile.WoodworkingJob;Merged.AlchemyJob=Save->Profile.AlchemyJob;Merged.FlourMillJob=Save->Profile.FlourMillJob;Merged.EnhancementItem=Save->Profile.EnhancementItem;
            if(!Merged.EnhancementItem.InstanceId.IsEmpty())
                Merged.Items.RemoveAll([&](const auto& Item){return Item.InstanceId==Merged.EnhancementItem.InstanceId;});
            Merged.DungeonRun=Save->Profile.DungeonRun;
            ColdSteelWoodQuality::PreserveAuthoritative(Merged.Items,Save->Profile.Items);
            ColdSteelForgeQuality::PreserveAuthoritative(Merged.Items,Save->Profile.Items);
            UColdSteelEnhancementSystem::PreserveAuthoritative(Merged.Items,Save->Profile.Items);
            ColdSteelAssemblyQuality::PreserveAuthoritative(Merged.Items,Save->Profile.Items);
        }
        Merged.Survival=Save->Profile.Survival;
        ColdSteelProfileMerge::Progression(Merged,Save->Profile);
        ColdSteelProfileMerge::OfferingUsage(Merged,Save->Profile);
        PreserveSuper90ClientAmmo(Merged);
        PreservePistolClientAmmo(Merged);
        Model->AdoptNetMirror(Merged,true);
    }
    Model->SyncDungeonBattleTiles();
    bool bFormulaBuffsChanged=CurrentInventory.FormulaBuffs.Num()!=Save->Profile.FormulaBuffs.Num();
    if(!bFormulaBuffsChanged)
    {
        for(int32 bi=0;bi<CurrentInventory.FormulaBuffs.Num();++bi)
        {
            if(CurrentInventory.FormulaBuffs[bi].Id!=Save->Profile.FormulaBuffs[bi].Id
                || CurrentInventory.FormulaBuffs[bi].Battles!=Save->Profile.FormulaBuffs[bi].Battles
                || CurrentInventory.FormulaBuffs[bi].EventChecks!=Save->Profile.FormulaBuffs[bi].EventChecks
                || FMath::Abs(CurrentInventory.FormulaBuffs[bi].RemainingSeconds-Save->Profile.FormulaBuffs[bi].RemainingSeconds)>2.f)
            {
                bFormulaBuffsChanged=true;
                break;
            }
        }
    }
    if(bCampfireInventoryChanged||bGunsmithResolvedChanged)
        if(auto* Pawn=Cast<AFPSGAMECharacter>(GetPawn()))Pawn->ApplyColdSteelProfile(Model);
    if(bCampfireInventoryChanged||bGunsmithResolvedChanged||bFormulaBuffsChanged||
        !FColdSteelItem::StaticStruct()->CompareScriptStruct(&CurrentInventory.EnhancementItem,&Save->Profile.EnhancementItem,0)||
        !FColdSteelForgeJob::StaticStruct()->CompareScriptStruct(&CurrentInventory.ForgeJob,&Save->Profile.ForgeJob,0)||
        !FColdSteelGunAssemblyJob::StaticStruct()->CompareScriptStruct(&CurrentInventory.GunAssemblyJob,&Save->Profile.GunAssemblyJob,0)||
        !FColdSteelWoodworkingJob::StaticStruct()->CompareScriptStruct(&CurrentInventory.WoodworkingJob,&Save->Profile.WoodworkingJob,0)||
        !FColdSteelAlchemyJob::StaticStruct()->CompareScriptStruct(&CurrentInventory.AlchemyJob,&Save->Profile.AlchemyJob,0)||
        !FColdSteelFlourMillJob::StaticStruct()->CompareScriptStruct(&CurrentInventory.FlourMillJob,&Save->Profile.FlourMillJob,0))
        Model->NotifyChanged();
    UE_LOG(LogTemp, Warning, TEXT("MPTEST mirror applied: %dB lv=%d"), MirrorBlob.Num(), Save->Profile.Level);
    TickSuper90Recovery();
    FinishCampfireReceipt();
    MirrorBlob.Reset();
}

void AColdSteelPlayerState::ServerSubmitProfileChunk_Implementation(int32 UploadId, int32 ChunkIndex, int32 TotalChunks, const TArray<uint8>& Chunk,uint32 AmmoRevision,APawn* SourcePawn,uint32 UploadPistolRevision,uint32 PistolIntentSequence,uint32 GunsmithSequence)
{
    if (GetLocalRole() != ROLE_Authority || TotalChunks <= 0 || TotalChunks > ColdSteelProfileTransfer::MaxChunks ||
        ChunkIndex < 0 || ChunkIndex >= TotalChunks || Chunk.Num() <= 0 || Chunk.Num() > ProfileChunkSize)
    {
        return;
    }
    if (UploadId != IncomingUploadId)
    {
        InvalidateTeamTravelReady();
        IncomingUploadId = UploadId;
        IncomingBlob.Reset();
        IncomingReceived = 0;
        IncomingTotal = TotalChunks;
        IncomingSuper90Revision=AmmoRevision;IncomingUploadPawn=SourcePawn;
        IncomingPistolAmmoRevision=UploadPistolRevision;IncomingPistolIntent=PistolIntentSequence;
        IncomingGunsmithSequence=GunsmithSequence;
    }
    // reliable 同 actor 通道保序：按到达顺序尾接即可，偏移不符说明丢包/重放，丢弃该包。
    if (ChunkIndex * ProfileChunkSize != IncomingBlob.Num()||IncomingTotal!=TotalChunks||IncomingSuper90Revision!=AmmoRevision||IncomingUploadPawn.Get()!=SourcePawn
        ||IncomingPistolAmmoRevision!=UploadPistolRevision||IncomingPistolIntent!=PistolIntentSequence||IncomingGunsmithSequence!=GunsmithSequence)
    {
        return;
    }
    IncomingBlob.Append(Chunk);
    ++IncomingReceived;
    if (IncomingReceived >= IncomingTotal)
    {
        TArray<uint8> Completed = MoveTemp(IncomingBlob);
        IncomingUploadId = INDEX_NONE;
        IncomingReceived = 0;
        IncomingTotal = 0;
        const auto* Health=GetPawn()?GetPawn()->FindComponentByClass<UFPSCombatHealthComponent>():nullptr;
        if(!SourcePawn||SourcePawn!=GetPawn()||(Health&&Health->IsDead()))
        {ClientRetryProfileUpload(UploadId);return;}
        auto ResolveGunsmith=[&]()
        {
            if(ProcessedGunsmithSequence==GunsmithSequence)return;
            ProcessedGunsmithSequence=GunsmithSequence;bForceOwnerMirror=true;ShadowMirrorTimer=3.f;
        };
        if (Completed == LastAppliedBlob&&ProcessedGunsmithSequence==GunsmithSequence) {LastAcceptedUploadId=UploadId;SendInventoryBaseline();return;}
        if (UColdSteelProfileSave* Save = BlobToSave(Completed))
        {
            UE_LOG(LogTemp, Warning, TEXT("MPTEST profile upload complete: %d bytes"), Completed.Num());
            const bool StaleInventory=ShadowModel&&Save->Profile.CampfireInventoryRevision!=ShadowModel->InventoryRevision();
            const bool Applied=ApplyGuestProfile(Save->Profile,true);
            if(Applied){LastAcceptedUploadId=UploadId;LastAppliedBlob=MoveTemp(Completed);SendInventoryBaseline();}
            // A revision reconciliation discarded uploaded inventory, so it
            // cannot acknowledge the new parts. Return the new inventory first;
            // the owner rebases surviving instances and uploads them normally.
            if(!Applied||!StaleInventory)ResolveGunsmith();
        }
    }
}

// ============================================================================
// 命中权威：服务端校验 + 影子档案复算（替代原"客户端报数值照单全收"）
// ============================================================================

