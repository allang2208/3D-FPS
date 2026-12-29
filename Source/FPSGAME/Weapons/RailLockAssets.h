#pragma once
#include "CoreMinimal.h"
#include "SecondaryShield.h"
#include "M249TacticalSeat.h"

// Each package contains the housing, optics and one rail-specific machined base.
// The fitted assembly uses the same native emitter sockets in every presentation.
namespace RailLockAssets
{
    inline FName PivotKey(const TCHAR* Family, int32 Body, bool Secondary, const FString& Kind)
    {
        const TCHAR* Device=Kind==TEXT("laser")?TEXT("RL"):(Kind==TEXT("blessed_laser")||Kind==SecondaryShield::Id)?TEXT("BL"):
            Kind==TEXT("flashlight")?TEXT("FL"):nullptr;
        if(!Family||!Device)return NAME_None;
        return FName(*FString::Printf(TEXT("SM_Direct_%s_%d_%d_%s"),Family,Body,Secondary?2:1,Device));
    }
    inline FString Mesh(const TCHAR* Family, int32 Body, bool Secondary, const FString& Kind)
    {
        if(Family&&Kind==SecondaryShield::Id)return SecondaryShield::Direct(Family,Body,Secondary);
        const TCHAR* Device=Kind==TEXT("laser")?TEXT("RL"):Kind==TEXT("blessed_laser")?TEXT("BL"):
            Kind==TEXT("flashlight")?TEXT("FL"):nullptr;
        if(!Family||!Device)return {};
        if(Kind==TEXT("flashlight"))
        {
            if(FCString::Strcmp(Family,TEXT("AKM"))==0&&Body==0&&!Secondary)
                return TEXT("/Game/Weapons/TacticalDevices20260913/DirectFit20261219/SM_Direct_AKM_0_1_FL");
            if(FCString::Strcmp(Family,TEXT("ASH12"))==0&&Body==2&&Secondary)
                return TEXT("/Game/Weapons/TacticalDevices20260913/FL01_R3/Direct/SM_FL01_Direct_ASH12Under");
            if(FCString::Strcmp(Family,TEXT("A762"))==0&&Body==1)
                return Secondary
                    ?TEXT("/Game/Weapons/TacticalDevices20260913/FL01_R3/Direct/SM_FL01_Direct_A762EM_2")
                    :TEXT("/Game/Weapons/TacticalDevices20260913/FL01_R3/Direct/SM_FL01_Direct_A762EM_1");
            return TEXT("/Game/Weapons/TacticalDevices20260913/FL01_R3/Direct/SM_FL01_Direct_Std");
        }
        if(FCString::Strcmp(Family,TEXT("LMG201"))==0)
            return FString::Printf(TEXT("/Game/Weapons/TacticalDevices20260913/DirectFit20261219/SM_Direct_LMG201_%d_1_%s"),
                Body,Device);
        if(FCString::Strcmp(Family,TEXT("ASH12"))==0)
            return FString::Printf(TEXT("/Game/Weapons/TacticalDevices20260913/DirectFit20261219/ASH12/SM_Direct_ASH12_%d_%d_%s"),
                Body,Secondary?2:1,Device);
        return FString::Printf(TEXT("/Game/Weapons/TacticalDevices20260913/DirectFit20261219/SM_Direct_%s_%d_%d_%s"),
            Family,Body,Secondary?2:1,Device);
    }
    inline FString ForParts(const FString& Definition,const FString& Body,bool Secondary,const FString& Kind)
    {
        if(Definition==TEXT("ue_m249"))
            return Secondary?FString():M249TacticalSeat::DevicePath(Kind);
        if(Definition==TEXT("ue_ash12"))
            return Mesh(TEXT("ASH12"),Body==TEXT("ash12_eclipse_x_system")?1:Body==TEXT("ash12_roseline_system")?2:0,Secondary,Kind);
        if(Definition==TEXT("ue_m4a1")&&!Secondary)
            return Mesh(TEXT("M4"),Body==TEXT("m4a1_energy_accelerator_system")?2:Body==TEXT("m4a1_frost_arcane_system")?1:0,false,Kind);
        if(Definition==TEXT("ue_hk416"))
        {
            const int32 Index=Body==TEXT("hk416_heavy_hydraulic_system")?2:Body==TEXT("hk416_silent_hunter_system")?1:0;
            return Index&&Secondary?FString():Mesh(TEXT("HK416"),Index,Secondary,Kind);
        }
        if(Definition==TEXT("ue_qbz191"))
        {
            const int32 Index=Body==TEXT("qbz191_argent_system")?2:Body==TEXT("qbz191_obsidian_system")?1:0;
            return Index==2&&Secondary?FString():Mesh(TEXT("QBZ191"),Index,Secondary,Kind);
        }
        if(Definition==TEXT("ue_a762"))
        {
            const int32 Index=Body==TEXT("a762_amethyst_energy_system")?2:Body==TEXT("a762_em_rail_system")?1:0;
            return Index==2&&Secondary?FString():Mesh(TEXT("A762"),Index,Secondary,Kind);
        }
        if(Definition==TEXT("ue_akm"))
        {
            const int32 Index=Body==TEXT("black_falcon_chassis")?2:Body==TEXT("iron_sturgeon_red_ridge")?1:0;
            return Index!=2&&Secondary?FString():Mesh(TEXT("AKM"),Index,Secondary,Kind);
        }
        if(Definition==TEXT("ue_lmg201"))
            return Mesh(TEXT("LMG201"),0,Secondary,Kind);
        return {};
    }
}
