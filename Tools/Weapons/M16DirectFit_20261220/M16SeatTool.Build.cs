using UnrealBuildTool;

public class M16SeatTool : ModuleRules
{
    public M16SeatTool(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new string[] {
            "Core", "CoreUObject", "Engine", "UnrealEd", "AnimationCore",
            "MeshDescription", "StaticMeshDescription", "SkeletalMeshDescription"
        });
    }
}
