#pragma once
#include "CoreMinimal.h"

// Shared by procedural placement and the shallow-water footprint.
// Coordinates are in local centimetres from the centre of T2.
namespace HedgeBriarCourt
{
    constexpr double Pitch=480.;
    constexpr double RowY=710.;
    constexpr double SpringZ=410.;
    constexpr double WaterZ=84.;
    constexpr double WaterRadius=118.;
    constexpr int32 Bays=4;
    struct FSequence
    {
        int32 Order[Bays]={0,1,2,3};
        int32 Shift=1;

        explicit FSequence(int32 Seed)
        {
            FRandomStream R{int32(uint32(Seed)^0x4bc102abU)};
            for (int32 I=Bays-1;I>0;--I)
            {
                const int32 Pick=R.RandRange(0,I);
                Swap(Order[I],Order[Pick]);
            }
            Shift=R.RandRange(1,Bays-1);
        }
        int32 At(int32 Row,int32 Bay) const
        {
            return Order[(Bay+Row*Shift)%Bays];
        }
    };
}
