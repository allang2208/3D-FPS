// Automated headless validation suite for the Shield weapon category and Wooden Buckler.
// Run via: fps.shield.Review [optional_output_json_path]

#include "HAL/IConsoleManager.h"
#include "HAL/FileManager.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Engine/GameInstance.h"
#include "Engine/DamageEvents.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/CommandLine.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/CombatStatusFormula.h"
#include "../UI/StatusEffectsComponent.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSQuickCombatComponent.h"
#include "../Skills/ColdSteelSkillTree.h"
#include "../Skills/ColdSteelSkillTreeLayout.h"
#include "../Skills/ShieldSlamTypes.h"
#include "../Skills/ShieldChargeTypes.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/NurseZombie.h"
#include "../Monsters/PoisonMaggotProjectile.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../UI/ColdSteelItemTooltipData.h"
#include "../UI/ColdSteelItemRarity.h"
#include "../UI/ColdSteelWeaponIcons.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Characters/FPSPlayerBodyAnimInstance.h"
#include "Shield/ShieldAudioSubsystem.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Sound/SoundBase.h"
#include "Kukri/KukriWeaponComponent.h"
#include "Kukri/KukriArmsMeshComponent.h"
#include "Shield/OffhandShieldComponent.h"
#include "Shield/OffhandShieldAssets.h"
#include "Shield/ShieldImpactFXSubsystem.h"
#include "Materials/MaterialInterface.h"
#include "PhysicsEngine/BodySetup.h"
#include "Animation/AnimSequence.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Character.h"
#include "MeleeGuardComponent.h"
#include "MeleeWeaponStats.h"
#include "RuneSwordGuardTuning.h"
#include "GunsmithSystem.h"
#if WITH_EDITOR
#include "../Development/ApartmentExteriorAuthoringTools.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkyLightComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SceneCapture2D.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Kismet/KismetMathLibrary.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#endif

namespace ShieldReviewInternal
{
struct FCheckEntry
{
    FString Name;
    bool bPassed = false;
    FString Detail;
};

static bool SetEnhanceLevel(FColdSteelItem& Item, int32 Level)
{
    TSharedPtr<FJsonObject> Obj;
    if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data), Obj) || !Obj) return false;
    Obj->SetNumberField(TEXT("enhanceLevel"), Level);
    Item.Data.Reset();
    FJsonSerializer::Serialize(Obj.ToSharedRef(), TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Item.Data));
    return true;
}

