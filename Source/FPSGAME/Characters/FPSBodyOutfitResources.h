#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"
#include "Misc/PackageName.h"
#include "UObject/SoftObjectPath.h"
#if WITH_EDITOR
#include "Engine/SkeletalMesh.h"
#endif

namespace FPSBodyOutfitResources
{
// Select the same authored rig as ConfigurationForHead, even during the first
// inventory refresh when the new character mesh may still be streaming.
inline TSharedPtr<FJsonObject> PreloadRig(const TSharedPtr<FJsonObject>& Root,FName Head)
{
    const TSharedPtr<FJsonObject>* Variants=nullptr;
    if(!Root||Head.IsNone()||!Root->TryGetObjectField(TEXT("body_variants"),Variants))return Root;
    const FString Id=Head.ToString();
    for(const auto& Pair:(*Variants)->Values)
    {
        const TSharedPtr<FJsonObject>* Rig=nullptr;
        const TSharedPtr<FJsonObject>* Heads=nullptr;
        bool Ready=false;
        if(Pair.Value->TryGetObject(Rig)&&(*Rig)->TryGetBoolField(TEXT("ready"),Ready)&&Ready
           &&(*Rig)->HasTypedField<EJson::Object>(TEXT("clips"))
           &&(*Rig)->TryGetObjectField(TEXT("heads"),Heads)&&(*Heads)->HasField(Id))
            return *Rig;
    }
    return Root;
}
#if WITH_EDITOR
// Uncooked meshes can be loaded UObjects while their skinning buffers are still building.
template <typename PathRange>
bool HasCompilingMesh(const PathRange& Paths)
{
    for(const FSoftObjectPath& Path:Paths)
        if(const auto* Mesh=Cast<USkeletalMesh>(Path.ResolveObject());Mesh&&Mesh->IsCompiling())return true;
    return false;
}
#endif
inline FName FittedShirt(const TSharedPtr<FJsonObject>& Recipe,FName Requested)
{
    if(!Recipe||Requested.IsNone())return NAME_None;
    const TSharedPtr<FJsonObject>* Variants=nullptr;FString Path;
    return Recipe->TryGetObjectField(TEXT("world_mesh_by_shirt"),Variants)
        &&(*Variants)->TryGetStringField(Requested.ToString(),Path)&&!Path.IsEmpty()?Requested:NAME_None;
}
inline FString StringForShirt(const TSharedPtr<FJsonObject>& Recipe,const TCHAR* Field,FName Shirt)
{
    FString Path;if(!Recipe)return Path;Recipe->TryGetStringField(Field,Path);
    const TSharedPtr<FJsonObject>* Variants=nullptr;
    if(!Shirt.IsNone()&&Recipe->TryGetObjectField(FString(Field)+TEXT("_by_shirt"),Variants))
        (*Variants)->TryGetStringField(Shirt.ToString(),Path);
    return Path;
}
// A selected legacy recipe can contain shirt-dependent backpack variants and
// both material override maps. Read its paths without loading the whole catalog.
inline void Gather(const TSharedPtr<FJsonValue>& Value, TSet<FSoftObjectPath>& Out)
{
    if (!Value) return;
    if (Value->Type == EJson::String)
    {
        const FString Path = Value->AsString();
        if (Path.StartsWith(TEXT("/Game/")) || Path.StartsWith(TEXT("/Engine/")))
            Out.Add(FSoftObjectPath(Path.Contains(TEXT(".")) ? Path : Path + TEXT(".") + FPackageName::GetShortName(Path)));
    }
    else if (Value->Type == EJson::Object)
        for (const auto& Pair : Value->AsObject()->Values) Gather(Pair.Value, Out);
    else if (Value->Type == EJson::Array)
        for (const auto& Element : Value->AsArray()) Gather(Element, Out);
}
inline void GatherSelected(const TSharedPtr<FJsonValue>& Value,FName Shirt,TSet<FSoftObjectPath>& Out,bool bRecipeRoot=false)
{
    if(!Value)return;
    if(Value->Type!=EJson::Object){Gather(Value,Out);return;}
    const auto Object=Value->AsObject();
    const bool bWornMesh=bRecipeRoot&&!StringForShirt(Object,TEXT("world_mesh"),Shirt).IsEmpty();
    for(const auto& Pair:Object->Values)
    {
        const FString Key(*Pair.Key);
        if(Key.EndsWith(TEXT("_by_shirt")))continue;
        // The icon studio streams its own source. The legacy static attachment
        // is needed only for recipes without a skeletal world presentation.
        if(bRecipeRoot&&(Key==TEXT("inventory_static_mesh")||(bWornMesh&&Key==TEXT("world_static_mesh"))))continue;
        auto Selected=Pair.Value;const TSharedPtr<FJsonObject>* Variants=nullptr;
        if(!Shirt.IsNone()&&Object->TryGetObjectField(Key+TEXT("_by_shirt"),Variants))
            if(auto Variant=(*Variants)->TryGetField(Shirt.ToString()))Selected=Variant;
        GatherSelected(Selected,Shirt,Out);
    }
}
inline void GatherOutfit(const TSharedPtr<FJsonValue>& Recipe,FName Requested,TSet<FSoftObjectPath>& Out)
{
    const FName Shirt=Recipe&&Recipe->Type==EJson::Object?FittedShirt(Recipe->AsObject(),Requested):NAME_None;
    GatherSelected(Recipe,Shirt,Out,true);
}
}
