#include "FPSQACookScope.h"

#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "GameDelegates.h"
#include "HAL/FileManager.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"

namespace FPSQACookScope
{
    // Old presentation table -> seven PWL instances -> their common parent.
    // Never expand this to a directory filter. Garden rain still uses NaturalV2.
    static bool IsOldSky(const FString& Path, FName ClassName)
    {
        if (FPackageName::GetLongPackagePath(Path) != TEXT("/Game/Weather/NaturalV2")) return false;
        const FString Leaf = FPackageName::GetShortName(Path);
        if (ClassName == TEXT("WeatherPresentationAssets")) return Leaf == TEXT("DA_WeatherPresentation");
        if (ClassName == TEXT("Material")) return Leaf == TEXT("M_Atmospheric_M_Cubemap_Sky_Material_c3b1beab");
        if (ClassName != TEXT("MaterialInstanceConstant")) return false;
        static const TCHAR* const Instances[] = {
            TEXT("MI_Atmospheric_MI_HDR_Night_Sky_02430b3e"),
            TEXT("MI_Atmospheric_MI_Overcast_Sky_384be5f3"),
            TEXT("MI_Atmospheric_MI_Sky_Sunrise_fbeff943"),
            TEXT("MI_Atmospheric_MI_Sky_Sunset_02_2aa2527e"),
            TEXT("MI_Atmospheric_MI_Sky_Sunset_9ed988a9"),
            TEXT("MI_Atmospheric_MI_Sky_Sunshine_01951044"),
            TEXT("MI_Atmospheric_MI_Sky_Sunshine_02_499567d3"),
        };
        for (const TCHAR* Instance : Instances) if (Leaf == Instance) return true;
        return false;
    }

    // No wildcard NeverCook. These are upper bounds on what a reviewed SHA-pinned
    // plan can omit. Maps, actors, shared skeletons, physics, effects and audio stay.
    static bool CanReview(const FString& Path, FName ClassName)
    {
        const bool bMesh = ClassName == TEXT("SkeletalMesh") || ClassName == TEXT("StaticMesh");
        if (bMesh)
        {
            static const TCHAR* const Roots[] = {
                TEXT("/Game/Characters/ModularOutfit20260924/"), TEXT("/Game/Characters/BackpackFit20261024/"),
                TEXT("/Game/Weapons/"), TEXT("/Game/Monsters/"), TEXT("/Game/Dungeons/"),
                TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/"), TEXT("/Game/WorldGeneration/"),
                TEXT("/Game/Props/CastingStation20260926/"), TEXT("/Game/Building/")
            };
            for (const TCHAR* Root : Roots) if (Path.StartsWith(Root)) return true;
            return false;
        }
        if (ClassName == TEXT("AnimSequence"))
        {
            return Path.StartsWith(TEXT("/Game/Weapons/G18/X13_20261218/")) ||
                Path.StartsWith(TEXT("/Game/Weapons/Saiga12K/AKM_R1/")) ||
                Path == TEXT("/Game/Monsters/SpiralPillarM14/Animations/A_M14_TrunkSlam_v13");
        }
        if (ClassName == TEXT("Material"))
        {
            // The installed native/ridge/broadblade guards all use GaleFeather.
            // Only the two superseded GaleWing parents have retired input textures.
            return Path == TEXT("/Game/Weapons/HighlandClaymore20260922/GaleWing20261107/Materials/M_GaleWing_Broadblade_Steel") ||
                Path == TEXT("/Game/Weapons/HighlandClaymore20260922/GaleWing20261107/Materials/M_GaleWing_Broadblade_Polish");
        }
        return ClassName == TEXT("M14SoftBodyData") &&
            (Path == TEXT("/Game/Monsters/SpiralPillarM14/DA_M14_XPBDCorpse_v17") ||
             Path == TEXT("/Game/Monsters/SpiralPillarM14/DA_M14_XPBDCorpse_v18"));
    }

