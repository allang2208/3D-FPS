#include "ColdSteelPickup.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"
#include "../Items/PortableJournal.h"
#include "../Movement/StableHorseGear.h"
#include "../Items/PotionVisuals.h"
#include "../Items/CampfireFoodCatalog.h"
#include "../Items/SpoiledFoodVisuals.h"
#include "../Weapons/MeleeRuneVisual.h"
#include "../Weapons/MeleeGuardAssets.h"
#include "../Weapons/ModularSwordVisual.h"
#include "../Weapons/Shield/ModularShieldVisual.h"
#include "../Weapons/Shield/OffhandShieldAssets.h"
#include "../Weapons/Staff/StaffCatalog.h"
#include "../Weapons/Staff/StaffAssembly.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"

namespace
{
    // The inventory studio can use a deliberately rotated display copy.
    // A dropped bag needs the rigid world mesh, never a fitted harness or an icon mesh.
    FString BackpackPickupPath(const FString& Definition)
    {
        static const TMap<FString,FString> Paths=[]()
        {
            TMap<FString,FString> Result;
            FString Raw;
            TSharedPtr<FJsonObject> Root;
            const TSharedPtr<FJsonObject>* Outfits=nullptr;
            if(!FFileHelper::LoadFileToString(Raw,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/player_body.json")))||
               !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Raw),Root)||!Root||
               !Root->TryGetObjectField(TEXT("outfits"),Outfits)||!Outfits||!*Outfits)return Result;
            for(const auto& Pair:(*Outfits)->Values)
            {
                const auto Entry=Pair.Value.IsValid()?Pair.Value->AsObject():nullptr;
                FString Path;
                if(Entry&&Entry->TryGetStringField(TEXT("world_static_mesh"),Path)&&!Path.IsEmpty())
                    Result.Add(FString(*Pair.Key),MoveTemp(Path));
            }
            return Result;
        }();
        return Paths.FindRef(Definition);
    }

#include "ColdSteelPickupMeshBounds.inl"
}

