from carry import *
PROJECT=P
write=save
import subprocess
root=ac/'Hand27/GuardStage' if os.environ.get('WARD_RIBBON')=='1' else ac/'GuardStage'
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
        PublicDependencyModuleNames.AddRange(new string[]{"Core","CoreUObject","Engine","MeshDescription","StaticMeshDescription","SkeletalMeshDescription","AnimationCore","ClothingSystemRuntimeCommon","ClothingSystemRuntimeInterface"});
    }
}''')
put(mod/'GuardPoseLibrary.h','''#pragma once
#include "Kismet/BlueprintFunctionLibrary.h"
#include "GuardPoseLibrary.generated.h"
class USkeletalMeshComponent;
class USkeletalMesh;
class UStaticMesh;
class USkeletalMeshLODSettings;
class UAnimSequence;
UCLASS()
class GUARDSTAGE_API UGuardPoseLibrary : public UBlueprintFunctionLibrary {
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable,Category="Studio")
    static void FreeBatch();
    UFUNCTION(BlueprintCallable,Category="Studio")
    static int32 ContactSource(USkeletalMesh* Mesh,const FString& File);
    UFUNCTION(BlueprintCallable,Category="Studio")
    static int32 FitDress(USkeletalMesh* Mesh,const FString& File);
    UFUNCTION(BlueprintCallable,Category="Studio")
    static int32 CarrySkin(USkeletalMesh* Source,USkeletalMesh* Dest,const FString& File);
    UFUNCTION(BlueprintCallable,Category="Studio")
    static void BakeCargo(const TArray<UStaticMesh*>& Models);
    UFUNCTION(BlueprintCallable,Category="Studio")
    static int32 CarryStatic(UStaticMesh* Dest,const FString& File);
    UFUNCTION(BlueprintCallable,Category="Studio")
    static bool Mask(USkeletalMesh* Mesh, const FString& Dest);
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


put(mod/'Carry.cpp',(tools/'Carry.cpp').read_text(encoding='utf-8-sig'))
put(mod/'Contact27.cpp',(tools/'Contact27.cpp').read_text(encoding='utf-8-sig'))
if os.environ.get('WARD_RIBBON')=='1':
    header=mod/'GuardPoseLibrary.h'
    put(header,header.read_text(encoding='utf8').replace('public:', '''public:
    UFUNCTION(BlueprintCallable,Category="Studio")
    static int32 InspectionLOD(USkeletalMeshComponent* Part,int32 Index);
    UFUNCTION(BlueprintCallable,Category="Studio")
    static int32 FitRibbonLevels(USkeletalMesh* Mesh,const FString& File);
    UFUNCTION(BlueprintCallable,Category="Studio")
    static bool ReduceDisplay(UStaticMesh* Mesh,const TArray<float>& Ratios);
'''))
    put(mod/'HandLod.cpp',(tools/'HandLod.cpp').read_text(encoding='utf-8-sig'))
