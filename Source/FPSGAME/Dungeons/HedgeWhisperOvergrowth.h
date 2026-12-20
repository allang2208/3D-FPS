#pragma once

#include "HedgeMazeGardenArt.h"

// T5-only rose canes. A run ends at a doorway or corner, not at a 320 cm kit seam.
namespace HedgeWhisperOvergrowth
{
using FVines = HedgeMazeGardenArt::FVineRuns;
using FPool = UHierarchicalInstancedStaticMeshComponent;

struct FRun
{
    int32 Face;
    int32 Line;
    double Start;
    double End;
    double Top;
};

struct FStyles
{
    // Shuffle without replacement within each family, including across facing walls.
    int32 Bag[3][4] = {};
    int32 Left[3] = {};
    int32 Last[3] = {-1,-1,-1};

    int32 Draw(int32 Family, FRandomStream& R)
    {
        auto& B=Bag[Family];
        if (!Left[Family])
        {
            for(int32 I=0;I<4;++I) B[I]=4*Family+I;
            for(int32 I=3;I>0;--I) Swap(B[I],B[R.RandRange(0,I)]);
            if(B[3]==Last[Family]) Swap(B[0],B[3]);
            Left[Family]=4;
        }
        Last[Family]=B[--Left[Family]];
        return Last[Family];
    }
};

struct FWalls
{
    TArray<FRun> Pieces;

    void Collect(const FVector& At,int32 Face,double Width,double Height)
    {
        if (Width<1.) return;
        const FVector N=FVines::Normal(Face);
        const double Mid=At|FVector(-N.Y,N.X,0.);
        Pieces.Add(FRun{Face,FMath::RoundToInt32(At|N),Mid-Width*.5,Mid+Width*.5,At.Z+Height});
    }

    void Plant(int32 Seed,FVines& Ivy,TFunctionRef<FPool*(const FString&)> PoolFor)
    {
        if (Pieces.IsEmpty()) return;
        Pieces.Sort([](const FRun& A,const FRun& B)
        {
            if (A.Face!=B.Face) return A.Face<B.Face;
            if (A.Line!=B.Line) return A.Line<B.Line;
            return A.Start<B.Start;
        });

        FStyles Styles;
        FRun Run=Pieces[0];
        for(int32 I=1;I<Pieces.Num();++I)
        {
            const FRun& Next=Pieces[I];
            if (Next.Face==Run.Face && Next.Line==Run.Line && FMath::Abs(Next.Start-Run.End)<.1)
                Run.End=Next.End;
            else
            {
                Dress(Run,Seed,Styles,Ivy,PoolFor);
                Run=Next;
            }
        }
        Dress(Run,Seed,Styles,Ivy,PoolFor);
    }

    static void Dress(const FRun& Run,int32 Seed,FStyles& Styles,FVines& Ivy,TFunctionRef<FPool*(const FString&)> PoolFor)
    {
        // Rounded-up half spans and drops of the centred FBX cuttings, in cm.
        constexpr double HalfSpan[]={102,144,162,140,168,155,165,167,169,159,87,154};
        constexpr double Extent[]={540,457,665,466,230,297,297,414,465,596,397,389};
        const double Edge=86.;
        const double Length=Run.End-Run.Start-2.*Edge;
        if (Length<184.) return;
        const FVector N=FVines::Normal(Run.Face);
        const FVector Along(-N.Y,N.X,0.);
        const FVector Rail=N*double(Run.Line)+Along*(Run.Start+Edge)+FVector(0.,0.,Run.Top);
        const double Yaw=N.Rotation().Yaw;
        const uint32 Key=GetTypeHash(FIntVector(Run.Face,Run.Line,FMath::RoundToInt32(Run.Start)));
        FRandomStream R{int32(HashCombineFast(Key,uint32(Seed)^0x57475234u))};
        const double Lush=R.FRandRange(.24f,.98f);
        int32 PreviousIvy=-1;
        auto Cane=[&](int32 Family,double Station,bool bSide)
        {
            const int32 Style=Styles.Draw(Family,R);
            const double ScaleY=FMath::Min(Length/(2.*HalfSpan[Style]),
                double(R.FRandRange(.82f,1.15f))*(bSide?.76:1.));
            const double Reach=HalfSpan[Style]*ScaleY;
            const double At=FMath::Clamp(Station,Reach,Length-Reach);
            // Upper leaders fall over the crest. Mid-wall forks emerge from the hedge
            // itself. Lower canes climb out of the hedge behind the planted border.
            double Depth=R.FRandRange(24.f,173.f);
            if (Family==1) Depth=R.FRandRange(164.f,451.f);
            if (Family==2) Depth=R.FRandRange(850.f,941.f);
            const double Clear=Family==2 ? Depth-22. : 960.-Depth-111.;
            const double ScaleZ=FMath::Min(Clear/Extent[Style],double(R.FRandRange(.79f,1.21f))*(bSide?.82:1.));
            const double Push=R.FRandRange(.74f,1.15f);
            const FVector Root=Rail+Along*At-N*11.-FVector(0.,0.,Depth);
            const FString Id=FString::Printf(TEXT("wg4_wild%02d"),Style);
            HedgeMazeGardenArt::FWallFoliage::Put(PoolFor(Id),Root,FRotator(0.,Yaw,0.),FVector(Push,ScaleY,ScaleZ));
            return At;
        };
        // A dense pocket can spill into the next bay, then leave several metres bare.
        double Cursor=FMath::Min(Length*.55,double(R.FRandRange(109.f,336.f)));
        int32 Previous=-1;
        while(Cursor<Length-65.)
        {
            const float Pick=R.FRand();
            int32 Family=Pick<.47f ? 0 : (Pick<.74f ? 1 : 2);
            if (Family==Previous) Family=(Family+R.RandRange(1,2))%3;
            Previous=Family;
            const double At=Cane(Family,Cursor,false);
            const double Sign=At<Length*.32 ? 1. : At>Length*.68 ? -1. : R.FRand()<.5f ? 1. : -1.;
            const bool bThicket=Length>420. && R.FRand()<Lush;
            if (bThicket)
            {
                const double Side=At+Sign*R.FRandRange(92.f,214.f);
                Cane(Family==1?0:1,Side,true);
            }
            if (Ivy.bEnabled)
            {
                const double T=At-Sign*R.FRandRange(44.f,151.f);
                const double Sink=R.FRandRange(65.f,318.f);
                Ivy.Hang(R,Rail,Yaw,Length,T,bThicket?0:2,PreviousIvy,527.,Sink);
            }
            Cursor=FMath::Max(Cursor,At)+R.FRandRange(417.f,792.f)+(bThicket?85.:0.);
        }
    }
};
}
