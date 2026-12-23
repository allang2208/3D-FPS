#pragma once
#include "CoreMinimal.h"
#include "../Weapons/SVCHWeaponAssets.h"
#include "../Weapons/AKMBodyExterior.h"
#include "../Weapons/AKMRedRidge.h"
#include "../Weapons/A762EMRail.h"
#include "../Weapons/A762Amethyst.h"
#include "../Weapons/M4FrostArcane.h"
#include "../Weapons/M4EnergyAccelerator.h"
#include "../Weapons/HK416SilentHunter.h"
#include "../Weapons/QBZ191Obsidian.h"
#include "../Weapons/HK416HeavyHydraulic.h"
#include "../Weapons/M16DawnVerdict.h"
#include "../Weapons/ASH12Eclipse.h"
#include "../Weapons/M16AstralOrrery.h"

// Generated from saved stock surfaces by read_stock_contacts.py.
// WPN_root units (including the native FBX 100x scale), not wrist centimetres.
namespace FPSBodyRifleStock
{
inline const FVector* Find(const FString& Mesh)
{
    if(Mesh==SVCHWeaponAssets::MeshPath)return &SVCHWeaponAssets::StockContact;
    static const FVector Stock0(0.0008034199,-0.2941002867,-0.0117000861);
    if(Mesh==AKMBlackFalcon::FactoryMeshPath || Mesh==AKMBlackFalcon::RaisedMeshPath || Mesh==AKMRedRidge::TrimmedBaseMeshPath)return &Stock0;
    static const FVector Stock1(-0.0000327822,-0.2410488809,0.0241449107);
    if(Mesh==M4FrostArcane::FactoryMeshPath||Mesh==M4FrostArcane::MeshPath||Mesh==M4EnergyAccelerator::MeshPath)return &Stock1;
    static const FVector Stock2(0.0005566303,-0.2134929431,0.0290855213);
    if(Mesh==QBZ191Argent::Mesh||Mesh==QBZ191Obsidian::Mesh||Mesh==QBZ191Obsidian::Factory)return &Stock2;
    static const FVector Stock3(-0.0000384494,-0.2684736883,0.0320686189);
    if(Mesh==HK416SilentHunter::FactoryMeshPath||Mesh==HK416SilentHunter::MeshPath||Mesh==HK416HeavyHydraulic::MeshPath)return &Stock3;
    static const FVector Stock4(0.0032886810,-0.4581960469,0.0238314121);
    if(Mesh==ASH12Eclipse::FactoryMeshPath||Mesh==ASH12Eclipse::MeshPath||Mesh==ASH12Eclipse::RosePath)return &Stock4;
    static const FVector Stock5(0.0002206065,-0.3274466648,0.0351930975);
    if(Mesh==M16DawnVerdict::FactoryMeshPath||Mesh==M16DawnVerdict::MeshPath||Mesh==M16AstralOrrery::MeshPath)return &Stock5;
    static const FVector Stock6(0.0005609117,-0.3258066926,0.0179999788);
    if(Mesh==TEXT("/Game/Weapons/A762/Integrated20260920/SK_A762_Manny.SK_A762_Manny")||Mesh==A762EMRail::MeshPath||Mesh==A762Amethyst::MeshPath)return &Stock6;
    static const FVector Stock7(0.0000388854,-0.3480299390,-0.0154545373);
    if(Mesh==TEXT("/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock.SK_SVD_ModularStock"))return &Stock7;
    static const FVector Stock8(0.0008022252,-0.3358733326,-0.0079286860);
    if(Mesh==TEXT("/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10.SK_LMG201_Cover10"))return &Stock8;
    static const FVector Stock9(-0.0000338962,-0.3587398376,0.0272986952);
    if(Mesh==TEXT("/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular.SK_PKM_Manny_Modular"))return &Stock9;
    // Installed M870 buttpad, measured by M870ThirdPersonAim20261018/read_geometry.py.
    // Its native root has scale 100, matching the units of the existing table.
    static const FVector StockM870(.0000000381,.0697706106,.5068294271);
    if(Mesh==TEXT("/Game/Weapons/M870/Tactical20261015/SK_M870_V7.SK_M870_V7")
        ||Mesh==TEXT("/Game/Weapons/M870_MW19_20261222/SK_M870_MW19_Manny.SK_M870_MW19_Manny"))return &StockM870;
    // Super90 & M249 buttpads in WPN_root space (100x native scale), matching M870/M4 conventions.
    static const FVector StockSuper90(.00038,.06500,.51818);
    if(Mesh==TEXT("/Game/Weapons/Super90/Cransh20261006/SK_Super90_V7.SK_Super90_V7")
        ||Mesh==TEXT("/Game/Weapons/Super90_MW22_20261222/SK_Super90_MW19_Manny.SK_Super90_MW19_Manny"))return &StockSuper90;
    static const FVector StockM249(.00000,-.31025,.03500);
    if(Mesh==TEXT("/Game/Weapons/M249/SK_M249_V7.SK_M249_V7"))return &StockM249;
    // 12K rubber buttpad from the current authored root-space surface, in metres.
    static const FVector StockSaiga12K(.0008,-.30838894,-.00164716);
    if(Mesh==TEXT("/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny.SK_Saiga12K_Manny"))return &StockSaiga12K;
    return nullptr;
}
}
