#include "ModularShieldVisual.h"
#include "../ShieldStats.h"
#include "../../UI/ColdSteelInventoryTypes.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"
#include "Misc/Crc.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

namespace
{
    const FName ShieldPartTag(TEXT("ModularShieldPart"));
    const FString ShieldKeyPrefix(TEXT("ShieldVisual="));

    TMap<FString, TSharedPtr<FJsonObject>>& ResolvedShieldCatalogs()
    {
        static TMap<FString, TSharedPtr<FJsonObject>> Cache;
        return Cache;
    }

    FString CatalogFileForDefinition(const FString& Definition, const FColdSteelItem* Item = nullptr)
    {
        FString File = Item ? ColdSteelInventory::Text(*Item, TEXT("modular_shield_catalog")) : FString();
        if (File.IsEmpty() && Definition == ColdSteelShield::WoodenBucklerId)
            File = TEXT("wooden-buckler-modules.json");
        return File;
    }

    TSharedPtr<FJsonObject> LoadCatalogForDefinition(const FString& Definition, const FColdSteelItem* Item = nullptr)
    {
        const FString File = CatalogFileForDefinition(Definition, Item);
        if (File.IsEmpty()) return nullptr;
        auto& Cache = ResolvedShieldCatalogs();
        if (const auto* Existing = Cache.Find(File)) return *Existing;
        FString Text;
        TSharedPtr<FJsonObject> Root;
        if (!FFileHelper::LoadFileToString(Text, *(FPaths::ProjectContentDir() / TEXT("ColdSteelData") / File))
            || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root)
        {
            return nullptr;
        }
        Cache.Add(File, Root);
        return Root;
    }

    FVector ReadVec(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, const FVector& Default = FVector::ZeroVector)
    {
        const TArray<TSharedPtr<FJsonValue>>* Values = nullptr;
        return Obj && Obj->TryGetArrayField(Field, Values) && Values->Num() == 3
            ? FVector((*Values)[0]->AsNumber(), (*Values)[1]->AsNumber(), (*Values)[2]->AsNumber())
            : Default;
    }

    FGunsmithParts ReadParts(const FColdSteelItem& Item, const FGunsmithParts* Draft)
    {
        if (Draft) return *Draft;
        FGunsmithParts Result;
        TSharedPtr<FJsonObject> Root;
        const TSharedPtr<FJsonObject>* Parts = nullptr;
        if (FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data), Root)
            && Root && Root->TryGetObjectField(TEXT("gunsmith_parts"), Parts))
        {
            for (const auto& Pair : (*Parts)->Values)
            {
                FString Value;
                if (Pair.Value->TryGetString(Value))
                    Result.Add(FString(*Pair.Key), Value);
            }
        }
        return Result;
    }

    TSharedPtr<FJsonObject> ResolveSlotSpec(const TSharedPtr<FJsonObject>& Root, const FString& Slot, const FGunsmithParts& Parts)
    {
        const TSharedPtr<FJsonObject>* Slots = nullptr;
        const TSharedPtr<FJsonObject>* Choices = nullptr;
        const TSharedPtr<FJsonObject>* Spec = nullptr;
        if (!Root || !Root->TryGetObjectField(TEXT("slots"), Slots) || !(*Slots)->TryGetObjectField(Slot, Choices))
            return nullptr;
        FString Selected = Parts.FindRef(Slot);
        if (Selected.IsEmpty() || Selected == TEXT("false"))
            Selected = TEXT("factory");
        if (!(*Choices)->TryGetObjectField(Selected, Spec) && !(*Choices)->TryGetObjectField(TEXT("factory"), Spec))
            return nullptr;
        return *Spec;
    }

    FString ResolveMeshPath(const TSharedPtr<FJsonObject>& Spec, bool bThrownVariant)
    {
        if (!Spec) return FString();
        FString Path;
        if (bThrownVariant && Spec->TryGetStringField(TEXT("thrown_mesh"), Path) && !Path.IsEmpty())
            return Path;
        Spec->TryGetStringField(TEXT("mesh"), Path);
        return Path;
    }

    FString ResolveRootMeshOverrideFromSpec(const TSharedPtr<FJsonObject>& Spec, bool bThrownVariant)
    {
        if (!Spec) return FString();
        FString Path;
        if (bThrownVariant && Spec->TryGetStringField(TEXT("thrown_root_mesh_override"), Path) && !Path.IsEmpty())
            return Path;
        Spec->TryGetStringField(TEXT("root_mesh_override"), Path);
        return Path;
    }

    FTransform ResolveTransform(const TSharedPtr<FJsonObject>& Spec)
    {
        const FVector RotDeg = ReadVec(Spec, TEXT("rotation_deg"));
        return FTransform(FRotator(RotDeg.X, RotDeg.Y, RotDeg.Z),
            ReadVec(Spec, TEXT("location_cm")),
            ReadVec(Spec, TEXT("scale"), FVector::OneVector));
    }

    TArray<FString> ResolveModuleSlots(const TSharedPtr<FJsonObject>& Root)
    {
        TArray<FString> Result;
        const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
        if (Root && Root->TryGetArrayField(TEXT("module_slots"), Arr))
        {
            for (const auto& V : *Arr) Result.Add(V->AsString());
            return Result;
        }
        return { TEXT("wood_body"), TEXT("boss"), TEXT("rim"), TEXT("grip_strap") };
    }

    FString ResolveRootMeshOverride(const TSharedPtr<FJsonObject>& Root, const FGunsmithParts& Parts, const FString& Primary, bool bThrownVariant)
    {
        for (const FString& Slot : ResolveModuleSlots(Root))
        {
            if (Slot == Primary) continue;
            const auto Spec = ResolveSlotSpec(Root, Slot, Parts);
            if (!Spec) continue;
            bool bHidden = false;
            Spec->TryGetBoolField(TEXT("hidden"), bHidden);
            if (bHidden) continue;
            const FString Override = ResolveRootMeshOverrideFromSpec(Spec, bThrownVariant);
            if (!Override.IsEmpty()) return Override;
        }
        return FString();
    }

    FString ResolveRootSlot(const TSharedPtr<FJsonObject>& Root)
    {
        FString Slot = TEXT("wood_body");
        if (Root) Root->TryGetStringField(TEXT("root_slot"), Slot);
        return Slot;
    }

    void AddNormalizedPath(TArray<FSoftObjectPath>& Out, const FString& Path)
    {
        if (Path.IsEmpty()) return;
        const FString Full = Path.Contains(TEXT("."))
            ? Path
            : (Path + TEXT(".") + FPaths::GetCleanFilename(Path));
        Out.AddUnique(FSoftObjectPath(Full));
    }
}

