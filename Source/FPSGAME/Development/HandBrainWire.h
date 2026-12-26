#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "HandBrainWire.generated.h"

class AHandBrainMonster;

// Opt-in editor fixture. The remote endpoint only acknowledges load readiness.
UCLASS(Transient,NotBlueprintable)
class AHandBrainWireController : public APlayerController
{
    GENERATED_BODY()
public:
    virtual void Tick(float Delta) override;
    UFUNCTION(Server,Reliable) void ServerReadyForBrain();
    UFUNCTION(Client,Reliable) void ClientBrainCase(int32 Index);
    bool ReadyForBrain=false;
private:
    int32 Stage=-1;
    int32 Seen=0;
    double ExitAt=-1.;
    float FirstAge=-1.f;
    void Report();
};

UCLASS(Transient,NotBlueprintable)
class AHandBrainWireMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    AHandBrainWireMode();
    virtual void BeginPlay() override;
    virtual void Tick(float Delta) override;
private:
    UPROPERTY() TObjectPtr<AHandBrainMonster> Brain;
    UPROPERTY() TObjectPtr<AHandBrainWireController> Peer;
    UPROPERTY() TObjectPtr<AHandBrainWireController> Host;
    UPROPERTY() TObjectPtr<APawn> Target;
    int32 Stage=-1,Failures=0;
    double At=0.,ExitAt=-1.;
    float Initial=0.f;
    FVector Start=FVector::ZeroVector;
    bool Started=false,Changed=false,Bound=false,Released=false;
    int32 Marks=0,Hits=0;
    void BeginCase();
    void FinishCase();
    void SpawnSubject(bool Late);
};
