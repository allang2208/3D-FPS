#pragma once

#include "CoreMinimal.h"
#include "NewPlayerTutorialTypes.generated.h"

UENUM()
enum class ENewPlayerTutorialStage : uint8
{
    Inactive = 0,
    MoveAndAttack = 1,
    CombatTutorial = 2,
    LootDropsTutorial = 3,
    FirstAidBlacksmith = 4,
    TalkToBlacksmith = 5,
    EquipAndSwitchSword = 6,
    SkillCombatTutorial = 7,
    TalkBlacksmithLevelUp = 8,
    AttributePointsTutorial = 9,
    PotionBagTutorial = 10,
    PotionQuickbarTutorial = 11,
    VisitChapel = 12,
    // Permanent high sentinel so future stage insertions never shift Completed in existing saves.
    Completed = 255
};

USTRUCT()
struct FNewPlayerTutorialState
{
    GENERATED_BODY()

    static constexpr uint32 FlagGiftGranted = 1u << 0;
    static constexpr uint32 FlagBagPotionUsed = 1u << 1;
    static constexpr uint32 FlagQuickbarPotionBound = 1u << 2;
    static constexpr uint32 FlagQuickbarPotionUsed = 1u << 3;
    static constexpr uint32 FlagLootPickedUp = 1u << 4;
    static constexpr uint32 FlagSwordEquipped = 1u << 5;
    static constexpr uint32 FlagSwordSwitched = 1u << 6;
    static constexpr uint32 FlagSkillsTaught = 1u << 7;
    static constexpr uint32 FlagHeavyStrikeUsed = 1u << 8;
    static constexpr uint32 FlagDashAttackUsed = 1u << 9;
    static constexpr uint32 FlagSkillRewardLevelGranted = 1u << 10;
    static constexpr uint32 FlagAttributePointsAllocated = 1u << 11;

    UPROPERTY() uint8 Stage = 0;
    UPROPERTY() uint8 DefeatedMask = 0;
    UPROPERTY() uint32 Flags = 0;
    UPROPERTY() uint32 Generation = 0;
    UPROPERTY() uint32 Revision = 0;

    ENewPlayerTutorialStage GetStage() const
    {
        if (Stage == static_cast<uint8>(ENewPlayerTutorialStage::Completed))
        {
            return ENewPlayerTutorialStage::Completed;
        }
        return Stage <= static_cast<uint8>(ENewPlayerTutorialStage::VisitChapel)
            ? static_cast<ENewPlayerTutorialStage>(Stage)
            : ENewPlayerTutorialStage::Inactive;
    }

    bool IsActive() const
    {
        const ENewPlayerTutorialStage S = GetStage();
        return S >= ENewPlayerTutorialStage::MoveAndAttack && S <= ENewPlayerTutorialStage::VisitChapel;
    }

    bool IsBarrierActive() const
    {
        const ENewPlayerTutorialStage S = GetStage();
        return S >= ENewPlayerTutorialStage::MoveAndAttack && S <= ENewPlayerTutorialStage::PotionQuickbarTutorial;
    }

    bool IsPotionTutorial() const
    {
        const ENewPlayerTutorialStage S = GetStage();
        return S == ENewPlayerTutorialStage::PotionBagTutorial || S == ENewPlayerTutorialStage::PotionQuickbarTutorial;
    }

    bool IsStatusTutorial() const
    {
        return GetStage() == ENewPlayerTutorialStage::AttributePointsTutorial;
    }

    bool IsInventoryTutorial() const
    {
        const ENewPlayerTutorialStage S = GetStage();
        return S == ENewPlayerTutorialStage::EquipAndSwitchSword
            || S == ENewPlayerTutorialStage::AttributePointsTutorial
            || S == ENewPlayerTutorialStage::PotionBagTutorial
            || S == ENewPlayerTutorialStage::PotionQuickbarTutorial;
    }

    bool HasFlag(uint32 Flag) const
    {
        return (Flags & Flag) != 0u;
    }

    bool IsCompleted() const
    {
        return GetStage() == ENewPlayerTutorialStage::Completed;
    }

    int32 DefeatedCount() const
    {
        int32 Count = 0;
        for (int32 i = 0; i < 3; ++i)
        {
            if ((DefeatedMask & (1u << i)) != 0u) ++Count;
        }
        return Count;
    }

    bool AreAllZombiesDefeated() const
    {
        return (DefeatedMask & 0x7u) == 0x7u;
    }

    int32 Wave2DefeatedCount() const
    {
        int32 Count = 0;
        for (int32 i = 0; i < 2; ++i)
        {
            if ((DefeatedMask & (1u << (3 + i))) != 0u) ++Count;
        }
        return Count;
    }

    bool AreWave2ZombiesDefeated() const
    {
        return (DefeatedMask & 0x18u) == 0x18u;
    }
};