bool AColdSteelPickup::BuildConsumable(const FColdSteelItem& Item)
{
    const FString& Id=Item.Definition;
    if(ColdSteelInventory::IsAfternoonNotebook(Item))
    {
        // Same measured hardcover geometry as the equipment folio.
        if(GetNetMode()==NM_DedicatedServer)
        {
            Body->SetBoxExtent(FVector(11.91553,15.6025,2.414));
            Mesh->SetStaticMesh(nullptr);
            return true;
        }
        auto* Book=LoadObject<UStaticMesh>(nullptr,*ColdSteelInventory::Text(Item,TEXT("world_mesh")));
        if(!Book)return false;
        const auto Bounds=Book->GetBounds();
        Mesh->EmptyOverrideMaterials();Mesh->SetStaticMesh(Book);
        Mesh->SetRelativeScale3D(FVector(1));Mesh->SetRelativeLocation(-Bounds.Origin);
        Body->SetBoxExtent(Bounds.BoxExtent.ComponentMax(FVector(1)));
        return true;
    }
    const bool bTailorFabric=Id.StartsWith(TEXT("tailor_fabric_"));
    const bool bServerOnly=GetNetMode()==NM_DedicatedServer||IsRunningDedicatedServer();
    const auto TryMeasuredBox=[this,bServerOnly](const FString& Path, double MinHalf, float Height=0.f)
    {
        if(!bServerOnly||Path.IsEmpty())return false;
        const FVector* Half=MeasuredPickupExtent(Path);
        if(!Half)return false;
        const float Scale=Height>0.f ? Height/FMath::Max(2.f*Half->Z,.01f) : 1.f;
        Body->SetBoxExtent((*Half*Scale).ComponentMax(FVector(MinHalf)));
        Mesh->SetStaticMesh(nullptr);
        return true;
    };
    if(GetNetMode()==NM_DedicatedServer&&Id==TEXT("ghost_rose"))
    {
        // Measured SM_HM_GRS_GhostRose_Pickup half-extents (20.44 x 9.63 x 5.59 cm); skip visual mesh/texture load on DS.
        Body->SetBoxExtent(FVector(20.5f,9.6f,5.6f));
        Mesh->SetStaticMesh(nullptr);
        return true;
    }
    if(bTailorFabric)
    {
        FString Path=ColdSteelInventory::Text(Item,TEXT("world_mesh"));
        if(Path.IsEmpty()||Path.Contains(TEXT("SM_WoodCore_Plain")))
        {
            const TCHAR* MeshKey=Id==TEXT("tailor_fabric_linen")?TEXT("SM_TailorFabric_Linen"):
                Id==TEXT("tailor_fabric_canvas")?TEXT("SM_TailorFabric_Canvas"):
                Id==TEXT("tailor_fabric_leather")?TEXT("SM_TailorFabric_Leather"):
                Id==TEXT("tailor_fabric_wool")?TEXT("SM_TailorFabric_Wool"):
                Id==TEXT("tailor_fabric_runesilk")?TEXT("SM_TailorFabric_Runesilk"):
                Id==TEXT("tailor_fabric_starweave")?TEXT("SM_TailorFabric_Starweave"):nullptr;
            if(MeshKey)Path=FString::Printf(TEXT("/Game/Items/TailoringFabrics20261225/Meshes/%s.%s"),MeshKey,MeshKey);
        }
        if(TryMeasuredBox(Path,1.5))return true;
        if(bServerOnly)
        {
            // Preserve the legacy fallback for unregistered fabric paths.
            Body->SetBoxExtent(FVector(15.f,8.5f,5.5f));
            Mesh->SetStaticMesh(nullptr);
            return true;
        }
        if(auto* Asset=Path.IsEmpty()?nullptr:LoadObject<UStaticMesh>(nullptr,*Path))
        {
            const auto Bounds=Asset->GetBounds();
            Mesh->EmptyOverrideMaterials();
            Mesh->SetStaticMesh(Asset);
            Mesh->SetRelativeScale3D(FVector::OneVector);
            Mesh->SetRelativeLocation(-Bounds.Origin);
            Body->SetBoxExtent(Bounds.BoxExtent.ComponentMax(FVector(1.5f)));
            return true;
        }
        return false;
    }
    static const TSet<FString> TieredLeathers = {
        TEXT("leather_t1"), TEXT("leather_t2"), TEXT("leather_t3"), TEXT("leather_t4")
    };
    if (TieredLeathers.Contains(Id))
    {
        FString Path = ColdSteelInventory::Text(Item, TEXT("world_mesh"));
        if (Path.IsEmpty())
        {
            const TCHAR* MeshKey = Id == TEXT("leather_t1") ? TEXT("SM_Leather_T1")
                : (Id == TEXT("leather_t2") ? TEXT("SM_Leather_T2")
                : (Id == TEXT("leather_t3") ? TEXT("SM_Leather_T3") : TEXT("SM_Leather_T4")));
            Path = FString::Printf(TEXT("/Game/Items/WildlifeLoot20261207/Meshes/%s.%s"), MeshKey, MeshKey);
        }
        auto* Asset = LoadObject<UStaticMesh>(nullptr, *Path);
        if (!Asset) return false;
        const auto Bounds = Asset->GetBounds();
        Mesh->EmptyOverrideMaterials();
        Mesh->SetStaticMesh(Asset);
        Mesh->SetRelativeScale3D(FVector::OneVector);
        Mesh->SetRelativeLocation(-Bounds.Origin);
        Body->SetBoxExtent(Bounds.BoxExtent.ComponentMax(FVector(1.5f)));
        return true;
    }
    // Resolve harvest appearance by definition, including old saved inventory/drops
    // whose instance snapshot predates the catalog world_mesh fields.
    const TCHAR* HarvestCrop=Id==TEXT("tomato")?TEXT("Tomato"):
        Id==TEXT("potato")?TEXT("Potato"):Id==TEXT("carrot")?TEXT("Carrot"):
        Id==TEXT("wheat")?TEXT("Wheat"):nullptr;
    if(HarvestCrop)
    {
        const FString Path=FString::Printf(TEXT("/Game/Items/CropHarvest20261111/Meshes/SM_Harvest_%s.SM_Harvest_%s"),HarvestCrop,HarvestCrop);
        auto* Asset=LoadObject<UStaticMesh>(nullptr,*Path);
        if(!Asset)
        {
            UE_LOG(LogTemp,Warning,TEXT("HarvestPickup: missing %s"),*Path);
            return false;
        }
        const auto Bounds=Asset->GetBounds();
        Mesh->EmptyOverrideMaterials();Mesh->SetStaticMesh(Asset);
        Mesh->SetRelativeScale3D(FVector(1));
        Mesh->SetRelativeRotation(FRotator::ZeroRotator);
        Mesh->SetRelativeLocation(-Bounds.Origin);
        Body->SetBoxExtent(Bounds.BoxExtent.ComponentMax(FVector(1.f)));
        return true;
    }
    if(Id==TEXT("spoiled_food"))
    {
        auto* Asset=LoadObject<UStaticMesh>(nullptr,SpoiledFoodVisuals::Mesh);
        if(!Asset)return false;
        const auto Bounds=Asset->GetBounds();
        Mesh->EmptyOverrideMaterials();Mesh->SetStaticMesh(Asset);
        Mesh->SetRelativeScale3D(FVector(1));Mesh->SetRelativeLocation(-Bounds.Origin);
        Body->SetBoxExtent(Bounds.BoxExtent.ComponentMax(FVector(1.f)));
        return true;
    }
    if(Id==TEXT("ammo_12g")||Id==TEXT("ammo_12g_flechette")||Id==TEXT("ammo_12g_slug"))
    {
        // Resolve by definition so existing saved drops also receive the authored carton.
        const TCHAR* Variant=Id==TEXT("ammo_12g")?TEXT("Buckshot"):Id==TEXT("ammo_12g_flechette")?TEXT("Flechette"):TEXT("Slug");
        const FString Path=FString::Printf(TEXT("/Game/Items/Ammo12Gauge20261012/Meshes/SM_12G_%s_Box.SM_12G_%s_Box"),Variant,Variant);
        auto* Asset=LoadObject<UStaticMesh>(nullptr,*Path);
        if(!Asset)return false;
        const auto Bounds=Asset->GetBounds();
        Mesh->EmptyOverrideMaterials();Mesh->SetStaticMesh(Asset);
        Mesh->SetRelativeScale3D(FVector(1));Mesh->SetRelativeLocation(-Bounds.Origin);
        Body->SetBoxExtent(Bounds.BoxExtent.ComponentMax(FVector(1.f)));
        return true;
    }
    if(ColdSteelStaff::IsStaff(Item))
    {
        return BuildStaff(Item);
    }
    if(ColdSteelInventory::IsShield(Item))
    {
        if(ColdSteelModularShield::Supports(Item))
        {
            Mesh->SetRelativeScale3D(FVector(1));
            if(ColdSteelModularShield::Apply(Mesh,Item))
            {
                const FBox Bounds=ColdSteelModularShield::LocalBounds(Mesh);
                Mesh->SetRelativeLocation(-Bounds.GetCenter());
                Body->SetBoxExtent(Bounds.GetExtent().ComponentMax(FVector(1.f)));
                return true;
            }
        }
        FString Path=ColdSteelInventory::Text(Item,TEXT("world_mesh"));
        if(Path.IsEmpty())Path=OffhandShieldAssets::BucklerMesh;
        if(auto* Asset=LoadObject<UStaticMesh>(nullptr,*Path))
        {
            const auto Bounds=Asset->GetBounds();
            Mesh->EmptyOverrideMaterials();
            Mesh->SetStaticMesh(Asset);Mesh->SetRelativeScale3D(FVector(1));Mesh->SetRelativeLocation(-Bounds.Origin);
            Body->SetBoxExtent(Bounds.BoxExtent.ComponentMax(FVector(1.f)));
            return true;
        }
        return false;
    }
    const FString Category=ColdSteelInventory::Text(Item,TEXT("category"));
    if(Category==TEXT("equipment")||Category==TEXT("magic_book")||Category==TEXT("horse_equipment"))
    {
        FString Path=ColdSteelInventory::Text(Item,TEXT("world_mesh"));
        if(Path.IsEmpty()&&Category==TEXT("equipment")&&ColdSteelInventory::Text(Item,TEXT("equipSlot"))==TEXT("backpack"))
            Path=BackpackPickupPath(Id);
        if(Path.IsEmpty()&&Category==TEXT("horse_equipment"))Path=StableHorseGear::WorldMesh(Id);
        if(TryMeasuredBox(Path,1.0))return true;
        if(auto* Asset=Path.IsEmpty()?nullptr:LoadObject<UStaticMesh>(nullptr,*Path))
        {
            const auto Bounds=Asset->GetBounds();
            Mesh->EmptyOverrideMaterials();
            Mesh->SetStaticMesh(Asset);Mesh->SetRelativeScale3D(FVector(1));Mesh->SetRelativeLocation(-Bounds.Origin);
            const FString MaterialPath=ColdSteelInventory::Text(Item,TEXT("world_material"));
            if(!MaterialPath.IsEmpty())if(auto* Material=LoadObject<UMaterialInterface>(nullptr,*MaterialPath))
                for(int32 Slot=0;Slot<Mesh->GetNumMaterials();++Slot)Mesh->SetMaterial(Slot,Material);
            Body->SetBoxExtent(Bounds.BoxExtent.ComponentMax(FVector(1.f)));
            return true;
        }
        return false;
    }
    if(ColdSteelInventory::IsMeleeWeapon(Item))
    {
        if(ColdSteelModularSword::Supports(Item))
        {
            Mesh->SetRelativeScale3D(FVector(1));
            if(!ColdSteelModularSword::Apply(Mesh,Item))return false;
            const FBox Bounds=ColdSteelModularSword::LocalBounds(Mesh);
            Mesh->SetRelativeLocation(-Bounds.GetCenter());Body->SetBoxExtent(Bounds.GetExtent().ComponentMax(FVector(1)));
            return true;
        }
        auto* Asset=LoadObject<UStaticMesh>(nullptr,*ColdSteelMeleeGuard::WorldMesh(Item));
        if(!Asset)return false;
        const auto Bounds=Asset->GetBounds();
        Mesh->SetStaticMesh(Asset);Mesh->SetRelativeScale3D(FVector(1));Mesh->SetRelativeLocation(-Bounds.Origin);
        ColdSteelMeleeRune::Apply(Mesh,ColdSteelMeleeRune::Selected(Item),Item.Definition);
        Body->SetBoxExtent(Bounds.BoxExtent.ComponentMax(FVector(1)));
        return true;
    }
    const bool bDocumentCollectible=Id==TEXT("search_usb_drive")||Id==TEXT("search_archive_tape")||
        Id==TEXT("search_encrypted_archive_case")||Id==TEXT("search_certified_admin_archive");
    const bool bMaintenanceCollectible=Id==TEXT("search_forging_alloy_blank")||Id==TEXT("search_assembly_component_box")||
        Id==TEXT("search_resin_adhesive")||Id==TEXT("search_laminated_strip")||Id==TEXT("search_precision_mechanism")||
        Id==TEXT("search_industrial_multimeter")||Id==TEXT("search_precision_tool_kit")||Id==TEXT("search_cordless_impact_wrench")||
        Id==TEXT("search_industrial_fuse_set")||Id==TEXT("search_power_control_module")||Id==TEXT("search_energy_storage_cell");
    const bool bServerCollectible=Id==TEXT("search_ram_module")||Id==TEXT("search_network_card")||
        Id==TEXT("search_hard_disk")||Id==TEXT("search_ssd")||Id==TEXT("search_processor")||
        Id==TEXT("search_graphics_card")||Id==TEXT("search_raid_controller")||Id==TEXT("search_compute_accelerator");
    const bool bAlchemyMaterial=Id==TEXT("alchemy_pure_base_fluid")||Id==TEXT("alchemy_compound_stabilizer")||
        Id==TEXT("alchemy_active_catalyst")||Id==TEXT("alchemy_redvein_extract")||
        Id==TEXT("alchemy_bluemarrow_crystals")||Id==TEXT("alchemy_silverleaf_essence");
    const bool bIncinerationCollectible=Id==TEXT("search_sealed_respirator_filter")||Id==TEXT("search_refractory_ceramic_module")||
        Id==TEXT("search_high_temperature_thermocouple")||Id==TEXT("search_industrial_filter_cartridge")||
        Id==TEXT("search_sealed_incineration_archive")||Id==TEXT("search_flue_gas_catalytic_core");
    const bool bLivingCollectible=Id==TEXT("search_private_perfume")||Id==TEXT("search_business_laptop")||
        Id==TEXT("search_portable_music_player")||Id==TEXT("search_compact_camera");
    const bool bWoodCore=Id.StartsWith(TEXT("wood_core_"));
    const bool bCavernForageMushroom=Id==TEXT("bolete_mushroom")||Id==TEXT("white_button_mushroom")||Id==TEXT("ghost_rose");
    if(Id==TEXT("astral_orrery_core")||Id==TEXT("golden_high_energy_crystal_block")||
        Id==TEXT("ue_xm108_frag_grenade")||Id==TEXT("ue_m440_incendiary_grenade")||Id==TEXT("ue_m84x_stun_grenade")||
        Id==TEXT("baguette_bread")||Id==TEXT("bread")||Id==TEXT("soda_can")||Id==TEXT("beer_dalishi")||CampfireFood::Contains(Id)||bDocumentCollectible||bMaintenanceCollectible||bServerCollectible||bAlchemyMaterial||bIncinerationCollectible||bLivingCollectible||bWoodCore||bCavernForageMushroom)
    {
        const FString PickupPath=ColdSteelInventory::Text(Item,TEXT("world_mesh"));
        if(TryMeasuredBox(PickupPath,1.0))return true;
        auto* Asset=LoadObject<UStaticMesh>(nullptr,*PickupPath);
        if(!Asset)return false;
        const auto Bounds=Asset->GetBounds();
        Mesh->EmptyOverrideMaterials();Mesh->SetStaticMesh(Asset);
        Mesh->SetRelativeScale3D(FVector(1));Mesh->SetRelativeLocation(-Bounds.Origin);
        Body->SetBoxExtent(Bounds.BoxExtent.ComponentMax(FVector(1)));
        return true;
    }
    const bool bMaterial=Id==TEXT("enhancement_stone")||Id==TEXT("magic_dust");
    if(Id==TEXT("horrific_eyeball"))
    {
        FString Path=ColdSteelInventory::Text(Item,TEXT("world_mesh"));
        if(Path.IsEmpty())Path=TEXT("/Game/Dungeons/HedgeMaze/HiddenPassage/Meshes/SM_HM_HP_SocketedEyeball.SM_HM_HP_SocketedEyeball");
        auto* Asset=LoadObject<UStaticMesh>(nullptr,*Path);
        if(!Asset)return false;
        const auto Bounds=Asset->GetBounds();
        const float Scale=FMath::Clamp(24.f/FMath::Max(2.f*Bounds.BoxExtent.Z,1.f),0.22f,1.0f);
        Mesh->EmptyOverrideMaterials();
        Mesh->SetStaticMesh(Asset);
        Mesh->SetRelativeScale3D(FVector(Scale));
        Mesh->SetRelativeLocation(-Bounds.Origin*Scale);
        Body->SetBoxExtent((Bounds.BoxExtent*Scale).ComponentMax(FVector(6.f)));
        return true;
    }
    const bool bScroll=Id.StartsWith(TEXT("enchant_scroll_"))||Id==TEXT("siege_blueprint_insulated_oil_pack");
    const bool bHealthPotion=Id==TEXT("hp_potion")||Id.StartsWith(TEXT("hp_potion_"));
    const bool bManaPotion=Id==TEXT("mp_potion")||Id.StartsWith(TEXT("mp_potion_"));
    const bool bUtilityElixir=Id==TEXT("stamina_elixir")||Id==TEXT("purify_elixir")||Id==TEXT("focus_elixir");
    const bool bWater=Id==TEXT("mineral_water");
    const bool bBeer=Id==TEXT("beer_1999")||Id==TEXT("wine_baifei")||Id==TEXT("liquor_chongtian");
    if(bHealthPotion||bManaPotion||bUtilityElixir||bWater||bBeer)
    {
        const int32 TierIndex=PotionVisuals::FindTier(Id);
        if(TierIndex==INDEX_NONE)return false;
        const auto& Visual=PotionVisuals::Tiers()[TierIndex];
        const int32 MaxUses=FMath::Max(1,int32(ColdSteelInventory::Number(Item,TEXT("maxUses"),1)));
        const int32 RemUses=FMath::Clamp(int32(ColdSteelInventory::Number(Item,TEXT("remainingUses"),MaxUses)),1,MaxUses);
        const FString& Closed=(bWater||bBeer)&&MaxUses>1&&RemUses<MaxUses&&!Visual.HalfClosed.IsEmpty()?Visual.HalfClosed:Visual.Closed;
        if(TryMeasuredBox(Closed,1.0,Visual.HeightCm))return true;
        auto* Asset=LoadObject<UStaticMesh>(nullptr,*Closed);
        auto* LiquidMaterial=LoadObject<UMaterialInterface>(nullptr,*(Visual.LiquidMaterial.IsEmpty()?PotionVisuals::LiquidMaterial(bManaPotion):Visual.LiquidMaterial));
        if(!Asset||!LiquidMaterial)return false;
        const auto Bounds=Asset->GetBounds();
        const float Scale=Visual.HeightCm/FMath::Max(2.f*Bounds.BoxExtent.Z,.01f);
        Mesh->EmptyOverrideMaterials();Mesh->SetStaticMesh(Asset);
        const int32 LiquidSlot=Mesh->GetMaterialIndex(TEXT("Liquid"));
        if(LiquidSlot!=INDEX_NONE)Mesh->SetMaterial(LiquidSlot,LiquidMaterial);
        Mesh->SetRelativeScale3D(FVector(Scale));Mesh->SetRelativeLocation(-Bounds.Origin*Scale);
        Body->SetBoxExtent((Bounds.BoxExtent*Scale).ComponentMax(FVector(1.f)));
        return true;
    }
    if(!bMaterial&&!bScroll)return false;
    const FString Path=bScroll?TEXT("/Game/Items/MagicScroll/magic_scroll/SM_magic_scroll.SM_magic_scroll"):FString::Printf(TEXT("/Game/Items/EnhancementMaterials/%s/SM_%s.SM_%s"),*Id,*Id,*Id);
    const float Height=bScroll?24.f:Id==TEXT("enhancement_stone")?14.f:16.f;
    if(TryMeasuredBox(Path,1.0,Height))return true;
    auto* Asset=LoadObject<UStaticMesh>(nullptr,*Path);
    if(!Asset){UE_LOG(LogTemp,Error,TEXT("ConsumablePickup: missing %s"),*Path);return false;}
    const FBoxSphereBounds Bounds=Asset->GetBounds();
    const float Scale=Height/FMath::Max(2.f*Bounds.BoxExtent.Z,.01f);
    Mesh->SetStaticMesh(Asset);Mesh->SetRelativeScale3D(FVector(Scale));Mesh->SetRelativeLocation(-Bounds.Origin*Scale);
    Body->SetBoxExtent((Bounds.BoxExtent*Scale).ComponentMax(FVector(1.f)));
    UE_LOG(LogTemp,Display,TEXT("ConsumablePickup: %s mesh=%s extent=%s"),*Id,*Path,*Body->GetUnscaledBoxExtent().ToString());
    return true;
}