static bool RunShieldReview(UWorld* World, const FString& OutputPath)
{
    TArray<FCheckEntry> Checks;
    auto Record = [&](const TCHAR* Name, bool bPass, const FString& Detail)
    {
        Checks.Add({ Name, bPass, Detail });
        UE_LOG(LogTemp, Display, TEXT("ShieldReview [%s] %s: %s"), bPass ? TEXT("PASS") : TEXT("FAIL"), Name, *Detail);
    };

    UGameInstance* OwnedGI = nullptr;
    FString SavedCmdLine;
    if (!World || !World->GetGameInstance())
    {
        SavedCmdLine = FCommandLine::Get();
        const FString Suffix = FGuid::NewGuid().ToString(EGuidFormats::Digits);
        FCommandLine::Set(*(SavedCmdLine + TEXT(" -ColdSteelProfile=ShieldReview_") + Suffix));
        OwnedGI = NewObject<UGameInstance>(GEngine);
        OwnedGI->AddToRoot();
        OwnedGI->InitializeStandalone(TEXT("ShieldReviewWorld"));
        World = OwnedGI->GetWorld();
    }

    auto CleanupGI = [&]()
    {
        if (OwnedGI)
        {
            UWorld* OwnedWorld = OwnedGI->GetWorld();
            if (OwnedWorld)
            {
                OwnedWorld->DestroyWorld(false);
                if (GEngine) GEngine->DestroyWorldContext(OwnedWorld);
            }
            OwnedGI->Shutdown();
            OwnedGI->RemoveFromRoot();
            OwnedGI = nullptr;
            FCommandLine::Set(*SavedCmdLine);
        }
    };

    UGameInstance* GI = World ? World->GetGameInstance() : nullptr;
    UColdSteelStatusModel* BaseModel = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr;
    UColdSteelEnhancementSystem* Enhance = GI ? GI->GetSubsystem<UColdSteelEnhancementSystem>() : nullptr;
    UGunsmithSystem* Gunsmith = GI ? GI->GetSubsystem<UGunsmithSystem>() : nullptr;
    if (!World || !GI || !BaseModel || !Enhance)
    {
        Record(TEXT("bootstrap"), false, TEXT("Missing World/GI/ColdSteelStatusModel/ColdSteelEnhancementSystem"));
        CleanupGI();
        return false;
    }

    // 1. Catalog & F6 Development Panel Registration
    const FString* CatalogJson = BaseModel->ItemDefinitions().Find(ColdSteelShield::WoodenBucklerId);
    Record(TEXT("catalog.definition_present"), CatalogJson != nullptr && !CatalogJson->IsEmpty(),
        CatalogJson ? TEXT("Found ue_wooden_buckler in items.json") : TEXT("Missing ue_wooden_buckler"));

    const FColdSteelCatalogEntry* CatalogEntry = BaseModel->ItemCatalog().FindByPredicate(
        [](const FColdSteelCatalogEntry& E) { return E.Definition == ColdSteelShield::WoodenBucklerId; });
    Record(TEXT("catalog.dev_panel_group"),
        CatalogEntry && CatalogEntry->Group == TEXT("武器") && CatalogEntry->Subgroup == TEXT("盾牌"),
        CatalogEntry ? FString::Printf(TEXT("Group=%s Subgroup=%s Name=%s"), *CatalogEntry->Group, *CatalogEntry->Subgroup, *CatalogEntry->Name)
                     : TEXT("Not found in ItemCatalog"));

    const FColdSteelItem Buckler = BaseModel->CreateItem(ColdSteelShield::WoodenBucklerId);

    // 1b. Backpack Icon SKILL Standard Compliance
    const FString IconRelPath = ColdSteelInventory::Text(Buckler, TEXT("ue_icon"));
    const FString IconDiskPath = FPaths::ProjectContentDir() / TEXT("ColdSteelData") / IconRelPath;
    const int64 IconBytes = IFileManager::Get().FileSize(*IconDiskPath);
    const double IconYaw = ColdSteelInventory::Number(Buckler, TEXT("ue_icon_yaw"), -90.0);
    auto* WeaponIcons = GI->GetSubsystem<UColdSteelWeaponIcons>();
    const bool bIconSupports = WeaponIcons && WeaponIcons->Supports(Buckler);
    Record(TEXT("icon.buckler_standard_and_png_ready"),
        IconRelPath == TEXT("Icons/ue_wooden_buckler.png") && bIconSupports && !FMath::IsNearlyEqual(IconYaw, -90.0, 1.0) && IconBytes > 1024,
        FString::Printf(TEXT("ue_icon=%s supports=%d yaw=%.1f diskBytes=%lld"),
            *IconRelPath, bIconSupports ? 1 : 0, IconYaw, IconBytes));
    Record(TEXT("item.identity_and_flags"),
        ColdSteelInventory::IsShield(Buckler)
        && !ColdSteelInventory::IsMeleeWeapon(Buckler)
        && !ColdSteelInventory::IsStaff(Buckler)
        && ColdSteelItemRarity::IsEquipment(Buckler)
        && Buckler.Magazine == 0 && Buckler.Reserve == 0
        && Buckler.StackMax == 1 && Buckler.Width == 2 && Buckler.Height == 2,
        FString::Printf(TEXT("IsShield=%d IsMelee=%d IsEquip=%d Mag=%d Size=%dx%d"),
            ColdSteelInventory::IsShield(Buckler) ? 1 : 0,
            ColdSteelInventory::IsMeleeWeapon(Buckler) ? 1 : 0,
            ColdSteelItemRarity::IsEquipment(Buckler) ? 1 : 0,
            Buckler.Magazine, Buckler.Width, Buckler.Height));

    const FString IconRel = ColdSteelInventory::Text(Buckler, TEXT("ue_icon"));
    const FString IconAbs = FPaths::ProjectContentDir() / TEXT("ColdSteelData") / IconRel;
    Record(TEXT("item.icon_png_exists"), !IconRel.IsEmpty() && FPaths::FileExists(IconAbs),
        FString::Printf(TEXT("ue_icon=%s exists=%d"), *IconRel, FPaths::FileExists(IconAbs) ? 1 : 0));

    // 1b. Imported UE5 Mesh & 6 Authored 1P Animations Asset Audit
    UStaticMesh* BucklerMesh = LoadObject<UStaticMesh>(nullptr, OffhandShieldAssets::BucklerMesh);
    const bool bHasGrip = BucklerMesh && BucklerMesh->FindSocket(TEXT("Grip")) != nullptr;
    const bool bHasBoss = BucklerMesh && BucklerMesh->FindSocket(TEXT("BossFront")) != nullptr;
    const FVector MeshSize = BucklerMesh ? BucklerMesh->GetBoundingBox().GetSize() : FVector::ZeroVector;
    const int32 MeshLods = BucklerMesh ? BucklerMesh->GetNumLODs() : 0;
    Record(TEXT("assets.sm_wooden_buckler"),
        BucklerMesh != nullptr && bHasGrip && bHasBoss && MeshLods >= 3
        && MeshSize.Y >= 48.f && MeshSize.Y <= 57.f && MeshSize.Z >= 48.f && MeshSize.Z <= 57.f,
        FString::Printf(TEXT("loaded=%d size=(%.1f,%.1f,%.1f)cm lods=%d sockets(Grip=%d,BossFront=%d)"),
            BucklerMesh ? 1 : 0, MeshSize.X, MeshSize.Y, MeshSize.Z, MeshLods, bHasGrip ? 1 : 0, bHasBoss ? 1 : 0));

    struct FAnimSpec { const TCHAR* Name; const TCHAR* Path; float ExpectedLen; };
    const FAnimSpec ShieldAnimSpecs[] = {
        { TEXT("Equip"), OffhandShieldAssets::EquipClip, OffhandShieldAssets::EquipSeconds },
        { TEXT("Idle"), OffhandShieldAssets::IdleClip, OffhandShieldAssets::IdleSeconds },
        { TEXT("AttackYield"), OffhandShieldAssets::AttackYieldClip, OffhandShieldAssets::YieldLengthSeconds },
        { TEXT("Guard"), OffhandShieldAssets::GuardClip, OffhandShieldAssets::GuardHoldStartSeconds + OffhandShieldAssets::GuardBreathSeconds },
        { TEXT("GuardHit"), OffhandShieldAssets::GuardHitClip, OffhandShieldAssets::GuardHitSeconds },
        { TEXT("GuardBreak"), OffhandShieldAssets::GuardBreakClip, OffhandShieldAssets::GuardBreakSeconds },
        { TEXT("Bash"), OffhandShieldAssets::BashClip, OffhandShieldAssets::BashLengthSeconds },
        { TEXT("Slam"), OffhandShieldAssets::SlamClip, ShieldSlam::LengthSeconds },
        { TEXT("Charge"), OffhandShieldAssets::ChargeClip, ShieldCharge::LengthSeconds },
    };
    bool bAllAnimsOk = true;
    FString AnimSummary;
    for (const auto& Spec : ShieldAnimSpecs)
    {
        UAnimSequence* Seq = LoadObject<UAnimSequence>(nullptr, Spec.Path);
        const float Len = Seq ? Seq->GetPlayLength() : -1.f;
        const bool bOk = Seq != nullptr && FMath::IsNearlyEqual(Len, Spec.ExpectedLen, 0.02f);
        if (!bOk) bAllAnimsOk = false;
        AnimSummary += FString::Printf(TEXT("%s=%.2fs(%s) "), Spec.Name, Len, bOk ? TEXT("ok") : TEXT("ERR"));
    }
    Record(TEXT("assets.animations_6_clips"), bAllAnimsOk, AnimSummary);

    // 2. Offhand-Only Slot Enforcement & 2H Weapon Lock/Displacement
    bool bAllSlotRulesValid = true;
    FString BadSlots;
    for (int32 Slot = 0; Slot < ColdSteelInventory::SlotNames().Num(); ++Slot)
    {
        const bool Expected = (Slot == 8 || Slot == 11);
        const bool Actual = ColdSteelInventory::CanEquip(Buckler, Slot);
        if (Actual != Expected)
        {
            bAllSlotRulesValid = false;
            BadSlots += FString::Printf(TEXT("slot%d(got=%d,exp=%d) "), Slot, Actual ? 1 : 0, Expected ? 1 : 0);
        }
    }
    Record(TEXT("equip.offhand_only_slots"), bAllSlotRulesValid,
        bAllSlotRulesValid ? TEXT("Only slots 8 and 11 accepted; main-hand 6/9 and all armor/accessory slots rejected")
                           : BadSlots);

    // Build an isolated profile for equipping / 2H displacement / active weapon set defense tests.
    FColdSteelProfile TestProfile;
    TestProfile.Level = 1;
    TestProfile.Attributes = { {TEXT("str"), 10}, {TEXT("dex"), 10}, {TEXT("intt"), 10}, {TEXT("con"), 10}, {TEXT("wis"), 10}, {TEXT("luck"), 10} };
    TestProfile.ActiveWeaponSlot = 6;
    UColdSteelStatusModel* Model = BaseModel->CreateEquipmentModel(TestProfile);
    const float BareDef = Model->Derived(TEXT("def"));
    const float BareMdef = Model->Derived(TEXT("mdef"));

    FColdSteelItem BagBuckler = Buckler;
    BagBuckler.Place = 0;
    BagBuckler.Cell = 0;
    FColdSteelItem BagSword = BaseModel->CreateItem(TEXT("ue_rune_sword"));
    BagSword.Place = 0;
    BagSword.Cell = 4;

    TestProfile.Items = { BagBuckler, BagSword };
    Model->AdoptNetMirror(TestProfile);

    // Move Buckler to main hand slot 6 -> must fail
    const FColdSteelProposal MainHandAttempt = ColdSteelInventory::Move(TestProfile.Items, BagBuckler.InstanceId, 1, 6);
    Record(TEXT("equip.reject_main_hand_move"), !MainHandAttempt.bValid, MainHandAttempt.Reason);

    // Move Buckler to offhand slot 8 -> must succeed
    const FColdSteelProposal OffhandAttempt = ColdSteelInventory::Move(TestProfile.Items, BagBuckler.InstanceId, 1, 8);
    Record(TEXT("equip.accept_offhand_move"), OffhandAttempt.bValid,
        OffhandAttempt.bValid ? TEXT("Equipped into slot 8") : OffhandAttempt.Reason);

    // Equip 2H greatsword into slot 6 while buckler is in slot 8 -> buckler displaced back to bag & slot 8 locked
    const FColdSteelProposal TwoHandDisplace = ColdSteelInventory::Move(OffhandAttempt.Items, BagSword.InstanceId, 1, 6);
    const bool bBucklerBackInBag = TwoHandDisplace.bValid && TwoHandDisplace.Items.ContainsByPredicate(
        [&](const FColdSteelItem& It) { return It.InstanceId == BagBuckler.InstanceId && It.Place == 0; });
    const bool bSlot8Locked = TwoHandDisplace.bValid && ColdSteelInventory::Locked(TwoHandDisplace.Items, 8);
    const FColdSteelProposal ReEquipWhileLocked = ColdSteelInventory::Move(TwoHandDisplace.Items, BagBuckler.InstanceId, 1, 8);
    Record(TEXT("equip.2h_displaces_and_locks_offhand"),
        bBucklerBackInBag && bSlot8Locked && !ReEquipWhileLocked.bValid,
        FString::Printf(TEXT("displaced=%d locked=%d reEquipRejected=%d"),
            bBucklerBackInBag ? 1 : 0, bSlot8Locked ? 1 : 0, !ReEquipWhileLocked.bValid ? 1 : 0));

    // 3. Active Weapon Set Physical & Magic Defense Activation (+0)
    TestProfile.Items = OffhandAttempt.Items;
    TestProfile.ActiveWeaponSlot = 6;
    Model->AdoptNetMirror(TestProfile);
    const float ActiveDef0 = Model->Derived(TEXT("def"));
    const float ActiveMdef0 = Model->Derived(TEXT("mdef"));
    const bool bActiveShieldFound = Model->ActiveShield() && Model->ActiveShield()->InstanceId == BagBuckler.InstanceId;
    Record(TEXT("defense.active_set_bonus_lv0"),
        bActiveShieldFound
        && FMath::IsNearlyEqual(ActiveDef0 - BareDef, 16.f, 0.01f)
        && FMath::IsNearlyEqual(ActiveMdef0 - BareMdef, 6.f, 0.01f)
        && (ActiveDef0 - BareDef) > (ActiveMdef0 - BareMdef),
        FString::Printf(TEXT("bare=(%.0f,%.0f) active=(%.0f,%.0f) delta=(+%.0f phys, +%.0f magic)"),
            BareDef, BareMdef, ActiveDef0, ActiveMdef0, ActiveDef0 - BareDef, ActiveMdef0 - BareMdef));

    // Switch to inactive weapon set 9 -> shield in slot 8 must NOT grant defense
    TestProfile.ActiveWeaponSlot = 9;
    Model->AdoptNetMirror(TestProfile);
    const float InactiveDef = Model->Derived(TEXT("def"));
    const float InactiveMdef = Model->Derived(TEXT("mdef"));
    Record(TEXT("defense.inactive_set_zero_bonus"),
        Model->ActiveShield() == nullptr
        && FMath::IsNearlyEqual(InactiveDef, BareDef, 0.01f)
        && FMath::IsNearlyEqual(InactiveMdef, BareMdef, 0.01f),
        FString::Printf(TEXT("inactive=(%.0f,%.0f) bare=(%.0f,%.0f)"), InactiveDef, InactiveMdef, BareDef, BareMdef));

    // 4. Enhancement Formula Verification (+0..+15 + Clamp + Legacy Armor Unchanged)
    Record(TEXT("enhance.supports_and_max_level"),
        Enhance->Supports(BagBuckler) && Enhance->MaxLevel(BagBuckler) == 15,
        FString::Printf(TEXT("Supports=%d MaxLevel=%d"), Enhance->Supports(BagBuckler) ? 1 : 0, Enhance->MaxLevel(BagBuckler)));

    const int32 ExpectedPhys[16] = { 16, 18, 20, 22, 25, 28, 31, 35, 39, 43, 47, 51, 56, 61, 66, 72 };
    const int32 ExpectedMag[16]  = {  6,  7,  8,  9, 10, 11, 12, 14, 15, 17, 18, 20, 21, 23, 25, 27 };
    bool bCurveExact = true;
    FString CurveMismatch;
    for (int32 L = 0; L <= 15; ++L)
    {
        FColdSteelItem Probe = Buckler;
        SetEnhanceLevel(Probe, L);
        const int32 GotPhys = FMath::RoundToInt(Enhance->Defense(Probe));
        const int32 GotMag = FMath::RoundToInt(Enhance->MagicDefense(Probe));
        if (GotPhys != ExpectedPhys[L] || GotMag != ExpectedMag[L])
        {
            bCurveExact = false;
            CurveMismatch += FString::Printf(TEXT("+%d(got=%d/%d,exp=%d/%d) "), L, GotPhys, GotMag, ExpectedPhys[L], ExpectedMag[L]);
        }
    }
    FColdSteelItem OverCap = Buckler;
    SetEnhanceLevel(OverCap, 25);
    const bool bClampExact = FMath::RoundToInt(Enhance->Defense(OverCap)) == 72 && FMath::RoundToInt(Enhance->MagicDefense(OverCap)) == 27;
    Record(TEXT("enhance.curve_0_to_15_and_clamp"), bCurveExact && bClampExact,
        bCurveExact && bClampExact ? TEXT("All 16 levels exact: +0=16/6, +5=28/11, +10=47/18, +15=72/27, +25 clamped to 72/27")
                                   : CurveMismatch);

    // Check legacy armor unchanged
    FColdSteelItem Chainmail = BaseModel->CreateItem(TEXT("ue_chainmail_shirt"));
    SetEnhanceLevel(Chainmail, 10);
    FColdSteelItem MageRobe = BaseModel->CreateItem(TEXT("ue_blue_mage_robe"));
    SetEnhanceLevel(MageRobe, 10);
    Record(TEXT("enhance.legacy_armor_unchanged"),
        Enhance->MaxLevel(Chainmail) == 10
        && FMath::RoundToInt(Enhance->Defense(Chainmail)) == 64
        && FMath::RoundToInt(Enhance->MagicDefense(Chainmail)) == 0
        && FMath::RoundToInt(Enhance->Defense(MageRobe)) == 81
        && FMath::RoundToInt(Enhance->MagicDefense(MageRobe)) == 63,
        FString::Printf(TEXT("chainmail+10=%.0f/%.0f mageRobe+10=%.0f/%.0f"),
            Enhance->Defense(Chainmail), Enhance->MagicDefense(Chainmail),
            Enhance->Defense(MageRobe), Enhance->MagicDefense(MageRobe)));

    // Verify Derived def/mdef at +15 equipped in active offhand
    FColdSteelItem Buckler15 = Buckler;
    SetEnhanceLevel(Buckler15, 15);
    Buckler15.Place = 1;
    Buckler15.Cell = 8;
    TestProfile.Items = { Buckler15 };
    TestProfile.ActiveWeaponSlot = 6;
    Model->AdoptNetMirror(TestProfile);
    Record(TEXT("defense.active_set_bonus_lv15"),
        FMath::IsNearlyEqual(Model->Derived(TEXT("def")) - BareDef, 72.f, 0.01f)
        && FMath::IsNearlyEqual(Model->Derived(TEXT("mdef")) - BareMdef, 27.f, 0.01f),
        FString::Printf(TEXT("lv15 delta=(+%.0f phys, +%.0f magic)"),
            Model->Derived(TEXT("def")) - BareDef, Model->Derived(TEXT("mdef")) - BareMdef));

    // 5. Guard & Parry Modifiers (-40% stamina, +30% parry window) in ColdSteelMelee::Evaluate & Live Authority Guard
    FColdSteelItem Kukri = BaseModel->CreateItem(TEXT("ue_kukri"));
    Kukri.Place = 1;
    Kukri.Cell = 6;
    // 5a: Single Kukri (no shield)
    TestProfile.Items = { Kukri };
    TestProfile.ActiveWeaponSlot = 6;
    Model->AdoptNetMirror(TestProfile);
    const FMeleeWeaponStats SingleKukri = ColdSteelMelee::Evaluate(Kukri, Model);
    Record(TEXT("guard.baseline_single_kukri"),
        FMath::IsNearlyEqual(SingleKukri.BlockReduction, 0.25, 0.001)
        && FMath::IsNearlyEqual(SingleKukri.BlockStamina, 30.0, 0.01)
        && FMath::IsNearlyEqual(SingleKukri.ParrySeconds, 0.175, 0.001),
        FString::Printf(TEXT("DR=%.2f Stamina=%.2f Parry=%.4fs"), SingleKukri.BlockReduction, SingleKukri.BlockStamina, SingleKukri.ParrySeconds));

    // 5b: Kukri + Wooden Buckler
    FColdSteelItem OffShield = Buckler;
    OffShield.Place = 1;
    OffShield.Cell = 8;
    TestProfile.Items = { Kukri, OffShield };
    TestProfile.ActiveWeaponSlot = 6;
    Model->AdoptNetMirror(TestProfile);
    const FMeleeWeaponStats ShieldKukri = ColdSteelMelee::Evaluate(Kukri, Model);
    Record(TEXT("guard.kukri_plus_buckler_stats"),
        FMath::IsNearlyEqual(ShieldKukri.BlockReduction, 0.50, 0.001)
        && FMath::IsNearlyEqual(ShieldKukri.BlockStamina, 12.0, 0.01)
        && FMath::IsNearlyEqual(ShieldKukri.ParrySeconds, 0.455, 0.001),
        FString::Printf(TEXT("DR=%.2f Stamina=%.2f (-40%% vs 20) Parry=%.4fs (+30%% vs 0.35)"),
            ShieldKukri.BlockReduction, ShieldKukri.BlockStamina, ShieldKukri.ParrySeconds));

    // 5c: Live UMeleeGuardComponent authority ResolveGuardDamage verification
    FActorSpawnParameters SpawnParams;
    SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    AFPSGAMECharacter* Defender = World->SpawnActor<AFPSGAMECharacter>(FVector(0.f, 0.f, 200.f), FRotator::ZeroRotator, SpawnParams);
    AActor* Attacker = World->SpawnActor<AActor>(FVector(150.f, 0.f, 200.f), FRotator(0.f, 180.f, 0.f), SpawnParams);
    if (Attacker)
    {
        USceneComponent* Root = NewObject<USceneComponent>(Attacker, TEXT("AttackerRoot"));
        Attacker->SetRootComponent(Root);
        Attacker->AddInstanceComponent(Root);
        Root->RegisterComponent();
        Attacker->SetActorLocationAndRotation(FVector(150.f, 0.f, 200.f), FRotator(0.f, 180.f, 0.f));
    }
    APlayerController* ExistingPC = World->GetFirstPlayerController();
    APlayerController* TempPC = nullptr;
    APawn* PrevPawn = nullptr;
    if (!ExistingPC)
    {
        TempPC = World->SpawnActor<APlayerController>(FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
        if (TempPC)
        {
            TempPC->SetAsLocalPlayerController();
            TempPC->SetPlayerState(World->SpawnActor<AColdSteelPlayerState>(FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams));
        }
        ExistingPC = TempPC;
    }
    else
    {
        PrevPawn = ExistingPC->GetPawn();
    }
    bool bAuthChecked = false;
    if (Defender && Attacker && ExistingPC)
    {
        ExistingPC->Possess(Defender);
        ExistingPC->SetControlRotation(FRotator::ZeroRotator);
        if (!Defender->HasActorBegunPlay()) Defender->DispatchBeginPlay();
        if (!Attacker->HasActorBegunPlay()) Attacker->DispatchBeginPlay();
        auto* Guard = UMeleeGuardComponent::Find(Defender);
        auto* KukriComp = Defender->FindComponentByClass<UKukriWeaponComponent>();
        auto* ShieldComp = UOffhandShieldComponent::Find(Defender);
        const FColdSteelProfile SavedBase = BaseModel->Snapshot();
        FColdSteelProfile AuthProfile = SavedBase;
        AuthProfile.Items = { Kukri, OffShield };
        AuthProfile.ActiveWeaponSlot = 6;
        AuthProfile.ActiveProductionTool.Reset();
        AuthProfile.Stamina = 100.f;
        BaseModel->AdoptNetMirror(AuthProfile);
        BaseModel->AttachPawn(Defender);
        if (ShieldComp)
        {
            ShieldComp->RefreshEquipment(BaseModel);
            const bool bEnteredEquip = ShieldComp->IsEquipped()
                && ShieldComp->OwnsLeftHand()
                && ShieldComp->CurrentClipName() == OffhandShieldAssets::ClipEquip;
            for (int32 Step = 0; Step < 20; ++Step)
                ShieldComp->TickComponent(0.05f, LEVELTICK_All, nullptr);
            const bool bSettledIdle = ShieldComp->CurrentClipName() == OffhandShieldAssets::ClipIdle
                && !ShieldComp->IsEquipping();
            Record(TEXT("offhand.equip_to_idle_flow"), bEnteredEquip && bSettledIdle,
                FString::Printf(TEXT("enteredEquip=%d settledIdle=%d clip=%s"),
                    bEnteredEquip ? 1 : 0, bSettledIdle ? 1 : 0, *ShieldComp->CurrentClipName().ToString()));
        }
        if (KukriComp)
        {
            for (int32 Step = 0; Step < 30; ++Step)
                KukriComp->TickComponent(0.1f, LEVELTICK_All, nullptr);
            // Verify main-hand Kukri swing triggers AttackYield on paired offhand shield, then recovers cleanly to Idle.
            if (ShieldComp)
            {
                KukriComp->BeginPrimaryAttack();
                bool bSawYield = false;
                for (int32 Step = 0; Step < 8; ++Step)
                {
                    KukriComp->TickComponent(0.03f, LEVELTICK_All, nullptr);
                    ShieldComp->TickComponent(0.03f, LEVELTICK_All, nullptr);
                    if (ShieldComp->IsAttackYielding() && ShieldComp->CurrentClipName() == OffhandShieldAssets::ClipAttackYield)
                        bSawYield = true;
                }
                for (int32 Step = 0; Step < 40; ++Step)
                {
                    KukriComp->TickComponent(0.04f, LEVELTICK_All, nullptr);
                    ShieldComp->TickComponent(0.04f, LEVELTICK_All, nullptr);
                }
                const bool bRecoveredIdle = !ShieldComp->IsAttackYielding()
                    && ShieldComp->CurrentClipName() == OffhandShieldAssets::ClipIdle;
                Record(TEXT("offhand.attack_yield_and_recovery"), bSawYield && bRecoveredIdle,
                    FString::Printf(TEXT("sawYield=%d recoveredIdle=%d clip=%s"),
                        bSawYield ? 1 : 0, bRecoveredIdle ? 1 : 0, *ShieldComp->CurrentClipName().ToString()));
            }
        }
        if (Guard)
        {
            Guard->RefreshEquipment(BaseModel);
            const float ShieldMasteryCdr = BaseModel->MasteryEffect(TEXT("shieldMastery")).CooldownReduction;
            const float ExpectedStamMul = 0.60f * FMath::Max(0.20f, 1.f - ShieldMasteryCdr);
            const float ExpectedParryMul = 1.30f * (1.f + ShieldMasteryCdr);
            const float ExpectedBlockStam = 20.f * ExpectedStamMul;
            const bool bHostOk = Guard->Host() == EMeleeGuardHost::KukriShield
                && Guard->HasShieldGuard()
                && Guard->IsShieldGuard()
                && FMath::IsNearlyEqual(Guard->StatScale(), 1.f, 0.001f)
                && FMath::IsNearlyEqual(Guard->BlockStaminaMultiplier(), ExpectedStamMul, 0.002f)
                && FMath::IsNearlyEqual(Guard->ParryWindowMultiplier(), ExpectedParryMul, 0.002f);
            Record(TEXT("guard.authority_host_and_multipliers"), bHostOk,
                FString::Printf(TEXT("Host=%d Scale=%.2f StamMul=%.4f(exp %.4f) ParryMul=%.4f(exp %.4f)"),
                    int32(Guard->Host()), Guard->StatScale(), Guard->BlockStaminaMultiplier(), ExpectedStamMul,
                    Guard->ParryWindowMultiplier(), ExpectedParryMul));

            // Raise guard through the real local-authority path (Kukri + Wooden Buckler -> drives UOffhandShieldComponent!).
            Guard->ForceAuditNetworkLoweredAt(World->GetTimeSeconds() - 10.0);
            Guard->BeginGuard();
            if (ShieldComp)
            {
                for (int32 Step = 0; Step < 8; ++Step)
                    ShieldComp->TickComponent(0.04f, LEVELTICK_All, nullptr);
            }
            const bool bRaised = Guard->IsGuarding();
            const bool bShieldPlayingGuard = ShieldComp && ShieldComp->CurrentClipName() == OffhandShieldAssets::ClipGuard;
            const double Now = World->GetTimeSeconds();
            // Case 1: t = 0.42s (> 0.35s base parry window, <= 0.455s shield-boosted parry window) -> MUST PARRY!
            Guard->ForceAuditGuardStartedAt(Now - 0.42);
            const float StaminaBeforeParry = BaseModel->Stamina();
            const UDamageType* MeleeDmg = GetDefault<UEnemyMeleeDamage>();
            const float ParryRemDmg = Guard->ResolveGuardDamage(100.f, MeleeDmg, nullptr, Attacker);
            const bool bHitClipOnParry = ShieldComp && ShieldComp->CurrentClipName() == OffhandShieldAssets::ClipGuardHit;
            Record(TEXT("guard.authority_extended_parry_042s"),
                bRaised && bShieldPlayingGuard && bHitClipOnParry && FMath::IsNearlyZero(ParryRemDmg) && FMath::IsNearlyEqual(BaseModel->Stamina(), StaminaBeforeParry, 0.01f),
                FString::Printf(TEXT("raised=%d guardClip=%d hitClip=%d t=0.42s RemainingDmg=%.1f StaminaSpent=%.2f"),
                    bRaised ? 1 : 0, bShieldPlayingGuard ? 1 : 0, bHitClipOnParry ? 1 : 0, ParryRemDmg, StaminaBeforeParry - BaseModel->Stamina()));

            // Reset guard for normal block test at t = 0.50s (> parry window) -> MUST BLOCK with expected stamina!
            Guard->ClearGuard();
            Guard->BeginGuard();
            if (ShieldComp) ShieldComp->TickComponent(0.25f, LEVELTICK_All, nullptr);
            const bool bReRaised = Guard->IsGuarding();
            Guard->ForceAuditGuardStartedAt(Now - 0.55);
            const float StaminaBeforeBlock = BaseModel->Stamina();
            const float BlockRemDmg = Guard->ResolveGuardDamage(100.f, MeleeDmg, nullptr, Attacker);
            const float BlockStaminaSpent = StaminaBeforeBlock - BaseModel->Stamina();
            Record(TEXT("guard.authority_block_stamina_minus_40pct"),
                bReRaised && FMath::IsNearlyEqual(BlockRemDmg, 50.f, 0.1f) && FMath::IsNearlyEqual(BlockStaminaSpent, ExpectedBlockStam, 0.08f),
                FString::Printf(TEXT("raised=%d t=0.55s RemainingDmg=%.1f (exp 50) StaminaSpent=%.2f (exp %.2f)"),
                    bReRaised ? 1 : 0, BlockRemDmg, BlockStaminaSpent, ExpectedBlockStam));

            // GuardBreak test: low stamina (< 12) triggers GuardBreak clip on OffhandShield!
            Guard->ClearGuard();
            Guard->PresentGuardBreak();
            const bool bBreakClip = Guard->IsGuardBreakActive()
                && ShieldComp && ShieldComp->CurrentClipName() == OffhandShieldAssets::ClipGuardBreak;
            Record(TEXT("offhand.guard_break_presentation"), bBreakClip,
                FString::Printf(TEXT("breakActive=%d clip=%s"),
                    Guard->IsGuardBreakActive() ? 1 : 0,
                    ShieldComp ? *ShieldComp->CurrentClipName().ToString() : TEXT("None")));
            Guard->ClearGuard();

            // Lone Offhand Shield (empty main hand): EMeleeGuardHost::Shield with -40% stamina & +30% parry!
            FColdSteelProfile LoneProfile = AuthProfile;
            LoneProfile.Items = { OffShield };
            LoneProfile.Stamina = 100.f;
            BaseModel->AdoptNetMirror(LoneProfile);
            if (ShieldComp)
            {
                ShieldComp->RefreshEquipment(BaseModel);
                for (int32 Step = 0; Step < 20; ++Step)
                    ShieldComp->TickComponent(0.05f, LEVELTICK_All, nullptr);
            }
            Guard->RefreshEquipment(BaseModel);
            Guard->ForceAuditNetworkLoweredAt(World->GetTimeSeconds() - 10.0);
            Guard->BeginGuard();
            const bool bLoneHost = Guard->Host() == EMeleeGuardHost::Shield && Guard->IsShieldGuard() && Guard->IsGuarding();
            Guard->ForceAuditGuardStartedAt(World->GetTimeSeconds() - 0.55);
            const float LoneStamBefore = BaseModel->Stamina();
            const float LoneRemDmg = Guard->ResolveGuardDamage(100.f, MeleeDmg, nullptr, Attacker);
            const float LoneStamSpent = LoneStamBefore - BaseModel->Stamina();
            Record(TEXT("guard.lone_offhand_shield_authority"),
                bLoneHost && FMath::IsNearlyEqual(LoneRemDmg, 50.f, 0.1f) && FMath::IsNearlyEqual(LoneStamSpent, ExpectedBlockStam, 0.08f),
                FString::Printf(TEXT("Host=%d raised=%d remDmg=%.1f stamSpent=%.2f(exp %.2f)"),
                    int32(Guard->Host()), bLoneHost ? 1 : 0, LoneRemDmg, LoneStamSpent, ExpectedBlockStam));
            Guard->ClearGuard();

            // Staff + Wooden Buckler -> EMeleeGuardHost::Shield; Pistol + Wooden Buckler -> None (pistol keeps RMB ADS)
            FColdSteelItem StaffItem = BaseModel->CreateItem(TEXT("ue_apprentice_staff"));
            StaffItem.Place = 1; StaffItem.Cell = 6;
            FColdSteelProfile StaffProfile = AuthProfile;
            StaffProfile.Items = { StaffItem, OffShield };
            BaseModel->AdoptNetMirror(StaffProfile);
            Guard->RefreshEquipment(BaseModel);
            const bool bStaffShieldHost = Guard->Host() == EMeleeGuardHost::Shield && Guard->HasShieldGuard();

            FColdSteelItem PistolItem = BaseModel->CreateItem(TEXT("ue_m1911"));
            PistolItem.Place = 1; PistolItem.Cell = 6;
            FColdSteelProfile PistolProfile = AuthProfile;
            PistolProfile.Items = { PistolItem, OffShield };
            BaseModel->AdoptNetMirror(PistolProfile);
            if (ShieldComp) ShieldComp->RefreshEquipment(BaseModel);
            Guard->RefreshEquipment(BaseModel);
            const bool bPistolShieldKeepsADS = Guard->Host() == EMeleeGuardHost::None && ShieldComp && ShieldComp->IsEquipped();
            Record(TEXT("guard.multi_weapon_pairings"), bStaffShieldHost && bPistolShieldKeepsADS,
                FString::Printf(TEXT("staffPlusShieldHost=%d pistolPlusShieldGuardNoneAndEquipped=%d"),
                    bStaffShieldHost ? 1 : 0, bPistolShieldKeepsADS ? 1 : 0));

            // 5a-extra. Forward Shield Bash Quick Combat (Kukri+Shield & Lone Shield)
            if (ShieldComp)
            {
                auto* Quick = Defender->FindComponentByClass<UFPSQuickCombatComponent>();
                // Ensure quickCombat skill is learned and stamina full on test profile
                FColdSteelProfile BashProfile = AuthProfile;
                BashProfile.Items = { Kukri, OffShield };
                BashProfile.ActiveWeaponSlot = 6;
                BashProfile.Stamina = 100.f;
                if (!BashProfile.LearnedSkills.Contains(TEXT("quickCombat")))
                    BashProfile.LearnedSkills.Add(TEXT("quickCombat"));
                BaseModel->AdoptNetMirror(BashProfile);
                ShieldComp->RefreshEquipment(BaseModel);
                for (int32 Step = 0; Step < 20; ++Step) ShieldComp->TickComponent(0.05f, LEVELTICK_All, nullptr);
                const bool bKukriBashStarted = ShieldComp->BeginQuickCombat();
                const bool bKukriBashStyle = Quick && Quick->GetStyle() == EQuickCombatStyle::ShieldBash && ShieldComp->IsQuickCombatActive()
                    && ShieldComp->CurrentClipName() == OffhandShieldAssets::ClipBash;
                FVector ProbePos = FVector::ZeroVector;
                const bool bProbeOk = ShieldComp->GetQuickCombatStrikeProbe(ProbePos) && !ProbePos.IsNearlyZero();
                for (int32 Step = 0; Step < 25; ++Step)
                {
                    ShieldComp->AdvanceActionBeforeCamera(0.04f);
                    ShieldComp->TickComponent(0.04f, LEVELTICK_All, nullptr);
                }
                const bool bKukriBashDone = !ShieldComp->IsQuickCombatActive() && ShieldComp->CurrentClipName() == OffhandShieldAssets::ClipIdle;

                // Lone Offhand Shield (empty main hand) must also trigger forward Shield Bash!
                FColdSteelProfile LoneBashProfile = BashProfile;
                LoneBashProfile.Items = { OffShield };
                BaseModel->AdoptNetMirror(LoneBashProfile);
                ShieldComp->RefreshEquipment(BaseModel);
                for (int32 Step = 0; Step < 20; ++Step) ShieldComp->TickComponent(0.05f, LEVELTICK_All, nullptr);
                const bool bLoneBashStarted = Defender->CanStartQuickCombatPriority() && ShieldComp->BeginQuickCombat();
                const bool bLoneBashActive = ShieldComp->IsQuickCombatActive() && Quick && Quick->GetStyle() == EQuickCombatStyle::ShieldBash;
                if (Quick) Quick->Cancel();
                for (int32 Step = 0; Step < 4; ++Step) ShieldComp->TickComponent(0.05f, LEVELTICK_All, nullptr);

                Record(TEXT("offhand.shield_bash_quick_combat"),
                    bKukriBashStarted && bKukriBashStyle && bProbeOk && bKukriBashDone && bLoneBashStarted && bLoneBashActive,
                    FString::Printf(TEXT("kukriStart=%d style=%d probe=%d done=%d loneStart=%d loneActive=%d"),
                        bKukriBashStarted ? 1 : 0, bKukriBashStyle ? 1 : 0, bProbeOk ? 1 : 0,
                        bKukriBashDone ? 1 : 0, bLoneBashStarted ? 1 : 0, bLoneBashActive ? 1 : 0));

                // 5a-yield. Main-hand ShieldBash clearance across Kukri/Staff/Pistol/Spellbook/Unarmed + smooth cancel-return
                BaseModel->AdoptNetMirror(BashProfile);
                Defender->ApplyColdSteelProfile(BaseModel);
                ShieldComp->RefreshEquipment(BaseModel);
                if (KukriComp) KukriComp->RefreshEquipment(BaseModel);
                for (int32 Step = 0; Step < 25; ++Step)
                {
                    ShieldComp->AdvanceActionBeforeCamera(0.05f);
                    ShieldComp->TickComponent(0.05f, LEVELTICK_All, nullptr);
                    if (KukriComp) KukriComp->TickComponent(0.05f, LEVELTICK_All, nullptr);
                }
                const bool bRestZero = !ShieldComp->HasMainHandBashClearance();
                const bool bClearBashStart = ShieldComp->BeginQuickCombat();
                // Advance to punch peak (~0.20 s, Progress ~0.35)
                for (int32 Step = 0; Step < 5; ++Step)
                {
                    ShieldComp->AdvanceActionBeforeCamera(0.04f);
                    ShieldComp->TickComponent(0.04f, LEVELTICK_All, nullptr);
                }
                if (KukriComp) KukriComp->TickComponent(0.04f, LEVELTICK_All, nullptr);
                FTransform KukriClearT = FTransform::Identity;
                const bool bKukriClear = ShieldComp->EvaluateKukriBashClearance(KukriClearT);
                const float KukriPeakShiftY = float(KukriClearT.TransformPosition(FVector(28., 20., -20.)).Y - 20.);
                FVector StaffOff = FVector::ZeroVector; FQuat StaffRot = FQuat::Identity;
                const bool bStaffClear = ShieldComp->GetStaffBashClearance(StaffOff, StaffRot) && StaffOff.Y >= 20.f;
                FVector PistolLoc(22., 10., -11.); FQuat PistolRot = FQuat::Identity;
                const bool bPistolClear = ShieldComp->EvaluatePistolBashClearance(0.f, PistolLoc, PistolRot) && (PistolLoc.Y - 10.) >= 24.;
                FVector BookOff = FVector::ZeroVector, BookPivot = FVector::ZeroVector; FQuat BookRot = FQuat::Identity;
                const bool bBookClear = ShieldComp->GetSpellbookBashClearance(BookOff, BookRot, BookPivot) && BookOff.Y >= 20.f;
                FVector FistOff = FVector::ZeroVector, FistPivot = FVector::ZeroVector; FQuat FistRot = FQuat::Identity;
                const bool bFistClear = ShieldComp->GetUnarmedBashClearance(FistOff, FistRot, FistPivot) && FistOff.Y >= 17.f;
                const USceneComponent* KukriJump = (KukriComp && KukriComp->ArmsMesh()) ? KukriComp->ArmsMesh()->GetAttachParent() : nullptr;
                const float LiveJumpShiftY = KukriJump ? float(KukriJump->GetRelativeTransform().TransformPosition(FVector(28., 20., -20.)).Y - 20.) : 0.f;

                // Test mid-bash cancel: zero 1-frame pop + smooth monotonic quintic return to zero.
                if (Quick) Quick->Cancel();
                FTransform InstantCancelT = FTransform::Identity;
                ShieldComp->EvaluateKukriBashClearance(InstantCancelT);
                const float InstantCancelY = float(InstantCancelT.TransformPosition(FVector(28., 20., -20.)).Y - 20.);
                ShieldComp->AdvanceActionBeforeCamera(0.01f); // transitions into BashReturnAge = 0
                ShieldComp->AdvanceActionBeforeCamera(0.02f);
                FTransform EarlyRetT = FTransform::Identity;
                ShieldComp->EvaluateKukriBashClearance(EarlyRetT);
                const float EarlyRetY = float(EarlyRetT.TransformPosition(FVector(28., 20., -20.)).Y - 20.);
                ShieldComp->AdvanceActionBeforeCamera(0.06f);
                FTransform MidRetT = FTransform::Identity;
                ShieldComp->EvaluateKukriBashClearance(MidRetT);
                const float MidRetY = float(MidRetT.TransformPosition(FVector(28., 20., -20.)).Y - 20.);
                ShieldComp->AdvanceActionBeforeCamera(0.12f);
                if (KukriComp) KukriComp->TickComponent(0.04f, LEVELTICK_All, nullptr);
                const bool bCancelSettled = !ShieldComp->HasMainHandBashClearance();
                const float SettledJumpY = KukriJump ? float(KukriJump->GetRelativeTransform().TransformPosition(FVector(28., 20., -20.)).Y - 20.) : 0.f;

                const bool bAllClearOk = bRestZero && bClearBashStart && bKukriClear && KukriPeakShiftY >= 24.f
                    && bStaffClear && bPistolClear && bBookClear && bFistClear
                    && LiveJumpShiftY >= 18.f && InstantCancelY >= 20.f
                    && EarlyRetY >= 18.f && MidRetY < EarlyRetY && MidRetY > 1.f
                    && bCancelSettled && FMath::Abs(SettledJumpY) <= 0.5f;
                Record(TEXT("offhand.shield_bash_mainhand_clearance"), bAllClearOk,
                    FString::Printf(TEXT("rest=%d start=%d kukriY=%.1f staffY=%.1f pistolY=%.1f bookY=%.1f fistY=%.1f liveJumpY=%.1f cancel(inst=%.1f early=%.1f mid=%.1f settled=%d jumpY=%.2f)"),
                        bRestZero ? 1 : 0, bClearBashStart ? 1 : 0, KukriPeakShiftY, StaffOff.Y, float(PistolLoc.Y - 10.), BookOff.Y, FistOff.Y,
                        LiveJumpShiftY, InstantCancelY, EarlyRetY, MidRetY, bCancelSettled ? 1 : 0, SettledJumpY));

                // 5a-guard-clear. Main-hand Shield Guard clearance (Kukri/Staff/Torch/Unarmed zero clipping + smooth raise & lower)
                {
                    Guard->RefreshEquipment(BaseModel);
                    Guard->BeginGuard();
                    for (int32 Step = 0; Step < 10; ++Step)
                    {
                        ShieldComp->AdvanceActionBeforeCamera(0.025f);
                        ShieldComp->TickComponent(0.025f, LEVELTICK_All, nullptr);
                        if (KukriComp) KukriComp->TickComponent(0.025f, LEVELTICK_All, nullptr);
                    }
                    const bool bGuardClearFlag = ShieldComp->HasMainHandBashClearance();
                    FTransform GuardKukriT = FTransform::Identity;
                    const bool bGuardKukriOk = ShieldComp->EvaluateKukriBashClearance(GuardKukriT);
                    const float GuardKukriY = float(GuardKukriT.TransformPosition(FVector(28., 20., -20.)).Y - 20.);
                    FVector GuardStaffOff = FVector::ZeroVector; FQuat GuardStaffRot = FQuat::Identity;
                    const bool bGuardStaffOk = ShieldComp->GetStaffBashClearance(GuardStaffOff, GuardStaffRot) && GuardStaffOff.Y >= 15.f;
                    FVector GuardFistOff = FVector::ZeroVector, GuardFistPivot = FVector::ZeroVector; FQuat GuardFistRot = FQuat::Identity;
                    const bool bGuardFistOk = ShieldComp->GetUnarmedBashClearance(GuardFistOff, GuardFistRot, GuardFistPivot) && GuardFistOff.Y >= 13.f;
                    const float GuardLiveJumpY = KukriJump ? float(KukriJump->GetRelativeTransform().TransformPosition(FVector(28., 20., -20.)).Y - 20.) : 0.f;

                    // Release guard and verify smooth return to zero.
                    Guard->ReleaseGuard();
                    for (int32 Step = 0; Step < 20; ++Step)
                    {
                        ShieldComp->AdvanceActionBeforeCamera(0.025f);
                        ShieldComp->TickComponent(0.025f, LEVELTICK_All, nullptr);
                        if (KukriComp) KukriComp->TickComponent(0.025f, LEVELTICK_All, nullptr);
                    }
                    const bool bGuardSettled = !ShieldComp->HasMainHandBashClearance();
                    const float GuardEndJumpY = KukriJump ? float(KukriJump->GetRelativeTransform().TransformPosition(FVector(28., 20., -20.)).Y - 20.) : 0.f;
                    Record(TEXT("offhand.shield_guard_mainhand_clearance"),
                        bGuardClearFlag && bGuardKukriOk && GuardKukriY >= 18.f && GuardKukriY <= 23.f
                        && bGuardStaffOk && bGuardFistOk && GuardLiveJumpY >= 17.f
                        && bGuardSettled && FMath::Abs(GuardEndJumpY) <= 0.5f,
                        FString::Printf(TEXT("active=%d kukriY=%.1f staffY=%.1f fistY=%.1f liveJumpY=%.1f settled=%d endY=%.2f"),
                            bGuardClearFlag ? 1 : 0, GuardKukriY, GuardStaffOff.Y, GuardFistOff.Y,
                            GuardLiveJumpY, bGuardSettled ? 1 : 0, GuardEndJumpY));
                }
            }

            // 5b. Audio Routing (4-way):
            //   - Blade normal block  -> S_MeleeBlock_01/02
            //   - Shield normal block -> S_RuneSword_Parry (kept per user)
            //   - Blade parry         -> S_SwordParry
            //   - Wooden shield parry -> S_Shield_ParryTrigger_01..03 (AudioV2_Final Ref02 optimization)
            const USoundBase* ShieldBlockSfx = Guard->SelectGuardImpactSound(false, true);
            const USoundBase* BladeBlockSfx = Guard->SelectGuardImpactSound(false, false);
            const USoundBase* BladeParrySfx = Guard->SelectGuardImpactSound(true, false);
            const USoundBase* ShieldParrySfx = Guard->SelectGuardImpactSound(true, true);
            const bool bShieldBlockOk = ShieldBlockSfx && ShieldBlockSfx->GetPathName().Contains(TEXT("S_RuneSword_Parry"));
            const bool bBladeBlockOk = BladeBlockSfx && BladeBlockSfx->GetPathName().Contains(TEXT("S_MeleeBlock_"));
            const bool bBladeParryOk = BladeParrySfx && BladeParrySfx->GetPathName().Contains(TEXT("S_SwordParry"));
            const bool bShieldParryOk = ShieldParrySfx && ShieldParrySfx->GetPathName().Contains(TEXT("S_Shield_ParryTrigger_"));
            Record(TEXT("audio.four_way_guard_and_parry_routing"),
                bShieldBlockOk && bBladeBlockOk && bBladeParryOk && bShieldParryOk,
                FString::Printf(TEXT("bladeBlock=%s shieldBlock=%s bladeParry=%s shieldParry=%s"),
                    BladeBlockSfx ? *BladeBlockSfx->GetName() : TEXT("None"),
                    ShieldBlockSfx ? *ShieldBlockSfx->GetName() : TEXT("None"),
                    BladeParrySfx ? *BladeParrySfx->GetName() : TEXT("None"),
                    ShieldParrySfx ? *ShieldParrySfx->GetName() : TEXT("None")));

            // 5b2. UShieldAudioSubsystem full bank + attenuation/concurrency + no-repeat check
            if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
            {
                ShieldAudio->PreloadBank();
                int32 ResolvedCues = 0;
                const int32 TotalCues = static_cast<int32>(EShieldAudioCue::Count);
                for (int32 CueIdx = 0; CueIdx < TotalCues; ++CueIdx)
                {
                    if (ShieldAudio->ResolveCueSound(static_cast<EShieldAudioCue>(CueIdx), Defender))
                        ++ResolvedCues;
                }
                const USoundBase* ParryA = ShieldAudio->ResolveCueSound(EShieldAudioCue::ParryTrigger, Defender);
                const USoundBase* ParryB = ShieldAudio->ResolveCueSound(EShieldAudioCue::ParryTrigger, Defender);
                const bool bNoRepeatParry = ParryA && ParryB && ParryA != ParryB;
                const bool bAttOk = ShieldAudio->GetAttenuation() != nullptr;
                const bool bConOk = ShieldAudio->GetConcurrency() != nullptr;
                Record(TEXT("audio.shield_audio_subsystem_bank"),
                    ResolvedCues == TotalCues && bNoRepeatParry && bAttOk && bConOk,
                    FString::Printf(TEXT("cues=%d/%d noRepeatParry=%d att=%d con=%d"),
                        ResolvedCues, TotalCues, bNoRepeatParry ? 1 : 0, bAttOk ? 1 : 0, bConOk ? 1 : 0));
            }

            // 5c. Third-Person (F6) Shield Visibility, Guard Availability, Strap Mount & 7-State Kinematics
            FColdSteelProfile TpProfile = AuthProfile;
            TpProfile.Items = { Kukri, OffShield };
            TpProfile.ActiveWeaponSlot = 6;
            TpProfile.Stamina = 100.f;
            BaseModel->AdoptNetMirror(TpProfile);
            Defender->ApplyColdSteelProfile(BaseModel);
            if (ShieldComp) ShieldComp->RefreshEquipment(BaseModel);
            Guard->RefreshEquipment(BaseModel);

            auto* Body = Defender->FindComponentByClass<UFPSPlayerBodyComponent>();
            auto* Tuning = GI->GetSubsystem<UDevelopmentTuningSubsystem>();
            const bool bCanEditTp = Tuning && Tuning->CanEdit(ExistingPC);
            const bool bSetTp = Tuning && Tuning->SetEnabled(EDevelopmentTuningOption::ThirdPersonView, true, ExistingPC);
            const bool bTpEnabled = Body && bSetTp && Body->IsThirdPersonViewEnabled();
            if (Body)
            {
                Body->RefreshViewMode();
                Body->RefreshEquipment();
                for (int32 Step = 0; Step < 25; ++Step)
                {
                    if (ShieldComp) ShieldComp->TickComponent(0.03f, LEVELTICK_All, nullptr);
                    Body->TickComponent(0.03f, LEVELTICK_All, nullptr);
                }
            }
            UStaticMeshComponent* WorldShield = nullptr;
            TInlineComponentArray<UStaticMeshComponent*> AllStatic(Defender);
            for (auto* Comp : AllStatic)
                if (Comp && Comp->ComponentHasTag(TEXT("OffhandShield"))) { WorldShield = Comp; break; }

            auto* BodyMesh = Body ? Body->GetBodyMesh() : nullptr;
            auto* BodyAnim = BodyMesh ? Cast<UFPSPlayerBodyAnimInstance>(BodyMesh->GetAnimInstance()) : nullptr;
            const bool bWorldShieldVisible = WorldShield && WorldShield->GetStaticMesh()
                && WorldShield->GetAttachParent() == BodyMesh
                && WorldShield->GetAttachSocketName() == TEXT("hand_l")
                && WorldShield->IsVisible() && !WorldShield->bHiddenInGame && !WorldShield->bOwnerNoSee;
            const bool bFpHiddenInTp = ShieldComp && ShieldComp->StaticShieldMesh() && !ShieldComp->StaticShieldMesh()->IsVisible();
            const bool bGuardWorksInTp = ShieldComp && ShieldComp->CanOperateLeftHand() && ShieldComp->CanStartGuard();
            const bool bFistAndFlag = BodyAnim && BodyAnim->bShieldEquipment && (BodyAnim->EquipmentGripHands & 2) != 0;
            Record(TEXT("third_person.shield_visible_and_f6_guard_ready"),
                bTpEnabled && bWorldShieldVisible && bFpHiddenInTp && bGuardWorksInTp && bFistAndFlag,
                FString::Printf(TEXT("canEdit=%d setTp=%d tp=%d worldVis=%d fpHidden=%d f6Guard=%d flag=%d gripMask=%u mesh=%s"),
                    bCanEditTp ? 1 : 0, bSetTp ? 1 : 0, bTpEnabled ? 1 : 0, bWorldShieldVisible ? 1 : 0, bFpHiddenInTp ? 1 : 0,
                    bGuardWorksInTp ? 1 : 0, (BodyAnim && BodyAnim->bShieldEquipment) ? 1 : 0,
                    BodyAnim ? BodyAnim->EquipmentGripHands : 0u,
                    (WorldShield && WorldShield->GetStaticMesh()) ? *WorldShield->GetStaticMesh()->GetName() : TEXT("None")));

            // Evaluate 6 body-native 3P shield states on the real body anim graph (Carry, Equip, Yield, Guard, GuardHit, GuardBreak)
            bool bPoseMetricsOk = false;
            FString PoseReport;
            if (Body && BodyMesh && BodyAnim && WorldShield)
            {
                struct FPoseSample
                {
                    const TCHAR* Name;
                    uint8 Mode;
                    float Progress;
                    FVector ShieldCenter;
                    FVector FrontNormal;
                    float StrapErrCm = 999.f;
                    float TorsoDistCm = 0.f;
                };
                TArray<FPoseSample> Samples = {
                    { TEXT("Carry"),      0, 0.0f,  FVector::ZeroVector, FVector::ZeroVector, 999.f, 0.f },
                    { TEXT("Equip"),      1, 0.25f, FVector::ZeroVector, FVector::ZeroVector, 999.f, 0.f },
                    { TEXT("Yield"),      2, 1.0f,  FVector::ZeroVector, FVector::ZeroVector, 999.f, 0.f },
                    { TEXT("Guard"),      3, 1.0f,  FVector::ZeroVector, FVector::ZeroVector, 999.f, 0.f },
                    { TEXT("GuardHit"),   4, 0.18f, FVector::ZeroVector, FVector::ZeroVector, 999.f, 0.f },
                    { TEXT("GuardBreak"), 5, 0.22f, FVector::ZeroVector, FVector::ZeroVector, 999.f, 0.f },
                    { TEXT("Bash"),       6, 0.22f, FVector::ZeroVector, FVector::ZeroVector, 999.f, 0.f },
                    { TEXT("SlamWindup"), 7, 0.145f, FVector::ZeroVector, FVector::ZeroVector, 999.f, 0.f },
                    { TEXT("SlamApex"),   7, 0.285f, FVector::ZeroVector, FVector::ZeroVector, 999.f, 0.f },
                    { TEXT("ChargeRush"), 8, 0.500f, FVector::ZeroVector, FVector::ZeroVector, 999.f, 0.f },
                };
                const FTransform BodyInv = BodyMesh->GetComponentTransform().Inverse();
                bool bAllStrapAligned = true;
                for (auto& S : Samples)
                {
                    FFPSBodyState TestState = Body->CurrentBodyState();
                    TestState.ShieldPose = S.Mode;
                    TestState.ShieldPoseProgress = S.Progress;
                    Body->SetAuthoritativeState(TestState);
                    BodyAnim->BodyState = TestState;
                    for (int32 Step = 0; Step < 20; ++Step)
                    {
                        BodyAnim->NativeUpdateAnimation(0.03f);
                        BodyMesh->TickAnimation(0.03f, false);
                        BodyMesh->RefreshBoneTransforms();
                        BodyMesh->UpdateComponentToWorld();
                        BodyMesh->UpdateChildTransforms();
                    }
                    const FTransform ShieldCS = WorldShield->GetComponentTransform() * BodyInv;
                    const FTransform ElbowCS = BodyMesh->GetSocketTransform(TEXT("lowerarm_l"), RTS_Component);
                    const FTransform WristCS = BodyMesh->GetSocketTransform(TEXT("hand_l"), RTS_Component);
                    const FTransform SpineCS = BodyMesh->GetSocketTransform(TEXT("spine_03"), RTS_Component);
                    const FVector ElbowInSh = ShieldCS.InverseTransformPosition(ElbowCS.GetLocation());
                    const FVector WristInSh = ShieldCS.InverseTransformPosition(WristCS.GetLocation());
                    const float ErrElbow = FVector2D(ElbowInSh.X - (-1.0), ElbowInSh.Z - (-3.0)).Size();
                    const float ErrWrist = FVector2D(WristInSh.X - (-1.0), WristInSh.Z - (-3.0)).Size();
                    S.StrapErrCm = FMath::Max(ErrElbow, ErrWrist);
                    S.ShieldCenter = ShieldCS.GetLocation();
                    S.FrontNormal = ShieldCS.GetUnitAxis(EAxis::X);
                    S.TorsoDistCm = FVector::Distance(S.ShieldCenter, SpineCS.GetLocation());
                    bAllStrapAligned &= (S.StrapErrCm <= 1.8f);
                    const float OffPerpDeg = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(S.FrontNormal.Y, -1.f, 1.f)));
                    PoseReport += FString::Printf(TEXT("%s[pos=(%.1f,%.1f,%.1f) n=(%.2f,%.2f,%.2f) off=%.1fd strapErr=%.2fcm torsoDist=%.1fcm] "),
                        S.Name, S.ShieldCenter.X, S.ShieldCenter.Y, S.ShieldCenter.Z,
                        S.FrontNormal.X, S.FrontNormal.Y, S.FrontNormal.Z, OffPerpDeg, S.StrapErrCm, S.TorsoDistCm);
                }
                const auto& CarryS = Samples[0];
                const auto& YieldS = Samples[2];
                const auto& GuardS = Samples[3];
                const auto& BreakS = Samples[5];
                const auto& BashS = Samples[6];
                const auto& SlamWindS = Samples[7];
                const auto& SlamApexS = Samples[8];
                const auto& ChargeRushS = Samples[9];
                // Body mesh space: +Y forward, +X left, +Z up.
                const bool bCarryNaturalSide = CarryS.ShieldCenter.X >= 14.f && CarryS.ShieldCenter.Y <= 30.f && CarryS.ShieldCenter.Z <= 120.f;
                const bool bGuardSquaresForward = GuardS.FrontNormal.Y >= 0.91f && GuardS.FrontNormal.Y > CarryS.FrontNormal.Y
                    && GuardS.ShieldCenter.X >= -18.f && GuardS.ShieldCenter.X <= 8.f && GuardS.ShieldCenter.Z <= 136.f;
                const bool bGuardRaisesHigher = GuardS.ShieldCenter.Z > CarryS.ShieldCenter.Z + 12.f;
                const bool bYieldOpensOuter = YieldS.ShieldCenter.X > CarryS.ShieldCenter.X + 4.f;
                const bool bBreakKnocksWide = BreakS.ShieldCenter.X > GuardS.ShieldCenter.X + 12.f;
                const bool bClearOfTorso = CarryS.TorsoDistCm >= 18.f && GuardS.TorsoDistCm >= 18.f && GuardS.ShieldCenter.Y >= 20.f;
                // Mode 6 Quick Shield Bash: drives forward along centerline with squared iron boss (no -42 cm rightward overshoot!).
                const bool bBashThrustsForward = BashS.ShieldCenter.Y >= GuardS.ShieldCenter.Y + 6.f
                    && BashS.ShieldCenter.X >= -24.f && BashS.ShieldCenter.X <= 12.f && BashS.FrontNormal.Y >= 0.80f;
                // Mode 7 Shield Slam: clean cross-chest gather (Y >= 16 cm, no chest clip) -> wide FRONT-LEFT sweep (Y >= 12 cm, never behind back!).
                const bool bSlamOutwardSweep = SlamWindS.ShieldCenter.Y >= 16.f && SlamWindS.ShieldCenter.Z <= 136.f
                    && SlamApexS.ShieldCenter.X > SlamWindS.ShieldCenter.X + 25.f
                    && SlamApexS.ShieldCenter.Y >= 12.f && SlamApexS.FrontNormal.Y >= -0.05f
                    && SlamApexS.StrapErrCm <= 1.5f;
                // Mode 8 Shield Charge: centered guard tuck close to Guard torso proximity with zero strap drift.
                const bool bChargeBracedForward = ChargeRushS.FrontNormal.Y >= 0.90f && ChargeRushS.ShieldCenter.Y >= 20.f
                    && ChargeRushS.ShieldCenter.X >= -20.f && ChargeRushS.ShieldCenter.X <= 10.f
                    && ChargeRushS.StrapErrCm <= 1.8f && ChargeRushS.TorsoDistCm <= GuardS.TorsoDistCm + 3.5f;
                bPoseMetricsOk = bAllStrapAligned && bCarryNaturalSide && bGuardSquaresForward && bGuardRaisesHigher
                    && bYieldOpensOuter && bBreakKnocksWide && bClearOfTorso && bBashThrustsForward
                    && bSlamOutwardSweep && bChargeBracedForward;
            }
            Record(TEXT("third_person.shield_6state_pose_kinematics"), bPoseMetricsOk, PoseReport);

            // 5c-charge-legs. Verify 3P Shield Charge lower-body stances (Prep crouch + Brake plant) AND real displacement-driven running legs during Rush!
            {
                bool bLegsOk = false;
                FString LegDetail;
                if (Body && BodyMesh && BodyAnim)
                {
                    if (auto* MoveComp = Cast<UFPSCharacterMovementComponent>(Defender->GetCharacterMovement()))
                        MoveComp->SetMovementMode(MOVE_Walking);
                    BodyAnim->bFalling = false;
                    auto EvalPose = [&](uint8 PoseMode, float Prog, float InSpeed, int32 Steps)
                    {
                        FFPSBodyState S = Body->CurrentBodyState();
                        S.ShieldPose = PoseMode;
                        S.ShieldPoseProgress = Prog;
                        Body->SetAuthoritativeState(S);
                        BodyAnim->BodyState = S;
                        BodyAnim->Speed = InSpeed;
                        BodyAnim->Direction = 0.f;
                        for (int32 I = 0; I < Steps; ++I)
                        {
                            BodyAnim->Clock += 0.025f;
                            BodyAnim->NativeUpdateAnimation(0.025f);
                            BodyMesh->TickAnimation(0.025f, false);
                            BodyMesh->RefreshBoneTransforms();
                        }
                    };
                    EvalPose(0, 0.f, 0.f, 16);
                    const float IdlePelvisZ = static_cast<float>(BodyMesh->GetSocketTransform(TEXT("pelvis"), RTS_Component).GetLocation().Z);

                    EvalPose(8, 0.19f, 0.f, 16);
                    const float PrepPelvisZ = static_cast<float>(BodyMesh->GetSocketTransform(TEXT("pelvis"), RTS_Component).GetLocation().Z);
                    const float PrepFootLY = static_cast<float>(BodyMesh->GetSocketTransform(TEXT("foot_l"), RTS_Component).GetLocation().Y);
                    const float PrepFootRY = static_cast<float>(BodyMesh->GetSocketTransform(TEXT("foot_r"), RTS_Component).GetLocation().Y);
                    const float PrepSplit = PrepFootLY - PrepFootRY;

                    // Simulate real swept capsule travel during active rush (Mode 8, P=0.45):
                    // Body->TickComponent MUST derive non-zero Speed from displacement & drive dynamic foot stride!
                    const FVector StartLoc = Defender->GetActorLocation();
                    const FVector Fwd = Defender->GetActorForwardVector().GetSafeNormal2D();
                    FFPSBodyState RushState = Body->CurrentBodyState();
                    RushState.ShieldPose = 8;
                    RushState.ShieldPoseProgress = 0.45f;
                    Body->SetAuthoritativeState(RushState);
                    float PeakDerivedSpeed = 0.f;
                    float MinFootLY = 9999.f, MaxFootLY = -9999.f;
                    float MinFootLZ = 9999.f, MaxFootLZ = -9999.f;
                    for (int32 Step = 1; Step <= 18; ++Step)
                    {
                        Defender->SetActorLocation(StartLoc + Fwd * (22.f * float(Step)), false, nullptr, ETeleportType::TeleportPhysics);
                        Body->TickComponent(0.025f, LEVELTICK_All, nullptr);
                        PeakDerivedSpeed = FMath::Max(PeakDerivedSpeed, BodyAnim->Speed);
                        BodyAnim->Clock += 0.025f;
                        BodyAnim->NativeUpdateAnimation(0.025f);
                        BodyMesh->TickAnimation(0.025f, false);
                        BodyMesh->RefreshBoneTransforms();
                        const FVector FL = BodyMesh->GetSocketTransform(TEXT("foot_l"), RTS_Component).GetLocation();
                        MinFootLY = FMath::Min(MinFootLY, static_cast<float>(FL.Y));
                        MaxFootLY = FMath::Max(MaxFootLY, static_cast<float>(FL.Y));
                        MinFootLZ = FMath::Min(MinFootLZ, static_cast<float>(FL.Z));
                        MaxFootLZ = FMath::Max(MaxFootLZ, static_cast<float>(FL.Z));
                    }
                    Defender->SetActorLocation(StartLoc, false, nullptr, ETeleportType::TeleportPhysics);
                    const float StrideSpanY = MaxFootLY - MinFootLY;
                    const float StrideLiftZ = MaxFootLZ - MinFootLZ;

                    EvalPose(8, 0.74f, 0.f, 16);
                    const float BrakeFootLY = static_cast<float>(BodyMesh->GetSocketTransform(TEXT("foot_l"), RTS_Component).GetLocation().Y);
                    const float BrakeFootRY = static_cast<float>(BodyMesh->GetSocketTransform(TEXT("foot_r"), RTS_Component).GetLocation().Y);
                    const float BrakeSplit = BrakeFootLY - BrakeFootRY;

                    EvalPose(0, 0.f, 0.f, 10);
                    bLegsOk = (PrepPelvisZ <= IdlePelvisZ - 3.5f)
                        && (PrepSplit >= 16.f)
                        && (PeakDerivedSpeed >= 500.f)
                        && (StrideSpanY >= 24.f)
                        && (StrideLiftZ >= 6.f)
                        && (BrakeSplit >= 18.f);
                    LegDetail = FString::Printf(TEXT("pelvisZ(idle=%.1f prep=%.1f) prepSplit=%.1fcm rushSpd=%.0fcm/s stride(Y=%.1fcm Z=%.1fcm) brakeSplit=%.1fcm"),
                        IdlePelvisZ, PrepPelvisZ, PrepSplit, PeakDerivedSpeed, StrideSpanY, StrideLiftZ, BrakeSplit);
                }
                Record(TEXT("third_person.shield_charge_legs_gait_and_stances"), bLegsOk, LegDetail);
            }

            // 5c-charge-tuck. Verify 1P Shield Charge V3 BodyLungeOffset stays compactly tucked near Guard (<= 2.5 cm forward)
            {
                float MaxForwardX = 0.f;
                for (int32 S = 0; S <= 60; ++S)
                {
                    const float T = (float(S) / 60.f) * ShieldCharge::LengthSeconds;
                    MaxForwardX = FMath::Max(MaxForwardX, float(ShieldCharge::BodyLungeOffset(T).X));
                }
                const float PeakX = float(ShieldCharge::BodyLungeOffset(ShieldCharge::RamPeakSeconds).X);
                const bool bCompactTuck = MaxForwardX <= 2.5f && PeakX >= 1.5f && PeakX <= 2.5f;
                Record(TEXT("skill.shield_charge_compact_guard_tuck"), bCompactTuck,
                    FString::Printf(TEXT("maxBodyLungeX=%.2fcm peakRamX=%.2fcm (gate<=2.5cm)"), MaxForwardX, PeakX));
            }

            // 5d. Live 1P Shield Slam execution + main-hand clearance + 3P Mode 7 state sync
            {
                FColdSteelProfile SlamProfile = AuthProfile;
                SlamProfile.Items = { Kukri, OffShield };
                SlamProfile.ActiveWeaponSlot = 6;
                SlamProfile.Stamina = 150.f;
                SlamProfile.ShieldSlamCooldown = SlamProfile.ShieldSlamCooldownDuration = 0.f;
                SlamProfile.SkillTreeVersion = 3;
                SlamProfile.LearnedSkills.AddUnique(TEXT("shieldMastery"));
                SlamProfile.LearnedSkills.AddUnique(TEXT("shieldSlam"));
                SlamProfile.Skills.FindOrAdd(TEXT("shieldMastery")).Level = 10;
                SlamProfile.Skills.FindOrAdd(TEXT("shieldSlam")).Level = 10;
                BaseModel->AdoptNetMirror(SlamProfile);
                if (ShieldComp)
                {
                    ShieldComp->RefreshEquipment(BaseModel);
                    for (int32 Step = 0; Step < 20; ++Step) ShieldComp->TickComponent(0.04f, LEVELTICK_All, nullptr);
                    const bool bStarted = ShieldComp->BeginShieldSlam();
                    const bool bClipOk = ShieldComp->IsShieldSlamActive() && ShieldComp->CurrentClipName() == OffhandShieldAssets::ClipSlam;
                    uint8 BodyMode = 0; float BodyProg = 0.f;
                    ShieldComp->AdvanceActionBeforeCamera(0.15f);
                    ShieldComp->TickComponent(0.02f, LEVELTICK_All, nullptr);
                    ShieldComp->SampleBodyShieldState(BodyMode, BodyProg);
                    const bool bClearance = ShieldComp->HasMainHandBashClearance();
                    FVector CamLoc; FRotator CamRot; float CamFOV = 0.f;
                    ShieldComp->GetShieldSlamCameraMotion(CamLoc, CamRot, CamFOV);
                    const bool bCameraActive = !CamLoc.IsNearlyZero() || !CamRot.IsNearlyZero();
                    const bool bCooldownStarted = BaseModel->ShieldSlamCooldown() > 0.f;
                    for (int32 Step = 0; Step < 30; ++Step)
                    {
                        ShieldComp->AdvanceActionBeforeCamera(0.03f);
                        ShieldComp->TickComponent(0.03f, LEVELTICK_All, nullptr);
                    }
                    const bool bFinishedClean = !ShieldComp->IsShieldSlamActive() && ShieldComp->CurrentClipName() == OffhandShieldAssets::ClipIdle;
                    Record(TEXT("skill.shield_slam_1p_exec_and_3p_mode7"),
                        bStarted && bClipOk && BodyMode == 7 && BodyProg > 0.2f && bClearance && bCameraActive && bCooldownStarted && bFinishedClean,
                        FString::Printf(TEXT("started=%d clip=%s mode=%d prog=%.2f clear=%d cam=%d cd=%.1fs endIdle=%d"),
                            bStarted ? 1 : 0, *ShieldComp->CurrentClipName().ToString(), int32(BodyMode), BodyProg,
                            bClearance ? 1 : 0, bCameraActive ? 1 : 0, BaseModel->ShieldSlamCooldown(), bFinishedClean ? 1 : 0));

                    // 5e. Live 1P Shield Charge execution + main-hand clearance + movement lock + 3P Mode 8 state sync
                    FColdSteelProfile ChargeProfile = SlamProfile;
                    ChargeProfile.Stamina = 150.f;
                    ChargeProfile.ShieldChargeCooldown = ChargeProfile.ShieldChargeCooldownDuration = 0.f;
                    ChargeProfile.LearnedSkills.AddUnique(TEXT("shieldCharge"));
                    ChargeProfile.Skills.FindOrAdd(TEXT("shieldCharge")).Level = 10;
                    BaseModel->AdoptNetMirror(ChargeProfile);
                    if (auto* MoveComp = Cast<UFPSCharacterMovementComponent>(Defender->GetCharacterMovement()))
                        MoveComp->SetMovementMode(MOVE_Walking);
                    const bool bChargeStarted = ShieldComp->BeginShieldCharge();
                    const bool bChargeClipOk = ShieldComp->IsShieldChargeActive() && ShieldComp->CurrentClipName() == OffhandShieldAssets::ClipCharge;
                    // Step through 0.20s guard-brace prep into mid-linear-acceleration rush (ChargeAge ~ 0.44s, Prog ~ 0.49).
                    for (int32 Step = 0; Step < 18; ++Step)
                    {
                        ShieldComp->AdvanceActionBeforeCamera(0.025f);
                        ShieldComp->TickComponent(0.025f, LEVELTICK_All, nullptr);
                    }
                    uint8 ChargeMode = 0; float ChargeProg = 0.f;
                    ShieldComp->SampleBodyShieldState(ChargeMode, ChargeProg);
                    const bool bChargeBrace = ShieldComp->IsShieldChargeBracing();
                    const bool bChargeMoveLock = ShieldComp->IsShieldChargeMovementLocked() && Defender->IsMeleeSkillMovementLocked();
                    const bool bChargeClear = ShieldComp->HasMainHandBashClearance();
                    FVector ChargeCamLoc; FRotator ChargeCamRot; float ChargeCamFOV = 0.f;
                    ShieldComp->GetShieldChargeCameraMotion(ChargeCamLoc, ChargeCamRot, ChargeCamFOV);
                    const bool bChargeCamOk = (!ChargeCamLoc.IsNearlyZero() || !ChargeCamRot.IsNearlyZero()) && ChargeCamFOV > 1.f;
                    const bool bChargeCdOk = BaseModel->ShieldChargeCooldown() > 0.f;
                    for (int32 Step = 0; Step < 40; ++Step)
                    {
                        ShieldComp->AdvanceActionBeforeCamera(0.03f);
                        ShieldComp->TickComponent(0.03f, LEVELTICK_All, nullptr);
                    }
                    const bool bChargeEndIdle = !ShieldComp->IsShieldChargeActive() && ShieldComp->CurrentClipName() == OffhandShieldAssets::ClipIdle;
                    Record(TEXT("skill.shield_charge_1p_exec_and_3p_mode8"),
                        bChargeStarted && bChargeClipOk && ChargeMode == 8 && ChargeProg > 0.25f
                        && bChargeBrace && bChargeMoveLock && bChargeClear && bChargeCamOk && bChargeCdOk && bChargeEndIdle,
                        FString::Printf(TEXT("started=%d clip=%s mode=%d prog=%.2f brace=%d lock=%d clear=%d fov=%.1f cd=%.1fs endIdle=%d"),
                            bChargeStarted ? 1 : 0, *ShieldComp->CurrentClipName().ToString(), int32(ChargeMode), ChargeProg,
                            bChargeBrace ? 1 : 0, bChargeMoveLock ? 1 : 0, bChargeClear ? 1 : 0, ChargeCamFOV,
                            BaseModel->ShieldChargeCooldown(), bChargeEndIdle ? 1 : 0));

                    // 5e-v4. Verify V4 guard-brace prep phase (0% slide across 0..0.20s), strict linear velocity acceleration
                    //        v(u)=0.12+1.76u across 0.20..0.62s, and level-scaled distance + sqrt duration scaling!
                    {
                        const float Prep0 = ShieldCharge::RushDistanceAlpha(0.10f);
                        const float PrepEnd = ShieldCharge::RushDistanceAlpha(ShieldCharge::BraceSeconds - 0.001f);
                        const float Span = ShieldCharge::RushEndSeconds - ShieldCharge::BraceSeconds;
                        const float A0 = ShieldCharge::RushDistanceAlpha(ShieldCharge::BraceSeconds);
                        const float A1 = ShieldCharge::RushDistanceAlpha(ShieldCharge::BraceSeconds + Span * 0.25f);
                        const float A2 = ShieldCharge::RushDistanceAlpha(ShieldCharge::BraceSeconds + Span * 0.50f);
                        const float A3 = ShieldCharge::RushDistanceAlpha(ShieldCharge::BraceSeconds + Span * 0.75f);
                        const float A4 = ShieldCharge::RushDistanceAlpha(ShieldCharge::RushEndSeconds);
                        const float D1 = A1 - A0, D2 = A2 - A1, D3 = A3 - A2, D4 = A4 - A3;
                        // Strictly linear acceleration => constant second difference: D2-D1 == D3-D2 == D4-D3 == 0.88 * 2 * (0.25)^2 = 0.11!
                        const bool bLinearAccelOk = FMath::IsNearlyZero(Prep0) && FMath::IsNearlyZero(PrepEnd)
                            && D1 > 0.f && D2 > D1 && D3 > D2 && D4 > D3
                            && FMath::IsNearlyEqual(D2 - D1, D3 - D2, 0.002f)
                            && FMath::IsNearlyEqual(D3 - D2, D4 - D3, 0.002f);
                        const FShieldChargeCast Lv1C = BaseModel->ShieldChargeStats(1, false);
                        const FShieldChargeCast Lv10C = BaseModel->ShieldChargeStats(10, false);
                        const FShieldChargeCast Lv20C = BaseModel->ShieldChargeStats(20, false);
                        const float Scale1 = ShieldCharge::RushDurationScale(Lv1C.ChargeDistanceCM);
                        const float Scale10 = ShieldCharge::RushDurationScale(Lv10C.ChargeDistanceCM);
                        const float Scale20 = ShieldCharge::RushDurationScale(Lv20C.ChargeDistanceCM);
                        const bool bLevelDistOk = Lv1C.ChargeDistanceCM < Lv10C.ChargeDistanceCM
                            && Lv10C.ChargeDistanceCM < Lv20C.ChargeDistanceCM
                            && Lv20C.ChargeDistanceCM >= Lv1C.ChargeDistanceCM * 2.2f
                            && Scale1 < Scale10 && Scale10 < Scale20;
                        Record(TEXT("skill.shield_charge_prep_phase_and_linear_accel"), bLinearAccelOk && bLevelDistOk,
                            FString::Printf(TEXT("prep=%.3f/%.3f qSteps=(%.3f,%.3f,%.3f,%.3f) d2=(%.3f,%.3f,%.3f) dist(Lv1=%.0f Lv10=%.0f Lv20=%.0f) durScale=(%.2f,%.2f,%.2f)"),
                                Prep0, PrepEnd, D1, D2, D3, D4, D2 - D1, D3 - D2, D4 - D3,
                                Lv1C.ChargeDistanceCM, Lv10C.ChargeDistanceCM, Lv20C.ChargeDistanceCM, Scale1, Scale10, Scale20));
                    }

                    // 5f. Live authority Shield Charge frontal mitigation (Lv1=35% -> Lv20=100% immunity, rear flank unmitigated) + axial head-on recoil check
                    {
                        if (!World->GetAuthGameMode()) World->SetGameMode(FURL());
                        const bool bWasInvincible = Tuning && UDevelopmentTuningSubsystem::IsPlayerOptionEnabled(Defender, EDevelopmentTuningOption::Invincible);
                        if (Tuning && bWasInvincible) Tuning->SetEnabled(EDevelopmentTuningOption::Invincible, false, ExistingPC);
                        Defender->SetCanBeDamaged(true);
                        auto* HealthComp = Defender->FindComponentByClass<UFPSCombatHealthComponent>();
                        FColdSteelProfile MitProfile = TestProfile;
                        MitProfile.Items = { Kukri, OffShield };
                        MitProfile.ActiveWeaponSlot = 6;
                        MitProfile.SkillTreeVersion = 3;
                        MitProfile.LearnedSkills = { TEXT("shieldMastery"), TEXT("shieldSlam"), TEXT("shieldCharge") };
                        MitProfile.Skills.FindOrAdd(TEXT("shieldMastery")).Level = 10;
                        MitProfile.Skills.FindOrAdd(TEXT("shieldSlam")).Level = 10;
                        auto ResetDefenderHealth = [&](int32 ChargeLv)
                        {
                            MitProfile.Skills.FindOrAdd(TEXT("shieldCharge")).Level = ChargeLv;
                            MitProfile.Health = 500.f;
                            MitProfile.Stamina = 150.f;
                            MitProfile.ShieldChargeCooldown = MitProfile.ShieldChargeCooldownDuration = 0.f;
                            BaseModel->AdoptNetMirror(MitProfile);
                            Defender->ApplyColdSteelProfile(BaseModel);
                            if (HealthComp) { HealthComp->MaxHealth = 500.f; HealthComp->Health = 500.f; }
                            if (auto* MoveComp = Cast<UFPSCharacterMovementComponent>(Defender->GetCharacterMovement()))
                                MoveComp->SetMovementMode(MOVE_Walking);
                        };
                        FDamageEvent MeleeEv(UEnemyMeleeDamage::StaticClass());
                        const FVector DefLoc = Defender->GetActorLocation();
                        const FVector FrontLoc = DefLoc + FVector(150.f, 0.f, 0.f);
                        const FVector RearLoc = DefLoc + FVector(-150.f, 0.f, 0.f);

                        // Baseline non-charging frontal hit
                        ResetDefenderHealth(1);
                        Attacker->SetActorLocation(FrontLoc);
                        const float BaseDmg = Defender->TakeDamage(100.f, MeleeEv, nullptr, Attacker);

                        // Lv 1 Shield Charge: frontal damage reduced by 35% (takes ~65% of BaseDmg)
                        ResetDefenderHealth(1);
                        const bool bLv1Start = ShieldComp->BeginShieldCharge();
                        const bool bLv1BraceFrame0 = ShieldComp->IsShieldChargeBracing();
                        const float Lv1FrontDmg = Defender->TakeDamage(100.f, MeleeEv, nullptr, Attacker);
                        ShieldComp->CancelShieldCharge();

                        // Lv 20 Shield Charge: frontal damage reduced by 100% (takes EXACT 0.0!), rear flank still takes full BaseDmg!
                        ResetDefenderHealth(20);
                        const bool bLv20Start = ShieldComp->BeginShieldCharge();
                        Attacker->SetActorLocation(FrontLoc);
                        const float Lv20FrontDmg = Defender->TakeDamage(100.f, MeleeEv, nullptr, Attacker);
                        Attacker->SetActorLocation(RearLoc);
                        const float Lv20RearDmg = Defender->TakeDamage(100.f, MeleeEv, nullptr, Attacker);
                        ShieldComp->CancelShieldCharge();
                        Attacker->SetActorLocation(FrontLoc);
                        if (Tuning && bWasInvincible) Tuning->SetEnabled(EDevelopmentTuningOption::Invincible, true, ExistingPC);

                        // Dedicated head-on axial recoil (post-hitstop settle must have X < 0 and Y == 0, zero sideways Slam bias!)
                        const FVector AxialSettle = ShieldCharge::RecoilOffset(0.18f, 1.2f, true, ShieldCharge::HitStopArrestSeconds);
                        const bool bAxialRecoilOk = AxialSettle.X < -2.f && FMath::IsNearlyZero(AxialSettle.Y, 0.01f);
                        const bool bLv1RatioOk = BaseDmg > 1.f && FMath::IsNearlyEqual(Lv1FrontDmg / BaseDmg, 0.65f, 0.05f);
                        const bool bLv20ImmuneOk = FMath::IsNearlyZero(Lv20FrontDmg, 0.001f) && Lv20RearDmg > BaseDmg * 0.85f;
                        Record(TEXT("skill.shield_charge_frontal_mitigation_lv1_and_lv20"),
                            bLv1Start && bLv1BraceFrame0 && bLv20Start && bLv1RatioOk && bLv20ImmuneOk && bAxialRecoilOk,
                            FString::Printf(TEXT("base=%.1f lv1Front=%.1f(%.0f%%) lv20Front=%.2f(immune) lv20Rear=%.1f frame0Brace=%d axialSettle=(%.2f,%.2f)"),
                                BaseDmg, Lv1FrontDmg, BaseDmg > 0.f ? (1.f - Lv1FrontDmg / BaseDmg) * 100.f : 0.f,
                                Lv20FrontDmg, Lv20RearDmg, bLv1BraceFrame0 ? 1 : 0, AxialSettle.X, AxialSettle.Y));

                        // 5g. Shield Charge Specialization Suite (8 nodes, dual-core exclusion, live mechanics & VFX)
                        {
                            // 5g-1: Tree schema, effective 26-point cost, 8 implemented nodes, 8 icons & status tiles
                            const ColdSteelSkillTree::FSpec* ChargeSpec = ColdSteelSkillTree::FindSpec(ShieldCharge::SkillId);
                            int32 ImplCount = 0;
                            int32 IconsOk = 0;
                            if (ChargeSpec)
                            {
                                for (const auto& N : ChargeSpec->Nodes)
                                {
                                    if (N.bImplemented) ++ImplCount;
                                    const FString IconFile = FPaths::ProjectContentDir() / TEXT("ColdSteelData") / N.Icon;
                                    if (!N.Icon.IsEmpty() && IFileManager::Get().FileSize(*IconFile) > 20000) ++IconsOk;
                                }
                            }
                            const bool bStatusTilesOk = UStatusEffectsComponent::HasType(TEXT("shieldChargeWard"))
                                && UStatusEffectsComponent::HasType(TEXT("shieldChargeMomentum"));
                            const bool bSchemaOk = ChargeSpec && ChargeSpec->Nodes.Num() == 8 && ChargeSpec->Rows.Num() == 3
                                && ChargeSpec->TotalCost() == 26 && ImplCount == 8 && IconsOk == 8 && bStatusTilesOk;
                            Record(TEXT("spec.shield_charge_tree_schema_and_icons"), bSchemaOk,
                                FString::Printf(TEXT("nodes=%d rows=%d totalCost=%d impl=%d icons=%d statusTiles=%d"),
                                    ChargeSpec ? ChargeSpec->Nodes.Num() : 0, ChargeSpec ? ChargeSpec->Rows.Num() : 0,
                                    ChargeSpec ? ChargeSpec->TotalCost() : 0, ImplCount, IconsOk, bStatusTilesOk ? 1 : 0));

                            // 5g-2: Dual-core mutual exclusion & stat deltas across all 8 nodes
                            FColdSteelProfile SpecProf = MitProfile;
                            SpecProf.Skills.FindOrAdd(TEXT("shieldCharge")).Level = 20;
                            auto& SCMap = SpecProf.SkillSpecs.FindOrAdd(ShieldCharge::SkillId).Ranks;
                            SCMap.Empty();
                            SCMap.Add(TEXT("heavyImpact"), 3);      // 3 pts
                            SCMap.Add(TEXT("armorShatter"), 3);     // 6 pts
                            SCMap.Add(TEXT("bulwarkMomentum"), 2);  // 2 pts
                            SCMap.Add(TEXT("galeRush"), 2);         // 2 pts
                            SCMap.Add(TEXT("breakthroughReflux"), 2); // 4 pts
                            SCMap.Add(TEXT("earthshatterCore"), 1); // 3 pts -> total 20 pts
                            FString ValidReason;
                            const bool bCoreAValid = ColdSteelSkillTree::Validate(SpecProf, ValidReason);
                            const bool bCoreBBlocked = !ColdSteelSkillTree::CanInvest(SpecProf, ShieldCharge::SkillId, TEXT("vanguardComboCore"));
                            const ColdSteelSkillTree::FSpecNode* CoreBNode = ChargeSpec ? ChargeSpec->Find(TEXT("vanguardComboCore")) : nullptr;
                            const FName ConflictId = CoreBNode ? ColdSteelSkillTree::ExclusiveConflict(SpecProf, ShieldCharge::SkillId, *CoreBNode) : NAME_None;
                            BaseModel->AdoptNetMirror(SpecProf);
                            const FShieldChargeCast Base20 = BaseModel->ShieldChargeStats(20, false);
                            const FShieldChargeCast CoreA20 = BaseModel->ShieldChargeStats(20, true);
                            // Also test Path 2 + Core B build (20 pts)
                            SCMap.Empty();
                            SCMap.Add(TEXT("heavyImpact"), 3);      // 3
                            SCMap.Add(TEXT("bulwarkMomentum"), 3);  // 3
                            SCMap.Add(TEXT("counterShock"), 2);     // 4
                            SCMap.Add(TEXT("galeRush"), 3);         // 3
                            SCMap.Add(TEXT("breakthroughReflux"), 2); // 4
                            SCMap.Add(TEXT("vanguardComboCore"), 1); // 3 -> 20 pts
                            const bool bCoreBValid = ColdSteelSkillTree::Validate(SpecProf, ValidReason);
                            BaseModel->AdoptNetMirror(SpecProf);
                            const FShieldChargeCast CoreB20 = BaseModel->ShieldChargeStats(20, true);
                            const FShieldChargeCast BaseLv1 = BaseModel->ShieldChargeStats(1, false);
                            const FShieldChargeCast CoreBLv1 = BaseModel->ShieldChargeStats(1, true);
                            const bool bStatsOk = bCoreAValid && bCoreBBlocked && ConflictId == TEXT("earthshatterCore") && bCoreBValid
                                && CoreA20.Damage > Base20.Damage * 1.33f
                                && FMath::IsNearlyEqual(CoreA20.ToughnessDamage - Base20.ToughnessDamage, 180.f, 1.f)
                                && FMath::IsNearlyEqual(CoreA20.HitWidthCM - Base20.HitWidthCM, 45.f, 0.5f)
                                && FMath::IsNearlyEqual(CoreA20.PhysicalVulnerabilityBonus, 0.26f, 0.005f)
                                && CoreA20.CritVulnerabilityStacks == 3
                                && FMath::IsNearlyEqual(CoreA20.ArrestWallBonusDamageRatio, 0.85f, 0.005f)
                                && CoreA20.bEarthshatterCore && !CoreA20.bVanguardComboCore
                                && CoreB20.bVanguardComboCore && !CoreB20.bEarthshatterCore
                                && FMath::IsNearlyEqual(CoreBLv1.FrontalDamageReduction - BaseLv1.FrontalDamageReduction, 0.36f, 0.005f)
                                && FMath::IsNearlyEqual(CoreB20.GuardHalfAngleDegrees, 120.f, 0.1f)
                                && CoreB20.ChargeDistanceCM > Base20.ChargeDistanceCM * 1.34f
                                && CoreB20.StaminaCost < Base20.StaminaCost * 0.72f
                                && CoreB20.CooldownSeconds < Base20.CooldownSeconds - 2.0f
                                && CoreB20.CounterShockMaxStacks == 2 && CoreB20.RefluxMaxTriggers == 5;
                            Record(TEXT("spec.shield_charge_dual_core_exclusion_and_stats"), bStatsOk,
                                FString::Printf(TEXT("validA=%d blockB=%d conflict=%s validB=%d dmg(%.0f->%.0f) width(%.0f->%.0f) dist(%.0f->%.0f) cd(%.1f->%.1f) drLv1(%.0f%%->%.0f%%) arc=%.0f"),
                                    bCoreAValid ? 1 : 0, bCoreBBlocked ? 1 : 0, *ConflictId.ToString(), bCoreBValid ? 1 : 0,
                                    Base20.Damage, CoreA20.Damage, Base20.HitWidthCM, CoreA20.HitWidthCM,
                                    Base20.ChargeDistanceCM, CoreB20.ChargeDistanceCM, Base20.CooldownSeconds, CoreB20.CooldownSeconds,
                                    BaseLv1.FrontalDamageReduction * 100.f, CoreBLv1.FrontalDamageReduction * 100.f, CoreB20.GuardHalfAngleDegrees * 2.f));

                            // 5g-3: Live Bulwark Ward (铁壁余势 30% omni DR + light-stagger poise) & CounterShock (逆势蓄震 stamina + weakness wave)
                            {
                                if (Tuning && bWasInvincible) Tuning->SetEnabled(EDevelopmentTuningOption::Invincible, false, ExistingPC);
                                auto* DefStatus = UCombatStatusFormula::GetOrAdd(Defender);
                                if (DefStatus) DefStatus->PurgeTransient();
                                SpecProf.Health = 500.f;
                                SpecProf.Stamina = 90.f;
                                SpecProf.ShieldChargeCooldown = SpecProf.ShieldChargeCooldownDuration = 0.f;
                                BaseModel->AdoptNetMirror(SpecProf);
                                Defender->ApplyColdSteelProfile(BaseModel);
                                if (HealthComp) { HealthComp->MaxHealth = 500.f; HealthComp->Health = 500.f; }
                                if (auto* MoveComp = Cast<UFPSCharacterMovementComponent>(Defender->GetCharacterMovement()))
                                    MoveComp->SetMovementMode(MOVE_Walking);
                                FActorSpawnParameters ZP;
                                ZP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
                                ANurseZombie* ShockZombie = World->SpawnActor<ANurseZombie>(DefLoc + FVector(-80.f, 160.f, 0.f), FRotator::ZeroRotator, ZP);
                                if (ShockZombie)
                                {
                                    if (!ShockZombie->HasActorBegunPlay()) ShockZombie->DispatchBeginPlay();
                                    ShockZombie->MaxHealth = 5000.f;
                                    ShockZombie->Health = 5000.f;
                                }
                                const bool bStartedCS = ShieldComp->BeginShieldCharge();
                                const float StamAfterCast = BaseModel->Stamina();
                                Attacker->SetActorLocation(FrontLoc);
                                Defender->TakeDamage(100.f, MeleeEv, nullptr, Attacker); // frontal block #1 -> CounterShock!
                                const float StamAfterBlock = BaseModel->Stamina();
                                const int32 ZombieWeakness = (ShockZombie && ShockZombie->FindComponentByClass<UCombatStatusFormula>())
                                    ? ShockZombie->FindComponentByClass<UCombatStatusFormula>()->WeaknessCount() : 0;
                                // Advance charge to natural completion (Lv20+GaleRush ~1.13s) -> triggers 铁壁余势 ward
                                for (int32 S = 0; S < 46; ++S)
                                {
                                    ShieldComp->AdvanceActionBeforeCamera(0.03f);
                                    ShieldComp->TickComponent(0.03f, LEVELTICK_All, nullptr);
                                }
                                const float WardRemLogged = DefStatus ? DefStatus->ShieldChargeWardRemaining() : 0.f;
                                const bool bWardActive = WardRemLogged > 3.0f
                                    && FMath::IsNearlyEqual(DefStatus->ShieldChargeWardDamageMultiplier(), 0.70f, 0.01f);
                                // Verify light stagger (0.25s <= 0.35s) is resisted by poise
                                if (DefStatus) DefStatus->AddStun(0.25f);
                                const bool bPoiseBlockedLightStun = DefStatus && !DefStatus->IsStunned();
                                // Verify 30% omni DR live from rear
                                Attacker->SetActorLocation(RearLoc);
                                const float WardRearDmg = Defender->TakeDamage(100.f, MeleeEv, nullptr, Attacker);
                                const bool bWardDmgReduced = BaseDmg > 1.f && FMath::IsNearlyEqual(WardRearDmg / BaseDmg, 0.70f, 0.05f);
                                if (ShockZombie) ShockZombie->Destroy();
                                if (DefStatus) DefStatus->PurgeTransient();
                                Record(TEXT("spec.shield_charge_bulwark_ward_and_counter_shock"),
                                    bStartedCS && StamAfterBlock > StamAfterCast + 10.f && ZombieWeakness >= 2
                                    && bWardActive && bPoiseBlockedLightStun && bWardDmgReduced,
                                    FString::Printf(TEXT("stam(%.1f->%.1f) weakness=%d wardRem=%.1fs poiseOk=%d rearDmg=%.1f/base=%.1f"),
                                        StamAfterCast, StamAfterBlock, ZombieWeakness,
                                        WardRemLogged,
                                        bPoiseBlockedLightStun ? 1 : 0, WardRearDmg, BaseDmg));
                            }

                            // 5g-4: Live ArmorShatter + BreakthroughReflux + Core A Earthshatter (3.6m vs 4.2m upgraded) + pooled FX
                            {
                                FColdSteelProfile CoreAProf = SpecProf;
                                auto& MapA = CoreAProf.SkillSpecs.FindOrAdd(ShieldCharge::SkillId).Ranks;
                                MapA.Empty();
                                MapA.Add(TEXT("heavyImpact"), 3);
                                MapA.Add(TEXT("armorShatter"), 3);
                                MapA.Add(TEXT("galeRush"), 2);
                                MapA.Add(TEXT("breakthroughReflux"), 2);
                                MapA.Add(TEXT("earthshatterCore"), 1);
                                CoreAProf.Stamina = 100.f;
                                CoreAProf.ShieldChargeCooldown = 8.0f;
                                CoreAProf.ShieldChargeCooldownDuration = 8.0f;
                                BaseModel->AdoptNetMirror(CoreAProf);
                                const FShieldChargeCast CastA = BaseModel->ShieldChargeStats(20, true);
                                FActorSpawnParameters ZP;
                                ZP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
                                ANurseZombie* TargetZ = World->SpawnActor<ANurseZombie>(DefLoc + FVector(220.f, 0.f, 0.f), FRotator::ZeroRotator, ZP);
                                bool bContactOk = false, bVulnsOk = false, bRefluxOk = false, bWaveOk = false, bFxCycleOk = false;
                                float PhysMul = 1.f; int32 CritVuln = 0; float CdAfterReflux = 8.f; int32 WaveHits = 0;
                                if (TargetZ && TargetZ->Combat)
                                {
                                    if (!TargetZ->HasActorBegunPlay()) TargetZ->DispatchBeginPlay();
                                    TargetZ->MaxHealth = 5000.f;
                                    TargetZ->Health = 5000.f;
                                    bool bKilled = false, bBoss = false;
                                    bContactOk = UOffhandShieldComponent::ExecuteAuthoritativeShieldChargeContact(
                                        Defender, BaseModel, TargetZ, DefLoc, FVector::ForwardVector, CastA, bKilled, bBoss, false, 0);
                                    if (auto* ZStatus = TargetZ->FindComponentByClass<UCombatStatusFormula>())
                                    {
                                        PhysMul = ZStatus->PhysicalVulnerabilityMultiplier();
                                        CritVuln = ZStatus->CriticalVulnerabilityCount();
                                    }
                                    bVulnsOk = FMath::IsNearlyEqual(PhysMul, 1.26f, 0.01f) && CritVuln == 3;
                                    const float StamBefore = BaseModel->Stamina();
                                    BaseModel->ApplyShieldChargeReflux(CastA.RefluxCooldownRefund, CastA.RefluxStaminaRefund);
                                    CdAfterReflux = BaseModel->ShieldChargeCooldown();
                                    bRefluxOk = CdAfterReflux < 7.0f && BaseModel->Stamina() > StamBefore + 5.f;
                                    int32 WaveKills = 0;
                                    WaveHits = UOffhandShieldComponent::ExecuteAuthoritativeShieldChargeEarthshatter(
                                        Defender, BaseModel, DefLoc, CastA, true, 0, WaveKills, true);
                                    bWaveOk = WaveHits >= 1;
                                    TargetZ->Destroy();
                                }
                                if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
                                {
                                    ShieldFX->PrepareBackground();
                                    ShieldFX->EmitShieldChargeEarthshatter(DefLoc, DefLoc.Z - 88.f, 420.f, true, nullptr);
                                    const int32 Peak = ShieldFX->ActiveEffectCount();
                                    for (int32 S = 0; S < 35; ++S) ShieldFX->Tick(0.04f);
                                    bFxCycleOk = Peak > 0 && ShieldFX->ActiveEffectCount() == 0 && !ShieldFX->IsTickable();
                                }
                                Record(TEXT("spec.shield_charge_armor_shatter_earthshatter_and_reflux"),
                                    bContactOk && bVulnsOk && bRefluxOk && bWaveOk && bFxCycleOk,
                                    FString::Printf(TEXT("contact=%d physMul=%.2f critVuln=%d cdAfterReflux=%.2fs waveHits=%d fxPoolOk=%d"),
                                        bContactOk ? 1 : 0, PhysMul, CritVuln, CdAfterReflux, WaveHits, bFxCycleOk ? 1 : 0));
                            }

                            // 5g-5: Live Core B Vanguard Combo (240° guard arc, slow immunity, 破阵乘胜 + ShieldSlam CD reset + free stam +55% dmg/+180 tough/+25% atk spd)
                            {
                                FColdSteelProfile CoreBProf = SpecProf;
                                CoreBProf.Stamina = 120.f;
                                CoreBProf.ShieldChargeCooldown = CoreBProf.ShieldChargeCooldownDuration = 0.f;
                                CoreBProf.ShieldSlamCooldown = 6.5f;
                                CoreBProf.ShieldSlamCooldownDuration = 7.0f;
                                BaseModel->AdoptNetMirror(CoreBProf);
                                Defender->ApplyColdSteelProfile(BaseModel);
                                if (HealthComp) { HealthComp->MaxHealth = 500.f; HealthComp->Health = 500.f; }
                                if (auto* MoveComp = Cast<UFPSCharacterMovementComponent>(Defender->GetCharacterMovement()))
                                    MoveComp->SetMovementMode(MOVE_Walking);
                                auto* DefStatus = UCombatStatusFormula::GetOrAdd(Defender);
                                if (DefStatus) DefStatus->PurgeTransient();
                                const FShieldSlamCast SlamBase = BaseModel->ShieldSlamStats(-1);

                                const bool bStartB = ShieldComp->BeginShieldCharge();
                                // Side-flank at 105 deg (cos = -0.258): blocked by Core B 240-deg (120-deg half) guard!
                                const FVector Flank105 = DefLoc + FVector(-40.f, 145.f, 0.f);
                                Attacker->SetActorLocation(Flank105);
                                const float FlankDmg = Defender->TakeDamage(100.f, MeleeEv, nullptr, Attacker);
                                const bool bArc240Blocked = FMath::IsNearlyZero(FlankDmg, 0.001f);
                                // Slow immunity check mid-charge
                                if (DefStatus) DefStatus->AddSlow(4.f, 0.5f);
                                const bool bSlowImmuneOk = ShieldComp->IsShieldChargeSlowImmune()
                                    && DefStatus && DefStatus->MovementMultiplier() >= 0.99f;
                                ShieldComp->CancelShieldCharge();
                                // Trigger Momentum + Slam CD reset as on first enemy hit
                                const FShieldChargeCast CastB = BaseModel->ShieldChargeStats(20, true);
                                if (DefStatus)
                                    DefStatus->AddShieldChargeMomentum(CastB.MomentumSeconds, CastB.MomentumDamageBonus,
                                        CastB.MomentumToughnessBonus, CastB.MomentumAttackSpeedBonus);
                                BaseModel->ResetShieldSlamCooldown();
                                const float SlamCdReset = BaseModel->ShieldSlamCooldown();
                                const FShieldSlamCast SlamBuffed = BaseModel->ShieldSlamStats(-1);
                                const float MeleeSpdBuffed = float(ColdSteelMelee::TemporaryModifiers(BaseModel).AttackSpeed);
                                const bool bCommittedBuffedSlam = BaseModel->CommitShieldSlamCast(SlamBuffed);
                                const bool bConsumedAfterSlam = DefStatus && !DefStatus->HasShieldChargeMomentum();
                                // Also verify 1H heavy melee consumption path via ConsumeShieldChargeMomentum
                                if (DefStatus)
                                    DefStatus->AddShieldChargeMomentum(CastB.MomentumSeconds, CastB.MomentumDamageBonus,
                                        CastB.MomentumToughnessBonus, CastB.MomentumAttackSpeedBonus);
                                float ConsumedDmg = 0.f, ConsumedTough = 0.f;
                                const bool bHeavyConsume1 = DefStatus && DefStatus->ConsumeShieldChargeMomentum(777u, &ConsumedDmg, &ConsumedTough);
                                const bool bHeavySameSwing = DefStatus && DefStatus->ConsumeShieldChargeMomentum(777u, &ConsumedDmg, &ConsumedTough);
                                const bool bHeavyNextSwingBlocked = DefStatus && !DefStatus->ConsumeShieldChargeMomentum(778u, &ConsumedDmg, &ConsumedTough);
                                if (DefStatus) DefStatus->PurgeTransient();
                                Attacker->SetActorLocation(FrontLoc);
                                if (Tuning && bWasInvincible) Tuning->SetEnabled(EDevelopmentTuningOption::Invincible, true, ExistingPC);

                                const bool bCoreBLiveOk = bStartB && bArc240Blocked && bSlowImmuneOk
                                    && FMath::IsNearlyZero(SlamCdReset) && FMath::IsNearlyZero(SlamBuffed.StaminaCost)
                                    && SlamBuffed.Damage > SlamBase.Damage * 1.50f
                                    && FMath::IsNearlyEqual(SlamBuffed.ToughnessDamage - SlamBase.ToughnessDamage, 180.f, 1.f)
                                    && FMath::IsNearlyEqual(MeleeSpdBuffed, 1.25f, 0.01f)
                                    && bCommittedBuffedSlam && bConsumedAfterSlam
                                    && bHeavyConsume1 && bHeavySameSwing && bHeavyNextSwingBlocked;
                                Record(TEXT("spec.shield_charge_vanguard_combo_core_live"), bCoreBLiveOk,
                                    FString::Printf(TEXT("arc240Dmg=%.2f slowImm=%d slamCd=%.1f stam=%.0f dmg(%.0f->%.0f) tough(+%.0f) spd=%.2fx consume=%d heavySerial=(%d,%d,%d)"),
                                        FlankDmg, bSlowImmuneOk ? 1 : 0, SlamCdReset, SlamBuffed.StaminaCost,
                                        SlamBase.Damage, SlamBuffed.Damage, SlamBuffed.ToughnessDamage - SlamBase.ToughnessDamage,
                                        MeleeSpdBuffed, bConsumedAfterSlam ? 1 : 0,
                                        bHeavyConsume1 ? 1 : 0, bHeavySameSwing ? 1 : 0, bHeavyNextSwingBlocked ? 1 : 0));
                            }
                        }

                        // 5h. Shield Slam Specialization Suite (8 nodes, dual-core exclusion, live guard/aegis/gale/bastion)
                        {
                            // 5h-1: Tree schema, effective 26-point cost, 8 implemented nodes, 8 icons & 4 status tiles
                            const ColdSteelSkillTree::FSpec* SlamSpec = ColdSteelSkillTree::FindSpec(ShieldSlam::SkillId);
                            int32 ImplCount = 0;
                            int32 IconsOk = 0;
                            if (SlamSpec)
                            {
                                for (const auto& N : SlamSpec->Nodes)
                                {
                                    if (N.bImplemented) ++ImplCount;
                                    const FString IconFile = FPaths::ProjectContentDir() / TEXT("ColdSteelData") / N.Icon;
                                    if (!N.Icon.IsEmpty() && IFileManager::Get().FileSize(*IconFile) > 20000) ++IconsOk;
                                }
                            }
                            const bool bTilesOk = UStatusEffectsComponent::HasType(TEXT("shieldSlamAegis"))
                                && UStatusEffectsComponent::HasType(TEXT("shieldSlamParryCounter"))
                                && UStatusEffectsComponent::HasType(TEXT("shieldSlamSwiftStride"))
                                && UStatusEffectsComponent::HasType(TEXT("shieldSlamBastion"));
                            const bool bSchemaOk = SlamSpec && SlamSpec->Nodes.Num() == 8 && SlamSpec->Rows.Num() == 3
                                && SlamSpec->TotalCost() == 26 && ImplCount == 8 && IconsOk == 8 && bTilesOk;
                            Record(TEXT("spec.shield_slam_tree_schema_and_icons"), bSchemaOk,
                                FString::Printf(TEXT("nodes=%d rows=%d totalCost=%d impl=%d icons=%d statusTiles=%d"),
                                    SlamSpec ? SlamSpec->Nodes.Num() : 0, SlamSpec ? SlamSpec->Rows.Num() : 0,
                                    SlamSpec ? SlamSpec->TotalCost() : 0, ImplCount, IconsOk, bTilesOk ? 1 : 0));

                            // 5h-2: Dual-core mutual exclusion & stat deltas across all 8 nodes
                            FColdSteelProfile SlamSpecProf = MitProfile;
                            SlamSpecProf.Skills.FindOrAdd(TEXT("shieldSlam")).Level = 20;
                            auto& SSMap = SlamSpecProf.SkillSpecs.FindOrAdd(ShieldSlam::SkillId).Ranks;
                            SSMap.Empty();
                            SSMap.Add(TEXT("wideSweep"), 3);      // 3
                            SSMap.Add(TEXT("boneCrusher"), 3);    // 6
                            SSMap.Add(TEXT("aegisSweep"), 2);     // 2
                            SSMap.Add(TEXT("swiftSweep"), 2);     // 2
                            SSMap.Add(TEXT("sweepReflux"), 2);    // 4
                            SSMap.Add(TEXT("galeBlastCore"), 1);  // 3 -> 20 pts
                            FString ReasonA;
                            const bool bCoreAValid = ColdSteelSkillTree::Validate(SlamSpecProf, ReasonA);
                            const bool bCoreBBlocked = !ColdSteelSkillTree::CanInvest(SlamSpecProf, ShieldSlam::SkillId, TEXT("bastionCounterCore"));
                            const ColdSteelSkillTree::FSpecNode* CoreBNode = SlamSpec ? SlamSpec->Find(TEXT("bastionCounterCore")) : nullptr;
                            const FName ConflictId = CoreBNode ? ColdSteelSkillTree::ExclusiveConflict(SlamSpecProf, ShieldSlam::SkillId, *CoreBNode) : NAME_None;
                            BaseModel->AdoptNetMirror(SlamSpecProf);
                            const FShieldSlamCast Base20 = BaseModel->ShieldSlamStats(20, false);
                            const FShieldSlamCast CoreA20 = BaseModel->ShieldSlamStats(20, true);
                            // Also test Core B build (20 pts)
                            SSMap.Empty();
                            SSMap.Add(TEXT("wideSweep"), 3);          // 3
                            SSMap.Add(TEXT("aegisSweep"), 3);         // 3
                            SSMap.Add(TEXT("parryRetaliation"), 2);   // 4
                            SSMap.Add(TEXT("swiftSweep"), 3);         // 3
                            SSMap.Add(TEXT("sweepReflux"), 2);        // 4
                            SSMap.Add(TEXT("bastionCounterCore"), 1); // 3 -> 20 pts
                            FString ReasonB;
                            const bool bCoreBValid = ColdSteelSkillTree::Validate(SlamSpecProf, ReasonB);
                            BaseModel->AdoptNetMirror(SlamSpecProf);
                            const FShieldSlamCast CoreB20 = BaseModel->ShieldSlamStats(20, true);
                            const bool bStatsOk = bCoreAValid && bCoreBBlocked && ConflictId == TEXT("galeBlastCore") && bCoreBValid
                                && CoreA20.RangeCM > Base20.RangeCM * 1.34f
                                && FMath::IsNearlyEqual(CoreA20.FanHalfAngleDegrees * 2.f, 156.f, 0.5f)
                                && FMath::IsNearlyEqual(CoreA20.ToughnessDamage - Base20.ToughnessDamage, 240.f, 1.f)
                                && CoreA20.Damage > Base20.Damage * 1.30f
                                && FMath::IsNearlyEqual(CoreA20.StunSeconds, 1.4f, 0.01f)
                                && CoreA20.ArmorCorrosionStacks == 6
                                && FMath::IsNearlyEqual(CoreA20.WallSlamBonusRatio, 0.80f, 0.01f)
                                && CoreA20.bGaleBlastCore && !CoreA20.bBastionCounterCore
                                && CoreB20.bBastionCounterCore && !CoreB20.bGaleBlastCore
                                && FMath::IsNearlyEqual(CoreB20.CastFrontalDamageReduction, 0.70f, 0.01f)
                                && FMath::IsNearlyEqual(CoreB20.AegisDefenseMultiplier, 3.0f, 0.01f)
                                && CoreB20.CooldownSeconds < Base20.CooldownSeconds - 2.0f
                                && CoreB20.StaminaCost < Base20.StaminaCost * 0.66f
                                && CoreB20.KnockbackCM > Base20.KnockbackCM * 1.28f;
                            Record(TEXT("spec.shield_slam_dual_core_exclusion_and_stats"), bStatsOk,
                                FString::Printf(TEXT("validA=%d blockB=%d conflict=%s validB=%d range(%.0f->%.0f) angle=%.0f dmg(%.0f->%.0f) cd(%.1f->%.1f) castDR=%.0f%%"),
                                    bCoreAValid ? 1 : 0, bCoreBBlocked ? 1 : 0, *ConflictId.ToString(), bCoreBValid ? 1 : 0,
                                    Base20.RangeCM, CoreA20.RangeCM, CoreA20.FanHalfAngleDegrees * 2.f,
                                    Base20.Damage, CoreA20.Damage, Base20.CooldownSeconds, CoreB20.CooldownSeconds,
                                    CoreB20.CastFrontalDamageReduction * 100.f));

                            // 5h-3: Live Cast DR (70%) + Aegis Shield Absorption + Parry Retaliation (Block/Parry CD & Counter Buff)
                            {
                                if (Tuning && bWasInvincible) Tuning->SetEnabled(EDevelopmentTuningOption::Invincible, false, ExistingPC);
                                auto* DefStatus = UCombatStatusFormula::GetOrAdd(Defender);
                                if (DefStatus) DefStatus->PurgeTransient();
                                SlamSpecProf.Health = 500.f;
                                SlamSpecProf.Stamina = 120.f;
                                SlamSpecProf.ShieldSlamCooldown = SlamSpecProf.ShieldSlamCooldownDuration = 0.f;
                                BaseModel->AdoptNetMirror(SlamSpecProf);
                                Defender->ApplyColdSteelProfile(BaseModel);
                                if (HealthComp) { HealthComp->MaxHealth = 500.f; HealthComp->Health = 500.f; }
                                const bool bSlamStart = ShieldComp->BeginShieldSlam();
                                const bool bSlamBrace = ShieldComp->IsShieldSlamBracing();
                                Attacker->SetActorLocation(FrontLoc);
                                const float CastFrontDmg = Defender->TakeDamage(100.f, MeleeEv, nullptr, Attacker);
                                const bool bCastDr70Ok = BaseDmg > 1.f && FMath::IsNearlyEqual(CastFrontDmg / BaseDmg, 0.30f, 0.05f);
                                ShieldComp->CancelShieldSlam();

                                // Test Aegis absorption live in FPSCombatHealthComponent
                                if (DefStatus) DefStatus->AddShieldSlamAegis(60.f, 180.f, 6.f);
                                const float AegisBefore = DefStatus ? DefStatus->ShieldSlamAegisAmount() : 0.f;
                                const float HPBefore = HealthComp ? HealthComp->Health : 500.f;
                                Defender->TakeDamage(100.f, MeleeEv, nullptr, Attacker); // ~64 post-armor -> 60 absorbed, ~4 to HP!
                                const float AegisAfter = DefStatus ? DefStatus->ShieldSlamAegisAmount() : 0.f;
                                const float HPLost = HealthComp ? (HPBefore - HealthComp->Health) : 999.f;
                                const bool bAegisAbsorbedOk = AegisBefore >= 59.f && AegisAfter < 1.f && HPLost < BaseDmg * 0.25f;

                                // Test Parry Retaliation on normal block (-1.8s) & perfect parry (-7.0s + 4s Counter buff!)
                                SlamSpecProf.ShieldSlamCooldown = 6.5f;
                                SlamSpecProf.ShieldSlamCooldownDuration = 7.0f;
                                BaseModel->AdoptNetMirror(SlamSpecProf);
                                const FShieldSlamCast BaseSlamNow = BaseModel->ShieldSlamStats(-1, true);
                                UOffhandShieldComponent::HandleAuthoritativeShieldGuardEvent(Defender, BaseModel, false, Attacker);
                                const float CdAfterBlock = BaseModel->ShieldSlamCooldown();
                                UOffhandShieldComponent::HandleAuthoritativeShieldGuardEvent(Defender, BaseModel, true, Attacker);
                                const float CdAfterParry = BaseModel->ShieldSlamCooldown();
                                const FShieldSlamCast CounterSlam = BaseModel->ShieldSlamStats(-1, true);
                                const bool bCommittedCounter = BaseModel->CommitShieldSlamCast(CounterSlam);
                                const bool bCounterConsumed = DefStatus && !DefStatus->HasShieldSlamParryCounter();
                                if (DefStatus) DefStatus->PurgeTransient();
                                Record(TEXT("spec.shield_slam_aegis_cast_dr_and_parry_retaliation"),
                                    bSlamStart && bSlamBrace && bCastDr70Ok && bAegisAbsorbedOk
                                    && FMath::IsNearlyEqual(CdAfterBlock, 4.7f, 0.1f) && FMath::IsNearlyZero(CdAfterParry)
                                    && FMath::IsNearlyZero(CounterSlam.StaminaCost) && CounterSlam.Damage > BaseSlamNow.Damage * 1.55f
                                    && FMath::IsNearlyEqual(CounterSlam.ToughnessDamage - BaseSlamNow.ToughnessDamage, 280.f, 1.f)
                                    && bCommittedCounter && bCounterConsumed,
                                    FString::Printf(TEXT("castDrDmg=%.1f/base=%.1f aegis(%.0f->%.0f hpLost=%.1f) cdBlock=%.1fs cdParry=%.1fs counterDmg(%.0f->%.0f) consumed=%d"),
                                        CastFrontDmg, BaseDmg, AegisBefore, AegisAfter, HPLost, CdAfterBlock, CdAfterParry,
                                        BaseSlamNow.Damage, CounterSlam.Damage, bCounterConsumed ? 1 : 0));
                            }

                            // 5h-4: Live BoneCrusher + SweepReflux (Slam+Charge CD & SwiftStride) + Core A Gale Blast (8.0m + projectile shatter)
                            {
                                FColdSteelProfile GaleProf = SlamSpecProf;
                                auto& GMap = GaleProf.SkillSpecs.FindOrAdd(ShieldSlam::SkillId).Ranks;
                                GMap.Empty();
                                GMap.Add(TEXT("wideSweep"), 3);
                                GMap.Add(TEXT("boneCrusher"), 3);
                                GMap.Add(TEXT("swiftSweep"), 2);
                                GMap.Add(TEXT("sweepReflux"), 2);
                                GMap.Add(TEXT("galeBlastCore"), 1);
                                GaleProf.Stamina = 80.f;
                                GaleProf.ShieldSlamCooldown = 6.0f;
                                GaleProf.ShieldSlamCooldownDuration = 6.0f;
                                GaleProf.ShieldChargeCooldown = 8.0f;
                                GaleProf.ShieldChargeCooldownDuration = 8.0f;
                                BaseModel->AdoptNetMirror(GaleProf);
                                auto* DefStatus = UCombatStatusFormula::GetOrAdd(Defender);
                                if (DefStatus) DefStatus->PurgeTransient();
                                const FShieldSlamCast GaleCast = BaseModel->ShieldSlamStats(20, true);
                                FActorSpawnParameters ZP;
                                ZP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
                                ANurseZombie* NearZ = World->SpawnActor<ANurseZombie>(DefLoc + FVector(220.f, 0.f, 0.f), FRotator::ZeroRotator, ZP);
                                ANurseZombie* FarZ = World->SpawnActor<ANurseZombie>(DefLoc + FVector(650.f, 0.f, 0.f), FRotator::ZeroRotator, ZP);
                                ANurseZombie* SideZ = World->SpawnActor<ANurseZombie>(DefLoc + FVector(200.f, 160.f, 0.f), FRotator::ZeroRotator, ZP);
                                APoisonMaggotProjectile* HostileProj = World->SpawnActor<APoisonMaggotProjectile>(DefLoc + FVector(500.f, 0.f, 45.f), FRotator::ZeroRotator, ZP);
                                for (ANurseZombie* Z : { NearZ, FarZ, SideZ })
                                {
                                    if (Z)
                                    {
                                        if (!Z->HasActorBegunPlay()) Z->DispatchBeginPlay();
                                        Z->MaxHealth = 5000.f; Z->Health = 5000.f;
                                    }
                                }
                                int32 Kills = 0;
                                const int32 Hits = UOffhandShieldComponent::ExecuteAuthoritativeShieldSlamFan(
                                    Defender, BaseModel, DefLoc + FVector(0.f, 0.f, 45.f), FVector::ForwardVector, GaleCast, Kills, false);
                                const int32 FarCorrosion = (FarZ && FarZ->FindComponentByClass<UCombatStatusFormula>())
                                    ? FarZ->FindComponentByClass<UCombatStatusFormula>()->ArmorCorrosionCount() : 0;
                                const bool bProjShattered = !IsValid(HostileProj) || HostileProj->IsActorBeingDestroyed();
                                const float SlamCdAfter = BaseModel->ShieldSlamCooldown();
                                const float ChargeCdAfter = BaseModel->ShieldChargeCooldown();
                                const float SwiftMul = DefStatus ? DefStatus->ShieldSlamSwiftStrideMultiplier() : 1.f;
                                if (NearZ) NearZ->Destroy();
                                if (FarZ) FarZ->Destroy();
                                if (SideZ) SideZ->Destroy();
                                if (IsValid(HostileProj)) HostileProj->Destroy();
                                if (DefStatus) DefStatus->PurgeTransient();
                                Record(TEXT("spec.shield_slam_bone_crusher_reflux_and_gale_blast"),
                                    Hits >= 3 && FarCorrosion == 6 && bProjShattered
                                    && SlamCdAfter < 4.0f && ChargeCdAfter < 6.0f && FMath::IsNearlyEqual(SwiftMul, 1.25f, 0.01f),
                                    FString::Printf(TEXT("hits=%d farCorrosion=%d projShattered=%d slamCd=%.1fs chargeCd=%.1fs swift=%.2fx"),
                                        Hits, FarCorrosion, bProjShattered ? 1 : 0, SlamCdAfter, ChargeCdAfter, SwiftMul));
                            }

                            // 5h-5: Live Core B Bastion Counter (5s -40% stam / +25% parry + 360° 4.2m Aftershock full Aegis + Auto Parry Wave)
                            {
                                SlamSpecProf.Stamina = 120.f;
                                SlamSpecProf.ShieldSlamCooldown = 0.f;
                                BaseModel->AdoptNetMirror(SlamSpecProf);
                                if (HealthComp) { HealthComp->MaxHealth = 500.f; HealthComp->Health = 500.f; }
                                auto* DefStatus = UCombatStatusFormula::GetOrAdd(Defender);
                                if (DefStatus) DefStatus->PurgeTransient();
                                const FShieldSlamCast BastionCast = BaseModel->ShieldSlamStats(20, true);
                                FActorSpawnParameters ZP;
                                ZP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
                                ANurseZombie* RearZ = World->SpawnActor<ANurseZombie>(DefLoc + FVector(-260.f, 0.f, 0.f), FRotator::ZeroRotator, ZP);
                                ANurseZombie* FrontZ = World->SpawnActor<ANurseZombie>(DefLoc + FVector(210.f, 0.f, 0.f), FRotator::ZeroRotator, ZP);
                                for (ANurseZombie* Z : { RearZ, FrontZ })
                                {
                                    if (Z) { if (!Z->HasActorBegunPlay()) Z->DispatchBeginPlay(); Z->MaxHealth = 5000.f; Z->Health = 5000.f; }
                                }
                                int32 DummyKills = 0;
                                UOffhandShieldComponent::ExecuteAuthoritativeShieldSlamFan(
                                    Defender, BaseModel, DefLoc + FVector(0.f, 0.f, 45.f), FVector::ForwardVector, BastionCast, DummyKills, false);
                                const bool bBastionActive = DefStatus && DefStatus->HasShieldSlamBastion()
                                    && FMath::IsNearlyEqual(DefStatus->ShieldSlamBastionStaminaMultiplier(), 0.60f, 0.01f)
                                    && FMath::IsNearlyEqual(DefStatus->ShieldSlamBastionParryMultiplier(), 1.25f, 0.01f);
                                int32 WaveKills = 0;
                                const int32 AfterHits = UOffhandShieldComponent::ExecuteAuthoritativeShieldSlamAftershock(
                                    Defender, BaseModel, DefLoc, BastionCast, WaveKills, false);
                                const int32 RearWeakness = (RearZ && RearZ->FindComponentByClass<UCombatStatusFormula>())
                                    ? RearZ->FindComponentByClass<UCombatStatusFormula>()->WeaknessCount() : 0;
                                const float FullAegis = DefStatus ? DefStatus->ShieldSlamAegisAmount() : 0.f;
                                // Auto Parry Wave when parrying during Bastion
                                const float FrontHPBefore = FrontZ ? FrontZ->Health : 5000.f;
                                UOffhandShieldComponent::HandleAuthoritativeShieldGuardEvent(Defender, BaseModel, true, FrontZ);
                                const float FrontHPAfter = FrontZ ? FrontZ->Health : 5000.f;
                                const bool bParryWaveHit = FrontHPAfter < FrontHPBefore - 5.f;
                                if (RearZ) RearZ->Destroy();
                                if (FrontZ) FrontZ->Destroy();
                                if (DefStatus) DefStatus->PurgeTransient();
                                if (Tuning && bWasInvincible) Tuning->SetEnabled(EDevelopmentTuningOption::Invincible, true, ExistingPC);
                                Record(TEXT("spec.shield_slam_bastion_counter_core_live"),
                                    bBastionActive && AfterHits >= 2 && RearWeakness >= 2 && FullAegis >= 175.f && bParryWaveHit,
                                    FString::Printf(TEXT("bastion=%d afterHits=%d rearWeak=%d fullAegis=%.0f parryWaveDmg=%.1f"),
                                        bBastionActive ? 1 : 0, AfterHits, RearWeakness, FullAegis, FrontHPBefore - FrontHPAfter));
                            }
                        }
                    }
                }
            }
            if (Tuning) Tuning->SetEnabled(EDevelopmentTuningOption::ThirdPersonView, false, ExistingPC);

            bAuthChecked = true;
        }
        BaseModel->AdoptNetMirror(SavedBase);
        if (PrevPawn && ExistingPC && !TempPC) ExistingPC->Possess(PrevPawn);
        else if (ExistingPC) ExistingPC->UnPossess();
        Defender->Destroy();
        Attacker->Destroy();
        if (TempPC) TempPC->Destroy();
    }
    if (!bAuthChecked)
    {
        Record(TEXT("guard.authority_spawn"), false, TEXT("Failed to spawn Defender/Attacker or locate UMeleeGuardComponent"));
    }

    // 6. Network Sanitization Security Check
    FColdSteelItem Forged = Buckler;
    Forged.Magazine = 99;
    {
        TSharedPtr<FJsonObject> Obj;
        if (FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Forged.Data), Obj) && Obj)
        {
            TSharedPtr<FJsonObject> FakeDef = MakeShared<FJsonObject>();
            FakeDef->SetNumberField(TEXT("base"), 9999);
            FakeDef->SetNumberField(TEXT("perEnhance"), 500);
            Obj->SetObjectField(TEXT("defense"), FakeDef);
            TSharedPtr<FJsonObject> FakeShield = MakeShared<FJsonObject>();
            FakeShield->SetNumberField(TEXT("guardStaminaMultiplier"), 0.01);
            FakeShield->SetNumberField(TEXT("parryWindowMultiplier"), 9.0);
            Obj->SetObjectField(TEXT("shield"), FakeShield);
            Forged.Data.Reset();
            FJsonSerializer::Serialize(Obj.ToSharedRef(), TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Forged.Data));
        }
    }
    const bool bSanitized = BaseModel->SanitizeNetworkItem(Forged);
    const FShieldStats PostSanitize = ColdSteelShield::Evaluate(Forged, BaseModel);
    Record(TEXT("network.sanitize_forged_shield"),
        bSanitized && Forged.Magazine == 0
        && FMath::IsNearlyEqual(PostSanitize.BasePhysicalDefense, 16., 0.01)
        && FMath::IsNearlyEqual(PostSanitize.GuardStaminaMultiplier, 0.60, 0.001)
        && FMath::IsNearlyEqual(PostSanitize.ParryWindowMultiplier, 1.30, 0.001),
        FString::Printf(TEXT("ok=%d mag=%d physBase=%.0f stamMul=%.2f parryMul=%.2f"),
            bSanitized ? 1 : 0, Forged.Magazine, PostSanitize.BasePhysicalDefense,
            PostSanitize.GuardStaminaMultiplier, PostSanitize.ParryWindowMultiplier));

    // 7. Tooltip Compliance (ItemTooltipStandard20260928.md: zero raw English keys, complete stats & formulas)
    TestProfile.Items = { Kukri, OffShield };
    TestProfile.ActiveWeaponSlot = 6;
    Model->AdoptNetMirror(TestProfile);
    const FColdSteelTooltipContent ShieldTip = BuildColdSteelItemTooltip(OffShield, Model, Gunsmith);
    bool bHasFormulaRow = false, bHasStaminaMod = false, bHasParryMod = false, bRawEnglishLeak = false;
    FString LeakToken;
    auto CheckRaw = [&](const FString& Text)
    {
        for (const TCHAR* Raw : { TEXT("weapon_shield"), TEXT("offhand"), TEXT("guardStaminaMultiplier"), TEXT("parryWindowMultiplier") })
            if (Text.Contains(Raw)) { bRawEnglishLeak = true; LeakToken = Text; }
    };
    CheckRaw(ShieldTip.Type);
    for (const auto& Row : ShieldTip.Summary) { CheckRaw(Row.Label); CheckRaw(Row.Value); }
    for (const auto& Card : ShieldTip.Cards)
    {
        for (const auto& Row : Card.Rows)
        {
            CheckRaw(Row.Label);
            CheckRaw(Row.Value);
            if (Row.FieldId == TEXT("formula_defense") && Row.Value.Contains(TEXT("16"))) bHasFormulaRow = true;
            if (Row.FieldId == TEXT("shield_guard_stamina") && Row.Value.Contains(TEXT("-40"))) bHasStaminaMod = true;
            if (Row.FieldId == TEXT("shield_parry_window") && Row.Value.Contains(TEXT("+30"))) bHasParryMod = true;
        }
    }
    Record(TEXT("tooltip.shield_content_and_no_raw_keys"),
        ShieldTip.Name == TEXT("木质小圆盾") && ShieldTip.Type == TEXT("盾牌")
        && bHasFormulaRow && bHasStaminaMod && bHasParryMod && !bRawEnglishLeak,
        FString::Printf(TEXT("Name=%s Type=%s Formula=%d Stam=%d Parry=%d RawLeak=%d(%s)"),
            *ShieldTip.Name, *ShieldTip.Type, bHasFormulaRow ? 1 : 0, bHasStaminaMod ? 1 : 0,
            bHasParryMod ? 1 : 0, bRawEnglishLeak ? 1 : 0, *LeakToken));

    const FColdSteelTooltipContent KukriTip = BuildColdSteelItemTooltip(Kukri, Model, Gunsmith);
    bool bKukriMentionsShield = false;
    for (const auto& Card : KukriTip.Cards)
        for (const auto& Row : Card.Rows)
            if ((Row.Label.Contains(TEXT("持盾防御")) || Row.Value.Contains(TEXT("持盾防御")))
                && Row.Value.Contains(TEXT("-40%")) && Row.Value.Contains(TEXT("+30%")))
                bKukriMentionsShield = true;
    Record(TEXT("tooltip.kukri_paired_with_shield"), bKukriMentionsShield,
        bKukriMentionsShield ? TEXT("Kukri tooltip displays live 持盾防御 (-40% stamina, +30% parry)")
                             : TEXT("Missing 持盾防御 note on paired kukri tooltip"));

    // 8. Shield Mastery & Shield Slam Skill Tree, Dedicated Branch, Lv 1-20 Scaling & Passive Bonuses
    {
        const auto& Tree = ColdSteelSkillTree::Get();
        const auto* ShieldBranch = Tree.FindBranch(TEXT("shield"));
        const auto* MasteryNode = Tree.Find(TEXT("shieldMastery"));
        const auto* SlamNode = Tree.Find(TEXT("shieldSlam"));
        const bool bInMeleeGroup = Tree.Groups.ContainsByPredicate([](const ColdSteelSkillTree::FGroup& G) {
            return G.Id == TEXT("melee") && G.Branches.Contains(TEXT("shield"));
        });
        const bool bTreeOk = ShieldBranch && ShieldBranch->Lanes == 1 && bInMeleeGroup
            && MasteryNode && MasteryNode->Branch == TEXT("shield") && MasteryNode->Lane == 0 && MasteryNode->Column == 0 && MasteryNode->Requires.IsEmpty()
            && SlamNode && SlamNode->Branch == TEXT("shield") && SlamNode->Lane == 0 && SlamNode->Column == 1 && SlamNode->bActive
            && SlamNode->Requires.Num() == 1 && SlamNode->Requires[0].Skills.Contains(TEXT("shieldMastery")) && SlamNode->Requires[0].Level == 3;
        Record(TEXT("skill_tree.shield_branch_and_nodes"), bTreeOk,
            FString::Printf(TEXT("branch=%d inMelee=%d masteryCol=%d slamCol=%d"),
                ShieldBranch ? 1 : 0, bInMeleeGroup ? 1 : 0,
                MasteryNode ? MasteryNode->Column : -1, SlamNode ? SlamNode->Column : -1));

        FColdSteelProfile MasteryProfile = TestProfile;
        MasteryProfile.SkillTreeVersion = 3;
        MasteryProfile.LearnedSkills = { TEXT("shieldMastery"), TEXT("shieldSlam") };
        MasteryProfile.Skills.FindOrAdd(TEXT("shieldMastery")).Level = 20;
        MasteryProfile.Skills.FindOrAdd(TEXT("shieldSlam")).Level = 1;
        MasteryProfile.Items = { Buckler15 };
        MasteryProfile.ActiveWeaponSlot = 6;
        Model->AdoptNetMirror(MasteryProfile);
        const float DefLv20 = Model->Derived(TEXT("def")) - BareDef;
        const float MdefLv20 = Model->Derived(TEXT("mdef")) - BareMdef;
        const double GuardStamLv20 = ColdSteelShield::ActiveGuardStaminaMultiplier(Model);
        const double ParryWinLv20 = ColdSteelShield::ActiveParryWindowMultiplier(Model);
        const bool bMasteryBonusOk = FMath::IsNearlyEqual(DefLv20, FMath::FloorToFloat(72.f * 1.30f), 0.1f)
            && FMath::IsNearlyEqual(MdefLv20, FMath::FloorToFloat(27.f * 1.30f), 0.1f)
            && FMath::IsNearlyEqual(GuardStamLv20, 0.48, 0.002)
            && FMath::IsNearlyEqual(ParryWinLv20, 1.56, 0.002);
        Record(TEXT("skill.shield_mastery_lv20_bonuses"), bMasteryBonusOk,
            FString::Printf(TEXT("defDelta=+%.0f(exp 93) mdefDelta=+%.0f(exp 35) guardStamMul=%.3f(exp 0.480) parryMul=%.3f(exp 1.560)"),
                DefLv20, MdefLv20, GuardStamLv20, ParryWinLv20));

        const FShieldSlamCast SlamLv1 = Model->ShieldSlamStats(1);
        const FShieldSlamCast SlamLv20 = Model->ShieldSlamStats(20);
        const bool bSlamScalingOk = FMath::IsNearlyEqual(SlamLv1.RangeCM, 280.f, 1.f)
            && FMath::IsNearlyEqual(SlamLv20.RangeCM, 380.f, 1.f)
            && FMath::IsNearlyEqual(SlamLv1.FanHalfAngleDegrees, 60.f, 0.1f)
            && FMath::IsNearlyEqual(SlamLv1.KnockbackCM, 240.f, 1.f)
            && FMath::IsNearlyEqual(SlamLv20.KnockbackCM, 360.f, 1.f)
            && FMath::IsNearlyEqual(SlamLv1.ToughnessDamage, 320.f, 1.f)
            && FMath::IsNearlyEqual(SlamLv20.ToughnessDamage, 520.f, 1.f)
            && SlamLv20.Damage > SlamLv1.Damage
            && Model->CanBindQuickSkill(TEXT("shieldSlam"));
        Record(TEXT("skill.shield_slam_lv1_to_lv20_stats"), bSlamScalingOk,
            FString::Printf(TEXT("Lv1(dmg=%.0f rng=%.0f kb=%.0f tough=%.0f cd=%.1f stam=%.0f) -> Lv20(dmg=%.0f rng=%.0f kb=%.0f tough=%.0f cd=%.1f stam=%.0f) bind=%d"),
                SlamLv1.Damage, SlamLv1.RangeCM, SlamLv1.KnockbackCM, SlamLv1.ToughnessDamage, SlamLv1.CooldownSeconds, SlamLv1.StaminaCost,
                SlamLv20.Damage, SlamLv20.RangeCM, SlamLv20.KnockbackCM, SlamLv20.ToughnessDamage, SlamLv20.CooldownSeconds, SlamLv20.StaminaCost,
                Model->CanBindQuickSkill(TEXT("shieldSlam")) ? 1 : 0));

        // 8b. Shield Charge Skill Tree Node (Col 2, requires shieldSlam Lv3), Icon & Lv 1-20 Scaling
        const auto* ChargeNode = Tree.Find(TEXT("shieldCharge"));
        const FString ChargeIconPath = FPaths::ProjectContentDir() / TEXT("ColdSteelData/Skills/shield_charge_cold_steel.png");
        const int64 ChargeIconBytes = IFileManager::Get().FileSize(*ChargeIconPath);
        const bool bChargeTreeOk = ChargeNode && ChargeNode->Branch == TEXT("shield") && ChargeNode->Lane == 0
            && ChargeNode->Column == 2 && ChargeNode->bActive
            && ChargeNode->Requires.Num() == 1
            && ChargeNode->Requires[0].Skills.Contains(TEXT("shieldSlam")) && ChargeNode->Requires[0].Level == 3
            && ChargeIconBytes > 10000;
        Record(TEXT("skill_tree.shield_charge_node_and_prereq"), bChargeTreeOk,
            FString::Printf(TEXT("node=%d col=%d active=%d prereqSlamLv=%d iconBytes=%lld"),
                ChargeNode ? 1 : 0, ChargeNode ? ChargeNode->Column : -1,
                (ChargeNode && ChargeNode->bActive) ? 1 : 0,
                (ChargeNode && ChargeNode->Requires.Num() > 0) ? ChargeNode->Requires[0].Level : -1,
                ChargeIconBytes));

        MasteryProfile.LearnedSkills.AddUnique(TEXT("shieldCharge"));
        MasteryProfile.Skills.FindOrAdd(TEXT("shieldCharge")).Level = 1;
        Model->AdoptNetMirror(MasteryProfile);
        const FShieldChargeCast ChargeLv1 = Model->ShieldChargeStats(1);
        const FShieldChargeCast ChargeLv20 = Model->ShieldChargeStats(20);
        const bool bChargeStatsOk = FMath::IsNearlyEqual(ChargeLv1.ChargeDistanceCM, 450.f, 1.f)
            && FMath::IsNearlyEqual(ChargeLv20.ChargeDistanceCM, 1100.f, 1.f)
            && FMath::IsNearlyEqual(ChargeLv1.HitWidthCM, 115.f, 0.5f)
            && FMath::IsNearlyEqual(ChargeLv1.FrontalDamageReduction, 0.35f, 0.005f)
            && FMath::IsNearlyEqual(ChargeLv20.FrontalDamageReduction, 1.00f, 0.005f)
            && FMath::IsNearlyEqual(ChargeLv1.StunSeconds, 1.4f, 0.01f)
            && FMath::IsNearlyEqual(ChargeLv20.StunSeconds, 2.2f, 0.01f)
            && FMath::IsNearlyEqual(ChargeLv1.KnockbackCM, 200.f, 1.f)
            && FMath::IsNearlyEqual(ChargeLv20.KnockbackCM, 320.f, 1.f)
            && FMath::IsNearlyEqual(ChargeLv1.ToughnessDamage, 260.f, 1.f)
            && FMath::IsNearlyEqual(ChargeLv20.ToughnessDamage, 440.f, 1.f)
            && FMath::IsNearlyEqual(ChargeLv1.CooldownSeconds, 14.0f, 0.05f)
            && FMath::IsNearlyEqual(ChargeLv20.CooldownSeconds, 8.5f, 0.05f)
            && FMath::IsNearlyEqual(ChargeLv1.StaminaCost, 32.f, 0.1f)
            && FMath::IsNearlyEqual(ChargeLv20.StaminaCost, 48.f, 0.1f)
            && ChargeLv20.Damage > ChargeLv1.Damage
            && Model->CanBindQuickSkill(TEXT("shieldCharge"));
        Record(TEXT("skill.shield_charge_lv1_to_lv20_stats"), bChargeStatsOk,
            FString::Printf(TEXT("Lv1(dmg=%.0f dist=%.0f dr=%.0f%% stun=%.1fs kb=%.0f tough=%.0f cd=%.1f stam=%.0f) -> Lv20(dmg=%.0f dist=%.0f dr=%.0f%% stun=%.1fs kb=%.0f tough=%.0f cd=%.1f stam=%.0f) bind=%d"),
                ChargeLv1.Damage, ChargeLv1.ChargeDistanceCM, ChargeLv1.FrontalDamageReduction * 100.f, ChargeLv1.StunSeconds, ChargeLv1.KnockbackCM, ChargeLv1.ToughnessDamage, ChargeLv1.CooldownSeconds, ChargeLv1.StaminaCost,
                ChargeLv20.Damage, ChargeLv20.ChargeDistanceCM, ChargeLv20.FrontalDamageReduction * 100.f, ChargeLv20.StunSeconds, ChargeLv20.KnockbackCM, ChargeLv20.ToughnessDamage, ChargeLv20.CooldownSeconds, ChargeLv20.StaminaCost,
                Model->CanBindQuickSkill(TEXT("shieldCharge")) ? 1 : 0));
    }

    // 8c. Unified Global Knockback Physics & ReceiveDirectedStun Audit
    {
        const float Dur100 = UMonsterCombatComponent::ComputeKnockbackDuration(100.f);
        const float Dur220 = UMonsterCombatComponent::ComputeKnockbackDuration(220.f);
        const float Dur360 = UMonsterCombatComponent::ComputeKnockbackDuration(360.f);
        const bool bDurCurveOk = FMath::IsNearlyEqual(Dur100, 0.15f, 0.005f)
            && Dur220 > Dur100 && Dur360 > Dur220 && Dur360 <= 0.305f;

        FActorSpawnParameters DummyParams;
        DummyParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        ANurseZombie* DummyVictim = World->SpawnActor<ANurseZombie>(FVector(500.f, 0.f, 200.f), FRotator::ZeroRotator, DummyParams);
        bool bNoFrame0Teleport = false;
        bool bStunAndPushSet = false;
        bool bCubicMoved = false;
        bool bTotalDistOk = false;
        float Frame0Delta = -1.f;
        float AfterTickDelta = -1.f;
        float TotalDelta = -1.f;
        float StunRem = 0.f;
        if (DummyVictim && DummyVictim->Combat)
        {
            if (!DummyVictim->HasActorBegunPlay()) DummyVictim->DispatchBeginPlay();
            if (auto* Move = DummyVictim->GetCharacterMovement()) Move->SetMovementMode(MOVE_Flying);
            auto* Combat = DummyVictim->Combat.Get();
            const FVector BeforeLoc = DummyVictim->GetActorLocation();
            Combat->ReceiveDirectedStun(nullptr, 1.8f, FVector(1.f, 0.f, 0.f), 260.f);
            Frame0Delta = FVector::Dist2D(BeforeLoc, DummyVictim->GetActorLocation());
            bNoFrame0Teleport = Frame0Delta < 1.f; // Eliminated legacy 20% instant teleport pop!
            StunRem = Combat->StunSecondsRemaining();
            bStunAndPushSet = Combat->bStunned && StunRem >= 1.65f;
            Combat->TickComponent(0.06f, LEVELTICK_All, nullptr);
            AfterTickDelta = FVector::Dist2D(BeforeLoc, DummyVictim->GetActorLocation());
            bCubicMoved = AfterTickDelta >= 120.f && AfterTickDelta <= 195.f;
            for (int32 Step = 0; Step < 12; ++Step)
                Combat->TickComponent(0.025f, LEVELTICK_All, nullptr);
            TotalDelta = FVector::Dist2D(BeforeLoc, DummyVictim->GetActorLocation());
            bTotalDistOk = FMath::IsNearlyEqual(TotalDelta, 260.f, 8.f);
            DummyVictim->Destroy();
        }
        Record(TEXT("knockback.unified_duration_and_cubic_physics"),
            bDurCurveOk && bNoFrame0Teleport && bStunAndPushSet && bCubicMoved && bTotalDistOk,
            FString::Printf(TEXT("dur(100=%.3fs 220=%.3fs 360=%.3fs) frame0Pop=%.2fcm tick60ms=%.1fcm total=%.1fcm stunned=%d stunRem=%.2fs"),
                Dur100, Dur220, Dur360, Frame0Delta, AfterTickDelta, TotalDelta, bStunAndPushSet ? 1 : 0, StunRem));
    }

    // 9. Shield Kinetic VFX Assets, Poly/Collision Budget & Zero-Idle-Tick Gate
    {
        auto* FanMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/FX/SM_ShieldSlam_FanArc.SM_ShieldSlam_FanArc"));
        auto* DomeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/FX/SM_ShieldBash_Dome.SM_ShieldBash_Dome"));
        auto* WakeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/FX/SM_ShieldCharge_Wake.SM_ShieldCharge_Wake"));
        auto* WaveMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/FX/M_ShieldKineticWave.M_ShieldKineticWave"));
        const int32 FanTris = (FanMesh && FanMesh->GetRenderData() && FanMesh->GetRenderData()->LODResources.Num() > 0)
            ? FanMesh->GetRenderData()->LODResources[0].GetNumTriangles() : -1;
        const int32 DomeTris = (DomeMesh && DomeMesh->GetRenderData() && DomeMesh->GetRenderData()->LODResources.Num() > 0)
            ? DomeMesh->GetRenderData()->LODResources[0].GetNumTriangles() : -1;
        const int32 WakeTris = (WakeMesh && WakeMesh->GetRenderData() && WakeMesh->GetRenderData()->LODResources.Num() > 0)
            ? WakeMesh->GetRenderData()->LODResources[0].GetNumTriangles() : -1;
        const int32 FanColl = (FanMesh && FanMesh->GetBodySetup()) ? FanMesh->GetBodySetup()->AggGeom.GetElementCount() : 0;
        const int32 DomeColl = (DomeMesh && DomeMesh->GetBodySetup()) ? DomeMesh->GetBodySetup()->AggGeom.GetElementCount() : 0;
        const int32 WakeColl = (WakeMesh && WakeMesh->GetBodySetup()) ? WakeMesh->GetBodySetup()->AggGeom.GetElementCount() : 0;
        const bool bMatOk = WaveMat && WaveMat->GetBlendMode() == BLEND_Translucent && WaveMat->IsTwoSided()
            && WaveMat->GetShadingModels().HasShadingModel(MSM_Unlit);
        const auto* CDO = GetDefault<UShieldImpactFXSubsystem>();
        const bool bIdleZeroTick = CDO && !CDO->IsTickable() && CDO->ActiveEffectCount() == 0;
        const bool bFxOk = FanMesh && DomeMesh && WakeMesh && bMatOk && bIdleZeroTick
            && FanTris > 0 && FanTris <= 350 && DomeTris > 0 && DomeTris <= 250 && WakeTris > 0 && WakeTris <= 300
            && FanColl == 0 && DomeColl == 0 && WakeColl == 0;
        Record(TEXT("fx.shield_kinetic_assets_and_pool_budget"), bFxOk,
            FString::Printf(TEXT("fan=%d(tris=%d coll=%d) dome=%d(tris=%d coll=%d) wake=%d(tris=%d coll=%d) matOk=%d idleTick=%d"),
                FanMesh ? 1 : 0, FanTris, FanColl, DomeMesh ? 1 : 0, DomeTris, DomeColl,
                WakeMesh ? 1 : 0, WakeTris, WakeColl, bMatOk ? 1 : 0, bIdleZeroTick ? 0 : 1));

        if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
        {
            ShieldFX->PrepareBackground();
            ShieldFX->EmitShieldChargePrep(FVector(0.f, 0.f, 150.f), FVector::ForwardVector, 60.f, nullptr);
            FActorSpawnParameters DummyP;
            DummyP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
            AActor* WakeHost = World->SpawnActor<AActor>(AActor::StaticClass(), FVector(0.f, 0.f, 150.f), FRotator::ZeroRotator, DummyP);
            if (WakeHost && !WakeHost->GetRootComponent())
            {
                auto* Root = NewObject<USceneComponent>(WakeHost);
                WakeHost->SetRootComponent(Root);
                Root->RegisterComponent();
            }
            const int32 WakeSlot = WakeHost ? ShieldFX->BeginShieldChargeWake(WakeHost, FVector::ForwardVector, 88.f, nullptr, false) : INDEX_NONE;
            for (int32 Step = 1; Step <= 6; ++Step)
            {
                if (WakeHost) WakeHost->SetActorLocation(FVector(55.f * float(Step), 0.f, 150.f));
                ShieldFX->UpdateShieldChargeWake(WakeSlot, 0.12f + 0.14f * float(Step));
                ShieldFX->Tick(0.03f);
            }
            ShieldFX->EndShieldChargeWake(WakeSlot, false);
            ShieldFX->EmitShieldChargeBurst(FVector(0.f, 0.f, 150.f), FVector::ForwardVector, 60.f, nullptr, false);
            ShieldFX->EmitWallSlamImpact(FVector(200.f, 0.f, 150.f), -FVector::ForwardVector, 1.f);
            const int32 PeakActive = ShieldFX->ActiveEffectCount();
            for (int32 Step = 0; Step < 40; ++Step)
                ShieldFX->Tick(0.04f);
            if (WakeHost) WakeHost->Destroy();
            const int32 FinalActive = ShieldFX->ActiveEffectCount();
            const bool bPoolCycleOk = ShieldFX->IsPrepared() && WakeSlot != INDEX_NONE && PeakActive > 0 && FinalActive == 0 && !ShieldFX->IsTickable();
            Record(TEXT("fx.shield_charge_and_wall_slam_pooled"), bPoolCycleOk,
                FString::Printf(TEXT("prepared=%d wakeSlot=%d peakActive=%d finalActive=%d idleTick=%d"),
                    ShieldFX->IsPrepared() ? 1 : 0, WakeSlot, PeakActive, FinalActive, ShieldFX->IsTickable() ? 1 : 0));
        }
    }

    int32 Passed = 0, Failed = 0;
    for (const auto& C : Checks) { if (C.bPassed) ++Passed; else ++Failed; }
    UE_LOG(LogTemp, Display, TEXT("ShieldReview SUMMARY: %d/%d passed, %d failures"), Passed, Checks.Num(), Failed);

    if (!OutputPath.IsEmpty())
    {
        TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
        Root->SetNumberField(TEXT("passed"), Passed);
        Root->SetNumberField(TEXT("failed"), Failed);
        Root->SetNumberField(TEXT("total"), Checks.Num());
        TArray<TSharedPtr<FJsonValue>> Arr;
        for (const auto& C : Checks)
        {
            TSharedRef<FJsonObject> Entry = MakeShared<FJsonObject>();
            Entry->SetStringField(TEXT("name"), C.Name);
            Entry->SetBoolField(TEXT("passed"), C.bPassed);
            Entry->SetStringField(TEXT("detail"), C.Detail);
            Arr.Add(MakeShared<FJsonValueObject>(Entry));
        }
        Root->SetArrayField(TEXT("checks"), Arr);
        FString JsonOut;
        FJsonSerializer::Serialize(Root, TJsonWriterFactory<>::Create(&JsonOut));
        FFileHelper::SaveStringToFile(JsonOut, *OutputPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    }
    CleanupGI();
    return Failed == 0;
}

