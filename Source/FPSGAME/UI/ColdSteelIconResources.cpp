#include "../Weapons/Saiga12KAttachments.h"
#include "ColdSteelIconGrip.h"
#include "../Weapons/PolymerMagazine.h"
#include "../Weapons/Saiga12KMagazineAssets.h"
#include "../Weapons/LMG201WeaponAssets.h"
#include "../Weapons/LMG201Attachments.h"
#include "../Weapons/M249WeaponAssets.h"
#include "../Weapons/M249OpticAssets.h"
#include "../Weapons/M249Attachments.h"
#include "../Weapons/M249SideMagazine.h"
#include "../Weapons/HK416WeaponAssets.h"
#include "../Weapons/AR416Furniture.h"
#include "../Weapons/LegendaryTacticalStock.h"
#include "../Weapons/SniperSkeletonStock.h"
#include "../Weapons/CommonHK416Parts.h"
#include "../Weapons/ThermalScopeAssets.h"
#include "../Weapons/EOTech552Assets.h"
#include "../Weapons/LPVO1to6XAssets.h"
#include "../Weapons/KVScopeAssets.h"
#include "ColdSteelWeaponIcons.h"
#include "../Weapons/Super90WeaponAssets.h"
#include "../Weapons/Super90MW22Assets.h"
#include "../Weapons/PrismScope2XAssets.h"
#include "../Weapons/HolographicOpticAssets.h"
#include "../Weapons/M870OpticAssets.h"
#include "../Weapons/TubeShotgunAssets.h"
#include "../Weapons/Super90SpeedloaderAssets.h"
#include "ColdSteelEquipmentIconSource.h"
#include "ColdSteelMeleePreview.h"
#include "ColdSteelStaffPreview.h"
#include "../Weapons/ModularSwordVisual.h"
#include "../Weapons/Shield/ModularShieldVisual.h"
#include "../Weapons/Staff/StaffCatalog.h"
#include "../Weapons/Staff/StaffAssembly.h"
#include "../Weapons/Bow/BowAssembly.h"
#include "../Weapons/MeleeRuneVisual.h"
#include "../Weapons/FrostSwordRunes.h"
#include "../Weapons/A762Attachments.h"
#include "../Weapons/PKMAttachments.h"
#include "../Weapons/PSO1AttachmentAssets.h"
#include "../Weapons/PKMBipodComponent.h"
#include "../Weapons/M16Attachments.h"
#include "../Weapons/M16WeaponAssets.h"
#include "../Weapons/QBZ191Attachments.h"
#include "../Weapons/ASH12WeaponAssets.h"
#include "../Weapons/SVDWeaponAssets.h"
#include "../Weapons/SVCHWeaponAssets.h"
#include "../Weapons/SVCHMagazineAssets.h"
#include "../Weapons/SniperSuppressorAssets.h"
#include "../Weapons/M24WeaponAssets.h"
#include "../Weapons/AKMRedRidge.h"
#include "../Weapons/A762EMRail.h"
#include "../Weapons/A762Amethyst.h"
#include "../Weapons/M4FrostArcane.h"
#include "../Weapons/M4EnergyAccelerator.h"
#include "../Weapons/M4A1MW19Assets.h"
#include "../Weapons/AKMMW19Assets.h"
#include "../Weapons/PKMMW19Assets.h"
#include "../Weapons/M249MW19Assets.h"
#include "../Weapons/LMG201MW19Assets.h"
#include "../Weapons/HK416SilentHunter.h"
#include "../Weapons/QBZ191Obsidian.h"
#include "../Weapons/SkeletonFamily.h"
#include "../Weapons/HK416HeavyHydraulic.h"
#include "../Weapons/M16DawnVerdict.h"
#include "../Weapons/ASH12Eclipse.h"
#include "../Weapons/ASH12DirectFit.h"
#include "../Weapons/ResonanceGripR2.h"
#include "../Weapons/M16AstralOrrery.h"
#include "../Weapons/LegendaryIronSightAssets.h"
#include "../Weapons/AKMBodyExterior.h"
#include "../Weapons/M24Attachments.h"
#include "../Weapons/M24Bipod.h"
#include "../Weapons/M249Bipod.h"
#include "../Weapons/M249BipodAnimation.h"
#include "../Weapons/Saiga12KWeaponAssets.h"
#include "../Weapons/SVDAttachments.h"
#include "../Weapons/M1911WeaponAssets.h"
#include "../Weapons/G18WeaponAssets.h"
#include "../Weapons/PitViper2011WeaponAssets.h"
#include "../Weapons/DesertEagleAssets.h"
#include "../Weapons/NightjarAssets.h"
#include "../Weapons/PitViper2011SICompensator.h"
#include "../Weapons/DanWesson715WeaponAssets.h"
#include "../Weapons/RSH12WeaponAssets.h"
#include "../Weapons/RSH12OpticAssets.h"
#include "../Weapons/Super90OpticAssets.h"
#include "../Weapons/Super90ForegripAssets.h"
#include "../Weapons/Super90RearGripAssets.h"
#include "../Weapons/RearGripStandardSRGI1.h"
#include "../Weapons/Super90StockAssets.h"
#include "../Weapons/M870FurnitureAssets.h"
#include "../Weapons/ShotgunChokeAssets.h"
#include "../Weapons/ShotgunDuckbillAssets.h"
#include "../Weapons/ShotgunBirdcageAssets.h"
#include "../Weapons/ShotgunSuppressorAssets.h"
#include "../Weapons/Super90TubeMagazineAssets.h"
#include "../Weapons/M870TubeMagazineAssets.h"
#include "../Weapons/RSH12MuzzleAssets.h"
#include "../Weapons/RSH12TacticalAssets.h"
#include "../Weapons/TacticalDeviceVariants.h"
#include "../Weapons/RedLaserAssets.h"
#include "../Weapons/RailLockAssets.h"
#include "../Weapons/PistolGripSurface.h"
#include "../Weapons/DanWesson715FittedParts.h"
#include "../Production/ProductionHarvestAssets.h"
#include "../Characters/FPSPlayerBodyTypes.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/StreamableManager.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"

void UColdSteelWeaponIcons::ResetPreparation()
{
    if(ResourceLoad){ResourceLoad->CancelHandle();ResourceLoad.Reset();}
    RequiredResources.Reset();PrepareStep=0;AttachmentStep=0;BoundsSection=0;BoundsVertex=0;bBoundsStarted=false;
    WorkingBounds=FPreparedBounds();BoundsBoneMatrices.Reset();
}