namespace NewPlayerTutorial
{
    inline const FName TaskId(TEXT("tutorial.village_arrival"));
    inline const FName ObjMoveAndAttack(TEXT("move_and_attack"));
    inline const FName ObjDefeatZombies(TEXT("defeat_miner_zombies"));
    inline const FName ObjLootDrops(TEXT("loot_miner_drops"));
    inline const FName ObjFirstAidBlacksmith(TEXT("first_aid_blacksmith"));
    inline const FName ObjTalkBlacksmith(TEXT("talk_to_blacksmith"));
    inline const FName ObjEquipSwitchSword(TEXT("equip_switch_greatsword"));
    inline const FName ObjSkillCombat(TEXT("practice_heavy_and_dash"));
    inline const FName ObjTalkBlacksmithLevelUp(TEXT("talk_blacksmith_levelup"));
    inline const FName ObjAllocateAttributes(TEXT("allocate_attribute_points"));
    inline const FName ObjPotionBag(TEXT("use_potion_from_bag"));
    inline const FName ObjPotionQuickbar(TEXT("use_potion_from_quickbar"));
    inline const FName ObjVisitChapel(TEXT("visit_chapel"));

    inline const FString GiftWeaponId(TEXT("ue_forged_steel_greatsword"));
    inline const FString GiftPotionId(TEXT("hp_potion"));
    inline constexpr int64 GiftPotionCount = 2;
    inline const FName SkillHeavyStrike(TEXT("heavyStrike"));
    inline const FName SkillDashAttack(TEXT("dashAttack"));

    inline const TCHAR* ZombieDropIds[3] = { TEXT("iron_ore"), TEXT("copper_ore"), TEXT("stone") };

    enum class EPotionActionKind : uint8
    {
        UsedFromBackpack = 1,
        BoundToQuickbar = 2,
        UsedFromQuickbar = 3,
        PickedUpLootWithZ = 4,
        EquippedGiftSword = 5,
        SwitchedWeaponWithWheel = 6,
        UsedHeavyStrike = 7,
        UsedDashAttack = 8,
        AllocatedAttributePoint = 9
    };

    enum class EInventoryHighlightMode : uint8
    {
        None = 0,
        EquipGreatsword = 1,
        BagPotion = 2,
        DragPotionToQuickbar = 3
    };

    inline const FName TagBlacksmith(TEXT("NewPlayerTutorial.Blacksmith"));
    inline const FName TagBlacksmithBeacon(TEXT("NewPlayerTutorial.BlacksmithBeacon"));
    inline const FName TagMinerZombie(TEXT("NewPlayerTutorial.MinerZombie"));
    inline const FName TagArenaBarrier(TEXT("NewPlayerTutorial.ArenaBarrier"));
    inline constexpr const TCHAR* BlacksmithBeaconMeshPath =
        TEXT("/Game/Dungeons/UniversalEvents/VFX/SM_DungeonEvent_GoldPillar.SM_DungeonEvent_GoldPillar");

    inline constexpr int32 ZombieCount = 3;
    inline constexpr uint8 AllZombiesMask = 0x7u;
    inline constexpr int32 Wave2ZombieCount = 2;
    inline constexpr uint8 Wave2ZombiesMask = 0x18u;
    inline constexpr uint8 AllEncounterZombiesMask = 0x1Fu;

    // L_ForestPathVillage local village coordinates (cm, via VillageSite.World(X, Y)).
    inline const FVector2D TavernSpawnLocal(-1264.0, 1995.0);
    inline const FVector2D BlacksmithDoorLocal(-3100.0, -470.0);
    inline const FVector2D BlacksmithNpcLocal(-3140.0, -330.0);
    inline const FVector2D ZombieSpawnsLocal[ZombieCount] = {
        FVector2D(-2820.0, -140.0),
        FVector2D(-3120.0,  -20.0),
        FVector2D(-3440.0, -150.0)
    };
    // Wave-2 skill practice spawns along the wide main street toward the Village West Gate (-4600, 0).
    inline const FVector2D Wave2ZombieSpawnsLocal[Wave2ZombieCount] = {
        FVector2D(-3920.0, -55.0),
        FVector2D(-4140.0,  65.0)
    };
    // Alternate open-road Wave-2 spawns east of the Blacksmith yard if a player stands within 6m of the West Gate spawns.
    inline const FVector2D Wave2AltSpawnsLocal[Wave2ZombieCount] = {
        FVector2D(-2280.0, 260.0),
        FVector2D(-2060.0, 410.0)
    };

    inline constexpr double ArenaRadiusCm = 3450.0;
    inline constexpr double CombatTriggerRadiusCm = 1850.0;
    inline constexpr double ZombieInitialAggroCm = 1500.0;
    inline constexpr double ZombieCombatAggroCm = 2600.0;
    inline constexpr double Wave2MinSafeSpawnDistCm = 600.0;
    // Tuned for blank-slate Lv1 unarmed punching against MinerZombie (Def=31 -> 13 dmg/punch -> exact 3 punches = 39 HP).
    inline constexpr float TutorialZombieHealth = 39.0f;
    inline constexpr float TutorialZombieDamage = 5.0f;
    // Tuned for Forged Steel Greatsword Lv1 practice against MinerZombie (Def=31, 60/91 mitigation):
    // Light slash ~91 dmg (2 hits), Dash Attack ~164 dmg (1-shot), Heavy Strike ~229 dmg (1-shot).
    inline constexpr float Wave2ZombieHealth = 140.0f;
    inline constexpr float Wave2ZombieDamage = 6.0f;
    inline constexpr int32 TutorialZombieLevel = 1;
}