void ColdSteelModularShield::ResetCatalogCache()
{
    ResolvedShieldCatalogs().Reset();
}

bool ColdSteelModularShield::SupportsDefinition(const FString& Definition)
{
    return LoadCatalogForDefinition(Definition).IsValid();
}

bool ColdSteelModularShield::Supports(const FColdSteelItem& Item)
{
    return LoadCatalogForDefinition(Item.Definition, &Item).IsValid();
}

FString ColdSteelModularShield::Key(const FColdSteelItem& Item, const FGunsmithParts* Draft, bool bThrownVariant)
{
    const auto Root = LoadCatalogForDefinition(Item.Definition, &Item);
    if (!Root) return FString();
    const auto Parts = ReadParts(Item, Draft);
    FString Interface;
    Root->TryGetStringField(TEXT("interface"), Interface);
    FString Result = Item.Definition + TEXT("|") + Interface + (bThrownVariant ? TEXT("|thrown") : TEXT("|held"));
    for (const FString& Slot : ResolveModuleSlots(Root))
    {
        if (const auto Spec = ResolveSlotSpec(Root, Slot, Parts))
        {
            FString Serialized;
            FJsonSerializer::Serialize(Spec.ToSharedRef(), TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Serialized));
            Result += FString(TEXT("|")) + Slot + TEXT("=") + Parts.FindRef(Slot) + FString::Printf(TEXT(":%08x"), FCrc::StrCrc32(*Serialized));
        }
    }
    FString MatSlot = TEXT("wood_material");
    Root->TryGetStringField(TEXT("material_slot"), MatSlot);
    if (const auto MatSpec = ResolveSlotSpec(Root, MatSlot, Parts))
    {
        FString Serialized;
        FJsonSerializer::Serialize(MatSpec.ToSharedRef(), TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Serialized));
        Result += FString(TEXT("|")) + MatSlot + TEXT("=") + Parts.FindRef(MatSlot) + FString::Printf(TEXT(":%08x"), FCrc::StrCrc32(*Serialized));
    }
    return Result;
}

