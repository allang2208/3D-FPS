#include "../FPSGAMECharacter.h"
#include "../Movement/FPSDoorPushComponent.h"
#include "Containers/Ticker.h"
#include "CoreGlobals.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "InputCoreTypes.h"
#include "InputKeyEventArgs.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "UObject/Script.h"

#if WITH_EDITOR && !UE_BUILD_SHIPPING
namespace
{
struct FBaselineKey
{
    TWeakObjectPtr<UWorld> World;
    TWeakObjectPtr<APlayerController> Controller;
    TWeakObjectPtr<APawn> Pawn;
    FKey Key;
    bool bDown;
};

void TraceDoorCallspace(const TCHAR* Phase, const FBaselineKey& Input)
{
    if (!Input.bDown || Input.Key != EKeys::E) return;
    APawn* Pawn = Input.Pawn.Get();
    auto* Doors = Pawn ? Pawn->FindComponentByClass<UFPSDoorPushComponent>() : nullptr;
    UFunction* Toggle = Doors ? Doors->FindFunction(TEXT("ServerToggleDoor")) : nullptr;
    if (!Toggle) return;
    const auto Space = static_cast<FunctionCallspace::Type>(Doors->GetFunctionCallspace(Toggle, nullptr));
    UE_LOG(LogTemp, Display, TEXT("HILLS_ENTRY_KEY phase=%s key=E pawn=%s controller=%s script_guard=%d callspace=%s"),
        Phase, *Pawn->GetName(), *GetNameSafe(Input.Controller.Get()), GAllowActorScriptExecutionInEditor,
        FunctionCallspace::ToString(Space));
}

class FBaselineKeyQueue
{
public:
    ~FBaselineKeyQueue() { FTSTicker::RemoveTicker(TickHandle); }

    void Enqueue(FBaselineKey Input)
    {
        TraceDoorCallspace(TEXT("capture"), Input);
        Pending.Add(MoveTemp(Input));
        if (!TickHandle.IsValid())
            TickHandle = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateRaw(this, &FBaselineKeyQueue::Dispatch));
    }

private:
    bool Dispatch(float)
    {
        // Python wraps reflected calls in FEditorScriptExecutionGuard. During that call UE
        // dispatches even a server RPC locally. Let the native game loop deliver input.
        if (GAllowActorScriptExecutionInEditor) return true;
        TickHandle.Reset();
        TArray<FBaselineKey> Keys = MoveTemp(Pending);
        for (const FBaselineKey& Input : Keys)
        {
            UWorld* World = Input.World.Get();
            APlayerController* PC = Input.Controller.Get();
            APawn* Pawn = Input.Pawn.Get();
            if (!World || World->bIsTearingDown || !PC || PC->GetWorld() != World ||
                !PC->IsLocalController() || !Pawn || PC->GetPawn() != Pawn) continue;
            TraceDoorCallspace(TEXT("dispatch"), Input);
            if (Input.Key == EKeys::W)
                if (auto* Character = Cast<AFPSGAMECharacter>(Pawn))
                    Character->bMPAutoInputActive = Input.bDown;
            PC->InputKey(FInputKeyEventArgs::CreateSimulated(Input.Key,
                Input.bDown ? IE_Pressed : IE_Released, Input.bDown ? 1.f : 0.f));
        }
        return false;
    }

    TArray<FBaselineKey> Pending;
    FTSTicker::FDelegateHandle TickHandle;
};

FBaselineKeyQueue KeyQueue;
FAutoConsoleCommandWithWorldAndArgs HillsEntryBaselineInput(
    TEXT("fps.Test.HillsEntryKey"), TEXT("Feed a W or E press/release to the local baseline player."),
    FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
    {
        if (!FParse::Param(FCommandLine::Get(), TEXT("HillsEntryBaselineDrive")) ||
            !FParse::Param(FCommandLine::Get(), TEXT("HillsEntryTrace")) ||
            !World || !World->IsGameWorld() || Args.Num() != 2) return;
        UGameInstance* GI = World->GetGameInstance();
        APlayerController* PC = GI ? GI->GetFirstLocalPlayerController(World) : nullptr;
        if (!PC || !PC->GetPawn()) return;
        const FKey Key(*Args[0]);
        if (Key != EKeys::W && Key != EKeys::E) return;
        const bool bDown = Args[1] == TEXT("Down");
        if (!bDown && Args[1] != TEXT("Up")) return;
        KeyQueue.Enqueue({World, PC, PC->GetPawn(), Key, bDown});
    }));
}
#endif
