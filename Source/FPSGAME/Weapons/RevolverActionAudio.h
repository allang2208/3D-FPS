#pragma once
#include "CoreMinimal.h"

namespace RevolverActionAudio
{
    inline constexpr const TCHAR* Mechanism[]={TEXT("CylinderLatch"),TEXT("CylinderOpen"),TEXT("CylinderClose")};
    inline constexpr const TCHAR* Strikes[]={TEXT("Swing1"),TEXT("Swing2"),TEXT("Swing3"),TEXT("Hit1"),TEXT("Hit2"),TEXT("Hit3")};
    inline constexpr float LatchLead=.0255f,OpenLead=.10442f,CloseLead=.074f;
    inline FString Path(const TCHAR* Name)
    {
        return FString::Printf(TEXT("/Game/Weapons/DanWesson715/BasiliskAudioR3/S_Revolver_%s.S_Revolver_%s"),Name,Name);
    }
}
