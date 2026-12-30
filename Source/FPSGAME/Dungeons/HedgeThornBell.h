#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "HedgeThornBell.generated.h"

class ABelltailSerpentLord;

UCLASS()
class AHedgeThornBell final : public AActor
{
    GENERATED_BODY()
public:
    AHedgeThornBell();
    bool IsBronzeContact(const UPrimitiveComponent* Part) const;
    void Strike(const FHitResult& Hit, const FVector& Direction, float Damage, APawn* Striker);
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    FVector SwingDirection() const { return bAlongY ? -GetActorForwardVector() : GetActorRightVector(); }
    static bool IsArenaPlayer(const APawn* Pawn, const FBox& Bounds);
    UStaticMeshComponent* BronzeBody() const { return Shell.Get(); }
    UStaticMeshComponent* BronzeClapper() const { return Tongue.Get(); }
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;
    virtual float TakeDamage(float Amount,const FDamageEvent& Event,AController* InstigatorController,AActor* Causer) override;
private:
    void PollEncounter();
    void ApplyImpact(bool bShell, const FVector& Direction, double Power);
    FTimerHandle EncounterTimer;
    TWeakObjectPtr<ABelltailSerpentLord> Lord;
    FBox Arena = FBox(ForceInit);
    double RetryAt = 0., ResetAt = 0.;
    bool bSealed = false, bCleared = false;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> Frame;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> Shell;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> Tongue;
    UPROPERTY() TObjectPtr<class USoundWave> Toll;
    UPROPERTY() TObjectPtr<class USoundAttenuation> Attenuation;
    UPROPERTY(ReplicatedUsing=OnRep_Angles) FVector2D Angles = FVector2D::ZeroVector;
    UFUNCTION() void OnRep_Angles();
    UFUNCTION(NetMulticast,Unreliable) void Ring(float Strength);
    void Pose();
    void Sound(float Strength);
    FVector2D Display = FVector2D::ZeroVector;
    bool bAlongY=false;
    double Speed=0, RelativeSpeed=0, LastHit=-10, LastSound=-10;
};
