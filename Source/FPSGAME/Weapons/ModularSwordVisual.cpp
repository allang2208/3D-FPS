#include "ModularSwordVisual.h"
#include "EagleTalonGuardComponent.h"
#include "RavenQuillChargeComponent.h"
#include "../Weapons/PojunGrip.h"
#include "SwordTasselMeshComponent.h"
#include "MeleeRuneVisual.h"
#include "ZhanmadaoRuneInlay.h"
#include "FrostSwordRunes.h"
#include "Kukri/KukriEnchantment.h"
#include "Kukri/GhostScytheMist.h"
#include "Kukri/AstralEclipseRune.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/Crc.h"

namespace
{
const FName PartTag(TEXT("FrostSwordModule"));
const FString KeyPrefix=TEXT("FrostSwordVisual=");
const TCHAR* CrystalSurface=TEXT("/Game/Weapons/FrostCrystalSword20260915/GuardsSmooth20260915/M_FrostCrystalSword_SeamlessBronze.M_FrostCrystalSword_SeamlessBronze");
const TCHAR* CrystalGlass=TEXT("/Game/Weapons/FrostCrystalSword20260915/HighEnergyGlass20261102/M_FrostCrystalSword_HighEnergyGlass.M_FrostCrystalSword_HighEnergyGlass");
const TCHAR* CrystalGlassPreview=TEXT("/Game/Weapons/FrostCrystalSword20260915/HighEnergyGlass20261102/M_FrostCrystalSword_HighEnergyGlass_Preview.M_FrostCrystalSword_HighEnergyGlass_Preview");
UMaterialInterface* PersistentMaterial(UMaterialInterface* Material)
{
    while(auto* Dynamic=Cast<UMaterialInstanceDynamic>(Material))Material=Dynamic->Parent;
    return Material;
}
TMap<FString,TSharedPtr<FJsonObject>>& ResolvedCatalogs()
{
    static TMap<FString,TSharedPtr<FJsonObject>> Cache;
    return Cache;
}
TSharedPtr<FJsonObject> Catalog(const FColdSteelItem& Item)
{
    FString File=ColdSteelInventory::Text(Item,TEXT("modular_melee_catalog"));
    if(File.IsEmpty())File=ColdSteelInventory::Text(Item,TEXT("modular_sword_catalog"));
    if(File.IsEmpty()&&Item.Definition==TEXT("ue_steel_warhammer"))File=TEXT("warhammer-modules.json");
    if(File.IsEmpty()&&Item.Definition==TEXT("tool_pickaxe"))File=TEXT("pickaxe-modules.json");
    if(File.IsEmpty()&&Item.Definition==TEXT("tool_axe"))File=TEXT("axe-modules.json");
    if(File.IsEmpty()&&Item.Definition==TEXT("ue_kukri"))File=TEXT("kukri-modules.json");
    if(File.IsEmpty()&&Item.Definition==TEXT("ue_tactical_hatchet"))File=TEXT("tactical-hatchet-modules.json");
    if(File.IsEmpty()&&Item.Definition==TEXT("ue_crystal_dagger"))File=TEXT("crystal-dagger-modules.json");
    if(File.IsEmpty()&&Item.Definition==TEXT("ue_forged_steel_greatsword"))File=TEXT("forged-steel-greatsword-modules.json");
    if(File.IsEmpty())File=Item.Definition==TEXT("ue_frost_crystal_sword")?TEXT("frost-sword-modules.json"):
        Item.Definition==TEXT("ue_rune_sword")?TEXT("rune-sword-modules.json"):FString();
    if(File.IsEmpty())return nullptr;
    // The resolved catalog combines shared models with each host's fitting profile.
    auto& SharedSixPartCatalogs=ResolvedCatalogs();
    if(const auto* Existing=SharedSixPartCatalogs.Find(File))return *Existing;
    FString Text;TSharedPtr<FJsonObject> Root;
    if(!FFileHelper::LoadFileToString(Text,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData")/File))||
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Root)||!Root)return nullptr;
    const TSharedPtr<FJsonObject>* Profile=nullptr;
    if(Root->TryGetObjectField(TEXT("pommel_profile"),Profile))
    {
        FString LibraryFile,Finish;(*Profile)->TryGetStringField(TEXT("library"),LibraryFile);(*Profile)->TryGetStringField(TEXT("finish"),Finish);
        FString LibraryText;TSharedPtr<FJsonObject> Library;
        if(!FFileHelper::LoadFileToString(LibraryText,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData")/LibraryFile))||
            !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(LibraryText),Library)||!Library)return nullptr;
        const auto Choices=Root->GetObjectField(TEXT("slots"))->GetObjectField(TEXT("pommel"));
        const TSharedPtr<FJsonObject>* Finishes=nullptr,*Theme=nullptr;
        if(Library->TryGetObjectField(TEXT("finishes"),Finishes))(*Finishes)->TryGetObjectField(Finish,Theme);
        for(const auto& Pair:Library->GetObjectField(TEXT("options"))->Values)
        {
            auto Spec=MakeShared<FJsonObject>();Spec->Values=Pair.Value->AsObject()->Values;
            // Shared geometry follows the same weapon restriction as the workbench.
            // Unsupported legacy selections then resolve to this sword's factory pommel.
            const TArray<TSharedPtr<FJsonValue>>* Compatible=nullptr;
            if(Spec->TryGetArrayField(TEXT("weapons"),Compatible)&&!Compatible->IsEmpty()&&
                !Compatible->ContainsByPredicate([&](const TSharedPtr<FJsonValue>& Id){return Id->AsString()==Item.Definition;}))
            {Choices->RemoveField(Pair.Key);continue;}
            const TSharedPtr<FJsonObject>* Interfaces=nullptr,*Fitting=nullptr;
            FString Interface;Spec->TryGetStringField(TEXT("interface"),Interface);
            if((*Profile)->TryGetObjectField(TEXT("interfaces"),Interfaces))
                (*Interfaces)->TryGetObjectField(Interface,Fitting);
            for(const TCHAR* Field:{TEXT("location_cm"),TEXT("rotation_deg"),TEXT("scale"),TEXT("adapter")})
            {
                if(const auto* Value=(*Profile)->Values.Find(Field))Spec->Values.Add(Field,*Value);
                if(Fitting)if(const auto* Value=(*Fitting)->Values.Find(Field))Spec->Values.Add(Field,*Value);
            }
            const TSharedPtr<FJsonObject>* FinishSpec=nullptr;
            if(Theme&&(*Theme)->TryGetObjectField(Pair.Key,FinishSpec))
                for(const auto& Value:(*FinishSpec)->Values)Spec->Values.Add(Value.Key,Value.Value);
            Choices->SetObjectField(Pair.Key,Spec);
        }
    }
    SharedSixPartCatalogs.Add(File,Root);
    return Root;
}
FVector Vector(const TSharedPtr<FJsonObject>& Obj,const TCHAR* Field,const FVector& Default=FVector::ZeroVector)
{
    const TArray<TSharedPtr<FJsonValue>>* Values=nullptr;
    return Obj&&Obj->TryGetArrayField(Field,Values)&&Values->Num()==3?
        FVector((*Values)[0]->AsNumber(),(*Values)[1]->AsNumber(),(*Values)[2]->AsNumber()):Default;
}
FGunsmithParts Installed(const FColdSteelItem& Item,const FGunsmithParts* Draft)
{
    FGunsmithParts Result;TSharedPtr<FJsonObject> Root;const TSharedPtr<FJsonObject>* Parts=nullptr;
    if(Draft)Result=*Draft;
    else if(FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data),Root)&&Root&&Root->TryGetObjectField(TEXT("gunsmith_parts"),Parts))
        for(const auto& Pair:(*Parts)->Values){FString Value;if(Pair.Value->TryGetString(Value))Result.Add(FString(*Pair.Key),Value);}
    if(Item.Definition==ColdSteelFrostRunes::Zhanmadao)
        if(const TCHAR* Migrated=ColdSteelFrostRunes::LegacyBladeRune(Item.Definition,Result.FindRef(TEXT("blade_1"))))
        {
            Result.Remove(TEXT("blade_1"));
            Result.Add(TEXT("blade_2"),Migrated);
        }
    if(auto* Rune=Result.Find(ColdSteelFrostRunes::Slot(Item.Definition)))*Rune=ColdSteelFrostRunes::Upgrade(Item.Definition,*Rune);
    return Result;
}
TSharedPtr<FJsonObject> Part(const FColdSteelItem& Item,const TCHAR* Slot,const FGunsmithParts& Parts)
{
    const auto Root=Catalog(Item);const TSharedPtr<FJsonObject>* Slots=nullptr,*Choices=nullptr,*Spec=nullptr;
    if(!Root||!Root->TryGetObjectField(TEXT("slots"),Slots)||!(*Slots)->TryGetObjectField(Slot,Choices))return nullptr;
    const FString Selected=Parts.FindRef(Slot);
    // A head can supply matching factory furniture. Explicit grip and pommel
    // selections still win, and unequipping the head restores the stock parts.
    if((FCString::Strcmp(Slot,TEXT("grip"))==0||FCString::Strcmp(Slot,TEXT("pommel"))==0)
        &&(Selected.IsEmpty()||Selected==TEXT("false")||Selected==TEXT("factory")))
    {
        const TSharedPtr<FJsonObject>* Heads=nullptr,*Head=nullptr,*Furniture=nullptr;
        if((*Slots)->TryGetObjectField(TEXT("blade_1"),Heads)&&(*Heads)->TryGetObjectField(Parts.FindRef(TEXT("blade_1")),Head)
            &&(*Head)->TryGetObjectField(TEXT("factory_parts"),Furniture)&&(*Furniture)->TryGetObjectField(Slot,Spec))
            return *Spec;
    }
    if(!(*Choices)->TryGetObjectField(Selected,Spec)&&!(*Choices)->TryGetObjectField(TEXT("factory"),Spec))return nullptr;
    return *Spec;
}
// A guard can keep its selected wings and finish while using a blade-specific socket.
FString PartMeshPath(const TSharedPtr<FJsonObject>& Spec,const FGunsmithParts& Parts)
{
    FString Path;
    const TSharedPtr<FJsonObject>* Fitted=nullptr;
    if(Spec->TryGetObjectField(TEXT("mesh_by_blade"),Fitted)&&(*Fitted)->TryGetStringField(Parts.FindRef(TEXT("blade_1")),Path))
        return Path;
    Spec->TryGetStringField(TEXT("mesh"),Path);
    return Path;
}
TArray<FString> ModuleSlots(const FColdSteelItem& Item)
{
    const auto Root=Catalog(Item);const TArray<TSharedPtr<FJsonValue>>* Slots=nullptr;
    if(Root&&Root->TryGetArrayField(TEXT("module_slots"),Slots))
    {
        TArray<FString> Result;for(const auto& Slot:*Slots)Result.Add(Slot->AsString());return Result;
    }
    return {TEXT("blade_1"),TEXT("guard"),TEXT("grip"),TEXT("pommel")};
}
TSharedPtr<FJsonObject> RuneSurface(const FColdSteelItem& Item,const FGunsmithParts& Parts)
{
    const FString Enchantment=KukriEnchantment::Selected(Item);
    if(!Enchantment.IsEmpty())
    {
        const auto Root=Catalog(Item);const TSharedPtr<FJsonObject>* Surfaces=nullptr,*Spec=nullptr;
        if(Root&&Root->TryGetObjectField(TEXT("enchantment_surfaces"),Surfaces)&&
            (*Surfaces)->TryGetObjectField(Enchantment,Spec))return *Spec;
    }
    return Part(Item,ColdSteelFrostRunes::Slot(Item.Definition),Parts);
}
FString RootSlot(const FColdSteelItem& Item)
{
    FString Slot=TEXT("blade_1");if(const auto Root=Catalog(Item))Root->TryGetStringField(TEXT("root_slot"),Slot);return Slot;
}
FTransform ModuleTransform(const FColdSteelItem& Item,const FString& Slot,const TSharedPtr<FJsonObject>& Spec,const FGunsmithParts& Parts)
{
    const FVector PommelOffset=Vector(Part(Item,TEXT("grip"),Parts),TEXT("pommel_offset_cm"));
    const FVector HeadOffset=Vector(Part(Item,TEXT("shaft"),Parts),TEXT("head_offset_cm"));
    const auto Local=[&](const FString& Key,const TSharedPtr<FJsonObject>& Data)
    {
        const bool AtPommel=Key==TEXT("pommel")||Key==TEXT("pommel_mount")||Key==TEXT("tassel");
        const bool AtHead=Key==TEXT("head");
        const FVector R=Vector(Data,TEXT("rotation_deg"));
        return FTransform(FRotator(R.X,R.Y,R.Z),Vector(Data,TEXT("location_cm"))+(AtPommel?PommelOffset:AtHead?HeadOffset:FVector::ZeroVector),
            Vector(Data,TEXT("scale"),FVector(1)));
    };
    FTransform Result=Local(Slot,Spec);
    FString Parent;
    if(Spec->TryGetStringField(TEXT("parent_slot"),Parent)&&Parent!=Slot)
        if(const auto ParentSpec=Part(Item,*Parent,Parts))
        {
            FTransform ParentTransform=Local(Parent,ParentSpec);
            if(Slot==TEXT("lanyard")&&Parent==TEXT("pommel"))
                ParentTransform.AddToTranslation(Vector(ParentSpec,TEXT("lanyard_offset_cm")));
            Result=Result*ParentTransform;
        }
    return Result;
}
}

