#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "PriestessGuardAnimInstance.generated.h"

UCLASS(Transient)
class FPSGAME_API UPriestessGuardAnimInstance : public UAnimInstance
{
    GENERATED_BODY()
public:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override;
};
