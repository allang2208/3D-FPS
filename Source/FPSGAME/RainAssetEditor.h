#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "RainAssetEditor.generated.h"
class UNiagaraSystem;
class UWorld;
UCLASS()
class FPSGAME_API URainAssetEditor : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable,Category="Weather|Editor")
    static bool SetInput(UNiagaraSystem* System,const FString& Emitter,const FString& Script,const FString& Module,const FString& Input,const FString& Type,const FString& Value);
    UFUNCTION(BlueprintCallable,Category="Weather|Editor")
    static bool CompileRain(UNiagaraSystem* System,bool bForce=false);
    /** Compile a spline effect with an explicit per-component UObject source. */
    UFUNCTION(BlueprintCallable,Category="VFX|Editor")
    static bool BindSplineUserObject(UNiagaraSystem* System,FName ParameterName);
    UFUNCTION(BlueprintCallable,Category="Weather|Editor")
    static FString ReadInput(UNiagaraSystem* System,const FString& Emitter,const FString& Script,const FString& Module,const FString& Input);
    UFUNCTION(BlueprintCallable,Category="VFX|Editor")
    static bool ConfigureFluidInputs(UNiagaraSystem* System,const FString& ChangesJson);
    /** Ensure UWorld::FXSystem & FSceneInterface::FXSystem exist in headless commandlets for Niagara QA/SimCache. */
    UFUNCTION(BlueprintCallable,Category="VFX|Editor")
    static bool EnsureCommandletFXSystem(UWorld* World);
};
