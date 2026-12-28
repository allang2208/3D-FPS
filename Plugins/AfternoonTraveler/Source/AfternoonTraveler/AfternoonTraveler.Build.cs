using UnrealBuildTool;

public class AfternoonTraveler : ModuleRules
{
    public AfternoonTraveler(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "AnimGraphRuntime", "ProceduralMeshComponent", "Niagara" });
        RuntimeDependencies.Add("$(PluginDir)/Resources/TideR3.bin", StagedFileType.UFS);
        if (Target.bBuildEditor)
        {
            PrivateDependencyModuleNames.AddRange(new[] { "RenderCore", "RHI", "ImageWrapper" });
        }
    }
}
