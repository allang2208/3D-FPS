#pragma once
#include "CoreMinimal.h"
#include "../Weapons/StarMarrowSpell.h"

enum class EFireballOrigin : uint8 { Spell, ElementalArrow, Weapon };

struct FFireballTuning
{
    float MagicBase=8.5f, MagicPerLevel=.5f;
    float UnitsToCM=1.5f, RadiusBase=80, RadiusPerLevel=5, Speed=1600, Range=1200;
    /** Downward acceleration of the flying orb, cm/s². 0 keeps the old straight shot. */
    float Gravity=400;
    float RadiusScale=1.65f;
    float ManaCost=50, ManaCostPerLevel=2, Cooldown=12, MinimumCooldown=8, HoverDuration=30;
    int32 HitExperience=8, MultiHitExperience=20, MultiKillExperience=20;
};

// One immutable cast: later level-ups and equipment/attribute changes do not alter it.
struct FFireballCast
{
    FStarMarrowSpell StarMarrow;
    // A corpse-centered blast can start inside the victim's ragdoll.
    TWeakObjectPtr<AActor> BlastOriginActor;
    float CriticalChance=0, CriticalDamageBonus=0, MagicPenetration=0, MagicDamageBonus=0;
    // Radius is the single world-space extent shared by damage and impact presentation.
    float Damage=0, Radius=0, Speed=0, Range=0, MagicMultiplier=0;
    float Gravity=400;
    float ManaCost=50, Cooldown=12, HoverDuration=30;
    float CastSpeed=1,CastHasteStacks=0,CastHasteDuration=5;
    float BurnMagicAttack=0,BurnMultiplier=0,BurnSeconds=3,BurnTick=.5f;
    // Specialization (skill-tree.json, 2026-11-28): straight flight + speed, ignite burn, quake aftershock, molten overcharge.
    float DropDelay=0;
    int32 SpecBurnStacks=0;
    float SpecBurnMagicAttack=0,SpecBurnSeconds=3.5f,SpecBurnMultiplier=.5f;
    float AftershockDelay=.6f,AftershockDamage=0;
    bool bMoltenCoreEnabled=false;
    float MoltenChargeSeconds=3.f,MoltenDamageBonus=.25f,MoltenRadiusBonus=.20f;
    bool bGrantChain=false;
};