void UColdSteelWeaponIcons::BeginResourceLoad(const FColdSteelItem& Item)
{
    FFPSPerformanceScope Scope(bCatalogExport?nullptr:GetGameInstance(),TEXT("Icon.ResourceRequest"));
    ResetPreparation();
    TArray<FSoftObjectPath> Paths;
    const auto Add=[&](const FString& Path,bool Required=false)
    {
        if(Path.IsEmpty())return;
        const FSoftObjectPath Ref(Path.Contains(TEXT("."))?Path:Path+TEXT(".")+FPaths::GetCleanFilename(Path));
        if(Required)RequiredResources.AddUnique(Ref);
        // Optional family fittings may not exist for a particular weapon. Never synchronously load to probe them.
        if(Required||Ref.ResolveObject()||FPackageName::DoesPackageExist(Ref.GetLongPackageName()))Paths.AddUnique(Ref);
    };
    Add(TEXT("/Game/UI/GunsmithWorkbench/T_StudioEnvironment"),true);
    const FString& D=Item.Definition;
    if(ColdSteelStaff::IsStaff(Item))
    {
        const FGunsmithParts Factory;
        ColdSteelStaffAssembly::Gather(ColdSteelStaff::Resolve(Item,bCatalogExport?&Factory:nullptr),RequiredResources);
        RequiredResources.AddUnique(ColdSteelStaffPreview::QuartzMaterialPath());
        for(const auto& Ref:RequiredResources)Paths.AddUnique(Ref);
    }
    else if(ColdSteelInventory::IsBow(Item))
    {
        ColdSteelBowAssembly::GatherResources(Item,RequiredResources);
        for(const auto& Ref:RequiredResources)Paths.AddUnique(Ref);
    }
    else if(ProductionHarvestAssets::IsIconSubject(D))
    {
        // 材料只需要拾取网格与分种材质；不能让它们落到下面的枪械装配分支去拉 SK_AKM。
        Add(ProductionHarvestAssets::PickupMesh(D,0).ToString(),true);
        Add(ProductionHarvestAssets::PickupMaterial(D).ToString(),true);
    }
    else if(const FSoftObjectPath OutfitMesh=ColdSteelEquipmentIconMesh(Item);OutfitMesh.IsValid())
    {
        // 刚性装备（登山包、模块化盾牌）：预取佩戴网格或模块化盾牌部件，材质贴图由捕获列表顺带常驻。
        if(ColdSteelModularShield::Supports(Item))
        {
            const FGunsmithParts Factory;
            ColdSteelModularShield::GatherVisualResources(Item,RequiredResources,bCatalogExport?&Factory:nullptr,false);
            for(const auto& Ref:RequiredResources)Paths.AddUnique(Ref);
            Add(OutfitMesh.ToString(),false);
        }
        else Add(OutfitMesh.ToString(),true);
    }
    else if(ColdSteelMeleePreview::Supports(Item))
    {
        if(ColdSteelModularSword::Supports(Item))
        {
            const FGunsmithParts Factory;
            ColdSteelModularSword::GatherVisualResources(Item,RequiredResources,bCatalogExport&&!ColdSteelMeleePreview::HasBladeCatalogIcons(D)?&Factory:nullptr);
            for(const auto& Ref:RequiredResources)Paths.AddUnique(Ref);
        }
        else Add(ColdSteelMeleePreview::MeshPath(Item),true);
        const FString Rune=bCatalogExport?FString():ColdSteelMeleeRune::Selected(Item);
        const bool Frost=D==ColdSteelFrostRunes::Definition;
        const FString Visual=Frost&&(Rune.IsEmpty()||Rune==TEXT("false"))?TEXT("erosion_rune"):Rune;
        if(Visual==TEXT("golden_glow_rune")&&D==TEXT("ue_rune_sword"))
        {
            Add(TEXT("/Game/Weapons/AzureRunesword20260913/NativeRuneGold20260922/MI_AzureRunesword_NativeGold"));
            Add(TEXT("/Game/Weapons/AzureRunesword20260913/NativeRuneGold20260922/T_RuneSword_NativeMask"));
            Add(TEXT("/Game/Weapons/AzureRunesword20260913/NativeRuneGold20260922/T_RuneSword_GuardNativeMask"));
        }
        else if(D==ColdSteelFrostRunes::XuanChi&&(Visual==ColdSteelFrostRunes::Jingang||Visual==ColdSteelFrostRunes::Zhenmo))
            Add(Visual==ColdSteelFrostRunes::Jingang?ColdSteelFrostRunes::JingangMask:ColdSteelFrostRunes::ZhenmoMask,true);
        else if(ColdSteelFrostRunes::SupportsEasternRunes(D)&&(Visual==ColdSteelFrostRunes::AuspiciousCloud||Visual==ColdSteelFrostRunes::Mountain))
        {
            Add(Visual==ColdSteelFrostRunes::Mountain?ColdSteelFrostRunes::MountainMask:ColdSteelFrostRunes::CloudMask,true);
        }
        else if(ColdSteelFrostRunes::IsWarhammer(D)&&ColdSteelFrostRunes::IsWarhammerRune(D,Visual))
        {
            Add(ColdSteelFrostRunes::WarhammerRuneMaterial(D));
            Add(TEXT("/Game/Weapons/MeleeRunes20260915/SurfaceV2/T_Mask_")+Visual);
        }
        else if(!Visual.IsEmpty()&&Visual!=TEXT("false"))
        {
            const bool Wild=D==TEXT("ue_highland_claymore")&&Visual==TEXT("wild_rune");
            const bool Spirit=Frost&&Visual==ColdSteelFrostRunes::SpiritBurst;
            Add(Wild?TEXT("/Game/Weapons/HighlandClaymore20260922/WildRune/M_SilverRuneSurface_HighlandWild"):
                Spirit?TEXT("/Game/Weapons/FrostSpiritBurst20260922/M_SilverRuneSurface_FrostSpirit"):
                TEXT("/Game/Weapons/MeleeRunes20260915/SurfaceV2/M_SilverRuneSurfaceV2"));
            Add(Wild?FString(TEXT("/Game/Weapons/HighlandClaymore20260922/WildRune/T_Mask_wild_rune")):
                TEXT("/Game/Weapons/MeleeRunes20260915/SurfaceV2/T_Mask_")+(Spirit?FString(TEXT("erosion_rune")):Visual==TEXT("golden_glow_rune")?FString(TEXT("resonance_rune")):Visual));
        }
    }
    else
    {
        if(D==TEXT("ue_super90")){Add(Super90MW22Assets::MeshPath,true);Add(Super90MW22Assets::AnimationPath(TEXT("idle")),true);}
        else if(D==M870WeaponAssets::Definition){Add(M870WeaponAssets::MeshPath,true);Add(M870WeaponAssets::AnimationPath(TEXT("idle")),true);}
        else if(D==TEXT("ue_svd")){Add(SVDWeaponAssets::MeshPath,true);Add(SVDWeaponAssets::AnimationPath(TEXT("idle")),true);}
        // The SVCh renders its icon from the same shared-Manny idle the SVD uses,
        // so it needs the same preloaded pair.
        else if(D==TEXT("ue_m24"))
        {
            Add(M24WeaponAssets::MeshPath,true);Add(M24WeaponAssets::AnimationPath(TEXT("idle")),true);
            Add(M24WeaponAssets::SupportGripProfile,true);Add(M24WeaponAssets::ExtendedMagazineProfile,true);
        }
        else if(D==TEXT("ue_svch")){Add(SVCHWeaponAssets::MeshPath,true);Add(SVDWeaponAssets::AnimationPath(TEXT("idle")),true);}
        else if(D==TEXT("ue_saiga12k")){Add(Saiga12KWeaponAssets::MeshPath,true);Add(Saiga12KWeaponAssets::AnimationPath(TEXT("idle")),true);}
        else if(D==TEXT("ue_lmg201"))
        {
            Add(LMG201WeaponAssets::MeshPath,true);Add(LMG201MW19Assets::AnimationPath(TEXT("idle")),true);
            for(int32 I=0;I<2;++I)Add(LMG201WeaponAssets::SightPath(I),true);
            for(const TCHAR* Name:{TEXT("BipodBase"),TEXT("BipodLegA"),TEXT("BipodLegB")})Add(LMG201WeaponAssets::PartPath(Name),true);
        }
        else if(D==TEXT("ue_a762")){Add(A762WeaponAssets::MeshPath,true);Add(AKMMW19Assets::AnimationPath(D,TEXT("idle")),true);for(int32 I=0;I<2;++I)Add(A762WeaponAssets::SightPath(I));}
        else if(D==M249WeaponAssets::Definition){Add(M249WeaponAssets::MeshPath,true);Add(M249MW19Assets::AnimationPath(TEXT("idle")),true);}
        else if(D==TEXT("ue_pkm_lowpoly")){Add(PKMLowpolyWeaponAssets::MeshPath,true);Add(PKMMW19Assets::AnimationPath(TEXT("idle")),true);}
        else if(D==TEXT("ue_m16a2")){Add(M16WeaponAssets::MeshPath,true);Add(M16WeaponAssets::AnimationPath(TEXT("idle")),true);}
        else if(D==TEXT("ue_ash12")){Add(ASH12WeaponAssets::MeshPath,true);Add(ASH12WeaponAssets::AnimationPath(TEXT("idle")),true);}
        else if(D==PitViper2011WeaponAssets::Definition){Add(PitViper2011WeaponAssets::MeshPath,true);Add(PitViper2011WeaponAssets::AnimationPath(TEXT("idle")),true);}
        else if(D==DesertEagleAssets::Definition){Add(DesertEagleAssets::MeshPath,true);Add(DesertEagleAssets::AnimationPath(TEXT("idle")),true);}
        else if(D==NightjarAssets::Definition){Add(NightjarAssets::MeshPath,true);Add(NightjarAssets::AnimationPath(TEXT("idle")),true);}
        else if(D==G18WeaponAssets::Definition){Add(G18WeaponAssets::MeshPath,true);Add(G18WeaponAssets::AnimationPath(TEXT("idle")),true);}
        else if(D==RSH12WeaponAssets::Definition){Add(RSH12WeaponAssets::MeshPath,true);Add(RSH12WeaponAssets::AnimationPath(TEXT("idle")),true);Add(RSH12WeaponAssets::ProfilePath,true);}
        else if(D==TEXT("ue_dan_wesson715")){Add(DanWesson715WeaponAssets::MeshPath,true);Add(DanWesson715WeaponAssets::AnimationPath(TEXT("idle")),true);}
        else if(D==TEXT("ue_qbz191"))
        {
            Add(TEXT("/Game/Weapons/QBZ191/RearGrip20260913/SK_QBZ191_Manny"),true);
            Add(M4A1MW19Assets::AnimationPath(D,TEXT("idle")),true);
            Add(TEXT("/Game/Weapons/QBZ191/Attachments20260913/SM_QBZ191_RearSight"));Add(TEXT("/Game/Weapons/QBZ191/Attachments20260913/SM_QBZ191_FrontSight"));
        }
        else if(D==HK416WeaponAssets::Definition){Add(HK416WeaponAssets::MeshPath,true);Add(M4A1MW19Assets::AnimationPath(D,TEXT("idle")),true);}
        else if(D==TEXT("ue_m4a1"))
        {
            Add(TEXT("/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416"),true);Add(M4A1MW19Assets::AnimationPath(D,TEXT("idle")),true);
            Add(TEXT("/Game/Weapons/M4FoldingSights/SM_M4_RearSight"));Add(TEXT("/Game/Weapons/M4FoldingSights/SM_M4_FrontSight"));
        }
        else
        {
            Add(TEXT("/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative"),true);
            Add(AKMMW19Assets::AnimationPath(D,TEXT("idle")),true);
        }
        const auto Parts=bCatalogExport?CatalogExportParts(Item):GetGameInstance()->GetSubsystem<UGunsmithSystem>()->Installed(Item);
        if(D==SVCHWeaponAssets::Definition)
            Add(Parts.FindRef(TEXT("magazine"))==TEXT("ext_mag")?SVCHMagazineAssets::Extended:SVCHMagazineAssets::Standard,true);
        if(D==M249WeaponAssets::Definition&&M249WeaponAssets::HasFactoryBipod(Parts.FindRef(TEXT("bipod"))))
        {
            Add(M249Bipod::Base,true);Add(M249Bipod::LegA,true);Add(M249Bipod::LegB,true);
            Add(M249BipodAnimation::Profile,true);
        }
        if(D==M24WeaponAssets::Definition&&!Parts.Contains(TEXT("optic")))Add(M24Attachments::MeshPath(M24Attachments::IronSight),true);
        if(D==M24WeaponAssets::Definition)
            Add(M24Attachments::MeshPath(Parts.FindRef(TEXT("body"))==M24Attachments::AdvancedAction?
                TEXT("m24_rail_seat_advanced"):TEXT("m24_rail_seat_native")),true);
        const FString Family=D==TEXT("ue_akm")?TEXT("AKM"):D==TEXT("ue_qbz191")?TEXT("QBZ191"):D==TEXT("ue_ash12")?TEXT("ASH12"):TEXT("M4");
        if(Parts.FindRef(TEXT("underbarrel"))==TEXT("angled_foregrip"))
        {
            const FString R2Path=ResonanceGrip::MeshPath(D,Parts.FindRef(TEXT("body")));
            if(!R2Path.IsEmpty())Add(R2Path,true);
        }
        if(Parts.FindRef(TEXT("optic"))==TEXT("prism_scope_2x"))
        {
            const FString PxPath=PrismScope2XAssets::MeshPath(D);
            if(!PxPath.IsEmpty())Add(PxPath,true);
        }
        if(Parts.FindRef(TEXT("optic"))==TEXT("holographic"))
        {
            const bool bRedRidge=Parts.FindRef(AKMRedRidge::Slot)==AKMRedRidge::Id;
            const FString HxPath=HolographicOpticAssets::MeshPath(D,bRedRidge);
            if(!HxPath.IsEmpty())Add(HxPath,true);
        }
        if(D==ASH12Eclipse::Weapon)
        {
            const int32 AshIndex=ASH12DirectFit::BodyIndex(Parts.FindRef(ASH12Eclipse::Slot));
            const FString Rail=ASH12DirectFit::RailPath(AshIndex);
            const FString Grip=ASH12DirectFit::GripPath(AshIndex,Parts.FindRef(TEXT("underbarrel")));
            if(!Rail.IsEmpty())Add(Rail,true);
            if(!Grip.IsEmpty())Add(Grip,true);
        }
        for(const auto& Part:Parts)
        {
            if(Part.Key==TacticalDeviceVariants::SecondarySlot&&
                (QBZ191Argent::SingleTactical(D,Parts)||A762Amethyst::SingleTactical(D,Parts)))continue;
            FString Key=Part.Value;
            if(TacticalDeviceVariants::IsSlot(Part.Key))
            {
                const FString Direct=RailLockAssets::ForParts(D,Parts.FindRef(TEXT("body")),Part.Key==TacticalDeviceVariants::SecondarySlot,Key);
                if(!Direct.IsEmpty()){Add(Direct,true);continue;}
            }
            if(TacticalDeviceVariants::IsDevice(Key)&&TacticalDeviceVariants::IsSlot(Part.Key))
            {
                const FString BodyKey=Parts.FindRef(TEXT("body"));
                if((D==M24WeaponAssets::Definition&&!M24Attachments::AdvancedInterfacesUnlocked(Parts))
                    ||(Part.Key==TacticalDeviceVariants::SecondarySlot &&
                        (HK416SilentHunter::IsInstalledParts(D,Parts)||HK416HeavyHydraulic::IsInstalledParts(D,Parts))))continue;
                const FString Device=RedLaserAssets::ForParts(D,BodyKey,Part.Key==TacticalDeviceVariants::SecondarySlot,Key);
                if(!Device.IsEmpty()){Add(Device,true);continue;}
            }
            if(Part.Key==TEXT("magazine")&&PolymerMagazine::Supports(D)&&PolymerMagazine::IsOption(Key))
            {
                Add(PolymerMagazine::MeshPath(D==TEXT("ue_lmg201"),Key==PolymerMagazine::Extended),true);
                continue;
            }
            if(Part.Key==TEXT("stock") && Key==TEXT("skeleton"))
            {
                const FString Frame=SkeletonFamily::Path(D,Parts.FindRef(TEXT("body")));
                if(!Frame.IsEmpty())
                {
                    Add(Frame,true);
                    if(D==TEXT("ue_m870"))Add(M870FurnitureAssets::MeshPath(TEXT("factory_reargrip")),true);
                    continue;
                }
            }
            if(D==QBZ191Obsidian::Weapon)
            {
                if(Part.Key==TEXT("body")&&Key==QBZ191Argent::Id)
                {
                    Add(QBZ191Argent::Mesh,true);
                    Add(QBZ191Argent::Path(TEXT("Rear")));Add(QBZ191Argent::Path(TEXT("Front")));
                    continue;
                }
                if(Part.Key!=TEXT("reargrip")&&QBZ191Argent::IsPiece(Part.Key,Key))
                {
                    Add(QBZ191Argent::PartPath(Key,Parts.FindRef(TEXT("body"))==QBZ191Argent::Id),true);
                    continue;
                }
                if(Part.Key==TEXT("body")&&Key==QBZ191Obsidian::Id)
                {
                    Add(QBZ191Obsidian::Mesh,true);
                    Add(QBZ191Obsidian::Path(TEXT("Rear")));Add(QBZ191Obsidian::Path(TEXT("Front")));
                    Add(QBZ191Obsidian::Path(TEXT("WideTrim")));continue;
                }
                if(Part.Key!=TEXT("reargrip")&&QBZ191Obsidian::IsPiece(Part.Key,Key))
                {
                    Add(QBZ191Obsidian::PartPath(Key,Parts.FindRef(TEXT("body"))==QBZ191Obsidian::Id),true);
                    continue;
                }
            }
            if(D==A762EMRail::Weapon && Part.Key==A762EMRail::Slot && Key==A762EMRail::Id)
            {
                Add(A762EMRail::MeshPath,true);
                continue;
            }
            if(D==A762Amethyst::Weapon && Part.Key==A762Amethyst::Slot && Key==A762Amethyst::Id)
            {
                Add(A762Amethyst::MeshPath,true);
                Add(A762Amethyst::MuzzleFlashMeshPath,false);
                Add(A762Amethyst::MuzzleFlashMaterialPath,false);
                Add(A762Amethyst::VentMistMaterialPath,false);
                Add(A762Amethyst::ReloadChimeSoundPath,false);
                continue;
            }
            if(D==M4FrostArcane::Weapon && Part.Key==M4FrostArcane::Slot && Key==M4EnergyAccelerator::Id)
            {
                Add(M4EnergyAccelerator::MeshPath,true);
                Add(LegendaryIronSights::M4EnergySpec.RearMeshPath,true);
                Add(LegendaryIronSights::M4EnergySpec.FrontMeshPath,true);
                Add(M4EnergyAccelerator::DischargeBurstMeshPath,false);
                Add(M4EnergyAccelerator::DischargeBurstMatPath,false);
                Add(M4EnergyAccelerator::RailTrailMeshPath,false);
                Add(M4EnergyAccelerator::RailTrailMatPath,false);
                Add(M4EnergyAccelerator::ChargeStartSoundPath,false);
                Add(M4EnergyAccelerator::ChargeMidSoundPath,false);
                Add(M4EnergyAccelerator::ChargeEndSoundPath,false);
                Add(M4EnergyAccelerator::ChargeStart3DSoundPath,false);
                Add(M4EnergyAccelerator::ChargeMid3DSoundPath,false);
                Add(M4EnergyAccelerator::ChargeEnd3DSoundPath,false);
                Add(M4EnergyAccelerator::DischargeFireSoundPath,false);
                Add(M4EnergyAccelerator::DischargeFire3DSoundPath,false);
                const FString RearGrip=Parts.FindRef(TEXT("reargrip"));
                if(const TCHAR* Gp=RearGripStandardSRGI1::UniversalGripMeshPathForDefinition(D,RearGrip))
                    Add(Gp,true);
                else if(const TCHAR* ExtPath=M4EnergyAccelerator::ResolveRearGripExtensionPath(RearGrip))
                    Add(ExtPath,true);
                const FString EnergyMag=Parts.FindRef(TEXT("magazine"));
                if(EnergyMag.IsEmpty()||EnergyMag==TEXT("false"))
                    Add(M4EnergyAccelerator::MagazineMeshPath,true);
                continue;
            }
            if(D==M4FrostArcane::Weapon && Part.Key==M4FrostArcane::Slot && Key==M4FrostArcane::Id)
            {
                Add(M4FrostArcane::MeshPath,true);
                Add(LegendaryIronSights::M4FrostSpec.RearMeshPath,true);
                Add(LegendaryIronSights::M4FrostSpec.FrontMeshPath,true);
                Add(M4FrostArcane::CryoSmokeMaterialPath,false);
                Add(M4FrostArcane::CryoSmokeStreamNiagaraPath,false);
                Add(M4FrostArcane::VentMistMaterialPath,false);
                Add(M4FrostArcane::MistCardMeshPath,false);
                Add(M4FrostArcane::CryoMist6WayAPath,false);
                Add(M4FrostArcane::CryoMist6WayBPath,false);
                Add(M4FrostArcane::IceShardMeshPath,false);
                Add(M4FrostArcane::IceShardMaterialPath,false);
                Add(M4FrostArcane::IceShardTrailMeshPath,false);
                Add(M4FrostArcane::IceShardTrailMaterialPath,false);
                Add(M4FrostArcane::ImpactBurstMaterialPath,false);
                continue;
            }
            if(D==HK416SilentHunter::Weapon && Part.Key==HK416SilentHunter::Slot && Key==HK416SilentHunter::Id)
            {
                Add(HK416SilentHunter::MeshPath,true);
                continue;
            }
            if(D==HK416HeavyHydraulic::Weapon && Part.Key==HK416HeavyHydraulic::Slot && Key==HK416HeavyHydraulic::Id)
            {
                Add(HK416HeavyHydraulic::MeshPath,true);
                continue;
            }
            if(D==ASH12Eclipse::Weapon && Part.Key==ASH12Eclipse::Slot && (Key==ASH12Eclipse::Id || Key==ASH12Eclipse::RoseId))
            {
                Add(Key==ASH12Eclipse::RoseId?ASH12Eclipse::RosePath:ASH12Eclipse::MeshPath,true);
                const auto& Spec = Key==ASH12Eclipse::RoseId ? LegendaryIronSights::ASH12RoseLineSpec : LegendaryIronSights::ASH12EclipseSpec;
                Add(Spec.RearMeshPath,true);
                Add(Spec.FrontMeshPath,true);
                continue;
            }
            if(D==M16DawnVerdict::Weapon && Part.Key==M16DawnVerdict::Slot && Key==M16DawnVerdict::Id)
            {
                Add(M16DawnVerdict::MeshPath,true);
                continue;
            }
            if(D==M16AstralOrrery::Weapon && Part.Key==M16AstralOrrery::Slot && Key==M16AstralOrrery::Id)
            {
                Add(M16AstralOrrery::MeshPath,true);
                Add(LegendaryIronSights::M16AstralSpec.RearMeshPath,true);
                Add(LegendaryIronSights::M16AstralSpec.FrontMeshPath,true);
                Add(M16AstralOrrery::OrbCoreMeshPath,false);
                Add(M16AstralOrrery::Ring1MeshPath,false);
                Add(M16AstralOrrery::Ring2MeshPath,false);
                Add(M16AstralOrrery::Ring3MeshPath,false);
                Add(M16AstralOrrery::TrailInnerMeshPath,false);
                Add(M16AstralOrrery::TrailMidMeshPath,false);
                continue;
            }
            if(D==AKMRedRidge::Weapon && Part.Key==AKMRedRidge::Slot && Key==AKMBlackFalcon::Id)
            {
                Add(AKMBlackFalcon::MeshPath,true);
                Add(LegendaryIronSights::AKMAegisSpec.RearMeshPath,true);
                Add(LegendaryIronSights::AKMAegisSpec.FrontMeshPath,true);
                if(AKMBlackFalcon::IsFactoryOption(Parts.FindRef(TEXT("optic"))))Add(AKMBlackFalcon::RaisedMeshPath,true);
                if(AKMBlackFalcon::IsFactoryOption(Parts.FindRef(TEXT("stock"))))Add(AKMBlackFalcon::StockPath,true);
                if(AKMBlackFalcon::IsFactoryOption(Parts.FindRef(TEXT("reargrip"))))Add(AKMBlackFalcon::RearGripPath,true);
                continue;
            }
            if(D==AKMRedRidge::Weapon && Part.Key==AKMRedRidge::Slot && Key==AKMRedRidge::Id)
            {
                Add(AKMRedRidge::TrimmedBaseMeshPath,true);
                Add(AKMRedRidge::MeshPath,true);
                Add(AKMRedRidge::RotorMeshPath,true);
                const FString Optic=Parts.FindRef(TEXT("optic"));
                if(!Optic.IsEmpty() && Optic!=TEXT("false") && Optic!=TEXT("none"))
                {
                    Add(AKMRedRidge::FoldedMeshPath,true);
                    if(Optic==TEXT("holographic"))Add(AKMRedRidge::RailHolographicPath,true);
                    if(Optic==PSO1AttachmentAssets::Variant)Add(AKMRedRidge::RailPSO1Path,true);
                }
                const FString Stock=Parts.FindRef(TEXT("stock"));
                if (Stock.IsEmpty() || Stock==TEXT("false"))
                    Add(AKMRedRidge::FactoryStockPath,true);
                else if (const TCHAR* PlateFree=AKMRedRidge::PlateFreeStockPath(Stock))
                    Add(PlateFree,true);
                continue;
            }
            if(Part.Key==TEXT("underbarrel")&&Key==LMGStabilityGrip::Id&&LMGStabilityGrip::Supports(D))
            {
                Add(LMGStabilityGrip::MeshPath(D),true);
                if(D!=M249WeaponAssets::Definition)
                {
                    Add(LMGStabilityGrip::ProfilePath(D),true);
                    // The shared component is first configured by its host's
                    // upright-grip route before receiving the fitted mesh.
                    Add(D==TEXT("ue_lmg201")?LMG201Attachments::MeshPath(TEXT("vertical")):PKMAttachments::MeshPath(TEXT("vertical")),true);
                }
                continue;
            }
            if(D==M249WeaponAssets::Definition)
            {
                if(Part.Key==TEXT("optic")&&M249OpticAssets::Supports(Key))
                {
                    Add(M249OpticAssets::MeshPath(Key),true);
                    const FString Moving=M249OpticAssets::MovingPart(Key);
                    if(!Moving.IsEmpty())Add(M249OpticAssets::MeshPath(Moving),true);
                    if(M249OpticAssets::NeedsRail(Key))Add(M249OpticAssets::Rail,true);
                }
                else if(Part.Key==TEXT("magazine")&&M249SideMagazine::Supports(Key))
                {
                    Add(M249SideMagazine::MeshPath(Key),true);Add(M249SideMagazine::PortMesh,true);
                }
                else if(M249Attachments::Supports(Part.Key,Key))
                {
                    if(Part.Key==TEXT("reargrip"))
                    {
                        if(const TCHAR* Gp=RearGripStandardSRGI1::UniversalGripMeshPathForDefinition(D,Key))Add(Gp,true);
                        else Add(M249Attachments::MeshPath(Key),true);
                    }
                    else Add(M249Attachments::MeshPath(Key),true);
                    if(Part.Key==TEXT("underbarrel"))Add(M249Attachments::ProfilePath(FName(*M249Attachments::ForegripFamily(Key))),true);
                }
                continue;
            }
            if(Part.Key==TEXT("stock")&&SniperSkeletonStock::IsReplacement(D,Key))
            {
                Add(SniperSkeletonStock::MeshPath(D,Parts.FindRef(TEXT("body"))==M24Attachments::AdvancedAction,Key),true);
                if(D==TEXT("ue_m24"))
                {
                    const FString RG=Parts.FindRef(TEXT("body"))==M24Attachments::AdvancedAction?Parts.FindRef(TEXT("reargrip")):FString();
                    if(const TCHAR* Gp=RearGripStandardSRGI1::UniversalGripMeshPathForDefinition(D,RG))Add(Gp,true);
                    else Add(SniperSkeletonStock::M24GripMeshPath(RG),true);
                    Add(SniperSkeletonStock::M24ProfilePath(SniperSkeletonStock::M24GripFamilyForVariant(RG,false)),true);
                    Add(SniperSkeletonStock::M24ProfilePath(SniperSkeletonStock::M24GripFamilyForVariant(RG,true)),true);
                    if (Key == SniperSkeletonStock::M24CarbonId)
                        for (const bool Extended : {false, true})
                            Add(SniperSkeletonStock::M24CarbonMeleePath(SniperSkeletonStock::M24GripFamilyForVariant(RG,Extended)),true);
                    if(Parts.FindRef(TEXT("body"))==M24Attachments::AdvancedAction)Add(SniperSkeletonStock::M24FrontMeshPath(),true);
                }
                continue;
            }
            if(Part.Key==TEXT("muzzle")&&Key==SniperSuppressorAssets::Part&&SniperSuppressorAssets::Supports(D))
            {
                Add(SniperSuppressorAssets::MeshPath,true);
                continue;
            }
            if(Part.Key==TEXT("muzzle")&&Key==SniperSuppressorAssets::Zhiming&&SniperSuppressorAssets::SupportsZhiming(D))
            {
                Add(SniperSuppressorAssets::ZhimingMesh,true);
                continue;
            }
            if(D==TEXT("ue_m24"))
            {
                if(Part.Key==TacticalDeviceVariants::PrimarySlot&&(TacticalDeviceVariants::IsLaser(Key)||Key==TEXT("flashlight")))
                    Add(TacticalDeviceVariants::FittedMeshPath(TEXT("M24"),Key,false),true);
                if(Part.Key==TEXT("reargrip")&&SniperSkeletonStock::IsReplacement(D,Parts.FindRef(TEXT("stock"))))continue;
                if(Part.Key==TEXT("bolt")&&Key==M24Attachments::CarbonBolt)Add(M24Attachments::CarbonBoltMaterial,true);
                if(Key==M24Bipod::Id){Add(M24Bipod::Base,true);Add(M24Bipod::LegA,true);Add(M24Bipod::LegB,true);Add(M24Bipod::Profile,true);}
                if(Part.Key==TEXT("optic"))Key=M24Attachments::OpticPart(Key);
                if(M24Attachments::IsPart(Key))Add(M24Attachments::MeshPath(Key),true);
                if(Part.Key==TEXT("optic"))
                {
                    const FString Moving=M24Attachments::MovingOpticPart(Key);
                    if(!Moving.IsEmpty())Add(M24Attachments::MeshPath(Moving),true);
                }
                continue;
            }
            if(Part.Key==TEXT("optic")&&Key==KVScopeAssets::Id)
            {
                Add(KVScopeAssets::MeshPath(D),true);Add(KVScopeAssets::SeatPath(D),true);
                // Native installation first configures the host LPVO (or 2x prism on RSH-12) interface.
                Key=D==RSH12WeaponAssets::Definition?TEXT("prism_scope_2x"):TEXT("lpvo_1_6x");
            }
            if(D==TEXT("ue_saiga12k"))
            {
                if(Key.IsEmpty()||Key==TEXT("false"))continue;
                if(TacticalDeviceVariants::IsSlot(Part.Key))
                    Add(TacticalDeviceVariants::FittedMeshPath(TEXT("Saiga12K"),Key,Part.Key==TEXT("tactical_secondary")),true);
                else if(Part.Key==TEXT("underbarrel"))
                {
                    const FString Grip=Saiga12KAttachments::ForegripFamily(Key);
                    if(!Grip.IsEmpty())
                    {
                        Add(Saiga12KAttachments::MeshPath(Grip),true);
                        Add(Saiga12KWeaponAssets::AnimationPath(TEXT("idle"),Grip),true);
                    }
                }
                else if(Part.Key==TEXT("magazine")&&Key==Saiga12KMagazineAssets::Part)Add(Saiga12KMagazineAssets::MeshPath,true);
                else if(Part.Key==TEXT("magazine")&&Key==Saiga12KMagazineAssets::DrumPart)Add(Saiga12KMagazineAssets::DrumMeshPath,true);
                else if(Part.Key==TEXT("reargrip"))
                {
                    if(const TCHAR* Gp=RearGripStandardSRGI1::UniversalGripMeshPathForDefinition(D,Key))Add(Gp,true);
                    else Add(Saiga12KAttachments::MeshPath(Key),true);
                }
                else if(Part.Key!=TEXT("magazine"))Add(Saiga12KAttachments::MeshPath(Key),true);
                if(Part.Key==TEXT("optic")&&Saiga12KAttachments::SupportsOptic(Key))
                {
                    if(Key!=TEXT("eoth_holographic"))Add(Saiga12KAttachments::MeshPath(TEXT("OpticSeat_")+Key),true);
                    if(Key==TEXT("lpvo_1_6x"))Add(Saiga12KAttachments::MeshPath(TEXT("lpvo_ring")),true);
                    if(Key==TEXT("thermal_scope"))Add(Saiga12KAttachments::MeshPath(TEXT("thermal_selector")),true);
                }
                continue;
            }
            if(D==TEXT("ue_m870")&&Part.Key==TEXT("stock"))
            {
                const FString Stock=Parts.FindRef(TEXT("stock"));
                if(M870FurnitureAssets::SupportsStock(Stock))
                {
                    Add(M870FurnitureAssets::MeshPath(Stock),true);
                    Add(M870FurnitureAssets::MeshPath(TEXT("factory_reargrip")),true);
                }
                continue;
            }
            if(D==TEXT("ue_m870")&&Part.Key==TEXT("underbarrel"))
            {
                const FString FamilyKey=M870FurnitureAssets::ForegripFamily(Key);
                if(!FamilyKey.IsEmpty())
                {
                    Add(M870FurnitureAssets::MeshPath(FamilyKey),true);
                    Add(M870FurnitureAssets::ProfilePath(FName(FamilyKey==TEXT("tactical_vertical")?TEXT("vertical"):*FamilyKey)),true);
                }
                continue;
            }
            if(D==Super90WeaponAssets::Definition&&Part.Key==TEXT("muzzle")
                &&(Key==ShotgunChokeAssets::Part||Key==ShotgunBirdcageAssets::Part||Key==ShotgunSuppressorAssets::Part||Key==ShotgunDuckbillAssets::Part))
            {
                const bool ExtendedTube=Parts.FindRef(TEXT("magazine"))==Super90TubeMagazineAssets::Part;
                Add(Key==ShotgunDuckbillAssets::Part?ShotgunDuckbillAssets::MeshPath:
                    Key==ShotgunSuppressorAssets::Part?(ExtendedTube?Super90TubeMagazineAssets::SuppressorMeshPath:ShotgunSuppressorAssets::MeshPath):
                    Key==ShotgunBirdcageAssets::Part?ShotgunBirdcageAssets::MeshPath:
                    (ExtendedTube?Super90TubeMagazineAssets::ChokeMeshPath:ShotgunChokeAssets::MeshPath),true);
                if(Key==ShotgunSuppressorAssets::Part)Add(ShotgunSuppressorAssets::SoundPath);
                continue;
            }
            if(D==Super90WeaponAssets::Definition&&Part.Key==TEXT("stock"))
            {
                if(Super90StockAssets::Supports(Key))Add(Super90StockAssets::MeshPath(Key),true);
                continue;
            }
            if(D==Super90WeaponAssets::Definition&&Part.Key==TEXT("magazine")&&Key==Super90TubeMagazineAssets::Part)
            {
                Add(Super90TubeMagazineAssets::MeshPath,true);continue;
            }
            if(D==M870WeaponAssets::Definition&&Part.Key==TEXT("magazine")&&Key==M870TubeMagazineAssets::Part)
            {
                Add(M870TubeMagazineAssets::MeshPath,true);continue;
            }
            if(Part.Key==TEXT("stock")&&Key==LegendaryTacticalStock::Part)
            {
                Add((HK416SilentHunter::IsInstalledParts(D,Parts)||HK416HeavyHydraulic::IsInstalledParts(D,Parts))
                    ?FString(HK416SilentHunter::LegendaryStockMeshPath)
                    :LegendaryTacticalStock::MeshPath(D),true);
                continue;
            }
            if(HK416SilentHunter::BlocksSlot(Part.Key)&&HK416SilentHunter::IsInstalledParts(D,Parts))
                continue;
            if(HK416HeavyHydraulic::BlocksSlot(Part.Key)&&HK416HeavyHydraulic::IsInstalledParts(D,Parts))
                continue;
            if(TacticalDeviceVariants::IsSlot(Part.Key)&&(TacticalDeviceVariants::SupportsSecondary(D)||D==Super90WeaponAssets::Definition||D==M870WeaponAssets::Definition||D==M16WeaponAssets::Definition))
            {
                // The AKM modern chassis and M16A2 underside rail mount M4-family rail clamps (TacticalDeviceComponent).
                const FString DeviceFamily=((D==AKMRedRidge::Weapon&&AKMBlackFalcon::TacticalUnlocked(Parts))||D==M16WeaponAssets::Definition)
                    ?FString(AKMBlackFalcon::TacticalMeshFamily):TacticalDeviceVariants::FamilyForDefinition(D);
                if(TacticalDeviceVariants::IsLaser(Key)||Key==TEXT("flashlight"))
                {
                    Add(TacticalDeviceVariants::FittedMeshPath(DeviceFamily,Key,D!=M16WeaponAssets::Definition&&Part.Key==TacticalDeviceVariants::SecondarySlot),true);
                    if(DeviceFamily==TEXT("M4")||DeviceFamily==TEXT("AKM")||DeviceFamily==TEXT("QBZ191"))
                    {
                        const FString Root=TEXT("/Game/Weapons/TacticalDevices20260913/");
                        if(Key==TEXT("flashlight"))
                            Add(Root+TEXT("HunyuanV3/")+DeviceFamily+TEXT("/flashlight/M_")+DeviceFamily+TEXT("_flashlight_Body_MetalTail"),true);
                        else if(Key!=TacticalDeviceVariants::BlessedLaser)
                            Add(Root+DeviceFamily+TEXT("/laser/M_")+DeviceFamily+TEXT("_laser_Body_OpticalV2"),true);
                    }
                }
                continue;
            }
            if(TacticalDeviceVariants::IsSlot(Part.Key)&&Key==TacticalDeviceVariants::BlessedLaser)
            {
                Add(TacticalDeviceVariants::BlessedMeshPath(TacticalDeviceVariants::FamilyForDefinition(D)));
                continue;
            }
            if(TacticalDeviceVariants::IsSlot(Part.Key))Key=TacticalDeviceVariants::MeshVariant(Key);
            if(Key.IsEmpty()||Key==TEXT("false")||Key==TEXT("factory"))continue;
            if(TacticalDeviceVariants::IsSlot(Part.Key)&&(D==TEXT("ue_m4a1")||D==TEXT("ue_akm")||D==TEXT("ue_qbz191")||D==TEXT("ue_ash12")))
            {
                if(D==TEXT("ue_ash12"))Add(TEXT("/Game/Weapons/ASH12/TacticalDevices20260920/")+Key+TEXT("/SM_ASH12_")+Key,true);
                else
                {
                    const FString Root=TEXT("/Game/Weapons/TacticalDevices20260913/");
                    Add(Root+(Key==TEXT("flashlight")?TEXT("HunyuanV3/"):TEXT(""))+Family+TEXT("/")+Key+TEXT("/SM_TacticalDevice"),true);
                    Add(Key==TEXT("flashlight")?Root+TEXT("HunyuanV3/")+Family+TEXT("/flashlight/M_")+Family+TEXT("_flashlight_Body_MetalTail")
                        :Root+Family+TEXT("/laser/M_")+Family+TEXT("_laser_Body_OpticalV2"),true);
                }
                continue;
            }
            if((D==Super90WeaponAssets::Definition||D==M870WeaponAssets::Definition)&&Part.Key==TEXT("reload_device")&&Key==Super90SpeedloaderAssets::Id)
            {
                Add(Super90SpeedloaderAssets::GuideFor(D==M870WeaponAssets::Definition),true);
                continue;
            }
            if(D==PitViper2011WeaponAssets::Definition && Part.Key==TEXT("muzzle") && Key==PitViper2011SICompensator::Part)
            {
                Add(PitViper2011SICompensator::MeshPath,true);
                continue;
            }
            if(Part.Key!=TEXT("reargrip")&&AR416Furniture::IsPart(Key)&&AR416Furniture::Supports(D))
            {
                Add(AR416Furniture::MeshPath(D,Key),true);
                continue;
            }
            if (D == RSH12WeaponAssets::Definition && Part.Key == TEXT("tactical") && RSH12TacticalAssets::Supports(Key))
            {
                Add(RSH12TacticalAssets::MeshPath(Key), true);
                continue;
            }
            if (D == RSH12WeaponAssets::Definition && Part.Key == TEXT("muzzle") && RSH12MuzzleAssets::Supports(Key))
            {
                Add(RSH12MuzzleAssets::FittedMeshPath(Key), true);
                continue;
            }
            if(D==TEXT("ue_m870") && Part.Key==TEXT("optic") && M870OpticAssets::Supports(Key))
            {
                Add(M870OpticAssets::MeshPath(Key),true);
                if(Key!=TEXT("thermal_scope") && Key!=TEXT("eoth_holographic") && Key!=TEXT("lpvo_1_6x"))Add(M870OpticAssets::SeatPath(Key),true);
                if(Key==TEXT("lpvo_1_6x"))Add(M870OpticAssets::MeshPath(TEXT("lpvo_ring")),true);
                if(Key==TEXT("thermal_scope"))Add(M870OpticAssets::MeshPath(TEXT("thermal_selector")),true);
                continue;
            }
            if(Part.Key==TEXT("optic")&&Key==TEXT("thermal_scope")&&ThermalScopeAssets::SupportsWeapon(D))
            {
                Add(ThermalScopeAssets::MeshPath(D),true);Add(ThermalScopeAssets::SelectorPath(D),true);
                Key=CommonHK416Parts::OpticInterface(D);
            }
            if (D == TEXT("ue_super90") && Part.Key == TEXT("optic") && Super90OpticAssets::Supports(Key))
            {
                Add(Super90OpticAssets::MeshPath(Key),true);
                if(Key==TEXT("lpvo_1_6x"))Add(Super90OpticAssets::MeshPath(TEXT("lpvo_ring")),true);
                continue;
            }
            if(D==TEXT("ue_super90")&&Part.Key==TEXT("underbarrel"))
            {
                const FString GripFamily=Super90ForegripAssets::Family(Key);
                if(!GripFamily.IsEmpty())Add(Super90ForegripAssets::MeshPath(GripFamily),true);
                continue;
            }
            if(Part.Key==TEXT("reargrip")&&RearGripStandardSRGI1::IsStandardizedForDefinition(D,Key))
            {
                if(const TCHAR* Gp=RearGripStandardSRGI1::UniversalGripMeshPathForDefinition(D,Key))Add(Gp,true);
                if(const TCHAR* Ap=RearGripStandardSRGI1::AdapterMeshPathForDefinition(D,Parts.FindRef(TEXT("body"))))Add(Ap,true);
                continue;
            }
            if(D==TEXT("ue_super90")&&Part.Key==TEXT("reargrip"))
            {
                continue;
            }
            if (D == RSH12WeaponAssets::Definition && Part.Key == TEXT("optic") && RSH12OpticAssets::Supports(Key))
            {
                Add(RSH12OpticAssets::MeshPath(Key), true);
                if (RSH12OpticAssets::NeedsRail(Key)) Add(RSH12OpticAssets::RailPath(Key), true);
                continue;
            }
            if (Part.Key == TEXT("optic") && Key == CommonHK416Parts::Optic && EOTech552Assets::SupportsWeapon(D))
            {
                Add(CommonHK416Parts::MeshPath(D, Key), true);
                // Native interface setup also needs its donor and any bridge.
                Key = CommonHK416Parts::OpticInterface(D);
                if (D == TEXT("ue_pkm_lowpoly")) Add(PKMAttachments::MeshPath(TEXT("optic_rail")), true);
            }
            if (Part.Key == TEXT("muzzle") && Key == CommonHK416Parts::Suppressor)
            {
                Add(CommonHK416Parts::MeshPath(D, Key), true);
                if (D == TEXT("ue_dan_wesson715"))
                { Add(DanWesson715FittedParts::MeshPath(DanWesson715FittedParts::Brake), true); continue; }
                Key = TEXT("suppressor");
            }
            if(D==HK416WeaponAssets::Definition)
            {
                if(Part.Key==TEXT("muzzle")&&Key==TEXT("true"))Key=TEXT("suppressor");
                if(Part.Key==TEXT("underbarrel"))
                    Key=Key==TEXT("vertical_foregrip")?TEXT("vertical"):Key==TEXT("tactical_vertical_foregrip")?TEXT("tactical_vertical"):Key==TEXT("canted_foregrip")?TEXT("canted"):Key==TEXT("prism_handstop")?TEXT("prism"):TEXT("angled");
                if(Key==TEXT("lpvo_1_6x"))Add(HK416WeaponAssets::AttachmentPath(TEXT("lpvo_ring")),true);
                Add(HK416WeaponAssets::AttachmentPath(Key),true);
                continue;
            }

            if(Part.Key==TEXT("reargrip")&&PistolGripSurface::IsPart(Key))
            {
                FGunsmithWeapon CatalogWeapon;
                const auto* GripWeapon=ColdSteelIconGrip::Resolve(GetGameInstance(),bCatalogExport,D,Key,CatalogWeapon);
                Add(PistolGripSurface::MeshPath(GripWeapon,Key),true);
                Add(PistolGripSurface::MaterialPath(Key,GripWeapon),true);
                continue;
            }
            if(Part.Key==TEXT("optic")&&Key==PSO1AttachmentAssets::Variant)
            {
                if(PSO1AttachmentAssets::Supports(D))Add(PSO1AttachmentAssets::MeshPath(D));
                continue;
            }
            if(Key==TEXT("angled_foregrip"))Key=TEXT("angled");
            else if(Key==TEXT("vertical_foregrip"))Key=TEXT("vertical");
            else if(Key==TEXT("tactical_vertical_foregrip"))Key=TEXT("tactical_vertical");
            else if(Key==TEXT("canted_foregrip"))Key=TEXT("canted");
            else if(Key==TEXT("prism_handstop"))Key=TEXT("prism");
            if(D==TEXT("ue_svd"))
            {
                if(Part.Key==TEXT("muzzle")&&Key==TEXT("true"))Key=TEXT("suppressor");
                if(Part.Key!=TEXT("barrel"))Add(SVDAttachments::MeshPath(Key));
                if(Part.Key==TEXT("optic"))Add(SVDAttachments::MeshPath(TEXT("optic_bridge")));
                if(Key==TEXT("lpvo_1_6x"))Add(SVDAttachments::MeshPath(TEXT("lpvo_ring")));
                continue;
            }
            if(D==SVCHWeaponAssets::Definition)
            {
                if(Part.Key==TEXT("underbarrel"))
                    Add(SVDAttachments::MeshPath(Key));
                else if(Part.Key==TEXT("optic"))
                {
                    if(Key==TEXT("lpvo_1_6x")){Add(LPVO1to6XAssets::MeshPath(D),true);Add(LPVO1to6XAssets::RingPath(),true);}
                    else
                    {
                        const FString Root=TEXT("/Game/Weapons/AttachmentFinish20260913/M4/Meshes/");
                        const FString Name=Key==TEXT("prism_scope_2x")?TEXT("SM_PrismScope2X"):Key==TEXT("panoramic_red_dot")?TEXT("SM_PanoramicRedDot"):TEXT("SM_M4_Holographic");
                        Add(Root+Name);
                    }
                }
                else if(Part.Key==TEXT("muzzle"))
                {
                    const FString MuzzleKey=Key==TEXT("true")?FString(TEXT("suppressor")):Key;
                    if(MuzzleKey==TEXT("tactical_suppressor"))Add(TacticalSuppressorAssets::MeshPath(TEXT("M4")));
                    else Add(TEXT("/Game/Weapons/M4MuzzlesV1/SM_M4_")+MuzzleKey);
                }
                continue;
            }
            if(D==TEXT("ue_lmg201"))
            {
                // The ammo box and belt are sections of the private feed mesh.
                if(Part.Key==TEXT("magazine")&&Key==TEXT("large_drum"))Add(LMG201WeaponAssets::DrumMeshPath);
                if(Part.Key==TEXT("bipod") || Part.Key==TEXT("magazine"))continue;
                if(Key==TEXT("true"))Key=TEXT("suppressor");
                Add(LMG201WeaponAssets::AttachmentPath(Key));
                if(Key==TEXT("lpvo_1_6x"))Add(LMG201WeaponAssets::AttachmentPath(TEXT("lpvo_ring")));
            }
            else if(D==TEXT("ue_a762"))Add(A762Attachments::MeshPath(Key));
            else if(D==TEXT("ue_pkm_lowpoly"))
            {
                if(Key==TEXT("pkm_bipod"))
                {Add(PKMBipodAssets::Base);Add(PKMBipodAssets::LegA);Add(PKMBipodAssets::LegB);}
                else Add(PKMAttachments::MeshPath(Key));
            }
            else if(D==TEXT("ue_m16a2"))
            {
                const FString M16Fit=M16DirectFit::Grip(M16DirectFit::BodyIndex(Parts.FindRef(TEXT("body"))),Key);
                Add(M16Fit.IsEmpty()?M16Attachments::MeshPath(Key):M16Fit);
            }
            else if(D==TEXT("ue_qbz191"))
            {
                // Resolve the same asset name as ConfigureFitted. The catalog stores the original suppressor as a bool.
                const bool bSuppressor=Part.Key==TEXT("muzzle")&&Key==TEXT("true");
                Add(QBZ191Attachments::MeshPath(bSuppressor?FString(TEXT("suppressor")):Key),bSuppressor);
            }
            else if(D==TEXT("ue_ash12"))Add(ASH12WeaponAssets::OpticMeshPath(Key));
            else if(D==G18WeaponAssets::Definition)
            {
                if(Part.Key==TEXT("muzzle")&&Key==TEXT("true"))Key=TEXT("suppressor");
                if(Part.Key!=TEXT("barrel")&&Part.Key!=TEXT("trigger"))Add(G18WeaponAssets::AttachmentPath(Key));
            }
            else if(D==TEXT("ue_m1911"))Add(M1911WeaponAssets::AttachmentPath(Key));
            else if(D==TEXT("ue_dan_wesson715"))
            {
                if(DanWesson715FittedParts::Supports(Key))Add(DanWesson715FittedParts::MeshPath(Key),true);
                else if(Part.Key==TEXT("optic")||TacticalDeviceVariants::IsSlot(Part.Key))Add(DanWesson715WeaponAssets::AttachmentPath(Key));
            }
            if(D==TEXT("ue_m4a1")||D==TEXT("ue_akm"))
            {
                if(Part.Key==TEXT("optic"))
                {
                    if(Key==TEXT("lpvo_1_6x")){Add(LPVO1to6XAssets::MeshPath(D),true);Add(LPVO1to6XAssets::RingPath(),true);}
                    else
                    {
                        const FString Root=D==TEXT("ue_akm")?TEXT("/Game/Weapons/AKMIntegration/SovietFab/OpticSteel/"):TEXT("/Game/Weapons/AttachmentFinish20260913/M4/Meshes/");
                        const FString Name=Key==TEXT("prism_scope_2x")?TEXT("SM_PrismScope2X"):Key==TEXT("panoramic_red_dot")?TEXT("SM_PanoramicRedDot"):D==TEXT("ue_akm")?TEXT("SM_AKM_optic"):TEXT("SM_M4_Holographic");
                        Add(Root+Name);
                    }
                    if(D==TEXT("ue_akm"))Add(TEXT("/Game/Weapons/AKMIntegration/SovietFab/Optics/SM_AKM_Mount_")+Key);
                }
                if(Part.Key==TEXT("underbarrel")||Part.Key==TEXT("muzzle"))
                {
                    const FString MuzzleOrGripKey=(Part.Key==TEXT("muzzle")&&Key==TEXT("true"))?FString(TEXT("suppressor")):Key;
                    if(Key==TEXT("angled"))Add(TEXT("/Game/Weapons/ResonanceGrip20260913/MeshyIntegration/")+Family+TEXT("/SM_ResonanceGrip"));
                    if(D==TEXT("ue_akm"))
                    {
                        if(Part.Key==TEXT("underbarrel")&&AKMBlackFalcon::TacticalUnlocked(Parts)&&AKMBlackFalcon::IsRailGripKey(*Key))
                            Add(AKMBlackFalcon::GripMeshPath(*Key),true);
                        else
                            Add(TEXT("/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_")+MuzzleOrGripKey+(MuzzleOrGripKey==TEXT("canted")?TEXT("_CompactMount"):TEXT("")));
                    }
                    else
                    {
                        if(Part.Key==TEXT("muzzle"))Add(TEXT("/Game/Weapons/M4MuzzlesV1/SM_M4_")+MuzzleOrGripKey);
                        if(Key==TEXT("prism"))Add(TEXT("/Game/Weapons/AttachmentFinish20260913/M4/Meshes/SM_PrismHandstop"));
                        if(Key==TEXT("vertical"))Add(TEXT("/Game/Weapons/M4VerticalGripCompact75/SM_VerticalForegrip"));
                        if(Key==TEXT("canted"))Add(TEXT("/Game/Weapons/M4CantedForegrip/SM_CantedForegrip"));
                    }
                }
                if(Part.Key==TEXT("stock"))
                {
                    if(Key==TEXT("skeleton"))Add(D==TEXT("ue_akm")?TEXT("/Game/Weapons/ReferenceStock5080/AKM/SM_SkeletonStock"):TEXT("/Game/Weapons/ReferenceStock5080/SM_SkeletonStock"));
                    if(Key==TEXT("qr_performance"))Add(TEXT("/Game/Weapons/QRPerformanceStock/Meshy20260913/")+Family+TEXT("/SM_PerformanceStock"));
                    if(Key==TEXT("core_stock"))Add(TEXT("/Game/Weapons/CoreStock20260914/Meshy0914005605/")+Family+TEXT("/SM_CoreStock"));
                    if(Key==TEXT("tactical_telescopic"))Add(TEXT("/Game/Weapons/TacticalTelescopicStock20260914/")+Family+TEXT("/SM_TacticalTelescopicStock"));
                    if(D==M4EnergyAccelerator::Weapon&&Key==M4EnergyAccelerator::StockId)Add(M4EnergyAccelerator::StockMeshPath,true);
                }
                if(Part.Key==TEXT("reargrip"))
                {
                    Add(FString::Printf(TEXT("/Game/Weapons/StableRearGripV2_20261214/%s/SM_%s_StableAntiSlipRearGrip"),*Family,*Family));
                    Add(TEXT("/Game/Weapons/RearGripFinish20260913/")+Family+TEXT("/balanced/SM_BalancedRearGrip"));
                    Add(TEXT("/Game/Weapons/RearGripFinish20260913/")+Family+TEXT("/phantom/SM_PhantomRearGrip"));
                    if(D==TEXT("ue_m4a1"))Add(TEXT("/Game/Weapons/RearGripFinish20260913/M4/balanced/Seam20260914/SM_BalancedRearGrip"));
                }
            }
            if(Key==TEXT("tactical_vertical")&&!(D==AKMRedRidge::Weapon&&AKMBlackFalcon::TacticalUnlocked(Parts)))
                Add(TEXT("/Game/Weapons/TacticalVerticalForegrip20260919/")+Family+TEXT("/SM_TacticalVerticalForegrip"));
            if(Key==TEXT("tactical_suppressor"))Add(D==TEXT("ue_ash12")?FString(ASH12WeaponAssets::TacticalSuppressorMeshPath):TacticalSuppressorAssets::MeshPath(*Family));
            if(D==TEXT("ue_ash12")&&Key==TEXT("ash12_tactical_suppressor"))Add(ASH12WeaponAssets::TacticalSuppressorMeshPath,true);
            if(D==TEXT("ue_ash12")&&Key==TEXT("ash12_tactical_brake"))Add(ASH12WeaponAssets::TacticalBrakeMeshPath,true);
            if(D==ASH12Eclipse::Weapon)
            {
                if(Key==ASH12Eclipse::LongMagazine)Add(ASH12Eclipse::LongMesh);
                if(ASH12Eclipse::IsRoseMagazine(Key))Add(Key==ASH12Eclipse::RoseLong?ASH12Eclipse::RoseLongPath:ASH12Eclipse::RoseStandardPath,true);
                if(ASH12Eclipse::IsPad(Key))Add(ASH12Eclipse::PadPath(Parts.FindRef(ASH12Eclipse::Slot),Key),true);
            }
            if(D==M4EnergyAccelerator::Weapon&&M4EnergyAccelerator::IsEnergyMagazineId(Key))
            {
                Add(M4EnergyAccelerator::ResolveMagazineMeshPath(Key),true);
            }
            if(Key==TEXT("ext_mag"))
            {
                if(D==TEXT("ue_akm"))Add(TEXT("/Game/Weapons/ExtMagContinuity20260919/SM_ExtMag_AKM40_Continuous"));
                if(D==TEXT("ue_m4a1"))Add(TEXT("/Game/Weapons/M4GridUnified20260919/SM_M4_ExtMag40_Grid"));
                if(D==TEXT("ue_qbz191"))Add(TEXT("/Game/Weapons/ExtMagRemodel20260919/SM_ExtMag_QBZ40_Remodel"));
                if(D==TEXT("ue_ash12"))Add(ASH12WeaponAssets::ExtendedMagazineMeshPath);
            }
            if(Key==TEXT("large_drum"))
            {
                if(D==TEXT("ue_akm"))Add(TEXT("/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_drum"));
                if(D==TEXT("ue_m4a1"))Add(TEXT("/Game/Weapons/AttachmentFinish20260913/M4/Meshes/SM_M4_LargeDrum"));
            }
            if(Key==TEXT("lpvo_1_6x"))
            {
                if(D==TEXT("ue_a762"))Add(A762Attachments::MeshPath(TEXT("lpvo_ring")));
                else if(D==TEXT("ue_pkm_lowpoly"))Add(PKMAttachments::MeshPath(TEXT("lpvo_ring")));
                else if(D==TEXT("ue_m16a2"))Add(M16Attachments::MeshPath(TEXT("lpvo_ring")));
                else if(D==TEXT("ue_qbz191"))Add(QBZ191Attachments::MeshPath(TEXT("lpvo_ring")));
                else if(D==TEXT("ue_ash12"))Add(ASH12WeaponAssets::OpticMeshPath(TEXT("lpvo_ring")));
            }
        }
    }
    // Keep the handle until capture/pickup preparation finishes, so GC cannot unload prefetched resources.
    ResourceLoad=bCatalogExport?UAssetManager::GetStreamableManager().RequestSyncLoad(Paths):
        UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths,FStreamableDelegate(),FStreamableManager::DefaultAsyncLoadPriority);
    SetWaitState(TEXT("AsyncResources"));
}
