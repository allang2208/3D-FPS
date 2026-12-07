#pragma once

#include "CoreMinimal.h"
class APlayerController;
class APawn;

namespace HillsEntryTrace
{
    bool Enabled(const UObject* Context);
    FGuid Id(const UObject* Context);
    bool Pending(const UObject* Context, const FGuid& TeamTravelId=FGuid());
    void Begin(const UObject* Context, const TCHAR* Reason, const FGuid& TeamTravelId=FGuid());
    void BeforeMap(const UObject* Context, const FString& Destination);
    void StartWorld(const UObject* Context);
    void Mark(const UObject* Context, FName Event, const FString& Detail=FString());
    void MarkFor(const UObject* Context, const FGuid& Id, FName Event, const FString& Detail=FString());
    void State(const UObject* Context, const TCHAR* Name, bool bReady, const APlayerController* Player=nullptr);
    void Paths(const UObject* Context, FName Batch, const TArray<FSoftObjectPath>& Assets);
    void InputReleased(const UObject* Context);
    void MovementInput(const APawn* Pawn, const FVector& WorldDirection, float Scale);
    void DoorAttempt(const APawn* Pawn, const AActor* Target);
    void Interaction(const UObject* Context, const APawn* Instigator, const AActor* Target, FName Action);
    void Close(const UObject* Context, const TCHAR* Reason);
}
