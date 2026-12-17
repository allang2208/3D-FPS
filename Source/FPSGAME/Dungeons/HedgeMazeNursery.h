#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"
#include "Misc/Base64.h"

// Shared sampler for the real collision surface, shrub root sockets and loose leaves.
// Grid coordinates follow the authoring mesh (cm, UE XY), with top triangles split NE/SW.
struct FHedgeNurseryGrid
{
    TArray<uint8> Heights;
    int32 N = 0;

    explicit FHedgeNurseryGrid(const TSharedPtr<FJsonObject>& Recipe)
    {
        FString Packed;
        if (Recipe.IsValid() && Recipe->TryGetStringField(TEXT("soil_grid"), Packed) &&
            FBase64::Decode(Packed, Heights))
        {
            if (Heights.Num()==3*33*33) N=32;
            else if (Heights.Num()==3*25*25) N=24;
        }
    }

    static uint32 CellKey(FIntPoint C, int32 Seed)
    {
        return HashCombineFast(GetTypeHash(C.X), HashCombineFast(GetTypeHash(C.Y), uint32(Seed)));
    }
    static double Rotation(uint32 H) { return 90.*double((H/3u)%4u); }

    double Z(uint32 H, FVector2D Offset, double Pitch) const
    {
        if (N==0) return 0.;
        const FVector2D T = (Offset.GetRotated(-Rotation(H))/Pitch + FVector2D(.5,.5))*N;
        const int32 X=FMath::Clamp(FMath::FloorToInt(T.X),0,N-1);
        const int32 Y=FMath::Clamp(FMath::FloorToInt(T.Y),0,N-1);
        const double U=FMath::Clamp(T.X-X,0.,1.), V=FMath::Clamp(T.Y-Y,0.,1.);
        const int32 Stride=N+1;
        const int32 I=int32(H%3u)*Stride*Stride+Y*Stride+X;
        const double A=Heights[I], B=Heights[I+1], C=Heights[I+Stride], D=Heights[I+Stride+1];
        return .1*(U+V<=1. ? A+(B-A)*U+(C-A)*V : D+(C-D)*(1.-U)+(B-D)*(1.-V));
    }
};