static FAutoConsoleCommandWithWorldAndArgs GShieldReviewCmd(
    TEXT("fps.shield.Review"),
    TEXT("Run automated validation suite for the Shield weapon category and Wooden Buckler. Optional arg: output json path."),
    FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
    {
        const FString OutPath = Args.Num() > 0 ? Args[0] : FString();
        RunShieldReview(World, OutPath);
    }));

#if WITH_EDITOR
static void RunShield3PVisualQA(UWorld* World, const FString& OutDir)
{
    if (!World || OutDir.IsEmpty()) return;
    IFileManager::Get().MakeDirectory(*OutDir, true);

    FString JsonText;
    TSharedPtr<FJsonObject> Config;
    if (!FFileHelper::LoadFileToString(JsonText, *(FPaths::ProjectContentDir() / TEXT("ColdSteelData/player_body.json")))
        || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(JsonText), Config) || !Config)
    {
        UE_LOG(LogTemp, Error, TEXT("Shield3PQA: failed loading player_body.json"));
        return;
    }

    auto* BodyAsset = LoadObject<USkeletalMesh>(nullptr, *Config->GetStringField(TEXT("body_mesh")));
    auto* BucklerMesh = LoadObject<UStaticMesh>(nullptr, OffhandShieldAssets::BucklerMesh);
    auto* WakeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/FX/SM_ShieldCharge_Wake.SM_ShieldCharge_Wake"));
    auto* WaveMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/FX/M_ShieldKineticWave.M_ShieldKineticWave"));
    auto* PlaneMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
    auto* CubeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
    auto* StoneMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Dungeons/AtmosphereV2/Materials/M_AncientStone.M_AncientStone"));
    if (!StoneMat) StoneMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/EngineMaterials/WorldGridMaterial.WorldGridMaterial"));
    if (!BodyAsset || !BucklerMesh)
    {
        UE_LOG(LogTemp, Error, TEXT("Shield3PQA: missing body or buckler mesh"));
        return;
    }

    TArray<AActor*> Spawned;
    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    SP.ObjectFlags |= RF_Transient;

    const FVector Base(0.f, 0.f, 4400.f);

    // Stage floor + rear reference columns so both 3P silhouette and Wake optical refraction read unmistakably!
    auto SpawnSM = [&](UStaticMesh* Mesh, UMaterialInterface* Mat, const FVector& Loc, const FRotator& Rot, const FVector& Scale, bool bShadow) -> AStaticMeshActor*
    {
        auto* A = World->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), Loc, Rot, SP);
        if (!A) return nullptr;
        auto* C = A->GetStaticMeshComponent();
        C->SetMobility(EComponentMobility::Movable);
        C->SetStaticMesh(Mesh);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetCastShadow(bShadow);
        if (Mat) C->SetMaterial(0, Mat);
        A->SetActorScale3D(Scale);
        Spawned.Add(A);
        return A;
    };

    if (PlaneMesh) SpawnSM(PlaneMesh, StoneMat, Base, FRotator::ZeroRotator, FVector(8.f, 8.f, 1.f), true);
    if (CubeMesh)
    {
        // High-contrast stone wall + columns positioned behind the character (+Y & -X) AND ahead (+X) for 1P refraction!
        SpawnSM(CubeMesh, StoneMat, Base + FVector(0.f, 220.f, 140.f), FRotator::ZeroRotator, FVector(6.f, 0.25f, 3.0f), true);
        SpawnSM(CubeMesh, StoneMat, Base + FVector(-220.f, 0.f, 140.f), FRotator::ZeroRotator, FVector(0.25f, 5.f, 3.0f), true);
        SpawnSM(CubeMesh, StoneMat, Base + FVector(280.f, 0.f, 140.f), FRotator::ZeroRotator, FVector(0.25f, 5.f, 3.0f), true);
        for (float Px : { -140.f, -50.f, 40.f, 130.f })
            SpawnSM(CubeMesh, StoneMat, Base + FVector(Px, 175.f, 130.f), FRotator::ZeroRotator, FVector(0.24f, 0.24f, 2.7f), true);
        for (float Py : { -120.f, -40.f, 40.f, 120.f })
            SpawnSM(CubeMesh, StoneMat, Base + FVector(220.f, Py, 130.f), FRotator::ZeroRotator, FVector(0.24f, 0.24f, 2.7f), true);
    }

    if (auto* Sun = World->SpawnActor<ADirectionalLight>(ADirectionalLight::StaticClass(), Base + FVector(0.f, 0.f, 500.f), FRotator(-38.f, 135.f, 0.f), SP))
    {
        Sun->GetLightComponent()->SetMobility(EComponentMobility::Movable);
        Sun->GetLightComponent()->SetIntensity(4.8f);
        Spawned.Add(Sun);
    }
    if (auto* Sky = World->SpawnActor<ASkyLight>(ASkyLight::StaticClass(), Base + FVector(0.f, 0.f, 400.f), FRotator::ZeroRotator, SP))
    {
        if (auto* SC = Cast<USkyLightComponent>(Sky->GetLightComponent()))
        {
            SC->SetMobility(EComponentMobility::Movable);
            SC->bRealTimeCapture = false;
            SC->SetIntensity(1.35f);
            SC->RecaptureSky();
        }
        Spawned.Add(Sky);
    }

    // Spawn standalone rigged character body facing +X (body mesh -90 yaw so mesh +Y points world +X!).
    AActor* StageActor = World->SpawnActor<AActor>(AActor::StaticClass(), Base, FRotator::ZeroRotator, SP);
    Spawned.Add(StageActor);
    auto* BodyMesh = NewObject<USkeletalMeshComponent>(StageActor, NAME_None, RF_Transient);
    StageActor->SetRootComponent(BodyMesh);
    StageActor->AddInstanceComponent(BodyMesh);
    BodyMesh->SetSkeletalMeshAsset(BodyAsset);
    BodyMesh->SetWorldLocationAndRotation(Base, FRotator(0.f, -90.f, 0.f));
    BodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BodyMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    BodyMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    BodyMesh->SetAnimInstanceClass(UFPSPlayerBodyAnimInstance::StaticClass());
    BodyMesh->RegisterComponentWithWorld(World);

    auto* Anim = Cast<UFPSPlayerBodyAnimInstance>(BodyMesh->GetAnimInstance());
    if (Anim)
    {
        const TArray<TSharedPtr<FJsonValue>>* ScaleArr = nullptr;
        if (Config->TryGetArrayField(TEXT("pose_scale"), ScaleArr) && ScaleArr->Num() == 3)
            Anim->PoseScale = FVector((*ScaleArr)[0]->AsNumber(), (*ScaleArr)[1]->AsNumber(), (*ScaleArr)[2]->AsNumber());
        const TSharedPtr<FJsonObject>* ClipsObj = nullptr;
        if (Config->TryGetObjectField(TEXT("clips"), ClipsObj))
            for (const auto& Pair : (*ClipsObj)->Values)
                if (!Pair.Key.ToView().StartsWith(TEXT("Forge.")))
                    if (auto* Seq = LoadObject<UAnimSequence>(nullptr, *Pair.Value->AsString()))
                        Anim->Clips.Add(FName(*Pair.Key), Seq);
        Anim->bShieldEquipment = true;
        Anim->EquipmentGripHands = 2;
        Anim->BodyState.Family = TEXT("Unarmed");
    }

    auto* ShieldMesh = NewObject<UStaticMeshComponent>(StageActor, NAME_None, RF_Transient);
    StageActor->AddInstanceComponent(ShieldMesh);
    ShieldMesh->SetStaticMesh(BucklerMesh);
    ShieldMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    ShieldMesh->AttachToComponent(BodyMesh, FAttachmentTransformRules::KeepRelativeTransform, TEXT("hand_l"));
    ShieldMesh->SetRelativeTransform(OffhandShieldAssets::ShieldInHandL());
    ShieldMesh->RegisterComponentWithWorld(World);

    // Optional Charge Wake preview mesh attached along world +X (facing direction of character).
    UStaticMeshComponent* WakeComp = nullptr;
    UMaterialInstanceDynamic* WakeMID = nullptr;
    if (WakeMesh && WaveMat)
    {
        WakeComp = NewObject<UStaticMeshComponent>(StageActor, NAME_None, RF_Transient);
        StageActor->AddInstanceComponent(WakeComp);
        WakeComp->SetStaticMesh(WakeMesh);
        WakeComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        WakeComp->SetCastShadow(false);
        WakeComp->SetVisibility(false);
        WakeComp->RegisterComponentWithWorld(World);
        WakeMID = WakeComp->CreateDynamicMaterialInstance(0, WaveMat);
    }

    UTextureRenderTarget2D* RT = UKismetRenderingLibrary::CreateRenderTarget2D(World, 640, 480, RTF_RGBA8_SRGB);
    auto* CapActor = World->SpawnActor<ASceneCapture2D>(ASceneCapture2D::StaticClass(), Base, FRotator::ZeroRotator, SP);
    Spawned.Add(CapActor);
    auto* Cap = CapActor ? CapActor->GetCaptureComponent2D() : nullptr;
    if (Cap && RT && Anim)
    {
        Cap->TextureTarget = RT;
        Cap->CaptureSource = SCS_FinalColorLDR;
        Cap->bCaptureEveryFrame = false;
        Cap->bCaptureOnMovement = false;
        Cap->bAlwaysPersistRenderingState = true;
        Cap->FOVAngle = 54.f;
        Cap->PostProcessBlendWeight = 1.f;
        Cap->PostProcessSettings.bOverride_AutoExposureMethod = true;
        Cap->PostProcessSettings.AutoExposureMethod = AEM_Manual;
        Cap->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
        Cap->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
        Cap->PostProcessSettings.bOverride_AutoExposureBias = true;
        Cap->PostProcessSettings.AutoExposureBias = 0.2f;

        auto SetPose = [&](uint8 Mode, float Prog, float InSpeed, int32 Steps, float StepDt = 0.025f)
        {
            Anim->BodyState.ShieldPose = Mode;
            Anim->BodyState.ShieldPoseProgress = Prog;
            Anim->Speed = InSpeed;
            Anim->Direction = 0.f;
            for (int32 I = 0; I < Steps; ++I)
            {
                Anim->Clock += StepDt;
                Anim->NativeUpdateAnimation(StepDt);
                BodyMesh->TickAnimation(StepDt, false);
                BodyMesh->RefreshBoneTransforms();
                BodyMesh->UpdateComponentToWorld();
                BodyMesh->UpdateChildTransforms();
            }
        };
        auto Snap = [&](const TCHAR* FileName, const FVector& CamOff, const FVector& TargetOff, float Fov = 54.f)
        {
            Cap->FOVAngle = Fov;
            const FVector CamPos = Base + CamOff;
            const FRotator Look = UKismetMathLibrary::FindLookAtRotation(CamPos, Base + TargetOff);
            CapActor->SetActorLocationAndRotation(CamPos, Look, false, nullptr, ETeleportType::TeleportPhysics);
            if (!UApartmentExteriorAuthoringTools::RenderCommandletCamera(Cap, 8))
                for (int32 K = 0; K < 4; ++K) Cap->CaptureScene();
            UKismetRenderingLibrary::ExportRenderTarget(World, RT, OutDir, FileName);
            UE_LOG(LogTemp, Display, TEXT("SHIELD_3P_QA_SHOT %s/%s"), *OutDir, FileName);
        };

        // Character faces world +X, left side is -Y, right side is +Y, up is +Z (head ~172 cm).
        // 1-2. Idle Carry (Front 3/4 + Left Side)
        SetPose(0, 0.f, 0.f, 18);
        Snap(TEXT("01_3P_Idle_Front3Q.png"), FVector(190.f, -115.f, 128.f), FVector(0.f, 0.f, 96.f));
        Snap(TEXT("02_3P_Idle_Side.png"), FVector(30.f, -220.f, 120.f), FVector(0.f, 0.f, 96.f));

        // 3-4. Guard (Front 3/4 + Side)
        SetPose(3, 1.f, 0.f, 18);
        Snap(TEXT("03_3P_Guard_Front3Q.png"), FVector(195.f, -110.f, 128.f), FVector(0.f, 0.f, 96.f));
        Snap(TEXT("04_3P_Guard_Side.png"), FVector(35.f, -225.f, 120.f), FVector(0.f, 0.f, 96.f));

        // 5-6. Quick Shield Bash Peak (Front 3/4 + Side)
        SetPose(6, 0.22f, 0.f, 18);
        Snap(TEXT("05_3P_Bash_Front3Q.png"), FVector(205.f, -115.f, 128.f), FVector(10.f, 0.f, 96.f));
        Snap(TEXT("06_3P_Bash_Side.png"), FVector(45.f, -230.f, 120.f), FVector(10.f, 0.f, 96.f));

        // 7-8. Shield Slam Windup & Outward Apex
        SetPose(7, 0.145f, 0.f, 18);
        Snap(TEXT("07_3P_Slam_Windup.png"), FVector(205.f, -110.f, 130.f), FVector(0.f, 0.f, 98.f));
        SetPose(7, 0.285f, 0.f, 18);
        Snap(TEXT("08_3P_Slam_Apex.png"), FVector(215.f, -125.f, 132.f), FVector(0.f, -12.f, 98.f));

        // 9-11. Shield Charge: Prep Brace Crouch, Mid-Rush Running Legs (Speed=860 cm/s!), Terminal Brake Stance
        SetPose(8, 0.19f, 0.f, 18);
        Snap(TEXT("09_3P_Charge_PrepBrace.png"), FVector(175.f, -155.f, 118.f), FVector(5.f, 0.f, 90.f));
        SetPose(8, 0.48f, 860.f, 22, 0.022f);
        Snap(TEXT("10_3P_Charge_RushLegs.png"), FVector(135.f, -205.f, 118.f), FVector(5.f, 0.f, 92.f));
        SetPose(8, 0.74f, 0.f, 18);
        Snap(TEXT("11_3P_Charge_Brake.png"), FVector(165.f, -175.f, 118.f), FVector(5.f, 0.f, 90.f));

        // 12-14. Shield Charge Aerodynamic Bow-Shroud VFX (Launch subtle vs Peak full 3P vs 1P clear-center view)
        if (WakeComp && WakeMID)
        {
            WakeComp->SetVisibility(true);
            WakeComp->SetWorldLocationAndRotation(Base + FVector(36.f, 0.f, 128.f), FRotator::ZeroRotator);
            WakeMID->SetScalarParameterValue(TEXT("ModeDome"), 0.f);
            WakeMID->SetScalarParameterValue(TEXT("ModeWake"), 1.f);
            WakeMID->SetScalarParameterValue(TEXT("Seed"), 0.27f);

            // Launch (SpeedAlpha = 0.16): crisp, restrained start compression (no giant O-ring!)
            SetPose(8, 0.26f, 240.f, 10, 0.022f);
            WakeComp->SetWorldScale3D(FVector(0.55f, 0.85f, 0.85f));
            WakeMID->SetScalarParameterValue(TEXT("SweepHead"), 0.18f);
            WakeMID->SetScalarParameterValue(TEXT("AgeNorm"), 0.24f);
            WakeMID->SetScalarParameterValue(TEXT("Fade"), 0.65f);
            WakeMID->SetScalarParameterValue(TEXT("RefractionStrength"), 0.046f);
            WakeMID->SetScalarParameterValue(TEXT("EdgeStrength"), 0.40f);
            Snap(TEXT("12_FX_ChargeWake_Launch3P.png"), FVector(165.f, -185.f, 125.f), FVector(0.f, 0.f, 105.f), 58.f);

            // Peak Rush (SpeedAlpha = 0.96): crisp streaming aerodynamic wind ribbons peeling off the buckler rim!
            SetPose(8, 0.56f, 1050.f, 14, 0.022f);
            WakeComp->SetWorldScale3D(FVector(1.06f, 1.01f, 1.01f));
            WakeMID->SetScalarParameterValue(TEXT("SweepHead"), 0.96f);
            WakeMID->SetScalarParameterValue(TEXT("AgeNorm"), 1.35f);
            WakeMID->SetScalarParameterValue(TEXT("Fade"), 1.0f);
            WakeMID->SetScalarParameterValue(TEXT("RefractionStrength"), 0.064f);
            WakeMID->SetScalarParameterValue(TEXT("EdgeStrength"), 0.56f);
            Snap(TEXT("13_FX_ChargeWake_Peak3P.png"), FVector(165.f, -195.f, 125.f), FVector(-15.f, 0.f, 105.f), 60.f);

            // 1P Eye-Level View looking straight through the open center (verifying peripheral speed-lines & crystal-clear center!)
            BodyMesh->SetVisibility(false, true);
            WakeComp->SetWorldLocationAndRotation(Base + FVector(30.f, 0.f, 126.f), FRotator::ZeroRotator);
            WakeComp->SetWorldScale3D(FVector(1.06f, 1.12f, 1.12f));
            WakeMID->SetScalarParameterValue(TEXT("RefractionStrength"), 0.068f);
            WakeMID->SetScalarParameterValue(TEXT("EdgeStrength"), 0.44f);
            Snap(TEXT("14_FX_ChargeWake_Peak1P.png"), FVector(-8.f, 0.f, 140.f), FVector(220.f, 0.f, 134.f), 82.f);
            BodyMesh->SetVisibility(true, true);
            WakeComp->SetVisibility(false);
        }
    }

    for (int32 I = Spawned.Num() - 1; I >= 0; --I)
        if (IsValid(Spawned[I])) Spawned[I]->Destroy();
    UE_LOG(LogTemp, Display, TEXT("SHIELD_3P_QA_DONE %s"), *OutDir);
}

static FAutoConsoleCommandWithWorldAndArgs GShield3PQACmd(
    TEXT("fps.shield.Capture3PQA"),
    TEXT("Capture headless D3D12 3P Shield poses, Charge legs, and ChargeWake VFX screenshots. Arg: output directory."),
    FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
    {
        const FString OutDir = Args.Num() > 0 ? Args[0] : (FPaths::ProjectSavedDir() / TEXT("Shield3PQA"));
        RunShield3PVisualQA(World, OutDir);
    }));
#endif
}
