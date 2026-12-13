#pragma once
#include "Commandlets/Commandlet.h"
#include "PlayerKnockdown1PAuditCommandlet.generated.h"

/**
 * Fast headless audit of first-person player knockdown across Staff, Staff+Spellbook, Unarmed,
 * Pistol+Offhand Kukri, Pistol+Offhand Shield, Mirrored Pistol, Late-Attached Viewmodel, and Greatsword.
 * Verifies zero hand/weapon separation, zero floating hands, zero T-pose snap, zero arm stretching,
 * Spellbook Focus cancellation, ViewmodelDrop(T) stump-safety envelope, and captures D3D12 1P verification frames.
 */
UCLASS()
class FPSGAME_API UPlayerKnockdown1PAuditCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
};