void ColdSteelModularShield::GatherVisualResources(const FColdSteelItem& Item, TArray<FSoftObjectPath>& Out, const FGunsmithParts* Draft, bool bThrownVariant)
{
    const auto Root = LoadCatalogForDefinition(Item.Definition, &Item);
    if (!Root) return;
    const auto Parts = ReadParts(Item, Draft);

    auto GatherSpec = [&](const TSharedPtr<FJsonObject>& Spec)
    {
        if (!Spec) return;
        AddNormalizedPath(Out, ResolveMeshPath(Spec, bThrownVariant));
        AddNormalizedPath(Out, ResolveRootMeshOverrideFromSpec(Spec, bThrownVariant));
        const TSharedPtr<FJsonObject>* Mats = nullptr;
        for (const TCHAR* Field : { TEXT("materials"), TEXT("surface_materials") })
        {
            if (Spec->TryGetObjectField(Field, Mats))
            {
                for (const auto& Pair : (*Mats)->Values)
                {
                    FString Path;
                    if (Pair.Value->TryGetString(Path)) AddNormalizedPath(Out, Path);
                }
            }
        }
    };

    for (const FString& Slot : ResolveModuleSlots(Root))
        GatherSpec(ResolveSlotSpec(Root, Slot, Parts));

    FString MatSlot = TEXT("wood_material");
    Root->TryGetStringField(TEXT("material_slot"), MatSlot);
    GatherSpec(ResolveSlotSpec(Root, MatSlot, Parts));
}

TArray<ColdSteelModularShield::FModuleGeometry> ColdSteelModularShield::DescribeGeometry(const FColdSteelItem& Item, const FGunsmithParts* Draft, bool bThrownVariant)
{
    TArray<FModuleGeometry> Result;
    const auto Root = LoadCatalogForDefinition(Item.Definition, &Item);
    if (!Root) return Result;

    const auto Parts = ReadParts(Item, Draft);
    const FString Primary = ResolveRootSlot(Root);
    const FString RootMeshOverride = ResolveRootMeshOverride(Root, Parts, Primary, bThrownVariant);

    FString MatSlot = TEXT("wood_material");
    FString MatTarget = Primary;
    Root->TryGetStringField(TEXT("material_slot"), MatSlot);
    Root->TryGetStringField(TEXT("material_target_slot"), MatTarget);

    const TSharedPtr<FJsonObject>* SurfaceMats = nullptr;
    if (const auto MatSpec = ResolveSlotSpec(Root, MatSlot, Parts))
        MatSpec->TryGetObjectField(TEXT("surface_materials"), SurfaceMats);

    for (const FString& Slot : ResolveModuleSlots(Root))
    {
        const auto Spec = ResolveSlotSpec(Root, Slot, Parts);
        if (!Spec) continue;
        bool bHidden = false;
        Spec->TryGetBoolField(TEXT("hidden"), bHidden);
        if (bHidden && Slot != Primary) continue;

        const FString Mesh = (Slot == Primary && !RootMeshOverride.IsEmpty())
            ? RootMeshOverride
            : ResolveMeshPath(Spec, bThrownVariant);
        if (Mesh.IsEmpty()) continue;

        FModuleGeometry Entry;
        Entry.Slot = Slot;
        Entry.Mesh = Mesh;
        Entry.bRoot = (Slot == Primary);
        Entry.RelativeTransform = Entry.bRoot ? FTransform::Identity : ResolveTransform(Spec);

        const TArray<TSharedPtr<FJsonValue>>* MaterialSlots = nullptr;
        const TSharedPtr<FJsonObject>* BaseMaterials = nullptr;
        Spec->TryGetObjectField(TEXT("materials"), BaseMaterials);
        if (Spec->TryGetArrayField(TEXT("material_slot_names"), MaterialSlots))
        {
            for (const auto& Value : *MaterialSlots)
            {
                const FString SlotName = Value->AsString();
                FString MatPath;
                if (BaseMaterials) (*BaseMaterials)->TryGetStringField(SlotName, MatPath);
                if (SurfaceMats && Slot == MatTarget)
                    (*SurfaceMats)->TryGetStringField(SlotName, MatPath);
                Entry.Materials.Add(MoveTemp(MatPath));
            }
        }
        Result.Add(MoveTemp(Entry));
    }
    return Result;
}

TArray<UStaticMeshComponent*> ColdSteelModularShield::Components(UStaticMeshComponent* Root)
{
    TArray<UStaticMeshComponent*> Result;
    if (!Root) return Result;
    Result.Add(Root);
    for (const auto& Child : Root->GetAttachChildren())
    {
        if (auto* Mesh = Cast<UStaticMeshComponent>(Child.Get()); Mesh && Mesh->ComponentHasTag(ShieldPartTag))
            Result.Add(Mesh);
    }
    return Result;
}