TSharedPtr<FJsonObject> ColdSteelModularSword::HangingDynamics(const UStaticMesh* Mesh)
{
    if(!Mesh)return nullptr;
    const FString MeshPath=Mesh->GetPathName();
    FColdSteelItem Item;
    const TCHAR* Slot=TEXT("lanyard");
    if(MeshPath.StartsWith(TEXT("/Game/Weapons/Kukri20261020/")))Item.Definition=TEXT("ue_kukri");
    else if(MeshPath.StartsWith(TEXT("/Game/Weapons/TacticalHatchet20261101/")))Item.Definition=TEXT("ue_tactical_hatchet");
    else if(MeshPath.StartsWith(TEXT("/Game/Weapons/CrystalDagger20261206/")))Item.Definition=TEXT("ue_crystal_dagger");
    else if(MeshPath.StartsWith(TEXT("/Game/Weapons/ForgedSteelGreatsword20261120/RingChainPommel/")))
    {Item.Definition=TEXT("ue_forged_steel_greatsword");Slot=TEXT("pommel");}
    else if(MeshPath.StartsWith(TEXT("/Game/Items/ProductionTools/PickaxeMods20261220/")))
    {Item.Definition=TEXT("tool_pickaxe");Slot=TEXT("fitting");}
    else if(MeshPath.StartsWith(TEXT("/Game/Items/ProductionTools/AxeMods20261220/")))
    {Item.Definition=TEXT("tool_axe");Slot=TEXT("fitting");}
    else return nullptr;
    const auto Root=Catalog(Item);
    const TSharedPtr<FJsonObject>* Slots=nullptr,*Choices=nullptr;
    if(!Root||!Root->TryGetObjectField(TEXT("slots"),Slots)||!(*Slots)->TryGetObjectField(Slot,Choices))return nullptr;
    for(const auto& Pair:(*Choices)->Values)
    {
        const auto Spec=Pair.Value->AsObject();FString Asset;
        if(Spec&&Spec->HasField(TEXT("guides_cm"))&&Spec->TryGetStringField(TEXT("mesh"),Asset)&&Asset==MeshPath)return Spec;
    }
    return nullptr;
}

