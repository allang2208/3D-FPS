#include "ColdSteelWeaponIconCatalogCommandlet.h"
#include "ColdSteelWeaponIcons.h"
#include "ColdSteelMeleePreview.h"
#include "../Weapons/ModularSwordVisual.h"
#include "../Weapons/A762Amethyst.h"
#include "../Weapons/A762EMRail.h"
#include "../Weapons/AKMRedRidge.h"
#include "../Weapons/AKMBodyExterior.h"
#include "../Weapons/M4FrostArcane.h"
#include "../Weapons/M4EnergyAccelerator.h"
#include "../Weapons/HK416SilentHunter.h"
#include "../Weapons/HK416HeavyHydraulic.h"
#include "../Weapons/M16DawnVerdict.h"
#include "../Weapons/ASH12Eclipse.h"
#include "../Weapons/M16AstralOrrery.h"
#include "Engine/GameInstance.h"
#include "HAL/FileManager.h"
#include "Misc/Paths.h"
#include "Misc/Parse.h"
#include "RenderingThread.h"
#include "UObject/StrongObjectPtr.h"

int32 UColdSteelWeaponIconCatalogCommandlet::Main(const FString& Params)
{
#if WITH_EDITOR
    // Deliberately do not call Init: this authoring task must not load or write a player profile.
    TStrongObjectPtr<UGameInstance> Owner(NewObject<UGameInstance>());
    TStrongObjectPtr<UColdSteelWeaponIcons> Icons(NewObject<UColdSteelWeaponIcons>(Owner.Get()));
    FString Directory=FPaths::ProjectContentDir()/TEXT("ColdSteelData/Icons");
    FParse::Value(*Params,TEXT("OutputDirectory="),Directory);
    IFileManager::Get().MakeDirectory(*Directory,true);
    int32 Failures=0;
    FString Requested;FParse::Value(*Params,TEXT("Definition="),Requested);
    // Every definition ColdSteelWeaponIcons::Supports must appear here: a weapon missing from
    // this list has no catalog image, so an icon capture that exhausts its retry budget falls
    // back to a blank slot, or to artwork shot on another rig.
    // 生产材料（矿石／金属锭／石块）走 ColdSteelMaterialIcon.cpp 的拾取物通道；木材的
    // 目录图由 Tools/HarvestTimber/render_wood_log_icon.py 离线渲染成 1x2 竖幅，不在此列。
    TArray<FString> Definitions=Requested.IsEmpty()?TArray<FString>{TEXT("ue_saiga12k"),TEXT("ue_m870"),TEXT("ue_super90"),TEXT("ue_svd"),TEXT("ue_svch"),TEXT("ue_m24"),TEXT("ue_m1911"),TEXT("ue_pit_viper2011"),TEXT("ue_g18"),TEXT("ue_akm"),TEXT("ue_a762"),TEXT("ue_lmg201"),TEXT("ue_m4a1"),TEXT("ue_hk416"),TEXT("ue_m16a2"),TEXT("ue_ash12"),TEXT("ue_qbz191"),TEXT("ue_pkm_lowpoly"),TEXT("ue_m249"),TEXT("ue_dan_wesson715"),TEXT("ue_rune_sword"),TEXT("ue_frost_crystal_sword"),TEXT("ue_highland_claymore"),TEXT("ue_forged_steel_greatsword"),
        TEXT("ue_tang_dao"),TEXT("ue_kukri"),TEXT("ue_tactical_hatchet"),TEXT("ue_crystal_dagger"),TEXT("ue_wooden_buckler"),TEXT("ue_apprentice_staff"),TEXT("bow_frontier_compound"),TEXT("ue_mountain_backpack"),TEXT("stone"),TEXT("iron_ore"),TEXT("copper_ore"),TEXT("silver_ore"),TEXT("gold_ore"),TEXT("ironIngot"),TEXT("copperIngot"),TEXT("silverIngot"),TEXT("goldIngot")}:TArray<FString>{Requested};
    // A scoped authoring batch shares one studio and never loads a player profile.
    FString RequestedBatch;
    if(FParse::Value(*Params,TEXT("Definitions="),RequestedBatch,false))
    {Definitions.Reset();RequestedBatch.ParseIntoArray(Definitions,TEXT(","),true);}
    FString PartsParam;FParse::Value(*Params,TEXT("Parts="),PartsParam,false);
    TMap<FString,FString> PartOverrides;
    if(!PartsParam.IsEmpty())
    {
        TArray<FString> Pairs;PartsParam.ParseIntoArray(Pairs,TEXT(","),true);
        for(const FString& Pair:Pairs)
        {
            FString K,V;
            if(Pair.Split(TEXT("="),&K,&V)&&!K.IsEmpty()&&!V.IsEmpty())PartOverrides.Add(K.TrimStartAndEnd(),V.TrimStartAndEnd());
        }
    }
    FString OutputFile;FParse::Value(*Params,TEXT("OutputFile="),OutputFile);
    for(const FString& Definition:Definitions)
    {
        const FString TargetFile=(!OutputFile.IsEmpty()&&Definitions.Num()==1)?OutputFile:(Directory/(Definition+TEXT(".png")));
        if(!Icons->ExportCatalogIcon(Definition,TargetFile,FString(),PartOverrides.IsEmpty()?nullptr:&PartOverrides))++Failures;
        if(PartOverrides.IsEmpty()&&FParse::Param(*Params,TEXT("WithBladeVariants"))&&ColdSteelMeleePreview::HasBladeCatalogIcons(Definition))
        {
            FColdSteelItem Item;Item.Definition=Definition;Item.Data=TEXT("{}");
            for(const FString& Blade:ColdSteelModularSword::CatalogBladeOptions(Item))
                if(!Icons->ExportCatalogIcon(Definition,Directory/(Definition+TEXT("_")+Blade+TEXT(".png")),Blade))++Failures;
        }
        if(PartOverrides.IsEmpty()&&FParse::Param(*Params,TEXT("WithBodyVariants"))&&Definition==A762Amethyst::Weapon)
        {
            for(const TCHAR* BodyId:{A762Amethyst::Id,A762EMRail::Id})
            {
                TMap<FString,FString> BodyParts;BodyParts.Add(A762Amethyst::Slot,BodyId);
                if(!Icons->ExportCatalogIcon(Definition,Directory/(Definition+TEXT("_")+BodyId+TEXT(".png")),FString(),&BodyParts))++Failures;
            }
        }
        if(PartOverrides.IsEmpty()&&FParse::Param(*Params,TEXT("WithBodyVariants"))&&Definition==M4FrostArcane::Weapon)
        {
            for(const TCHAR* BodyId:{M4FrostArcane::Id,M4EnergyAccelerator::Id})
            {
                TMap<FString,FString> BodyParts;BodyParts.Add(M4FrostArcane::Slot,BodyId);
                if(FCString::Strcmp(BodyId,M4EnergyAccelerator::Id)==0)
                    BodyParts.Add(TEXT("magazine"),M4EnergyAccelerator::MagazineId);
                if(!Icons->ExportCatalogIcon(Definition,Directory/(Definition+TEXT("_")+BodyId+TEXT(".png")),FString(),&BodyParts))++Failures;
            }
        }
        if(PartOverrides.IsEmpty()&&FParse::Param(*Params,TEXT("WithBodyVariants"))&&Definition==HK416SilentHunter::Weapon)
        {
            for(const TCHAR* BodyId:{HK416SilentHunter::Id,HK416HeavyHydraulic::Id})
            {
                TMap<FString,FString> BodyParts;BodyParts.Add(HK416SilentHunter::Slot,BodyId);
                if(!Icons->ExportCatalogIcon(Definition,Directory/(Definition+TEXT("_")+BodyId+TEXT(".png")),FString(),&BodyParts))++Failures;
            }
        }
        if(PartOverrides.IsEmpty()&&FParse::Param(*Params,TEXT("WithBodyVariants"))&&Definition==ASH12Eclipse::Weapon)
        {
            TMap<FString,FString> BodyParts;
            BodyParts.Add(ASH12Eclipse::Slot,ASH12Eclipse::RoseId);
            if(!Icons->ExportCatalogIcon(Definition,Directory/(Definition+TEXT("_")+ASH12Eclipse::RoseId+TEXT(".png")),FString(),&BodyParts))++Failures;
            BodyParts.Add(ASH12Eclipse::Slot,ASH12Eclipse::Id);
            if(!Icons->ExportCatalogIcon(Definition,Directory/(Definition+TEXT("_")+ASH12Eclipse::Id+TEXT(".png")),FString(),&BodyParts))++Failures;
        }
        if(PartOverrides.IsEmpty()&&FParse::Param(*Params,TEXT("WithBodyVariants"))&&Definition==M16DawnVerdict::Weapon)
        {
            for(const TCHAR* BodyId:{M16DawnVerdict::Id,M16AstralOrrery::Id})
            {
                TMap<FString,FString> BodyParts;BodyParts.Add(M16DawnVerdict::Slot,BodyId);
                if(!Icons->ExportCatalogIcon(Definition,Directory/(Definition+TEXT("_")+BodyId+TEXT(".png")),FString(),&BodyParts))++Failures;
            }
        }
        if(PartOverrides.IsEmpty()&&FParse::Param(*Params,TEXT("WithBodyVariants"))&&Definition==AKMRedRidge::Weapon)
        {
            for(const TCHAR* BodyId:{AKMRedRidge::Id,AKMBlackFalcon::Id})
            {
                TMap<FString,FString> BodyParts;BodyParts.Add(AKMRedRidge::Slot,BodyId);
                if(!Icons->ExportCatalogIcon(Definition,Directory/(Definition+TEXT("_")+BodyId+TEXT(".png")),FString(),&BodyParts))++Failures;
            }
        }
    }
    FlushRenderingCommands();Icons->Deinitialize();
    UE_LOG(LogTemp,Display,TEXT("WeaponIconCatalog: COMPLETE failures=%d"),Failures);
    return Failures?1:0;
#else
    return 1;
#endif
}
