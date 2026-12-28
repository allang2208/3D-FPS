using UnrealBuildTool;

public class FPSGameStreaming : ModuleRules
{
    public FPSGameStreaming(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject" });
    }
}