TArray<ColdSteelModularSword::FModuleGeometry> ColdSteelModularSword::DescribeGeometry(const FColdSteelItem& Item)
{
    TArray<FModuleGeometry> Result;
    const auto Parts=Installed(Item,nullptr);const FString Primary=RootSlot(Item);
    const auto Rune=RuneSurface(Item,Parts);
    const TSharedPtr<FJsonObject>* RuneMaterials=nullptr,*ShaftMaterials=nullptr;
    if(Rune)Rune->TryGetObjectField(TEXT("surface_materials"),RuneMaterials);
    if(const auto ShaftSpec=Part(Item,TEXT("shaft"),Parts))ShaftSpec->TryGetObjectField(TEXT("surface_materials"),ShaftMaterials);
    for(const FString& Slot:ModuleSlots(Item))if(const auto Spec=Part(Item,*Slot,Parts))
    {
        bool Hidden=false;Spec->TryGetBoolField(TEXT("hidden"),Hidden);
        if(Hidden)continue;
        const FString Mesh=PartMeshPath(Spec,Parts);if(Mesh.IsEmpty())continue;
        FModuleGeometry Entry;Entry.Slot=Slot;Entry.Mesh=Mesh;Entry.bRoot=Slot==Primary;
        Entry.RelativeTransform=Entry.bRoot?FTransform::Identity:ModuleTransform(Item,Slot,Spec,Parts);
        // Explicit slot order lets remote equipment carry the same persistent
        // surface overrides without loading a mesh just to inspect its materials.
        const TArray<TSharedPtr<FJsonValue>>* MaterialSlots=nullptr;
        const TSharedPtr<FJsonObject>* BaseMaterials=nullptr;
        Spec->TryGetObjectField(TEXT("materials"),BaseMaterials);
        if(Spec->TryGetArrayField(TEXT("material_slot_names"),MaterialSlots))
            for(const auto& Value:*MaterialSlots)
            {
                const FString Name=Value->AsString();FString Material;
                if(BaseMaterials)(*BaseMaterials)->TryGetStringField(Name,Material);
                if(ShaftMaterials)(*ShaftMaterials)->TryGetStringField(Name,Material);
                if(RuneMaterials)(*RuneMaterials)->TryGetStringField(Name,Material);
                Entry.Materials.Add(MoveTemp(Material));
            }
        Result.Add(MoveTemp(Entry));
    }
    return Result;
}

void ColdSteelModularSword::ResetCatalogCache()
{
    // A new game instance reloads the option catalog; its model catalog must
    // belong to the same session, including every newly imported grip.
    ResolvedCatalogs().Reset();
}

bool ColdSteelModularSword::Supports(const FColdSteelItem& Item)
{return Catalog(Item).IsValid();}

#if WITH_EDITOR
TArray<FString> ColdSteelModularSword::CatalogBladeOptions(const FColdSteelItem& Item)
{
    TArray<FString> Options;
    if(const auto Root=Catalog(Item))
    {
        const auto Slots=Root->GetObjectField(TEXT("slots"));
        const TSharedPtr<FJsonObject>* Blades=nullptr;
        if(Slots->TryGetObjectField(TEXT("blade_1"),Blades))
            for(const auto& Pair:(*Blades)->Values)Options.Emplace(*Pair.Key);
    }
    Options.Remove(TEXT("factory"));Options.Sort();
    return Options;
}
#endif

bool ColdSteelModularSword::UsesChixiaoDoubleHeavy(const FColdSteelItem& Item)
{
    return Item.Definition==ColdSteelFrostRunes::Zhanmadao&&!PojunGrip::Installed(Item)&&ColdSteelMeleeRune::Selected(Item)==ColdSteelFrostRunes::Chixiao;
}

bool ColdSteelModularSword::UsesZhufengWhirlwind(const FColdSteelItem& Item)
{
    return Item.Definition==ColdSteelFrostRunes::Zhanmadao&&!PojunGrip::Installed(Item)&&ColdSteelMeleeRune::Selected(Item)==ColdSteelFrostRunes::Zhufeng;
}

bool ColdSteelModularSword::UsesOverheadFinisher(const FColdSteelItem& Item,const FGunsmithParts* Draft)
{
    const auto Spec=Part(Item,TEXT("blade_1"),Installed(Item,Draft));
    FString Attack;
    return Spec&&Spec->TryGetStringField(TEXT("combo_third_attack"),Attack)&&Attack==TEXT("sprint_overhead_rectangle");
}

bool ColdSteelModularSword::UsesRisingDragonFinisher(const FColdSteelItem& Item,const FGunsmithParts* Draft)
{
    const auto Spec=Part(Item,TEXT("blade_1"),Installed(Item,Draft));
    FString Attack;
    return Spec&&Spec->TryGetStringField(TEXT("combo_third_attack"),Attack)&&Attack==TEXT("rising_dragon");
}

