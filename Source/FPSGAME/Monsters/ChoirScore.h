#pragma once
#include "DarkHighPriestBoss.h"
#include "MonsterCombatTuning.h"

namespace Choir
{
    using M=EChoirMove;
    struct FNote {const TCHAR* Id; int32 Frames; int32 Lock; int32 Release; float DamageMultiplier; float Cooldown;};
    inline constexpr FNote Notes[]={
        {TEXT("Rake"),93,31,38,1.00f,2.5f}, {TEXT("Sunder"),119,46,61,1.35f,3.3f},
        {TEXT("Needle"),155,45,56,0.95f,3.2f}, {TEXT("Chorus"),199,60,84,1.15f,13.f},
        {TEXT("Thorns"),214,49,82,0.80f,15.f}, {TEXT("Threads"),228,63,105,1.25f,18.f},
        {TEXT("Eclipse"),336,65,119,0.90f,38.f}, {TEXT("Ward"),168,44,63,0.f,28.f}};
    inline const FNote& Note(M Move){return Notes[uint8(Move)];}
    inline FString Anim(M Move){return FString::Printf(TEXT("/Game/Monsters/DarkHighPriest/Vestige/Animations/A_DHV_%s.A_DHV_%s"),Note(Move).Id,Note(Move).Id);}
    inline constexpr float ArmReach=MonsterCombatTuning::AttackDistance(MonsterCombatTuning::UnarmedMeleeRange);
    inline constexpr float BoltSpeed=1730.f, BoltRange=2220.f, WaveSpeed=1075.f, WaveRange=1250.f;
    inline constexpr float ThornRadius=128.f, ThreadWidth=51.f, SunRadius=1380.f, RayWidth=62.f;
    inline constexpr float LastWave=226.f/60.f, Volley2=174.f/60.f;
    inline constexpr float WardTime=7.f;
    // World-aligned, like the shared arcane glass material. No gameplay collision.
    inline const FVector WardOffset(0.,0.,47.);
    inline const FVector WardAxes(232.,232.,254.);
    inline constexpr TCHAR GlowPath[]=TEXT("/Game/Monsters/DarkHighPriest/Flow/Materials/M_DHG_Glow.M_DHG_Glow");
    inline constexpr TCHAR InkPath[]=TEXT("/Game/Monsters/DarkHighPriest/Flow/Materials/M_DHG_Ink.M_DHG_Ink");
    inline bool Basic(M Move){return Move<=M::Needle;}
    inline bool Melee(M Move){return Move<=M::Sunder;}
    inline FVector Dir(float Angle){return FRotator(0,Angle,0).Vector();}
}
