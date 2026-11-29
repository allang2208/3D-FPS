#pragma once
#include "FireMagicDamage.h"
#include "FireTornadoDamage.generated.h"

/** Magic damage tag for Fire Tornado ("火龙卷"); inherits UFireMagicDamage for magic mitigation & unblockable guard rules. */
UCLASS()
class FPSGAME_API UFireTornadoDamage : public UFireMagicDamage { GENERATED_BODY() };