void ColdSteelModularSword::GatherVisualResources(const FColdSteelItem& Item,TArray<FSoftObjectPath>& Out,const FGunsmithParts* Draft)
{
    // Resolve the same selected specs as Apply, including shared pommel adapters and finishes.
    const auto Parts=Installed(Item,Draft);
    const auto Add=[&Out](const FString& Path)
    {
        if(!Path.IsEmpty())Out.AddUnique(FSoftObjectPath(Path.Contains(TEXT("."))?Path:Path+TEXT(".")+FPaths::GetCleanFilename(Path)));
    };
    if(Item.Definition==TEXT("ue_rune_sword")&&(Parts.FindRef(TEXT("blade_2"))==TEXT("golden_glow_rune")||Parts.FindRef(TEXT("blade_2"))==TEXT("silver_glow_rune")))
    {
        Add(Parts.FindRef(TEXT("blade_2"))==TEXT("silver_glow_rune")?
            TEXT("/Game/Weapons/AzureRunesword20260913/SilverRune20261030/MI_AzureRunesword_NativeSilver"):
            TEXT("/Game/Weapons/AzureRunesword20260913/NativeRuneGold20260922/MI_AzureRunesword_NativeGold"));
        Add(TEXT("/Game/Weapons/AzureRunesword20260913/NativeRuneGold20260922/T_RuneSword_NativeMask"));
        Add(TEXT("/Game/Weapons/AzureRunesword20260913/NativeRuneGold20260922/T_RuneSword_GuardNativeMask"));
    }
    if(ColdSteelFrostRunes::IsWarhammer(Item.Definition)&&ColdSteelFrostRunes::IsWarhammerRune(Item.Definition,Parts.FindRef(TEXT("rune"))))
    {
        Add(ColdSteelFrostRunes::WarhammerRuneMaterial(Item.Definition,Parts.FindRef(TEXT("rune"))));
        if(ColdSteelFrostRunes::IsThunderExclusive(Parts.FindRef(TEXT("rune"))))
        {
            Add(TEXT("/Game/Weapons/ThunderGodHammer20261028/ExclusiveRunesV1/Textures/T_Normal_")+Parts.FindRef(TEXT("rune")));
            Add(TEXT("/Game/Weapons/ThunderGodHammer20261028/ExclusiveRunesV1/Textures/T_Roughness_")+Parts.FindRef(TEXT("rune")));
        }
        Add(TEXT("/Game/Weapons/MeleeRunes20260915/SurfaceV2/T_Mask_")+Parts.FindRef(TEXT("rune")));
    }
    if(ColdSteelFrostRunes::SupportsEasternRunes(Item.Definition)&&Parts.FindRef(TEXT("blade_2"))==ColdSteelFrostRunes::AuspiciousCloud)
        Add(ColdSteelFrostRunes::CloudMask);
    if(ColdSteelFrostRunes::SupportsEasternRunes(Item.Definition)&&Parts.FindRef(TEXT("blade_2"))==ColdSteelFrostRunes::Mountain)
        Add(ColdSteelFrostRunes::MountainMask);
    if(Item.Definition==ColdSteelFrostRunes::XuanChi&&Parts.FindRef(TEXT("blade_2"))==ColdSteelFrostRunes::Zhenmo)
        Add(ColdSteelFrostRunes::ZhenmoMask);
    if(Item.Definition==ColdSteelFrostRunes::XuanChi&&Parts.FindRef(TEXT("blade_2"))==ColdSteelFrostRunes::Jingang)
        Add(ColdSteelFrostRunes::JingangMask);
    if(Item.Definition==ColdSteelFrostRunes::Zhanmadao&&Parts.FindRef(TEXT("blade_2"))==ColdSteelFrostRunes::Beiwei)
        Add(ColdSteelFrostRunes::BeiweiMask);
    if(Item.Definition==ColdSteelFrostRunes::Zhanmadao&&ColdSteelFrostRunes::IsZhanmadaoLegendary(Parts.FindRef(TEXT("blade_2"))))
    {
        Add(TEXT("/Game/Weapons/MeleeRunes20260915/SurfaceV2/T_Mask_")+Parts.FindRef(TEXT("blade_2")));
        if(const auto* Art=ZhanmadaoRuneInlay::ForRune(Parts.FindRef(TEXT("blade_2"))))
        {
            Add(Art->Color);
            Add(Art->ORM);
        }
    }
    const auto Gather=[&Add,&Parts](const TSharedPtr<FJsonObject>& Spec)
    {
        const FString Mesh=PartMeshPath(Spec,Parts);if(!Mesh.IsEmpty())Add(Mesh);
        const TSharedPtr<FJsonObject>* Materials=nullptr;
        for(const TCHAR* Field:{TEXT("materials"),TEXT("surface_materials")})
            if(Spec->TryGetObjectField(Field,Materials))
                for(const auto& Pair:(*Materials)->Values){FString Path;if(Pair.Value->TryGetString(Path))Add(Path);}
    };
    if(const auto Rune=RuneSurface(Item,Parts))Gather(Rune);
    if(Item.Definition==TEXT("ue_tactical_hatchet")&&Parts.FindRef(TEXT("blade_1"))==TEXT("hatchet_ghost_scythe"))
    {
        Add(GhostScytheMist::MaterialPath);Add(GhostScytheMist::PlanePath);
    }
    if(Item.Definition==TEXT("ue_frost_crystal_sword")&&Parts.FindRef(TEXT("blade_material"))==TEXT("high_energy_magic_crystal"))
    {
        Add(CrystalGlass);Add(CrystalGlassPreview);
    }
    if(Item.Definition==TEXT("ue_frost_crystal_sword")&&Parts.FindRef(TEXT("blade_1"))==TEXT("rift_piercer"))
        for(const TCHAR* Name:{TEXT("M_RiftPiercer_Phantom"),TEXT("SM_RiftPiercer_Mote"),TEXT("M_RiftPiercer_Mote")})
            Add(FString(TEXT("/Game/Weapons/FrostCrystalSword20260915/RiftPiercer20261102/"))+Name);
    for(const FString& Slot:ModuleSlots(Item))
        if(const auto Spec=Part(Item,*Slot,Parts))
        {
            Gather(Spec);
            const TSharedPtr<FJsonObject>* Adapter=nullptr;
            if(Spec->TryGetObjectField(TEXT("adapter"),Adapter))Gather(*Adapter);
            const TSharedPtr<FJsonObject>* Tassel=nullptr;
            if(Spec->TryGetObjectField(TEXT("tassel"),Tassel))Gather(*Tassel);
        }
}

FString ColdSteelModularSword::ArmsMesh(const FColdSteelItem& Item)
{
    FString Path;if(const auto Root=Catalog(Item))Root->TryGetStringField(TEXT("arms_mesh"),Path);return Path;
}

FString ColdSteelModularSword::AnimationFolder(const FColdSteelItem& Item)
{
    FString Path;
    if(Supports(Item))
        if(const auto Grip=Part(Item,TEXT("grip"),Installed(Item,nullptr)))Grip->TryGetStringField(TEXT("animation_folder"),Path);
    return Path.IsEmpty()?ColdSteelInventory::Text(Item,TEXT("animation_folder")):Path;
}

FSwordGripFit ColdSteelModularSword::GripClearance(const FColdSteelItem& Item)
{
    FSwordGripFit Result;
    const auto Root=Catalog(Item);const auto Parts=Installed(Item,nullptr);
    const auto Read=[&](const TSharedPtr<FJsonObject>& Spec,const FString& Field)
    {
        const TSharedPtr<FJsonObject>* Fit=nullptr;
        if(Spec&&Spec->TryGetObjectField(Field,Fit))
        {
            for(int32 Side=0;Side<2;++Side)
            {
                const FString Prefix=Side==0?TEXT("right"):TEXT("left");
                const TArray<TSharedPtr<FJsonValue>>* Values=nullptr;
                if((*Fit)->TryGetArrayField(Prefix+TEXT("_offset_cm"),Values)&&Values->Num()==3)
                    Result.Offset[Side]=FVector((*Values)[0]->AsNumber(),(*Values)[1]->AsNumber(),(*Values)[2]->AsNumber());
                if((*Fit)->TryGetArrayField(Prefix+TEXT("_rotation"),Values)&&Values->Num()==4)
                    Result.Rotation[Side]=FQuat((*Values)[0]->AsNumber(),(*Values)[1]->AsNumber(),(*Values)[2]->AsNumber(),(*Values)[3]->AsNumber()).GetNormalized();
            }
            const TSharedPtr<FJsonObject>* Digits=nullptr;
            if((*Fit)->TryGetObjectField(TEXT("digits"),Digits))for(const auto& Pair:(*Digits)->Values)
            {
                const TArray<TSharedPtr<FJsonValue>>* Q=nullptr;
                if(Pair.Value->TryGetArray(Q)&&Q->Num()==4)
                    Result.Digits.Add(FName(*Pair.Key),FQuat((*Q)[0]->AsNumber(),(*Q)[1]->AsNumber(),(*Q)[2]->AsNumber(),(*Q)[3]->AsNumber()).GetNormalized());
            }
        }
    };
    const auto Grip=Part(Item,TEXT("grip"),Parts);
    Read(Root,TEXT("hand_fit"));Read(Grip,TEXT("hand_fit"));
    const TSharedPtr<FJsonObject>* BladeFits=nullptr;
    if(Grip&&Grip->TryGetObjectField(TEXT("hand_fit_by_blade"),BladeFits))
        Read(*BladeFits,Parts.FindRef(TEXT("blade_1")));
    Read(Part(Item,TEXT("guard"),Parts),TEXT("hand_fit"));
    return Result;
}

