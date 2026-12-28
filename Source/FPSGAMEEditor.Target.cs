using UnrealBuildTool;
using System.Collections.Generic;

public class FPSGAMEEditorTarget : TargetRules
{
    public FPSGAMEEditorTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V7;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        ExtraModuleNames.Add("FPSGAME");
        if (Target.Platform == UnrealTargetPlatform.Win64)
        {
            ExtraModuleNames.Add("FPSGameStreaming");
        }
    }
}
