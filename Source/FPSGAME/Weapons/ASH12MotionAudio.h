#pragma once
#include "CoreMinimal.h"

// Source-clock contacts shared by the factory body and Eclipse. The component's
// current sound set also supplies the permitted remote mechanical events.
namespace ASH12MotionAudio
{
    inline constexpr const TCHAR* Contacts[]={
        TEXT("MagOut"),TEXT("MagInsert"),TEXT("MagSeat"),TEXT("ChargePull"),TEXT("ChargeRelease")};
    inline FString Path(const TCHAR* Contact)
    {
        return FString::Printf(TEXT("/Game/Weapons/ASH12/EclipseX_R3/Motion/S_ASH12_%s.S_ASH12_%s"),Contact,Contact);
    }
}