FString ColdSteelModularSword::Key(const FColdSteelItem& Item,const FGunsmithParts* Draft,bool IncludeRune)
{
    if(!Supports(Item))return {};
    const auto Parts=Installed(Item,Draft);FString Result=Item.Definition+TEXT("|")+Catalog(Item)->GetStringField(TEXT("interface"));
    for(const FString& Slot:ModuleSlots(Item))
        if(const auto Spec=Part(Item,*Slot,Parts))
        {
            FString Settings;FJsonSerializer::Serialize(Spec.ToSharedRef(),TJsonWriterFactory<TCHAR,TCondensedJsonPrintPolicy<TCHAR>>::Create(&Settings));
            Result+=FString(TEXT("|"))+Slot+TEXT("=")+Parts.FindRef(Slot)+FString::Printf(TEXT(":%08x"),FCrc::StrCrc32(*Settings));
        }
    if(IncludeRune)Result+=TEXT("|rune=")+Parts.FindRef(ColdSteelFrostRunes::Slot(Item.Definition));
    if(ColdSteelInventory::IsTwoHandedSword(Item)||ColdSteelInventory::IsTwoHandedBlunt(Item))
        Result+=TEXT("|blade_material=")+Parts.FindRef(TEXT("blade_material"))+TEXT("|bladeFinishScope=shared20261101");
    if(Item.Definition==TEXT("ue_highland_claymore")&&Parts.FindRef(TEXT("blade_1"))==TEXT("highland_broadblade"))
        Result+=TEXT("|broadbladeGuardFinish=20261106-r1");
    if(Item.Definition==TEXT("ue_frost_crystal_sword")&&Parts.FindRef(TEXT("blade_material"))==TEXT("high_energy_magic_crystal"))
        Result+=TEXT("|crystalGlass=20261102-v2");
    if(Parts.FindRef(TEXT("blade_material"))==TEXT("damascus_steel"))
        Result+=FString::Printf(TEXT("|damascus:%u"),BladeFinishSeed(Item,Draft));
    if(IncludeRune&&KukriEnchantment::Supports(Item))Result+=TEXT("|enchantment=")+KukriEnchantment::Selected(Item);
    if(ColdSteelFrostRunes::IsWarhammer(Item.Definition))Result+=TEXT("|runePlacement=shaft-wrap-v2");
    if(Item.Definition==ColdSteelFrostRunes::Definition)Result+=TEXT("|innateErosion=spirit20260922");
    if(IncludeRune&&Item.Definition==TEXT("ue_rune_sword")&&(Parts.FindRef(TEXT("blade_2"))==TEXT("golden_glow_rune")||Parts.FindRef(TEXT("blade_2"))==TEXT("silver_glow_rune")))
        Result+=TEXT("|nativeInk=20260922-root2");
    return Result;
}

TArray<UStaticMeshComponent*> ColdSteelModularSword::Components(UStaticMeshComponent* Blade)
{
    TArray<UStaticMeshComponent*> Result;if(!Blade)return Result;Result.Add(Blade);
    for(const auto& Child:Blade->GetAttachChildren())
        if(auto* Mesh=Cast<UStaticMeshComponent>(Child.Get());Mesh&&Mesh->ComponentHasTag(PartTag))Result.Add(Mesh);
    return Result;
}

void ColdSteelModularSword::Clear(UStaticMeshComponent* Blade)
{
    if(!Blade)return;
    GhostScytheMist::Clear(Blade);
    AstralEclipseRune::ClearBladeMotes(Blade);
    for(auto* Mesh:Components(Blade))if(Mesh!=Blade){if(auto* Owner=Mesh->GetOwner())Owner->RemoveInstanceComponent(Mesh);Mesh->DestroyComponent();}
    Blade->ComponentTags.RemoveAll([](FName Tag){return Tag.ToString().StartsWith(KeyPrefix);});
}

uint8 ColdSteelModularSword::BladeFinishMode(const FColdSteelItem& Item,const FGunsmithParts* Draft)
{
    if(!ColdSteelInventory::IsTwoHandedSword(Item)&&!ColdSteelInventory::IsTwoHandedBlunt(Item))return 0;
    const FString Selected=Installed(Item,Draft).FindRef(TEXT("blade_material"));
    if(Item.Definition==TEXT("ue_frost_crystal_sword"))
        return Selected==TEXT("red_magic_crystal")?8:Selected==TEXT("high_energy_magic_crystal")?9:0;
    if(Item.Definition==TEXT("ue_highland_claymore"))
    {
        if(Selected==TEXT("blackthorn_steel"))return 10;
        if(Selected==TEXT("whitehart_mithril"))return 11;
    }
    static const TArray<FString> Common={TEXT("folded_steel"),TEXT("dark_iron"),TEXT("mithril"),TEXT("damascus_steel"),TEXT("meteoric_iron")};
    const int32 Index=Common.IndexOfByKey(Selected);if(Index!=INDEX_NONE)return uint8(Index+1);
    if(Item.Definition==TEXT("ue_rune_sword"))
        return Selected==TEXT("frost_crystal")?6:Selected==TEXT("time_sand_gold")?7:0;
    return 0;
}

uint32 ColdSteelModularSword::BladeFinishSeed(const FColdSteelItem& Item,const FGunsmithParts* Draft)
{
    if(BladeFinishMode(Item,Draft)!=4)return 0;
    // The existing saved item ID owns the appearance. No reroll on assembly,
    // workbench drafts, drop/pickup or remote reconstruction. Keep float-exact bits.
    // Retain the original salt so existing Zhanmadao blades keep their pattern.
    const FString Identity=TEXT("ZhanDamascusV2|")+(Item.InstanceId.IsEmpty()?Item.Definition:Item.InstanceId);
    return 1u+FCrc::StrCrc32(*Identity)%16777215u;
}

bool ColdSteelModularSword::UsesBladeSeatMask(const UStaticMeshComponent* Mesh,const FColdSteelItem& Item)
{
    return Mesh&&Mesh->ComponentHasTag(TEXT("SwordSlot=guard"))&&
        (Item.Definition==TEXT("ue_rune_sword")||Item.Definition==TEXT("ue_forged_steel_greatsword"));
}

bool ColdSteelModularSword::IsBladeFinishCarrier(const UStaticMeshComponent* Mesh,const FColdSteelItem& Item,const FGunsmithParts* Draft)
{
    if(!Mesh)return false;
    if(ColdSteelInventory::IsTwoHandedBlunt(Item))return Mesh->ComponentHasTag(TEXT("SwordSlot=hammer_heads"));
    if(!ColdSteelInventory::IsTwoHandedSword(Item))return false;
    if(Mesh->ComponentHasTag(TEXT("SwordSlot=blade_1")))return true;
    if(!Mesh->ComponentHasTag(TEXT("SwordSlot=guard")))return false;
    return UsesBladeSeatMask(Mesh,Item)||
        (Item.Definition==TEXT("ue_highland_claymore")&&
         Installed(Item,Draft).FindRef(TEXT("blade_1"))==TEXT("highland_broadblade"));
}

