from base import *
PROJECT=P
write=save
import subprocess
root=batch/'GuardStage'
mod=root/'Source/GuardStage'
def put(f,s):
    f.parent.mkdir(exist_ok=True,parents=True)
    f.write_text(s,encoding='utf8')
write(root/'GuardStage.uproject',dict(FileVersion=3,EngineAssociation="5.8",Modules=[dict(Name='GuardStage',Type='Editor',LoadingPhase='Default')],Plugins=[dict(Name=k,Enabled=True)for k in ('PythonScriptPlugin','EditorScriptingUtilities','GeometryScripting')]))
put(root/'Source/GuardStageEditor.Target.cs','''using UnrealBuildTool;
public class GuardStageEditorTarget : TargetRules {
    public GuardStageEditorTarget(TargetInfo t):base(t) {
        Type=TargetType.Editor;
        DefaultBuildSettings=BuildSettingsVersion.V7;
        IncludeOrderVersion=EngineIncludeOrderVersion.Latest;
        ExtraModuleNames.Add("GuardStage");
    }
}''')
put(mod/'GuardStage.Build.cs','''using UnrealBuildTool;
public class GuardStage : ModuleRules {
    public GuardStage(ReadOnlyTargetRules t):base(t){
        PCHUsage=PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new string[]{"Core","CoreUObject","Engine","MeshDescription","StaticMeshDescription","SkeletalMeshDescription","AnimationCore"});
    }
}''')
put(mod/'GuardPoseLibrary.h','''#pragma once
#include "Kismet/BlueprintFunctionLibrary.h"
#include "GuardPoseLibrary.generated.h"
class USkeletalMeshComponent;
class USkeletalMesh;
class USkeletalMeshLODSettings;
class UAnimSequence;
UCLASS()
class GUARDSTAGE_API UGuardPoseLibrary : public UBlueprintFunctionLibrary {
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable,Category="Studio")
    static void FreeBatch();
    UFUNCTION(BlueprintCallable,Category="Studio")
    static int32 RepairDistanceFans(USkeletalMesh* Gear, USkeletalMesh* Source);
    UFUNCTION(BlueprintCallable,Category="Studio")
    static int32 CopyAuthoredLevels(USkeletalMesh* Gear,USkeletalMesh* From);
    UFUNCTION(BlueprintCallable,Category="Studio")
    static int32 ReinforceSleeve(USkeletalMesh* Gear, FName MaterialName, bool LeftArm, bool RightArm);
    UFUNCTION(BlueprintCallable,Category="Studio")
    static int32 NormalFrame(USkeletalMesh* Gear,int32 Level);
    UFUNCTION(BlueprintCallable,Category="Studio")
    static int32 ClothSections(USkeletalMesh* Gear);
    UFUNCTION(BlueprintCallable,Category="Studio")
    static int32 TailorRobe(USkeletalMesh* Gear,bool Blue,bool Kaitlin);
    UFUNCTION(BlueprintCallable,Category="Studio")
    static int32 TailorDistance(USkeletalMesh* Gear, bool Gloves, float Rise, float WaistZ);
    UFUNCTION(BlueprintCallable,Category="Studio")
    static int32 CleanSurface(UObject* Obj, int32 Lod, const FString& Patch, USkeletalMeshLODSettings* Policy);
    UFUNCTION(BlueprintCallable,Category="Studio")
    static bool DumpWear(UObject* Obj, const FString& Out);
    UFUNCTION(BlueprintCallable,Category="Studio")
    static void Freeze(USkeletalMeshComponent* Mesh,UAnimSequence* Clip,float Seconds);
};
''')
put(mod/'GuardPoseLibrary.cpp','''#include "GuardPoseLibrary.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Modules/ModuleManager.h"
IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl,GuardStage,"GuardStage");
void UGuardPoseLibrary::Freeze(USkeletalMeshComponent* Mesh,UAnimSequence* Clip,float Seconds)
{
    if(!Mesh || !Clip) return;
    ++GFrameCounter;
    Mesh->SetAnimationMode(EAnimationMode::AnimationSingleNode);
    Mesh->SetAnimation(Clip);
    Mesh->SetPosition(Seconds,false);
    Mesh->SetPlayRate(0.f);
    Mesh->TickAnimation(0.f,false);
    Mesh->RefreshBoneTransforms();
    Mesh->UpdateComponentToWorld();
    Mesh->UpdateChildTransforms();
    Mesh->MarkRenderDynamicDataDirty();
}
''')
ini=(PROJECT/'Config/DefaultEngine.ini').read_text(encoding='utf-8-sig').split('[/Script/Engine.RendererSettings]')[1].split('[DerivedDataCacheStores]')[0]
put(root/'Config/DefaultEngine.ini','''[/Script/EngineSettings.GameMapsSettings]
EditorStartupMap=/Engine/Maps/Entry
GameDefaultMap=/Engine/Maps/Entry
[/Script/Engine.RendererSettings]'''+ini+'''
[/Script/WindowsTargetPlatform.WindowsTargetSettings]
DefaultGraphicsRHI=DefaultGraphicsRHI_DX12
+D3D12TargetedShaderFormats=PCD3D_SM6
''')


put(mod/'Readback.cpp',(here/'Readback.cpp').read_text(encoding='utf-8-sig'))


put(mod/'Repair.cpp',(here/'Repair.cpp').read_text(encoding='utf-8-sig'))