    // Keep the runtime map contract separate from the mesh exclusion plan.
    // Resolve the actual on-disk worlds again while the cooker owns the registry.
    static void CollectMapInputs(IAssetRegistry& Registry, const TSet<FName>& Maps,
        TSet<FName>& Pins, const FString& Ticket, const FString& Folder)
    {
        if (Maps.IsEmpty())
        {
            UE_LOG(LogTemp, Error, TEXT("QA runtime map manifest is empty: %s"), *Ticket);
            return;
        }
        TSet<FName> Required;
        TArray<FString> Receipt;
        for (const FName Map : Maps)
        {
            TArray<FAssetData> Assets;
            Registry.GetAssetsByPackageName(Map, Assets, true);
            if (!Pins.Contains(Map) || !Assets.ContainsByPredicate([](const FAssetData& Asset)
                { return Asset.AssetClassPath.GetAssetName() == TEXT("World"); }))
            {
                UE_LOG(LogTemp, Error, TEXT("Missing QA world or pin: %s"), *Map.ToString());
                continue;
            }
            Receipt.Add(TEXT("@") + Map.ToString());
            TArray<FName> Children;
            Registry.GetDependencies(Map, Children, UE::AssetRegistry::EDependencyCategory::Package,
                UE::AssetRegistry::EDependencyQuery::Game);
            for (const FName Child : Children)
            {
                if (Maps.Contains(Child) || !Child.ToString().StartsWith(TEXT("/Game/"))) continue;
                Assets.Reset();
                Registry.GetAssetsByPackageName(Child, Assets, true);
                if (Assets.ContainsByPredicate([](const FAssetData& Asset)
                    { return Asset.AssetClassPath.GetAssetName() == TEXT("World"); }))
                {
                    UE_LOG(LogTemp, Error, TEXT("Undeclared QA sublevel %s referenced by %s"),
                        *Child.ToString(), *Map.ToString());
                }
            }
            // Direct game dependencies only. WP actors and editor-only data are
            // transformed during cook and must not be required as loose packages.
            Children.Reset();
            Registry.GetDependencies(Map, Children, UE::AssetRegistry::EDependencyCategory::Package,
                UE::AssetRegistry::EDependencyQuery::Hard | UE::AssetRegistry::EDependencyQuery::Game);
            for (const FName Child : Children)
            {
                const FString Name = Child.ToString();
                if (!Name.StartsWith(TEXT("/Game/")) || Name.Contains(TEXT("/__ExternalActors__/")) ||
                    Name.Contains(TEXT("/__ExternalObjects__/")) || Maps.Contains(Child)) continue;
                Assets.Reset();
                Registry.GetAssetsByPackageName(Child, Assets, true);
                if (Assets.ContainsByPredicate([](const FAssetData& Asset)
                    {
                        const FName Type = Asset.AssetClassPath.GetAssetName();
                        return Type == TEXT("StaticMesh") || Type == TEXT("SkeletalMesh") ||
                            Type == TEXT("Material") || Type == TEXT("MaterialInstanceConstant") ||
                            Type == TEXT("NiagaraSystem") || Type == TEXT("TextureLightProfile") ||
                            Type == TEXT("Blueprint");
                    })) Required.Add(Child);
            }
        }
        for (const FName Child : Required)
        {
            Pins.Add(Child);
            Receipt.Add(TEXT("+") + Child.ToString());
        }
        Receipt.Sort();
        Receipt.Insert(TEXT("# ") + Ticket, 0);
        if (!FFileHelper::SaveStringArrayToFile(Receipt, *(Folder / TEXT("map-inputs.txt")),
            FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
            UE_LOG(LogTemp, Error, TEXT("Failed to record QA map dependencies for %s"), *Ticket);
    }

    static void Apply(TConstArrayView<const ITargetPlatform*>, TArray<FName>& Cook, TArray<FName>& NeverCook)
    {
        // One immutable per-run plan. A missing plan must never turn off normal content.
        FString Ticket;
        FGuid Id;
        if (!FParse::Value(FCommandLine::Get(), TEXT("FPSQAScope="), Ticket)
            || !FGuid::ParseExact(Ticket, EGuidFormats::Digits, Id)) return;
        const FString Folder = FPaths::ProjectSavedDir() / TEXT("BuildPackage") / TEXT("Scope") / Ticket;
        TArray<FString> Lines;
        if (!FFileHelper::LoadFileToStringArray(Lines, *(Folder / TEXT("plan.txt"))))
        {
            UE_LOG(LogTemp, Error, TEXT("QA scope input unavailable: %s"), *Ticket);
            return;
        }
        IAssetRegistry& Registry = FModuleManager::LoadModuleChecked<FAssetRegistryModule>("AssetRegistry").Get();
        Registry.WaitForCompletion();
        TSet<FName> Forced(Cook);
        TSet<FName> Denied(NeverCook);
        TSet<FName> Pins;
        TSet<FName> Maps;
        TSet<FName> Omit;
        TArray<FString> Applied;
        for (const FString& Line : Lines)
        {
            if (Line.StartsWith(TEXT("+/Game/"))) Pins.Add(FName(*Line.Mid(1)));
            if (Line.StartsWith(TEXT("@/Game/"))) Maps.Add(FName(*Line.Mid(1)));
        }
        CollectMapInputs(Registry, Maps, Pins, Ticket, Folder);
        for (FName Name : Pins)
        {
            if (Denied.Contains(Name))
            {
                UE_LOG(LogTemp, Error, TEXT("QA scope pin is already excluded: %s"), *Name.ToString());
                continue;
            }
            if (!Forced.Contains(Name)) Cook.Add(Name);
        }
        for (const FString& Line : Lines)
        {
            FString Size, Package;
            if (!Line.StartsWith(TEXT("-")) || !Line.Mid(1).Split(TEXT("\t"), &Size, &Package)) continue;
            if (!Package.StartsWith(TEXT("/Game/")) || !FPackageName::IsValidLongPackageName(Package)) continue;
            const FName Name(*Package);
            if (Pins.Contains(Name) || Denied.Contains(Name) || Registry.IsLoadingAssets()) continue;
            const FString Filename = FPaths::ProjectContentDir() / (Package.Mid(6) + TEXT(".uasset"));
            if (IFileManager::Get().FileSize(*Filename) != FCString::Atoi64(*Size)) continue;
            TArray<FAssetData> Assets;
            Registry.GetAssetsByPackageName(Name, Assets, true);
            if (Assets.Num() != 1) continue;
            const FName ClassName = Assets[0].AssetClassPath.GetAssetName();
            const bool bOldSky = IsOldSky(Package, ClassName);
            if (!bOldSky && !CanReview(Package, ClassName)) continue;
            // Include the reverse edges as they exist at cook time. New maps, soft links
            // and bundle management references win over the offline candidate list.
            TArray<FName> Referencers;
            Registry.GetReferencers(Name, Referencers, UE::AssetRegistry::EDependencyCategory::All);
            // Only M14's preview meshes and the retired sky chain have private owners.
            // A referencer can be ignored only AFTER it has passed every gate itself.
            // Unresolved order, cycles or another reference always retain the target.
            if (!Referencers.IsEmpty() &&
                ((!bOldSky && !Package.StartsWith(TEXT("/Game/Monsters/SpiralPillarM14/SK_M14_"))) ||
                 Referencers.ContainsByPredicate([&Omit, bOldSky](FName Ref)
                 {
                     return !Omit.Contains(Ref) ||
                         (bOldSky && !Ref.ToString().StartsWith(TEXT("/Game/Weather/NaturalV2/")));
                 }))) continue;
            Omit.Add(Name);
            NeverCook.Add(Name);
            Applied.Add(Package);
        }
        Cook.RemoveAll([&Omit](FName Package) { return Omit.Contains(Package); });
        Applied.Sort();
        Applied.Insert(TEXT("# ") + Ticket, 0);
        if (!FFileHelper::SaveStringArrayToFile(Applied, *(Folder / TEXT("applied.txt")),
            FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
        {
            UE_LOG(LogTemp, Error, TEXT("Cannot record QA scope: %s"), *Ticket);
        }
        UE_LOG(LogTemp, Display, TEXT("FPSQA_SCOPE %s pins=%d omitted=%d"), *Ticket, Pins.Num(), Omit.Num());
    }

    FDelegateHandle Install()
    {
        // Cooker state isn't guaranteed to be set when the primary module starts.
        // Only CookByTheBook broadcasts this delegate.
        if (FParse::Param(FCommandLine::Get(), TEXT("FPSQAReviewScope")))
            return FGameDelegates::Get().GetModifyCookDelegate().AddStatic(&Apply);
        return {};
    }

    void Remove(FDelegateHandle Handle)
    {
        if (Handle.IsValid()) FGameDelegates::Get().GetModifyCookDelegate().Remove(Handle);
    }
}
#endif
