#pragma once

#include "CoreMinimal.h"
#include "Components/StaticMeshComponent.h"
#include "SecurityHatComponent.generated.h"

class UDamageType;

/** Opt-in guard accessory. Point damage owns the one-time detach event. */
UCLASS(ClassGroup=(Monster), meta=(BlueprintSpawnableComponent))
class FPSGAME_API USecurityHatComponent : public UStaticMeshComponent
{
    GENERATED_BODY()
public:
    USecurityHatComponent();
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Security|Hat") FName HeadBone = TEXT("head");
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Security|Hat") FTransform HeadAttachmentTransform;
    /** When true, the worn hat blocks ECC_Visibility traces as a head hitbox until detached. */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Security|Hat") bool bEnableHelmetHitbox = false;
    /** When true, owner TakeDamage owns detachment (e.g. MinerZombie 1-hit headshot block passive). */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Security|Hat") bool bOwnerHandlesDetach = false;

    bool IsDropped() const { return bDropped; }
    /** Authoritatively spawns the tumbling physical hat on the ground, replicates bDropped, and disables hat collision. */
    bool DetachFromHit(const FVector& ShotDirection, const FVector& HitLocation, const FVector& InheritedVelocity);
    void SyncHelmetCollision();
protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
private:
    UPROPERTY(ReplicatedUsing=OnRep_Dropped) bool bDropped = false;
    UFUNCTION() void OnRep_Dropped();
    UFUNCTION() void OnOwnerPointDamage(AActor* DamagedActor, float Damage, AController* InstigatedBy,
        FVector HitLocation, UPrimitiveComponent* HitComponent, FName BoneName, FVector ShotFromDirection,
        const UDamageType* DamageType, AActor* DamageCauser);
};
