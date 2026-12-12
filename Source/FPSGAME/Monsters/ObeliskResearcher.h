#pragma once

#include "CoreMinimal.h"
#include "BlueCrystalResearcher.h"
#include "ObeliskResearcher.generated.h"

/** Same combat AI as the mine researcher. Only this summoned variant needs the climb. */
UCLASS()
class FPSGAME_API AObeliskResearcher : public ABlueCrystalResearcher
{
    GENERATED_BODY()
public:
    virtual void PostInitializeComponents() override;
};