void ColdSteelModularSword::ApplyBladeFinish(UStaticMeshComponent* Mesh,uint8 Mode,bool GuardRoot,uint32 FinishSeed)
{
    if(!Mesh)return;
    for(int32 Index=0;Index<Mesh->GetNumMaterials();++Index)
    {
        auto* Material=Mesh->GetMaterial(Index);float Existing=0.f;
        if(!Material||!Material->GetScalarParameterValue(FMaterialParameterInfo(TEXT("BladeFinishMode")),Existing))continue;
        const auto* Persistent=PersistentMaterial(Material);
        const FString Path=Persistent?Persistent->GetPathName():FString();
        const bool IsGlass=Path==CrystalGlass||Path==CrystalGlassPreview;
        const bool IsCrystal=Path==CrystalSurface||IsGlass||
            Path==TEXT("/Game/Skills/Whirlwind20260920/ForegroundV3/M_FrostCrystalSword_SeamlessBronze_4b9af578_WhirlwindV3.M_FrostCrystalSword_SeamlessBronze_4b9af578_WhirlwindV3");
        if(IsCrystal)
        {
            const TCHAR* Desired=Mode==9?CrystalGlass:CrystalSurface;
            if((Mode==9&&Path!=CrystalGlass)||(Mode!=9&&IsGlass))
                if(auto* Surface=LoadObject<UMaterialInterface>(nullptr,Desired))
                {
                    auto* Replacement=UMaterialInstanceDynamic::Create(Surface,Mesh);
                    Replacement->CopyMaterialUniformParameters(Material);
                    Mesh->SetMaterial(Index,Replacement);Material=Replacement;
                }
            // Translucent crystal uses the authored non-Nanite fallback mesh.
            if(Mesh->bDisallowNanite!=(Mode==9))
            {Mesh->bDisallowNanite=Mode==9;Mesh->MarkRenderStateDirty();}
        }
        auto* Dynamic=Cast<UMaterialInstanceDynamic>(Material);
        if(!Dynamic){Dynamic=UMaterialInstanceDynamic::Create(Material,Mesh);Mesh->SetMaterial(Index,Dynamic);}
        Dynamic->SetScalarParameterValue(TEXT("BladeFinishMode"),float(Mode));
        Dynamic->SetScalarParameterValue(TEXT("BladeFinishGuardRoot"),GuardRoot?1.f:0.f);
        Dynamic->SetScalarParameterValue(TEXT("DamascusSeed"),float(FinishSeed));
    }
}

bool ColdSteelModularSword::ApplyGlassPreview(UStaticMeshComponent* Blade)
{
    if(!Blade)return false;
    for(auto* Mesh:Components(Blade))for(int32 Index=0;Index<Mesh->GetNumMaterials();++Index)
    {
        auto* Source=Mesh->GetMaterial(Index);
        const auto* Persistent=PersistentMaterial(Source);
        if(!Persistent||Persistent->GetPathName()!=CrystalGlass)continue;
        // Icon studios preload this asset; the workbench also supports direct
        // assembly initialization, like its existing module material loading.
        auto* Preview=LoadObject<UMaterialInterface>(nullptr,CrystalGlassPreview);
        if(!Preview)return false;
        auto* Replacement=UMaterialInstanceDynamic::Create(Preview,Mesh);
        Replacement->CopyMaterialUniformParameters(Source);Mesh->SetMaterial(Index,Replacement);
    }
    return true;
}

