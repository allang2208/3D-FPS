#include "ColdSteelPickup.h"
#include "../Production/ProductionToolAppearance.h"
#include "../Weapons/ModularSwordVisual.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/StaticMesh.h"

bool AColdSteelPickup::BuildProductionTool(const FColdSteelItem& Item)
{
    if (ColdSteelInventory::Text(Item,TEXT("category"))!=TEXT("tool")) return false;
    const float Scale=ColdSteelInventory::Number(Item,TEXT("tool_scale"),.65);
    const FString Id=Item.InstanceId;
    const FColdSteelItem Snapshot=Item;
    if (ColdSteelModularSword::Supports(Item))
    {
        auto ApplyModular=[this,Scale,Snapshot]()
        {
            Mesh->SetRelativeScale3D(FVector(Scale));
            if (!ColdSteelModularSword::Apply(Mesh,Snapshot)) return false;
            ProductionToolAppearance::ApplyLevel(Mesh,Snapshot);
            const FBox Bounds=ColdSteelModularSword::LocalBounds(Mesh);
            Mesh->SetRelativeLocation(-Bounds.GetCenter()*Scale);
            Body->SetBoxExtent((Bounds.GetExtent()*Scale).ComponentMax(FVector(2)));
            Body->SetMassOverrideInKg(NAME_None,1.5f);
            return true;
        };
        TArray<FSoftObjectPath> Paths;
        ColdSteelModularSword::GatherVisualResources(Item,Paths);
        bool bAllResident=!Paths.IsEmpty();
        for (const auto& P:Paths) if (!P.ResolveObject()) { bAllResident=false; break; }
        if (bAllResident && ApplyModular()) { ProductionToolLoad.Reset(); return true; }
        ColdSteelModularSword::Clear(Mesh);
        Mesh->SetStaticMesh(nullptr);
        ProductionToolLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths,
            FStreamableDelegate::CreateWeakLambda(this,[this,Id,ApplyModular]()
            {
                if (Id!=ItemId) return;
                ApplyModular();
            }));
        return true;
    }
    ColdSteelModularSword::Clear(Mesh);
    const FSoftObjectPath Path(ColdSteelInventory::Text(Item,TEXT("tool_mesh")));
    auto ApplyLoadedMesh=[this,Scale,Snapshot](UStaticMesh* Asset)
    {
        if (!Asset) return;
        const auto Bounds=Asset->GetBounds();
        Mesh->SetStaticMesh(Asset); Mesh->SetRelativeScale3D(FVector(Scale));
        ProductionToolAppearance::ApplyLevel(Mesh,Snapshot);
        Mesh->SetRelativeLocation(-Bounds.Origin*Scale);
        Body->SetBoxExtent((Bounds.BoxExtent*Scale).ComponentMax(FVector(2)));
        Body->SetMassOverrideInKg(NAME_None,1.5f);
    };
    // 已常驻内存的工具网格直接同步装配并应用强化材质，避免强化刷新时祭坛模型闪隐一帧与轮廓粒子竞态。
    if (auto* Loaded=Cast<UStaticMesh>(Path.ResolveObject()))
    {
        ProductionToolLoad.Reset();
        ApplyLoadedMesh(Loaded);
        return true;
    }
    Mesh->SetStaticMesh(nullptr);
    ProductionToolLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(Path,
        FStreamableDelegate::CreateWeakLambda(this,[this,Path,Id,ApplyLoadedMesh]()
        {
            if (Id!=ItemId) return;
            ApplyLoadedMesh(Cast<UStaticMesh>(Path.ResolveObject()));
        }));
    return true;
}
