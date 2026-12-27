#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "GuardDropWireAudit.generated.h"

class APriestessGuardLord;

UCLASS(Transient, NotBlueprintable)
class AGuardDropWireController final : public APlayerController
{
    GENERATED_BODY()
public:
    virtual void Tick(float DeltaSeconds) override;
    UFUNCTION(Server,Reliable) void ServerObservedPlans(int32 Count,const FString& Keys,int32 Bodies);
    UFUNCTION(Client,Reliable) void ClientEndGuardAudit(bool Passed);
private:
    int32 Stage=0, Observed=-1, LastSent=-1, LastPose=0, PeerPose=0;
    FString PeerKeys;
    bool Good=true;
    double Start=0., Exit=0.;
    TWeakObjectPtr<APriestessGuardLord> Up,Down;
};

UCLASS(Transient,NotBlueprintable)
class AGuardDropWireMode final : public AGameModeBase
{
    GENERATED_BODY()
public:
    AGuardDropWireMode();
    virtual void BeginPlay() override;
};