void ColdSteelModularShield::Clear(UStaticMeshComponent* Root)
{
    if (!Root) return;
    for (auto* Mesh : Components(Root))
    {
        if (Mesh != Root)
        {
            if (auto* Owner = Mesh->GetOwner()) Owner->RemoveInstanceComponent(Mesh);
            Mesh->DestroyComponent();
        }
    }
    Root->ComponentTags.RemoveAll([](FName Tag) { return Tag.ToString().StartsWith(ShieldKeyPrefix); });
}

bool ColdSteelModularShield::Apply(UStaticMeshComponent* Root, const FColdSteelItem& Item, const FGunsmithParts* Draft, bool bThrownVariant)
{
    if (!Root) return false;
    if (IsRunningDedicatedServer() || (Root->GetWorld() && Root->GetWorld()->GetNetMode() == NM_DedicatedServer))
        return false;
    const auto CatalogRoot = LoadCatalogForDefinition(Item.Definition, &Item);
    if (!CatalogRoot) return false;

    const FString VisualKey = Key(Item, Draft, bThrownVariant);
    if (Root->ComponentHasTag(FName(*(ShieldKeyPrefix + VisualKey))))
        return true;

    const auto Parts = ReadParts(Item, Draft);
    const FString Primary = ResolveRootSlot(CatalogRoot);
    const FString RootMeshOverride = ResolveRootMeshOverride(CatalogRoot, Parts, Primary, bThrownVariant);

    FString MatSlot = TEXT("wood_material");
    FString MatTarget = Primary;
    CatalogRoot->TryGetStringField(TEXT("material_slot"), MatSlot);
    CatalogRoot->TryGetStringField(TEXT("material_target_slot"), MatTarget);

    TMap<FName, UMaterialInterface*> SurfaceOverrides;
    if (const auto MatSpec = ResolveSlotSpec(CatalogRoot, MatSlot, Parts))
    {
        const TSharedPtr<FJsonObject>* SurfaceMats = nullptr;
        if (MatSpec->TryGetObjectField(TEXT("surface_materials"), SurfaceMats))
        {
            for (const auto& Pair : (*SurfaceMats)->Values)
            {
                auto* Material = LoadObject<UMaterialInterface>(nullptr, *Pair.Value->AsString());
                if (!Material) return false;
                SurfaceOverrides.Add(FName(*Pair.Key), Material);
            }
        }
    }

    struct FInstall
    {
        FString Slot;
        TSharedPtr<FJsonObject> Spec;
        UStaticMesh* Asset = nullptr;
        TMap<FName, UMaterialInterface*> Materials;
    };
    TArray<FInstall> Plan;
    for (const FString& Slot : ResolveModuleSlots(CatalogRoot))
    {
        const auto Spec = ResolveSlotSpec(CatalogRoot, Slot, Parts);
        if (!Spec) return false;
        bool bHidden = false;
        Spec->TryGetBoolField(TEXT("hidden"), bHidden);
        if (bHidden && Slot != Primary) continue;

        const FString MeshPath = (Slot == Primary && !RootMeshOverride.IsEmpty())
            ? RootMeshOverride
            : ResolveMeshPath(Spec, bThrownVariant);
        auto* Asset = MeshPath.IsEmpty() ? nullptr : LoadObject<UStaticMesh>(nullptr, *MeshPath);
        if (!Asset) return false;

        FInstall Entry;
        Entry.Slot = Slot;
        Entry.Spec = Spec;
        Entry.Asset = Asset;

        const TSharedPtr<FJsonObject>* BaseMats = nullptr;
        if (Spec->TryGetObjectField(TEXT("materials"), BaseMats))
        {
            for (const auto& Pair : (*BaseMats)->Values)
            {
                auto* Material = LoadObject<UMaterialInterface>(nullptr, *Pair.Value->AsString());
                if (!Material) return false;
                Entry.Materials.Add(FName(*Pair.Key), Material);
            }
        }
        if (Slot == MatTarget)
        {
            for (const auto& Pair : SurfaceOverrides)
                if (Asset->GetMaterialIndex(Pair.Key) != INDEX_NONE)
                    Entry.Materials.Add(Pair.Key, Pair.Value);
        }
        Plan.Add(MoveTemp(Entry));
    }

    // Remove obsolete children from slots no longer present
    for (auto* Mesh : Components(Root))
    {
        if (Mesh != Root && !Plan.ContainsByPredicate([&](const FInstall& E) { return Mesh->ComponentHasTag(FName(*(TEXT("ShieldSlot=") + E.Slot))); }))
        {
            if (auto* Owner = Mesh->GetOwner()) Owner->RemoveInstanceComponent(Mesh);
            Mesh->DestroyComponent();
        }
    }

    Root->ComponentTags.RemoveAll([](FName Tag) { return Tag.ToString().StartsWith(TEXT("ShieldSlot=")); });
    Root->ComponentTags.AddUnique(FName(*(TEXT("ShieldSlot=") + Primary)));

    for (const auto& Entry : Plan)
    {
        UStaticMeshComponent* Mesh = Root;
        if (Entry.Slot != Primary)
        {
            const FName SlotTag(*(TEXT("ShieldSlot=") + Entry.Slot));
            Mesh = nullptr;
            for (auto* Child : Components(Root))
            {
                if (Child != Root && Child->ComponentHasTag(SlotTag))
                {
                    Mesh = Child;
                    break;
                }
            }
            if (!Mesh)
            {
                Mesh = NewObject<UStaticMeshComponent>(Root, NAME_None, RF_Transient);
                if (auto* Owner = Mesh->GetOwner()) Owner->AddInstanceComponent(Mesh);
                Mesh->ComponentTags.Add(ShieldPartTag);
                Mesh->ComponentTags.Add(SlotTag);
                Mesh->SetupAttachment(Root);
                Mesh->SetMobility(EComponentMobility::Movable);
                Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                Mesh->SetGenerateOverlapEvents(false);
                Mesh->SetCanEverAffectNavigation(false);
                Mesh->RegisterComponentWithWorld(Root->GetWorld());
            }
            Mesh->SetOnlyOwnerSee(Root->bOnlyOwnerSee);
            Mesh->SetOwnerNoSee(Root->bOwnerNoSee);
            Mesh->SetCastShadow(Root->CastShadow);
            Mesh->bCastDynamicShadow = Root->bCastDynamicShadow;
            Mesh->bReceivesDecals = Root->bReceivesDecals;
            Mesh->bVisibleInRayTracing = Root->bVisibleInRayTracing;
            Mesh->bAffectDistanceFieldLighting = Root->bAffectDistanceFieldLighting;
            Mesh->bAffectDynamicIndirectLighting = Root->bAffectDynamicIndirectLighting;
            Mesh->LDMaxDrawDistance = Root->LDMaxDrawDistance;
            Mesh->SetForcedLodModel(Root->GetForcedLodModel());
            Mesh->SetRelativeTransform(ResolveTransform(Entry.Spec));
            Mesh->SetVisibility(Root->IsVisible());
            Mesh->SetHiddenInGame(Root->bHiddenInGame);
        }

        if (Mesh->GetStaticMesh() != Entry.Asset)
        {
            Mesh->EmptyOverrideMaterials();
            Mesh->SetStaticMesh(Entry.Asset);
        }
        else
        {
            Mesh->EmptyOverrideMaterials();
        }
        for (const auto& Pair : Entry.Materials)
        {
            const int32 MatIdx = Mesh->GetMaterialIndex(Pair.Key);
            if (MatIdx != INDEX_NONE) Mesh->SetMaterial(MatIdx, Pair.Value);
        }
    }

    Root->ComponentTags.RemoveAll([](FName Tag) { return Tag.ToString().StartsWith(ShieldKeyPrefix); });
    Root->ComponentTags.Add(FName(*(ShieldKeyPrefix + VisualKey)));
    return true;
}

FBox ColdSteelModularShield::LocalBounds(UStaticMeshComponent* Root)
{
    FBox Bounds(ForceInit);
    for (auto* M : Components(Root))
    {
        if (M && M->GetStaticMesh())
            Bounds += M->GetStaticMesh()->GetBoundingBox().TransformBy(M == Root ? FTransform::Identity : M->GetRelativeTransform());
    }
    return Bounds;
}

FString ColdSteelModularShield::Appearance(const FColdSteelItem& Item, const FString& Slot, const FString& OptionId)
{
    const auto Root = LoadCatalogForDefinition(Item.Definition, &Item);
    if (!Root) return FString();
    FGunsmithParts Probe;
    Probe.Add(Slot, OptionId);
    const auto Spec = ResolveSlotSpec(Root, Slot, Probe);
    FString Out;
    if (Spec) Spec->TryGetStringField(TEXT("appearance"), Out);
    return Out;
}
