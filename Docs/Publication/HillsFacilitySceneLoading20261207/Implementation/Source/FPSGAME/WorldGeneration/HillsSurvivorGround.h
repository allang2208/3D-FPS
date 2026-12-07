#pragma once
#include "Templates/SharedPointer.h"
namespace HillsSurvivorGround
{
    struct FState;
    void Release(TSharedPtr<FState>& State);
    const TCHAR* WaitingFor(const TSharedPtr<FState>& State);
}
