using System.IO;
using System.Linq;
using System;
using UnrealBuildTool;

public class FPSGAME : ModuleRules
{
    public FPSGAME(ReadOnlyTargetRules Target) : base(Target)
    {
        if (Target.Type == TargetType.Game && Target.ProjectDefinitions.Contains("FPS_QA_BUILD=1"))
        {
            AdditionalPropertiesForReceipt.Add("FPSGAMEFriendQA", "1");
        }
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        if (Target.Type == TargetType.Editor && Target.Platform == UnrealTargetPlatform.Win64)
        {
            // Keep the engine's adaptive working set and shared PCH. Limit recompilation
            // of unrelated sources when one of the remaining unity groups changes.
            if (Target.bUseUnityBuild && Target.bUseAdaptiveUnityBuild)
                NumIncludedBytesPerUnityCPPOverride = Math.Min(Target.NumIncludedBytesPerUnityCPP, 256 * 1024);
            if (Target.bUsePCHFiles)
                MinFilesUsingPrecompiledHeaderOverride = 1;
            string stamp = Path.Combine(ModuleDirectory, "../../Intermediate/BuildEditorV2/Graph.stamp");
            if (File.Exists(stamp))
                ExternalDependencies.Add(Path.GetFullPath(stamp));
        }
        PublicDependencyModuleNames.AddRange(new[]
        {
            "Core",
            "CoreUObject",
            "Engine",
            "AnimGraphRuntime",
            "InputCore",
            "Niagara",
            "UMG",
            "Slate",
            "SlateCore",
            "CommonUI",
            "EnhancedInput",
            "GameplayTags",
            "AIModule",
            "NavigationSystem",
            "AdaptivePathfindingSystem",
            "GameplayTasks",
            "ImageWrapper"
            ,"Json"
            // Public headers expose RenderCore types: FacilityHallSpawnSubsystem.h and
            // GameResourcePreparation.h use FRenderCommandFence; TemperateVegetationRenderAudit.h
            // includes RenderingThread.h. Keep this dependency public for their consumers.
            ,"RenderCore"
        });
        RuntimeDependencies.Add("$(ProjectDir)/Content/ColdSteelData/...", StagedFileType.UFS);
        RuntimeDependencies.Add("$(ProjectDir)/Content/UI/GunsmithWorkbench/Fonts/...", StagedFileType.UFS);
        PrivateDependencyModuleNames.Add("AudioMixer");
        PrivateDependencyModuleNames.Add("AutoFootstep");
        PrivateDependencyModuleNames.Add("MoviePlayer");
        PrivateDependencyModuleNames.Add("ImageCore"); // Bounded expedition thumbnails decoded off the game thread.
        RuntimeDependencies.Add("$(ProjectDir)/Content/UI/TransitLoading/...", StagedFileType.UFS);
        RuntimeDependencies.Add("$(ProjectDir)/Content/UI/MainMenu/...", StagedFileType.UFS);
        PrivateDependencyModuleNames.Add("Sockets");
        PrivateDependencyModuleNames.Add("NetCore"); // Packed body-motion vectors link UE::Net quantization helpers.
        PrivateDependencyModuleNames.Add("PhysicsCore");
        PrivateDependencyModuleNames.Add("Chaos");
        PrivateDependencyModuleNames.Add("ChaosCore"); // TAABB methods used by dungeon geometry are exported by ChaosCore in UE 5.8.
        PrivateDependencyModuleNames.Add("FPSBlast");
        PrivateDependencyModuleNames.Add("AnimationCore");
        PrivateDependencyModuleNames.Add("HairStrandsCore");
        PrivateDependencyModuleNames.Add("AnimationWarpingRuntime");
        PrivateDependencyModuleNames.Add("RHI");
        if (Target.Platform == UnrealTargetPlatform.Win64)
        {
            PrivateDependencyModuleNames.Add("D3D12RHI"); // Public native-resource identity API for opt-in F6 capture.
            PublicSystemLibraries.Add("advapi32.lib"); // ETW controller/provider; no external recorder process.
        }
        PrivateDependencyModuleNames.AddRange(new[] { "ClothingSystemRuntimeCommon", "ClothingSystemRuntimeInterface" });
        PrivateDependencyModuleNames.AddRange(new[] { "PCG", "GeometryCore", "GeometryFramework" });
        if (Target.bBuildEditor) PrivateDependencyModuleNames.Add("NiagaraEditor");
        if (Target.bBuildEditor) PrivateDependencyModuleNames.Add("DirectoryWatcher"); // Live loose notebook pages.
        if (Target.bBuildEditor) PrivateDependencyModuleNames.Add("SlateRHIRenderer"); // Offscreen ammo-wheel diagnosis.
        if (Target.bBuildEditor) PrivateDependencyModuleNames.AddRange(new[] { "UnrealEd", "EditorScriptingUtilities", "AssetRegistry", "Projects" });
        PrivateDependencyModuleNames.AddRange(new[] { "MeshDescription", "StaticMeshDescription" });
        if (Target.bBuildEditor) PrivateDependencyModuleNames.Add("SkeletalMeshDescription");
        if (Target.bBuildEditor) PrivateDependencyModuleNames.AddRange(new[]
        {
            "ClothingSystemEditor", "ClothingSystemEditorInterface"
        });
        PrivateDependencyModuleNames.Add("ChaosCloth");
    }
}