bool ColdSteelModularSword::Apply(UStaticMeshComponent* Blade,const FColdSteelItem& Item,const FGunsmithParts* Draft,bool IncludeRune)
{
    if(!Blade||!Supports(Item))return false;
    const FString VisualKey=Key(Item,Draft,IncludeRune);
    const auto Parts=Installed(Item,Draft);
    const bool bHatchet=Item.Definition==TEXT("ue_tactical_hatchet");
    const bool bMist=bHatchet&&IncludeRune&&Parts.FindRef(TEXT("blade_1"))==TEXT("hatchet_ghost_scythe");
    const bool bAstral=IncludeRune&&AstralEclipseRune::InstalledInParts(Item.Definition,Parts);
    if(Blade->ComponentHasTag(FName(*(KeyPrefix+VisualKey))))
    {
        if(bHatchet)GhostScytheMist::Refresh(Blade,bMist);
        AstralEclipseRune::RefreshBladeMotes(Blade,bAstral);
        return true;
    }
    const FString PrimarySlot=RootSlot(Item);
    // The root is a real module too; cosmetic adapters need its authored slot.
    Blade->ComponentTags.RemoveAll([](FName Tag){return Tag.ToString().StartsWith(TEXT("SwordSlot="));});
    Blade->ComponentTags.AddUnique(FName(*(TEXT("SwordSlot=")+PrimarySlot)));
    struct FInstall {FString Slot;TSharedPtr<FJsonObject> Spec;UStaticMesh* Asset;TMap<FName,UMaterialInterface*> Materials;};
    TArray<FInstall> Plan;
    for(const FString& Slot:ModuleSlots(Item))
    {
        if(!IncludeRune&&Slot==ColdSteelFrostRunes::Slot(Item.Definition))continue;
        const auto Spec=Part(Item,*Slot,Parts);if(!Spec)return false;
        bool Hidden=false;Spec->TryGetBoolField(TEXT("hidden"),Hidden);
        if(Hidden&&Slot!=PrimarySlot)continue;
        auto* Asset=LoadObject<UStaticMesh>(nullptr,*PartMeshPath(Spec,Parts));if(!Asset)return false;
        Plan.Add({Slot,Spec,Asset,{}});
        const TSharedPtr<FJsonObject>* Adapter=nullptr;
        if(Slot==TEXT("pommel")&&Spec->TryGetObjectField(TEXT("adapter"),Adapter))
        {
            auto* Mount=LoadObject<UStaticMesh>(nullptr,*(*Adapter)->GetStringField(TEXT("mesh")));if(!Mount)return false;
            Plan.Add({TEXT("pommel_mount"),*Adapter,Mount,{}});
        }
        const TSharedPtr<FJsonObject>* Tassel=nullptr;
        if(Slot==TEXT("pommel")&&Spec->TryGetObjectField(TEXT("tassel"),Tassel))
        {
            auto* Tail=LoadObject<UStaticMesh>(nullptr,*(*Tassel)->GetStringField(TEXT("mesh")));if(!Tail)return false;
            Plan.Add({TEXT("tassel"),*Tassel,Tail,{}});
        }
    }
    TMap<FName,UMaterialInterface*> ShaftMaterials;
    if(const auto ShaftSpec=Part(Item,TEXT("shaft"),Parts))
    {
        const TSharedPtr<FJsonObject>* Materials=nullptr;
        if(ShaftSpec->TryGetObjectField(TEXT("surface_materials"),Materials))for(const auto& Pair:(*Materials)->Values)
        {
            auto* Material=LoadObject<UMaterialInterface>(nullptr,*Pair.Value->AsString());if(!Material)return false;
            ShaftMaterials.Add(FName(*Pair.Key),Material);
        }
    }
    TMap<FName,UMaterialInterface*> RuneMaterials;
    if(IncludeRune)
        if(const auto Rune=RuneSurface(Item,Parts))
        {
            const TSharedPtr<FJsonObject>* Materials=nullptr;
            if(Rune->TryGetObjectField(TEXT("surface_materials"),Materials))for(const auto& Pair:(*Materials)->Values)
            {
                auto* Material=LoadObject<UMaterialInterface>(nullptr,*Pair.Value->AsString());if(!Material)return false;
                RuneMaterials.Add(FName(*Pair.Key),Material);
            }
        }
    for(auto& Entry:Plan)
    {
        const TSharedPtr<FJsonObject>* Materials=nullptr;
        if(Entry.Spec->TryGetObjectField(TEXT("materials"),Materials))for(const auto& Pair:(*Materials)->Values)
        {
            auto* Material=LoadObject<UMaterialInterface>(nullptr,*Pair.Value->AsString());if(!Material)return false;
            Entry.Materials.Add(FName(*Pair.Key),Material);
        }
        for(const auto& Pair:ShaftMaterials)
            if(Entry.Asset->GetMaterialIndex(Pair.Key)!=INDEX_NONE)Entry.Materials.Add(Pair.Key,Pair.Value);
        for(const auto& Pair:RuneMaterials)
            if(Entry.Asset->GetMaterialIndex(Pair.Key)!=INDEX_NONE)Entry.Materials.Add(Pair.Key,Pair.Value);
    }
    // Factory parts have no adapter; remove the previous fitting when reverting.
    for(auto* Mesh:Components(Blade))if(Mesh!=Blade&&!Plan.ContainsByPredicate([&](const FInstall& Entry)
        {return Mesh->ComponentHasTag(FName(*(TEXT("SwordSlot=")+Entry.Slot)));}))
    {
        if(auto* Owner=Mesh->GetOwner())Owner->RemoveInstanceComponent(Mesh);
        Mesh->DestroyComponent();
    }
    for(const auto& Entry:Plan)
    {
        UStaticMeshComponent* Mesh=Blade;
        if(Entry.Slot!=PrimarySlot)
        {
            const FName SlotTag(*(TEXT("SwordSlot=")+Entry.Slot));Mesh=nullptr;
            for(auto* Child:Components(Blade))if(Child!=Blade&&Child->ComponentHasTag(SlotTag)){Mesh=Child;break;}
            const bool bHanging=Entry.Slot==TEXT("tassel")||Entry.Spec->HasField(TEXT("guides_cm"));
            if(Mesh&&bHanging!=Mesh->IsA<USwordTasselMeshComponent>())
            {
                if(auto* Owner=Mesh->GetOwner())Owner->RemoveInstanceComponent(Mesh);
                Mesh->DestroyComponent();Mesh=nullptr;
            }
            if(!Mesh)
            {
                Mesh=bHanging?NewObject<USwordTasselMeshComponent>(Blade,NAME_None,RF_Transient):NewObject<UStaticMeshComponent>(Blade,NAME_None,RF_Transient);
                if(auto* Owner=Mesh->GetOwner())Owner->AddInstanceComponent(Mesh);
                Mesh->ComponentTags.Add(PartTag);Mesh->ComponentTags.Add(SlotTag);
                Mesh->SetupAttachment(Blade);Mesh->SetMobility(EComponentMobility::Movable);
                Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);Mesh->SetCanEverAffectNavigation(false);
                Mesh->SetOnlyOwnerSee(Blade->bOnlyOwnerSee);Mesh->SetOwnerNoSee(Blade->bOwnerNoSee);
                const bool bIsRuneRelief=Entry.Slot==TEXT("blade_2");
                const bool bIsProductionTool=Item.Definition==TEXT("tool_pickaxe")||Item.Definition==TEXT("tool_axe");
                const bool bSkipSceneLighting=bIsRuneRelief||Blade->bOnlyOwnerSee||bIsProductionTool;
                Mesh->SetCastShadow(bIsRuneRelief?false:Blade->CastShadow);
                Mesh->bCastContactShadow=bIsRuneRelief?false:Blade->bCastContactShadow;
                Mesh->bReceivesDecals=bSkipSceneLighting?false:Blade->bReceivesDecals;
                if(bSkipSceneLighting)
                {
                    Mesh->bAffectDistanceFieldLighting=false;
                    Mesh->bVisibleInRayTracing=false;
                    if(bIsRuneRelief){Mesh->bAffectDynamicIndirectLighting=false;Mesh->LDMaxDrawDistance=2800.f;}
                }
                Mesh->SetForcedLodModel(Blade->GetForcedLodModel());
                Mesh->RegisterComponentWithWorld(Blade->GetWorld());
            }
            Mesh->SetRelativeTransform(ModuleTransform(Item,Entry.Slot,Entry.Spec,Parts));
            Mesh->SetVisibility(Blade->IsVisible());Mesh->SetHiddenInGame(Blade->bHiddenInGame);
        }
        if(Mesh->GetStaticMesh()!=Entry.Asset){Mesh->EmptyOverrideMaterials();Mesh->SetStaticMesh(Entry.Asset);}
        if(Entry.Slot==TEXT("guard"))
        {
            UEagleTalonGuardComponent::BindGuard(Mesh);
            URavenQuillChargeComponent::BindGuard(Mesh);
        }
        if(Entry.Slot==TEXT("pommel")||Item.Definition==TEXT("tool_pickaxe")||Item.Definition==TEXT("tool_axe")||!Entry.Materials.IsEmpty())Mesh->EmptyOverrideMaterials();
        for(const auto& Pair:Entry.Materials)
        {
            const int32 Index=Mesh->GetMaterialIndex(Pair.Key);
            if(Index!=INDEX_NONE)Mesh->SetMaterial(Index,Pair.Value);
        }
        if(auto* Tassel=Cast<USwordTasselMeshComponent>(Mesh))Tassel->Configure(Entry.Spec);
    }
    const FString SelectedRune=IncludeRune?Parts.FindRef(ColdSteelFrostRunes::Slot(Item.Definition)):FString();
    GhostScytheMist::Refresh(Blade,bMist);
    AstralEclipseRune::RefreshBladeMotes(Blade,bAstral);
    if(ColdSteelFrostRunes::IsWarhammer(Item.Definition))
    {
        // Clear the old center-seat overlay, then place ink only on the bare shaft.
        ColdSteelMeleeRune::Apply(Blade,FString(),Item.Definition);
        for(auto* Module:Components(Blade))if(Module->ComponentHasTag(TEXT("SwordSlot=shaft")))
            ColdSteelMeleeRune::Apply(Module,SelectedRune,Item.Definition);
    }
    else ColdSteelMeleeRune::Apply(Blade,SelectedRune,Item.Definition);
    if(Item.Definition==TEXT("ue_rune_sword"))
    {
        const auto Modules=Components(Blade);
        for(auto* Module:Modules)if(Module->ComponentHasTag(TEXT("SwordSlot=guard")))
            ColdSteelMeleeRune::Apply(Module,IncludeRune&&(Parts.FindRef(TEXT("blade_2"))==TEXT("golden_glow_rune")||Parts.FindRef(TEXT("blade_2"))==TEXT("silver_glow_rune"))?
                Parts.FindRef(TEXT("blade_2")):FString(),Item.Definition);
    }
    // Rune selection happens first. The broadblade's fitted guard uses the same
    // finish with an authored gem mask; other Highland blades keep their guards.
    const uint8 FinishMode=BladeFinishMode(Item,Draft);
    const uint32 FinishSeed=BladeFinishSeed(Item,Draft);
    for(auto* Module:Components(Blade))if(IsBladeFinishCarrier(Module,Item,Draft))
        ApplyBladeFinish(Module,FinishMode,UsesBladeSeatMask(Module,Item),FinishSeed);
    bool TraceFromAnimation=false;Catalog(Item)->TryGetBoolField(TEXT("trace_from_animation"),TraceFromAnimation);
    const FName TraceTag(TEXT("SwordTraceFromAnimation"));
    if(TraceFromAnimation)Blade->ComponentTags.AddUnique(TraceTag);else Blade->ComponentTags.Remove(TraceTag);
    const auto Spec=Part(Item,TEXT("blade_1"),Parts);
    FVector D=Vector(Spec,TEXT("rune_dimensions_cm"),FVector(12,10,63));
    if(SelectedRune==TEXT("highland_oath_rune") && Item.Definition==TEXT("ue_highland_claymore"))
    {
        // The ridge blade has a longer visible point than its combat trace.
        const FVector Tip=Vector(Spec,TEXT("visual_tip_cm"),FVector::ZeroVector);
        D.Z=FMath::Max(D.Z,Tip.Z*.93-D.Y);
    }
    for(int32 Slot=0;Slot<Blade->GetNumMaterials();++Slot)
    {
        if(auto* M=Cast<UMaterialInstanceDynamic>(Blade->GetOverlayMaterial(true,Slot)))
            M->SetVectorParameterValue(TEXT("Dimensions"),FLinearColor(D.X,D.Y,D.Z,0));
        if(auto* M=Cast<UMaterialInstanceDynamic>(Blade->GetMaterial(Slot));M&&
            (M->GetBaseMaterial()->GetName().StartsWith(TEXT("M_TangDaoBladeRuneSurface"))||
             M->GetBaseMaterial()->GetName().StartsWith(TEXT("M_XuanChiBladeRuneSurface"))))
            M->SetVectorParameterValue(TEXT("Dimensions"),FLinearColor(D.X,D.Y,D.Z,0));
    }
    Blade->ComponentTags.RemoveAll([](FName Tag){return Tag.ToString().StartsWith(KeyPrefix);});
    Blade->ComponentTags.Add(FName(*(KeyPrefix+VisualKey)));return true;
}

