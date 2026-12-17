#pragma once

#include "CoreMinimal.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "HedgeMazeNursery.h"

// A local, visual-only ground layer. No new actors, ground traces or gameplay random draws.
namespace HedgeMazeUnderstory
{
enum EPlant : uint8 { Tuft, Sedge, Sorrel, Dock, Bracken, SwordFern, Oat, Bloom, Count };
using FPool = UHierarchicalInstancedStaticMeshComponent;

inline void Scatter(const TSet<FIntPoint>& Beds, const TSet<FIntPoint>& GraveBeds,
    const FHedgeNurseryGrid& Nursery, const FVector& Origin, double Pitch, int32 Seed,
    const TArray<FVector2D>& Portals, TFunctionRef<FPool*(const FString&, float)> PoolFor)
{
    if (Beds.IsEmpty() || !Nursery.N) return;
    const TCHAR* const Names[] = { TEXT("tuft"), TEXT("sedge"), TEXT("sorrel"), TEXT("dock"),
        TEXT("bracken"), TEXT("swordfern"), TEXT("oat"), TEXT("bloom") };
    constexpr float Cull[] = { 2650.f,3000.f,2350.f,3350.f,3750.f,3650.f,3100.f,2700.f };
    constexpr double Radius[] = { 36.,38.,32.,40.,53.,47.,32.,29. };
    TArray<FTransform> Groups[Count];
    TArray<FIntPoint> Ordered=Beds.Array();
    Ordered.Sort([](const FIntPoint& A,const FIntPoint& B){return A.X==B.X ? A.Y<B.Y : A.X<B.X;});
    FRandomStream OriginNoise{int32(uint32(Seed)^0xa215ed17u)};
    const double A0=OriginNoise.FRand()*6.283185, A1=OriginNoise.FRand()*6.283185;
    const double Half=Pitch*.5;
    for (FIntPoint Cell : Ordered)
    {
        const uint32 H=FHedgeNurseryGrid::CellKey(Cell,Seed);
        const FVector2D Center=FVector2D(Origin)+FVector2D(Cell.X+.5,Cell.Y+.5)*Pitch;
        const bool Grave=GraveBeds.Contains(Cell);
        const bool PX=Beds.Contains(Cell+FIntPoint(1,0)), NX=Beds.Contains(Cell+FIntPoint(-1,0));
        const bool PY=Beds.Contains(Cell+FIntPoint(0,1)), NY=Beds.Contains(Cell+FIntPoint(0,-1));
        for (int32 Layer=0; Layer<2; ++Layer)
        {
            // Jitter the understory independently from the larger, arching clumps.
            const int32 N=Layer==0 ? 7 : 4;
            const double Step=Pitch/double(N);
            for (int32 J=0; J<N*N; ++J)
            {
                FRandomStream R{int32(HashCombineFast(H,0xcaa000u+uint32(Layer*97+J)))};
                const double X=((J%N)+R.FRandRange(.11f,.89f))*Step-Half;
                const double Y=((J/N)+R.FRandRange(.11f,.89f))*Step-Half;
                const FVector2D XY(X,Y), P=Center+XY;
                double Rim=Half*1.5;
                if (!PX) Rim=FMath::Min(Rim,Half-X);
                if (!NX) Rim=FMath::Min(Rim,Half+X);
                if (!PY) Rim=FMath::Min(Rim,Half-Y);
                if (!NY) Rim=FMath::Min(Rim,Half+Y);
                if (Rim<20. || (Layer==1 && Rim<42.) || (Grave && (Layer!=0 || Rim>84.))) continue;
                bool Reserved=false;
                for (const auto& Door:Portals)
                {
                    if ((P-Door).SizeSquared()<FMath::Square(Layer ? 355. : 271.))
                    { Reserved=true; break; }
                }
                if (Reserved) continue;
                // Continuous patches cross planted tile boundaries. No repeated ring around each tile.
                const double Moist=FMath::Clamp(.48+.24*FMath::Sin(P.X*.018+P.Y*.012+A0)
                    +.21*FMath::Cos(P.Y*.034-P.X*.008+A1)+.11*FMath::Sin(P.X*.073+P.Y*.045),0.,1.);
                const double Drift=FMath::Sin(P.X*.043-P.Y*.022+A1+.82*FMath::Sin(P.Y*.017+A0));
                const double Patch=FMath::SmoothStep(.08,.85,Moist+.13*Drift);
                const double Weight=Layer==0 ? .66+.33*Patch : .25+.60*Patch;
                if (R.FRand()>Weight*(Grave ? .65:1.)) continue;
                EPlant Kind;
                const double Pick=R.FRand();
                if (Layer==0)
                {
                    Kind=Pick<.14+.29*Moist ? Sorrel : (Pick<.63+.16*Drift ? Tuft : Sedge);
                }
                else if (Moist>.47 && Pick<.53) Kind=Drift>-.12 ? Bracken : SwordFern;
                else if (Pick<.20 && Drift>.23) Kind=Bloom;
                else Kind=Pick>.70 ? Dock : Oat;
                const double Size=FMath::Min((Rim-4.)/Radius[Kind],double(R.FRandRange(.79f,1.21f)));
                if (Size<.45) continue;
                const double Z=Nursery.Z(H,XY,Pitch);
                const double Tall=R.FRandRange(.80f,1.23f)*(.79+.39*Patch)
                    * FMath::Lerp(.71,1.,FMath::SmoothStep(24.,90.,Rim))*(Grave ? .69:1.);
                const double Heading=R.FRandRange(0.f,360.f);
                Groups[Kind].Emplace(FRotator(0.,Heading,0.),FVector(P,Origin.Z+Z-1.4),
                    FVector(Size,Size*R.FRandRange(.85f,1.00f),Tall*Size));
            }
        }
    }
    for (int32 K=0; K<Count; ++K)
    {
        if (Groups[K].IsEmpty()) continue;
        const FString Id=FString(TEXT("herb_"))+Names[K];
        if (FPool* Pool=PoolFor(Id,Cull[K]))
        {
            Pool->InstancingRandomSeed=int32((uint32(Seed)^FCrc::StrCrc32(*Id))&0x7fffffffu)|1;
            Pool->bAutoRebuildTreeOnInstanceChanges=false;
            Pool->AddInstances(Groups[K],false,true,false);
        }
    }
}
}
