#include "RainAssetEditor.h"
#include "Engine/World.h"
#include "FXSystem.h"
#include "NiagaraSystem.h"
#include "SceneInterface.h"
#if WITH_EDITOR
#include "NiagaraExternalSystemEditorUtilities.h"
#include "NiagaraDataInterfaceSpline.h"
#include "NiagaraEmitter.h"
#include "NiagaraScript.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "NiagaraEmitterEditorData.h"
#include "NiagaraNodeFunctionCall.h"
#include "ViewModels/NiagaraSystemViewModel.h"
#include "ViewModels/NiagaraEmitterHandleViewModel.h"
#include "ViewModels/Stack/NiagaraStackViewModel.h"
#include "ViewModels/Stack/NiagaraStackEntry.h"
#include "ViewModels/Stack/NiagaraStackModuleItem.h"
#include "ViewModels/Stack/NiagaraStackFunctionInput.h"
#include "UObject/StructOnScope.h"
#include "Serialization/JsonSerializer.h"
#include "UObject/UObjectHash.h"
#endif
bool URainAssetEditor::BindSplineUserObject(UNiagaraSystem* System,FName ParameterName)
{
#if WITH_EDITOR
    if(!System||ParameterName.IsNone())return false;
    System->Modify();
    System->GetExposedParameters().AddParameter(FNiagaraVariable(FNiagaraTypeDefinition::GetUObjectDef(),ParameterName));
    // Build the instance parameter layout before setting the compiled spline
    // defaults. Compilation can replace these interfaces, so binding is last.
    System->RequestCompile(true);
    System->WaitForCompilationComplete(true,false);
    if(!System->IsValid())return false;
    TArray<UObject*> Objects;GetObjectsWithOuter(System,Objects,true);
    int32 Count=0;
    for(UObject* Object:Objects)
        if(auto* Spline=Cast<UNiagaraDataInterfaceSpline>(Object))
        {
            Spline->Modify();
            Spline->SourceMode=ENDISpline_SourceMode::ParameterBindingOnly;
            Spline->SplineUserParameter.Parameter=FNiagaraVariable(FNiagaraTypeDefinition::GetUObjectDef(),ParameterName);
            ++Count;
        }
    System->OnCompiledDataInterfaceChanged();System->MarkPackageDirty();
    UE_LOG(LogTemp,Display,TEXT("Spline asset binding %s parameter=%s interfaces=%d"),*System->GetPathName(),*ParameterName.ToString(),Count);
    return Count>0;
#else
    return false;
#endif
}
bool URainAssetEditor::SetInput(UNiagaraSystem* System,const FString& Emitter,const FString& Script,const FString& Module,const FString& Input,const FString& Type,const FString& Value)
{
#if WITH_EDITOR
    if(!System)return false;
    UScriptStruct* Struct=LoadObject<UScriptStruct>(nullptr,*Type);
    if(!Struct)return false;
    FNiagaraExt_StackInputValue Data;
    Data.InitializeAs(Struct);
    if(!Struct->ImportText(*Value,Data.GetMutableMemory(),nullptr,PPF_None,GWarn,Struct->GetName()))return false;
    FNiagaraExt_StackItemReference Ref;
    Ref.System=System;Ref.EmitterName=*Emitter;Ref.ScriptName=*Script;Ref.ModuleName=*Module;
    TArray<FString> InputPath;Input.ParseIntoArray(InputPath,TEXT("|"),false);
    for(const FString& Part:InputPath)Ref.InputNameStack.Add(*Part);
    FNiagaraExternalEditContext Context(Ref);
    UNiagaraExternalEditUtilities::SetStackInputData(Ref,Data,Context);
    FNiagaraExt_StackInputValue Actual;
    UNiagaraExternalEditUtilities::GetStackInputData(Ref,Actual,Context);
    for(const auto& Error:Context.Errors)UE_LOG(LogTemp,Error,TEXT("RainAsset: %s"),*Error.ToString());
    return Context.Errors.IsEmpty()&&Actual.GetScriptStruct()==Struct&&Struct->CompareScriptStruct(Data.GetMemory(),Actual.GetMemory(),PPF_None);
#else
    return false;
#endif
}
FString URainAssetEditor::ReadInput(UNiagaraSystem* System,const FString& Emitter,const FString& Script,const FString& Module,const FString& Input)
{
#if WITH_EDITOR
    FNiagaraExt_StackItemReference Ref;
    Ref.System=System;Ref.EmitterName=*Emitter;Ref.ScriptName=*Script;Ref.ModuleName=*Module;
    TArray<FString> InputPath;Input.ParseIntoArray(InputPath,TEXT("|"),false);
    for(const FString& Part:InputPath)Ref.InputNameStack.Add(*Part);
    FNiagaraExternalEditContext Context(Ref);
    FNiagaraExt_StackInputValue Actual;
    UNiagaraExternalEditUtilities::GetStackInputData(Ref,Actual,Context);
    FString Result;
    if(Actual.IsValid())Actual.GetScriptStruct()->ExportText(Result,Actual.GetMemory(),nullptr,nullptr,PPF_None,nullptr);
    return Result;
#else
    return FString();
#endif
}
bool URainAssetEditor::CompileRain(UNiagaraSystem* System,bool bForce)
{
#if WITH_EDITOR
    if(!System)return false;
    const bool bDeferredBefore=System->NeedsRequestCompile();
    const bool bPendingBefore=System->HasOutstandingCompilationRequests(true);
    System->RequestCompile(bForce);
    System->WaitForCompilationComplete(true,false);
    const bool bComplete=System->IsValid()&&!System->HasOutstandingCompilationRequests(true);
    // Opt-in for QA asset repair only. A valid compiled system can still fail
    // the runtime readiness check if its two scripts disagree on attributes.
    if (FParse::Param(FCommandLine::Get(), TEXT("FPSQAValidateNiagara")))
    {
        const UNiagaraScript* Spawn = System->GetSystemSpawnScript();
        const UNiagaraScript* Update = System->GetSystemUpdateScript();
        const bool bSameAttributes = Spawn && Update &&
            Spawn->GetVMExecutableData().Attributes == Update->GetVMExecutableData().Attributes;
        const bool bReady = bComplete && System->IsReadyToRun();
        UE_LOG(LogTemp, Display, TEXT("FPSQA_NIAGARA %s attributes=%d ready=%d"),
            *System->GetPathName(), bSameAttributes, bReady);
        if (!bReady || !bSameAttributes) return false;
    }
    UE_LOG(LogTemp,Display,TEXT("RainAsset compile %s valid=%d deferred_before=%d pending_before=%d pending_after=%d"),
        *System->GetPathName(),System->IsValid(),bDeferredBefore,bPendingBefore,System->HasOutstandingCompilationRequests(true));
    return bComplete;
#else
    return false;
#endif
}
bool URainAssetEditor::ConfigureFluidInputs(UNiagaraSystem* System,const FString& ChangesJson)
{
#if WITH_EDITOR
    if(!System)return false;
    TArray<TSharedPtr<FJsonValue>> Changes;
    if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(ChangesJson),Changes))return false;
    System->Modify();
    for(const FNiagaraEmitterHandle& Handle:System->GetEmitterHandles())
        if(auto* Data=Handle.GetInstance().GetEmitterData())
            if(auto* Editor=Cast<UNiagaraEmitterEditorData>(Data->GetEditorData()))
                Editor->SetShowSummaryView(false);
    TSharedRef<FNiagaraSystemViewModel> VM=MakeShared<FNiagaraSystemViewModel>();
    FNiagaraSystemViewModelOptions Options;
    Options.bCanModifyEmittersFromTimeline=false;Options.bCompileForEdit=false;
    Options.bCanSimulate=false;Options.bCanAutoCompile=false;
    Options.bIsForDataProcessingOnly=true;Options.MessageLogGuid=System->GetAssetGuid();
    VM->Initialize(*System,Options);
    for(const auto& Change:Changes)
    {
        auto C=Change->AsObject();if(!C.IsValid())return false;
        const FString Emitter=C->GetStringField(TEXT("emitter"));
        const FString ModuleName=C->GetStringField(TEXT("module"));
        const FString InputName=C->GetStringField(TEXT("input"));
        UNiagaraStackFunctionInput* Target=nullptr;
        for(const auto& Handle:VM->GetEmitterHandleViewModels())
        {
            if(Handle->GetName().ToString()!=Emitter)continue;
            TArray<UNiagaraStackModuleItem*> Modules;
            Handle->GetEmitterStackViewModel()->GetRootEntry()->GetUnfilteredChildrenOfType(Modules,true);
            for(auto* Module:Modules)
            {
                if(Module->GetModuleNode().GetFunctionName()!=ModuleName)continue;
                TArray<UNiagaraStackFunctionInput*> Inputs;Module->GetUnfilteredChildrenOfType(Inputs,true);
                for(auto* Input:Inputs)
                    if(Input->GetInputParameterHandlePath().Num()==1&&Input->GetInputParameterHandle().GetName().ToString()==InputName)
                        Target=Input;
            }
        }
        if(!Target){UE_LOG(LogTemp,Error,TEXT("RainAsset fluid input missing %s/%s/%s"),*Emitter,*ModuleName,*InputName);return false;}
        FString Expr;
        if(C->TryGetStringField(TEXT("expression"),Expr))Target->SetCustomExpression(Expr);
        else
        {
            auto* Struct=Target->GetInputType().GetScriptStruct();if(!Struct)return false;
            auto Value=MakeShared<FStructOnScope>(Struct);
            if(!Struct->ImportText(*C->GetStringField(TEXT("value")),Value->GetStructMemory(),nullptr,PPF_None,GWarn,Struct->GetName()))return false;
            Target->SetLocalValue(Value);
        }
        UE_LOG(LogTemp,Display,TEXT("RainAsset fluid configured %s/%s/%s"),*Emitter,*ModuleName,*InputName);
    }
    System->MarkPackageDirty();
    return true;
#else
    return false;
#endif
}
bool URainAssetEditor::EnsureCommandletFXSystem(UWorld* World)
{
#if WITH_EDITOR
    if(!World||!World->Scene)return false;
    if(!World->FXSystem.IsValid())
    {
        World->FXSystem=FFXSystemInterface::Create(World->GetFeatureLevel(),World->Scene);
    }
    if(World->FXSystem.IsValid()&&World->Scene->GetFXSystem()!=World->FXSystem.Get())
    {
        World->Scene->SetFXSystem(World->FXSystem.Get());
    }
    return World->FXSystem.IsValid();
#else
    return false;
#endif
}
