#pragma once
#include "ColdSteelInventoryTypes.h"

namespace ColdSteelProfileRecovery
{
void LoadedAmmo(FColdSteelItem& Into,const FColdSteelItem& From);
inline void MartialCooldowns(FColdSteelProfile& Into,const FColdSteelProfile& From,float Age=0.f)
{
    if(From.MartialCooldownRevision<Into.MartialCooldownRevision)return;
    const bool Newer=From.MartialCooldownRevision>Into.MartialCooldownRevision;
    const float Whirlwind=FMath::Max(0.f,From.WhirlwindCooldown-Age);
    const float Uppercut=FMath::Max(0.f,From.SwordUppercutCooldown-Age);
    const float ChainSlash=FMath::Max(0.f,From.ChainSlashCooldown-Age);
    const float LeapStrike=FMath::Max(0.f,From.LeapStrikeCooldown-Age);
    const float ShadowStep=FMath::Max(0.f,From.ShadowStepCooldown-Age);
    const float ShieldSlam=FMath::Max(0.f,From.ShieldSlamCooldown-Age);
    const float ShieldCharge=FMath::Max(0.f,From.ShieldChargeCooldown-Age);
    const float ShieldThrow=FMath::Max(0.f,From.ShieldThrowCooldown-Age);
    Into.ChainSlashCooldown=Newer?ChainSlash:FMath::Min(Into.ChainSlashCooldown,ChainSlash);
    Into.LeapStrikeCooldown=Newer?LeapStrike:FMath::Min(Into.LeapStrikeCooldown,LeapStrike);
    Into.ShadowStepCooldown=Newer?ShadowStep:FMath::Min(Into.ShadowStepCooldown,ShadowStep);
    Into.ShieldSlamCooldown=Newer?ShieldSlam:FMath::Min(Into.ShieldSlamCooldown,ShieldSlam);
    Into.ShieldChargeCooldown=Newer?ShieldCharge:FMath::Min(Into.ShieldChargeCooldown,ShieldCharge);
    Into.ShieldThrowCooldown=Newer?ShieldThrow:FMath::Min(Into.ShieldThrowCooldown,ShieldThrow);
    Into.WhirlwindCooldown=Newer?Whirlwind:FMath::Min(Into.WhirlwindCooldown,Whirlwind);
    Into.SwordUppercutCooldown=Newer?Uppercut:FMath::Min(Into.SwordUppercutCooldown,Uppercut);
    if(Newer)
    {
        Into.WhirlwindCooldownDuration=From.WhirlwindCooldownDuration;
        Into.SwordUppercutCooldownDuration=From.SwordUppercutCooldownDuration;
        Into.ChainSlashCooldownDuration=From.ChainSlashCooldownDuration;
        Into.LeapStrikeCooldownDuration=From.LeapStrikeCooldownDuration;
        Into.ShadowStepCooldownDuration=From.ShadowStepCooldownDuration;
        Into.ShieldSlamCooldownDuration=From.ShieldSlamCooldownDuration;
        Into.ShieldChargeCooldownDuration=From.ShieldChargeCooldownDuration;
        Into.ShieldThrowCooldownDuration=From.ShieldThrowCooldownDuration;
        Into.MartialCooldownRevision=From.MartialCooldownRevision;
    }
}

// Only these spells use the server cast RPC. Melee action clocks keep their existing owner.
inline void NetworkSpells(FColdSteelProfile& Into,const FColdSteelProfile& From,float Age=0.f)
{
    const auto Remaining=[Age](float Value,bool Reserved=false){return FMath::Max(0.f,Value-(Reserved?0.f:Age));};
    Into.FireballCooldown=Remaining(From.FireballCooldown,From.bFireballReserved);Into.FireballCooldownDuration=From.FireballCooldownDuration;
    Into.IceSpikeCooldown=Remaining(From.IceSpikeCooldown,From.bIceSpikeReserved);Into.IceSpikeCooldownDuration=From.IceSpikeCooldownDuration;
    Into.LightningCooldown=Remaining(From.LightningCooldown);Into.LightningCooldownDuration=From.LightningCooldownDuration;
    Into.HolyLightCooldown=Remaining(From.HolyLightCooldown);Into.HolyLightCooldownDuration=From.HolyLightCooldownDuration;
    Into.SanctuaryDomainCooldown=Remaining(From.SanctuaryDomainCooldown);Into.SanctuaryDomainCooldownDuration=From.SanctuaryDomainCooldownDuration;
    Into.MeteorCooldown=Remaining(From.MeteorCooldown);Into.MeteorCooldownDuration=From.MeteorCooldownDuration;
    Into.FlameArmorCooldown=Remaining(From.FlameArmorCooldown);Into.FlameArmorCooldownDuration=From.FlameArmorCooldownDuration;
    Into.IceArmorCooldown=Remaining(From.IceArmorCooldown);Into.IceArmorCooldownDuration=From.IceArmorCooldownDuration;
    Into.LightningHasteCooldown=Remaining(From.LightningHasteCooldown);Into.LightningHasteCooldownDuration=From.LightningHasteCooldownDuration;
    Into.DragonBreathCooldown=Remaining(From.DragonBreathCooldown,From.bDragonBreathReserved);Into.DragonBreathCooldownDuration=From.DragonBreathCooldownDuration;
    Into.IceWallCooldown=Remaining(From.IceWallCooldown,From.bIceWallReserved);Into.IceWallCooldownDuration=From.IceWallCooldownDuration;
    Into.BlizzardCooldown=Remaining(From.BlizzardCooldown,From.bBlizzardReserved);Into.BlizzardCooldownDuration=From.BlizzardCooldownDuration;
    Into.AbsoluteZeroCooldown=Remaining(From.AbsoluteZeroCooldown,From.bAbsoluteZeroReserved);Into.AbsoluteZeroCooldownDuration=From.AbsoluteZeroCooldownDuration;
    Into.FireTornadoCooldown=Remaining(From.FireTornadoCooldown,From.bFireTornadoReserved);Into.FireTornadoCooldownDuration=From.FireTornadoCooldownDuration;
    Into.ThunderJudgmentCooldown=Remaining(From.ThunderJudgmentCooldown,From.bThunderJudgmentReserved);Into.ThunderJudgmentCooldownDuration=From.ThunderJudgmentCooldownDuration;
    Into.bFireballReserved=From.bFireballReserved;
    Into.bIceSpikeReserved=From.bIceSpikeReserved;
    Into.bDragonBreathReserved=From.bDragonBreathReserved;
    Into.bIceWallReserved=From.bIceWallReserved;
    Into.bBlizzardReserved=From.bBlizzardReserved;
    Into.bAbsoluteZeroReserved=From.bAbsoluteZeroReserved;
    Into.bFireTornadoReserved=From.bFireTornadoReserved;
    Into.bThunderJudgmentReserved=From.bThunderJudgmentReserved;
    Into.DragonBreathReservedMana=From.DragonBreathReservedMana;
    Into.IceWallReservedMana=From.IceWallReservedMana;
    Into.BlizzardReservedMana=From.BlizzardReservedMana;
    Into.AbsoluteZeroReservedMana=From.AbsoluteZeroReservedMana;
    Into.FireTornadoReservedMana=From.FireTornadoReservedMana;
    Into.ThunderJudgmentReservedMana=From.ThunderJudgmentReservedMana;
    Into.IlluminationArrowCooldown=Remaining(From.IlluminationArrowCooldown);
    Into.IlluminationArrowCooldownDuration=From.IlluminationArrowCooldownDuration;
    Into.MagicArrowRainCooldown=Remaining(From.MagicArrowRainCooldown);
    Into.MagicArrowRainCooldownDuration=From.MagicArrowRainCooldownDuration;
    Into.bMagicArrowRainReserved=From.bMagicArrowRainReserved;Into.MagicArrowRainReservedMana=From.MagicArrowRainReservedMana;
    Into.ElectricCooldowns=From.ElectricCooldowns;Into.ElectricCooldownDurations=From.ElectricCooldownDurations;
    Into.ElectricReservedMana=From.ElectricReservedMana;
    for(auto& Pair:Into.ElectricCooldowns)Pair.Value=Remaining(Pair.Value,Into.ElectricReservedMana.Contains(Pair.Key));
}

inline bool InterruptedSpells(FColdSteelProfile& Clean,float MaxMana)
{
    const bool AbandonedFireball=Clean.bFireballReserved;Clean.bFireballReserved=false;
    const bool AbandonedIce=Clean.bIceSpikeReserved;Clean.bIceSpikeReserved=false;
    const bool AbandonedIceWall=Clean.bIceWallReserved;Clean.bIceWallReserved=false;
    if(AbandonedIceWall)
    {
        Clean.Mana=FMath::Min(MaxMana,Clean.Mana+Clean.IceWallReservedMana);
        Clean.IceWallCooldown=Clean.IceWallCooldownDuration=0;
    }
    Clean.IceWallReservedMana=0;
    const bool AbandonedRain=Clean.bMagicArrowRainReserved;
    if(AbandonedRain)Clean.Mana=FMath::Min(MaxMana,Clean.Mana+Clean.MagicArrowRainReservedMana);
    Clean.bMagicArrowRainReserved=false;Clean.MagicArrowRainReservedMana=0;
    const bool AbandonedBlizzard=Clean.bBlizzardReserved;Clean.bBlizzardReserved=false;
    if(AbandonedBlizzard)
    {
        Clean.Mana=FMath::Min(MaxMana,Clean.Mana+Clean.BlizzardReservedMana);
        Clean.BlizzardCooldown=Clean.BlizzardCooldownDuration=0;
    }
    Clean.BlizzardReservedMana=0;
    const bool AbandonedAbsoluteZero=Clean.bAbsoluteZeroReserved;Clean.bAbsoluteZeroReserved=false;
    if(AbandonedAbsoluteZero)
    {
        Clean.Mana=FMath::Min(MaxMana,Clean.Mana+Clean.AbsoluteZeroReservedMana);
        Clean.AbsoluteZeroCooldown=Clean.AbsoluteZeroCooldownDuration=0;
    }
    Clean.AbsoluteZeroReservedMana=0;
    const bool AbandonedFireTornado=Clean.bFireTornadoReserved;Clean.bFireTornadoReserved=false;
    if(AbandonedFireTornado)
    {
        Clean.Mana=FMath::Min(MaxMana,Clean.Mana+Clean.FireTornadoReservedMana);
        Clean.FireTornadoCooldown=Clean.FireTornadoCooldownDuration=0;
    }
    Clean.FireTornadoReservedMana=0;
    const bool AbandonedThunderJudgment=Clean.bThunderJudgmentReserved;Clean.bThunderJudgmentReserved=false;
    if(AbandonedThunderJudgment)
    {
        Clean.Mana=FMath::Min(MaxMana,Clean.Mana+Clean.ThunderJudgmentReservedMana);
        Clean.ThunderJudgmentCooldown=Clean.ThunderJudgmentCooldownDuration=0;
    }
    Clean.ThunderJudgmentReservedMana=0;
    const bool AbandonedElectric=!Clean.ElectricReservedMana.IsEmpty();
    for(const auto& Reserved:Clean.ElectricReservedMana)
    {
        Clean.Mana=FMath::Min(MaxMana,Clean.Mana+Reserved.Value);
        Clean.ElectricCooldowns.Add(Reserved.Key,0);Clean.ElectricCooldownDurations.Add(Reserved.Key,0);
    }
    Clean.ElectricReservedMana.Reset();
    const bool AbandonedDragon=Clean.bDragonBreathReserved;
    if(AbandonedDragon)
    {
        Clean.Mana=FMath::Min(MaxMana,Clean.Mana+Clean.DragonBreathReservedMana);
        Clean.DragonBreathCooldown=Clean.DragonBreathCooldownDuration=0;
    }
    Clean.bDragonBreathReserved=false;Clean.DragonBreathReservedMana=0;
    const bool AbandonedQuick=Clean.bQuickCombatReserved||Clean.QuickCombatCooldown>0.f||Clean.QuickCombatCooldownDuration>0.f;
    Clean.bQuickCombatReserved=false;Clean.QuickCombatCooldown=Clean.QuickCombatCooldownDuration=0.f;
    return AbandonedRain||AbandonedFireball||AbandonedIce||AbandonedIceWall||AbandonedBlizzard||AbandonedAbsoluteZero||AbandonedFireTornado||AbandonedThunderJudgment||AbandonedElectric||AbandonedDragon||AbandonedQuick;
}

inline void AlchemyProgress(FColdSteelProfile& Into,const FColdSteelProfile& Other)
{
    auto& Job=Into.AlchemyJob;const auto& Previous=Other.AlchemyJob;
    if(!Job.Id.IsEmpty()&&Job.Id==Previous.Id&&(Previous.Revision>Job.Revision||
        (Previous.Revision==Job.Revision&&Previous.Elapsed>Job.Elapsed)))Job=Previous;
}

// A slow profile mirror must not rewind newer station RPC progress for the same paid job.
inline void StationProgress(FColdSteelProfile& Into,const FColdSteelProfile& Other)
{
    auto& Forge=Into.ForgeJob;const auto& PreviousForge=Other.ForgeJob;
    if(!Forge.Id.IsEmpty()&&Forge.Id==PreviousForge.Id)
    {
        if(PreviousForge.bFinished&&!Forge.bFinished)Forge=PreviousForge;
        Forge.Hits=FMath::Max(Forge.Hits,PreviousForge.Hits);
        Forge.bHammeredBlank|=PreviousForge.bHammeredBlank;
    }
    auto& Assembly=Into.GunAssemblyJob;const auto& PreviousAssembly=Other.GunAssemblyJob;
    if(!Assembly.Id.IsEmpty()&&Assembly.Id==PreviousAssembly.Id)
    {
        if(PreviousAssembly.bFinished&&!Assembly.bFinished)Assembly=PreviousAssembly;
        for(int32 I=0;I<Assembly.Scores.Num()&&I<30;++I)
            if(!(Assembly.InstalledMask&(1<<I))&&(PreviousAssembly.InstalledMask&(1<<I))&&PreviousAssembly.Scores.IsValidIndex(I))
                Assembly.Scores[I]=PreviousAssembly.Scores[I];
        Assembly.InstalledMask|=PreviousAssembly.InstalledMask;
        for(int32 I=0;I<Assembly.Misses.Num();++I)if(PreviousAssembly.Misses.IsValidIndex(I))
            Assembly.Misses[I]=FMath::Max(Assembly.Misses[I],PreviousAssembly.Misses[I]);
        if(PreviousAssembly.CalibrationVersion==Assembly.CalibrationVersion&&PreviousAssembly.CalibrationTime>Assembly.CalibrationTime)
        {
            Assembly.CalibrationSeconds=PreviousAssembly.CalibrationSeconds;
            Assembly.CalibrationTime=PreviousAssembly.CalibrationTime;
            Assembly.CalibrationError=PreviousAssembly.CalibrationError;
        }
    }
    AlchemyProgress(Into,Other);
    auto& Wood=Into.WoodworkingJob;const auto& PreviousWood=Other.WoodworkingJob;
    if(!Wood.Id.IsEmpty()&&Wood.Id==PreviousWood.Id&&
        ((PreviousWood.bFinished&&!Wood.bFinished)||(!Wood.bFinished&&PreviousWood.Elapsed>Wood.Elapsed)))Wood=PreviousWood;
}
}