FBox ColdSteelModularSword::LocalBounds(UStaticMeshComponent* Blade)
{
    FBox Bounds(ForceInit);
    for(auto* M:Components(Blade))if(M->GetStaticMesh())
        Bounds+=M->GetStaticMesh()->GetBoundingBox().TransformBy(M==Blade?FTransform::Identity:M->GetRelativeTransform());
    return Bounds;
}

TOptional<FVector> ColdSteelModularSword::PommelContact(UStaticMeshComponent* Blade,const FColdSteelItem& Item)
{
    const auto Grip=Part(Item,TEXT("grip"),Installed(Item,nullptr));
    const TSharedPtr<FJsonObject>* Contacts=nullptr;
    if(!Grip||!Grip->TryGetObjectField(TEXT("strike_contacts_cm"),Contacts))return {};
    TOptional<FVector> Distal;
    for(const auto* Module:Components(Blade))
    {
        if(!Module->ComponentHasTag(TEXT("SwordSlot=grip"))&&!Module->ComponentHasTag(TEXT("SwordSlot=pommel")))continue;
        const UStaticMesh* Mesh=Module->GetStaticMesh();
        if(!Mesh)continue;
        const FString Path=Mesh->GetPathName();
        if(!(*Contacts)->HasField(Path))continue;
        const FVector Point=Module->GetRelativeTransform().TransformPosition(Vector(*Contacts,*Path));
        if(!Distal.IsSet()||Point.Z<Distal.GetValue().Z)Distal=Point;
    }
    return Distal;
}

FTransform ColdSteelModularSword::BoneMount(const FColdSteelItem& Item)
{
    const TSharedPtr<FJsonObject>* Mount=nullptr;const TArray<TSharedPtr<FJsonValue>>* Q=nullptr;
    const auto Root=Catalog(Item);
    if(!Root||!Root->TryGetObjectField(TEXT("bone_mount"),Mount))return FTransform::Identity;
    if(PojunGrip::Installed(Item))
        if(const auto Grip=Part(Item,TEXT("grip"),Installed(Item,nullptr)))
        {
            const TSharedPtr<FJsonObject>* GripMount=nullptr;
            if(Grip->TryGetObjectField(TEXT("bone_mount"),GripMount))Mount=GripMount;
        }
    if(!(*Mount)->TryGetArrayField(TEXT("rotation_xyzw"),Q)||Q->Num()!=4)return FTransform::Identity;
    return FTransform(FQuat((*Q)[0]->AsNumber(),(*Q)[1]->AsNumber(),(*Q)[2]->AsNumber(),(*Q)[3]->AsNumber()).GetNormalized(),Vector(*Mount,TEXT("location_cm")),Vector(*Mount,TEXT("scale"),FVector(1)));
}

FVector ColdSteelModularSword::BladePoint(const FColdSteelItem& Item,bool Tip,bool bVisual)
{
    const auto Blade=Part(Item,TEXT("blade_1"),Installed(Item,nullptr));
    const FVector Trace=Vector(Blade,Tip?TEXT("trace_tip_cm"):TEXT("trace_base_cm"),FVector(0,0,Tip?80.6:3));
    return Tip&&bVisual?Vector(Blade,TEXT("visual_tip_cm"),Trace):Trace;
}

FString ColdSteelModularSword::Appearance(const FColdSteelItem& Item,const FString& Slot,const FString& Option)
{
    if(!Supports(Item))return {};
    const bool Factory=Option.IsEmpty()||Option==TEXT("false")||Option==TEXT("factory");
    if(Slot==TEXT("blade_2")&&ColdSteelFrostRunes::SupportsEasternRunes(Item.Definition)&&Option==ColdSteelFrostRunes::AuspiciousCloud)
        return TEXT("卷云主印 · 淡金云纹 · 玉青流光");
    if(Slot==TEXT("blade_2")&&ColdSteelFrostRunes::SupportsEasternRunes(Item.Definition)&&Option==ColdSteelFrostRunes::Mountain)
        return TEXT("三峰山印 · 层岩刻纹 · 土黄微光");
    if(Slot==TEXT("blade_2")&&Item.Definition==ColdSteelFrostRunes::XuanChi&&Option==ColdSteelFrostRunes::Zhenmo)
        return TEXT("金色太极八卦主印 · 沿刃符线 · 镇岳专属传说");
    if(Slot==TEXT("blade_2")&&Item.Definition==ColdSteelFrostRunes::XuanChi&&Option==ColdSteelFrostRunes::Jingang)
        return TEXT("金刚经行草 · 金色渐变经文 · 镇岳专属传说");
    if(Slot==TEXT("blade_2")&&Item.Definition==ColdSteelFrostRunes::Zhanmadao&&Option==ColdSteelFrostRunes::Beiwei)
        return TEXT("精忠报国行书 · 贴刃鎏金 · 武技金色剑气");
    if(Slot==TEXT("blade_2")&&Item.Definition==ColdSteelFrostRunes::Zhanmadao&&Option==ColdSteelFrostRunes::Chixiao)
        return TEXT("赤霄纵铭 · 朱红流光 · 双斩赤色剑气");
    if(Slot==TEXT("blade_2")&&Item.Definition==ColdSteelFrostRunes::Zhanmadao&&Option==ColdSteelFrostRunes::Zhufeng)
        return TEXT("逐风纵铭 · 青碧流光 · 旋斩青色剑气");
    if(Slot==TEXT("blade_2")&&Option==TEXT("strength_rune"))return TEXT("中轴重印 · 赤红微光");
    if(Slot==TEXT("blade_2")&&Option==TEXT("haste_rune"))return TEXT("疾风折纹 · 黄色流光");
    if(Slot==TEXT("blade_2"))return Factory?TEXT("保留原有刃面纹样"):TEXT("剑刃表面符文");
    const TSharedPtr<FJsonObject>* Slots=nullptr,*Choices=nullptr,*Spec=nullptr;
    const auto Root=Catalog(Item);
    const bool HasMesh=Root->TryGetObjectField(TEXT("slots"),Slots)&&(*Slots)->TryGetObjectField(Slot,Choices)&&
        (*Choices)->TryGetObjectField(Factory?TEXT("factory"):Option,Spec);
    if(!HasMesh)return TEXT("原装外形 · 数值改造");
    FString Label;if((*Spec)->TryGetStringField(TEXT("appearance"),Label))return Label;
    return Factory?TEXT("原装独立部件"):TEXT("可替换独立部件");
}
