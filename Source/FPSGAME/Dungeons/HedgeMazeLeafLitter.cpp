#include "HedgeMazeLeafLitter.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Math/RotationMatrix.h"
#include "HedgeMazeNursery.h"

namespace HedgeMazeLeafLitter
{
namespace
{
enum EKind : uint8 { Edge, Pocket, Fan, Crumb, KindCount };
constexpr int32 VariantCount = 4;
// Includes the outlying curled tips. Preserve the 162 cm portal clearance at every LOD.
constexpr double Span[] = { 102., 66., 58., 19. };
constexpr const TCHAR* Names[] = { TEXT("edge"), TEXT("pocket"), TEXT("fan"), TEXT("crumb") };
using FXY = FVector2D;
using FValues = TArray<TSharedPtr<FJsonValue>>;
FXY Side(FXY D) { return FXY(-D.Y, D.X); }
FIntPoint Bin(FXY P, double Size)
{
    return FIntPoint(FMath::FloorToInt(P.X / Size), FMath::FloorToInt(P.Y / Size));
}
uint32 Key(FXY P, uint32 Salt)
{
    return HashCombineFast(Salt, GetTypeHash(FIntPoint(FMath::RoundToInt(P.X), FMath::RoundToInt(P.Y))));
}
double Number(const FJsonObject& Json, const TCHAR* Field, double Fallback)
{
    double V;
    return Json.TryGetNumberField(Field, V) ? V : Fallback;
}
struct FMark
{
    FXY P, Out;
    double Scale, Rise;
    uint32 Order;
    EKind Kind;
    int32 Priority;
};

// World-space exclusion and ground projection. All measurements are centimetres.
struct FSurface
{
    FVector Origin;
    double Grid, Clearance;
    int32 Seed;
    const TSet<FIntPoint>& Mud;
    const TArray<FXY>& Portals;
    TSet<FIntPoint> Stone;
    const FHedgeNurseryGrid& Nursery;
    TMap<FIntPoint, TArray<FXY>> Occupied;

    bool Reserved(FXY P, double Radius) const
    {
        for (const FXY& Portal : Portals)
            if ((P - Portal).SizeSquared() < FMath::Square(Clearance + Radius)) return true;
        return false;
    }

    double SoilZ(FIntPoint C, FXY P) const
    {
        const FXY Center = FXY(Origin) + FXY(C.X+.5,C.Y+.5)*Grid;
        return Nursery.Z(FHedgeNurseryGrid::CellKey(C,Seed),P-Center,Grid);
    }

    bool Project(FMark& Mark, FTransform& Output)
    {
        const FXY P = Mark.P;
        const FIntPoint C = Bin(P - FXY(Origin), Grid);
        const bool bSoil = Mud.Contains(C);
        if (!bSoil && !Stone.Contains(C)) return false;
        double Z = Origin.Z;
        FVector Normal = FVector::UpVector;
        if (bSoil)
        {
            if (!Nursery.N) return false;
            // Keep flexible little islands on cambers. Long flat ribbons would bridge valleys.
            if (Mark.Kind == Edge) Mark.Kind = Fan;
            Mark.Scale *= .76;
            const double H = SoilZ(C,P);
            const double Dx = (SoilZ(C,P+FXY(6,0))-SoilZ(C,P-FXY(6,0)))/12.;
            const double Dy = (SoilZ(C,P+FXY(0,6))-SoilZ(C,P-FXY(0,6)))/12.;
            const FXY Slope(Dx,Dy);
            if (Slope.SizeSquared() > .16) return false;
            const FXY Center = FXY(Origin) + FXY(C.X+.5,C.Y+.5)*Grid;
            const auto Fits = [&](double R)
            {
                if (FMath::Max(FMath::Abs(P.X-Center.X),FMath::Abs(P.Y-Center.Y)) + R > Grid*.5) return false;
                for (FXY Offset : { Mark.Out*R, -Mark.Out*R, Side(Mark.Out)*R, -Side(Mark.Out)*R })
                    if (FMath::Abs(SoilZ(C,P+Offset)-H-FXY::DotProduct(Slope,Offset)) > .75) return false;
                return true;
            };
            if (!Fits(Span[Mark.Kind]*Mark.Scale))
            {
                Mark.Kind = Crumb;
                if (!Fits(Span[Crumb]*Mark.Scale)) return false;
            }
            Normal = FVector(-Dx,-Dy,1.).GetSafeNormal();
            Z += H+.045;
        }
        if (Reserved(P, Span[Mark.Kind]*Mark.Scale))
        {
            // At the last return before a gate use a short spray, never a ribbon across the opening.
            if (Mark.Kind!=Edge || Reserved(P,Span[Fan]*Mark.Scale)) return false;
            Mark.Kind=Fan;
        }
        const FIntPoint Bucket = Bin(P,48.);
        const double Spacing = Mark.Kind==Crumb ? 14. : Mark.Kind==Edge ? 46. : 25.;
        for (int32 DY=-1; DY<=1; ++DY)
            for (int32 DX=-1; DX<=1; ++DX)
                if (const TArray<FXY>* Near = Occupied.Find(Bucket + FIntPoint(DX,DY)))
                    for (FXY Other : *Near)
                        if ((Other-P).SizeSquared() < Spacing*Spacing) return false;
        Occupied.FindOrAdd(Bucket).Add(P);
        const FQuat Rot = FRotationMatrix::MakeFromZX(Normal, FVector(Mark.Out,0.)).ToQuat();
        const double ZScale = (Mark.Kind==Edge || Mark.Kind==Pocket) ? Mark.Rise : 1.;
        Output = FTransform(Rot, FVector(P,Z), FVector(Mark.Scale,Mark.Scale,ZScale));
        return true;
    }
};
}

void Scatter(const FJsonObject& Recipe, const FHedgeNurseryGrid& Nursery, int32 Seed, FVector Origin, double Grid,
    const FPools& Pools, const TArray<TPair<FIntPoint, int32>>& Paving, const TSet<FIntPoint>& Mud,
    const TArray<FXY>& Portals, const TOptional<FVector>& Fountain, FMakePool MakePool)
{
    const TSharedPtr<FJsonObject>* Shapes = nullptr;
    const FValues *Draw = nullptr, *WindXY = nullptr, *Scale = nullptr;
    if (Grid < 1. || !Recipe.TryGetObjectField(TEXT("shapes"), Shapes) || !Shapes->IsValid() ||
        !Recipe.TryGetArrayField(TEXT("draw_cm"),Draw) || Draw->Num()!=KindCount ||
        !Recipe.TryGetArrayField(TEXT("wind_xy"),WindXY) || WindXY->Num()!=2 ||
        !Recipe.TryGetArrayField(TEXT("scale"),Scale) || Scale->Num()!=2) return;

    const int32 Limit = FMath::Clamp(int32(Number(Recipe,TEXT("max_bunches"),4200)),0,10000);
    const uint32 Salt = HashCombineFast(uint32(Seed),uint32(Number(Recipe,TEXT("seed_salt"),2378159)));
    const double EdgeChance = Number(Recipe,TEXT("edge_chance"),.64);
    const double WallChance = Number(Recipe,TEXT("wall_chance"),.48);
    const double CornerChance = Number(Recipe,TEXT("corner_chance"),.9);
    const double ObjectChance = Number(Recipe,TEXT("object_chance"),.66);
    const double Loose = Number(Recipe,TEXT("sparse_chance"),.34);
    const double ReturnChance = Number(Recipe,TEXT("return_chance"),.82);
    const double SpillChance = Number(Recipe,TEXT("edge_spill_chance"),.36);
    const double Spill = FMath::Clamp(Number(Recipe,TEXT("spill_cm"),32.),25.,54.);
    const double ReturnLength = FMath::Clamp(Number(Recipe,TEXT("corner_return_cm"),39.),30.,56.);
    const double StationPitch = FMath::Clamp(Number(Recipe,TEXT("bank_spacing_cm"),133.),110.,180.);
    const double WaveLength = FMath::Clamp(Number(Recipe,TEXT("bank_wave_cm"),816.),540.,1280.);
    const double GapFloor = FMath::Clamp(Number(Recipe,TEXT("bank_gap_floor"),.205),.05,.42);
    const FXY Wind = FXY((*WindXY)[0]->AsNumber(),(*WindXY)[1]->AsNumber()).GetSafeNormal();
    FSurface Surface{Origin,Grid,Number(Recipe,TEXT("approach_clear_cm"),162.),
        Seed,Mud,Portals,{},Nursery,{}};
    for (const auto& Tile : Paving) Surface.Stone.Add(Tile.Key);

    TArray<FMark> Marks;
    Marks.Reserve(Limit);
    const auto Offer = [&](FRandomStream& Random, EKind Kind, FXY P, FXY D, int32 Priority, double Size = 1., double Rise = 1.)
    {
        const double S = Size * FMath::Lerp((*Scale)[0]->AsNumber(),(*Scale)[1]->AsNumber(),double(Random.FRand()));
        const double Turn = Kind==Edge ? 2.5 : 11.;
        const double Spin = (2.*Random.FRand()-1.)*Turn;
        Marks.Add(FMark{P,D.GetRotated(Spin),S,Rise,Key(P,Salt^uint32(Kind)),Kind,Priority});
    };
    const auto Visit = [&](FName Name, auto&& Process)
    {
        FPool* Pool = Pools.FindRef(Name);
        if (!Pool) return;
        for (int32 I=0; I<Pool->GetInstanceCount(); ++I)
        {
            FTransform T;
            if (Pool->GetInstanceTransform(I,T,true)) Process(T);
        }
    };

    // The axes of every footprint follow the placed actor. Feet on a bench stay separate.
    for (const auto& Pair : (*Shapes)->Values)
    {
        const TSharedPtr<FJsonObject> Shape = Pair.Value->AsObject();
        const FValues* Feet = nullptr;
        if (!Shape || !Shape->TryGetArrayField(TEXT("feet"),Feet)) continue;
        const FString Id(Pair.Key.ToView());
        bool bRound=false;
        Shape->TryGetBoolField(TEXT("round"),bRound);
        const bool bBench = Id==TEXT("HISM_StoneBench") || Id==TEXT("HISM_CanopyBench");
        const bool bHero = bBench || Id==TEXT("HISM_StoneUrn") || Id==TEXT("HISM_OssuaryCryptBrazier") ||
            Id==TEXT("HISM_CanopyBed") || Id==TEXT("HISM_CloisterFont") || Id==TEXT("CourtFountain");
        const double Fill = Number(*Shape,TEXT("fill"),.6);
        const auto FeetAt = [&](const FTransform& T)
        {
            if (FMath::Abs(T.GetLocation().Z-Origin.Z)>24.) return;
            const FXY Axis = FXY(T.GetUnitAxis(EAxis::X)).GetSafeNormal();
            for (const auto& Foot : *Feet)
            {
                const FValues& V = Foot->AsArray();
                if (V.Num()!=4) continue;
                const FXY Center(T.TransformPosition(FVector(V[0]->AsNumber(),V[1]->AsNumber(),0.)));
                const double X = V[2]->AsNumber()*FMath::Abs(T.GetScale3D().X);
                const double Y = V[3]->AsNumber()*FMath::Abs(T.GetScale3D().Y);
                FRandomStream Random(int32(Key(Center,Salt^0x52cdb7u)));
                if (!bHero && Random.FRand()>ObjectChance) continue;
                const int32 Steps = bRound ? (X>180. ? 20 : 8) : 4;
                // One strong accumulation on the sheltered face. Let the returns die off.
                const double Phase = bRound ? Random.FRand()*360./Steps : 0.;
                int32 Best=0;
                double Top=-2.;
                for (int32 I=0; I<Steps; ++I)
                {
                    const FXY D = Axis.GetRotated(Phase+360.*I/Steps);
                    const double W = FXY::DotProduct(D,Wind)+Random.FRandRange(-.46f,.46f);
                    if (W>Top) { Top=W; Best=I; }
                }
                for (int32 K=0; K<Steps; ++K)
                {
                    const int32 I=(Best+K)%Steps;
                    const double A = Phase+360.*I/Steps;
                    const FXY D=Axis.GetRotated(A);
                    const double W=FXY::DotProduct(D,Wind);
                    // The pile turns the corner, with one shorter return on the windward side.
                    const bool bReturn = K==1 || K==Steps-1;
                    const double Chance = Fill*(bRound ? .71 : .91)*(.92+.31*W);
                    if (K && !(bHero && K==1) && Random.FRand()>FMath::Max(Chance,bHero && bReturn ? ReturnChance : 0.)) continue;
                    const double Radius=bRound ? X : (I%2 ? Y : X);
                    const double Width=bRound ? 0. : (I%2 ? X : Y);
                    const double Contact=Radius+Random.FRandRange(3.f,5.5f);
                    const double Along=Width*Random.FRandRange(-.53f,.53f);
                    const FXY At=Center+D*Contact+Side(D)*Along;
                    const bool bHeavy=K==0 || (bHero && K==1) || (X>180. && W>.12);
                    const EKind Style=bHeavy ? (Width>110. || X>300. ? Edge : Pocket) : Fan;
                    Offer(Random,Style,At,D,bHero ? 0 : 1,bBench ? .94 : 1.);
                    if (bHeavy && Width>34. && Width<=110.)
                    {
                        const double End = FMath::Min(Width-3.,ReturnLength);
                        Offer(Random,Fan,Center+D*(Contact+3.)+Side(D)*(Along>=0. ? -End : End),D,1);
                    }
                    if (K==0 || Random.FRand()<Loose)
                    {
                        const double Spread=Spill+Random.FRandRange(3.f,15.f);
                        const FXY Trail=At+D*Spread+Side(D)*Random.FRandRange(-28.f,28.f);
                        Offer(Random,K==0 && bHero ? Fan : Crumb,Trail,D,bHero ? 2 : 4,.88);
                    }
                    if (K==0 && bBench)
                        Offer(Random,Fan,At+Side(D)*ReturnLength+D*5.,D,1,.87);
                }
            }
        };
        if (Id==TEXT("CourtFountain"))
        {
            if (Fountain.IsSet()) FeetAt(FTransform(Fountain.GetValue()));
        }
        else Visit(FName(*Id),FeetAt);
    }

    // Placed edging always faces towards flagstones. Resolve the corresponding floor
    // cell/face so a corridor cannot receive a second band from its structural wall.
    TSet<FIntPoint> Curbs;
    const auto Border = [&](FXY P, FXY D, bool bCurb, double Length)
    {
        // A run is addressed by its wall plane and facing, not the 320 cm kit seam.
        // Adjacent segments enumerate the same jittered stations, each owned by one
        // half-open interval. No fixed left/right pair and no forced minimum per bay.
        const FXY Tangent=Side(D);
        const double Normal=FMath::RoundToDouble(FXY::DotProduct(P-FXY(Origin),D));
        const double Center=FXY::DotProduct(P-FXY(Origin),Tangent);
        const int32 AxisId=FMath::RoundToInt(2.*D.X+5.*D.Y);
        const uint32 LineSalt=HashCombineFast(Salt^uint32(bCurb ? 0xc332u : 0xb994u),
            GetTypeHash(FIntPoint(int32(Normal),AxisId)));
        FRandomStream Line{int32(LineSalt)};
        const double Pitch=StationPitch*Line.FRandRange(.92f,1.08f);
        const double Phase=Line.FRand()*Pitch;
        const double LongWave=WaveLength*Line.FRandRange(.81f,1.19f);
        const double Phi=Line.FRand()*2.*UE_DOUBLE_PI;
        const double Psi=Line.FRand()*2.*UE_DOUBLE_PI;
        const double W=FXY::DotProduct(Wind,D);
        const double AlongWind=FXY::DotProduct(Wind,Tangent);
        const double Base=bCurb ? 17.5 : 10.;
        const double Gate=bCurb ? EdgeChance : WallChance;
        const bool bBed=Mud.Contains(Bin(P+D*Base-FXY(Origin),Grid));
        const double Start=Center-.5*Length;
        const double End=Center+.5*Length;
        const int32 First=FMath::FloorToInt((Start-Phase)/Pitch)-1;
        const int32 Last=FMath::CeilToInt((End-Phase)/Pitch)+1;
        for (int32 I=First; I<=Last; ++I)
        {
            FRandomStream Random{int32(HashCombineFast(LineSalt,GetTypeHash(I)))};
            const double AtDistance=(double(I)+Random.FRandRange(-.31f,.31f))*Pitch+Phase;
            if (AtDistance<Start || AtDistance>=End) continue;
            const double U=AtDistance*(2.*UE_DOUBLE_PI/LongWave);
            const double Exposure=.52+.345*FMath::Sin(U+Phi)+.185*FMath::Sin(2.37*U+Psi)
                +.075*W+Random.FRandRange(-.066f,.066f);
            const double Load=FMath::Clamp(Exposure,0.,1.);
            const double Reach=FMath::SmoothStep(GapFloor,.83,Load);
            const double Contact=(bBed ? 47. : Base)+Random.FRandRange(-1.7f,2.6f);
            const FXY At=P+Tangent*(AtDistance-Center)+D*Contact;
            const bool bBank=Load>GapFloor && Random.FRand()<Gate*(.76+.34*Reach);
            if (!bBank)
            {
                // Never fill every break. The blown-out side occasionally catches a few tips.
                if (Random.FRand()<Loose+.19*Reach)
                    Offer(Random,Load<GapFloor ? Crumb : Fan,At,D,3,.89);
                continue;
            }
            if (bBed)
            {
                Offer(Random,Fan,At,D,3);
                continue;
            }
            const double Rise=.70+.43*Reach+Random.FRandRange(-.042f,.042f);
            Offer(Random,Edge,At,D,2,.91+.12*Reach,Rise);
            const double Flow=AlongWind*29.+Random.FRandRange(-36.f,36.f);
            const double Depth=Spill*(.62+.44*Reach)+Random.FRandRange(-5.f,6.f);
            if (Random.FRand()<SpillChance*(.38+.70*Reach))
                Offer(Random,Fan,At+D*Depth+Tangent*Flow,D,3);
            else if (Random.FRand()<Loose)
                Offer(Random,Crumb,At+D*(Depth+14.)+Tangent*Flow,D,4);
        }
    };
    // The perpendicular kerbs at a planter's outside corner do not share a wall cell.
    // Pair their endpoints so windrows turn the corner instead of stopping halfway.
    TMap<FIntPoint,FXY> Ends;
    Visit(TEXT("HISM_Curb"),[&](const FTransform& T)
    {
        const FXY P(T.GetLocation()), D(T.GetUnitAxis(EAxis::X));
        // Splitting the kerb around a pilaster must not duplicate a whole cell of litter.
        const double Length=Grid*FMath::Abs(T.GetScale3D().Y);
        FXY WallMid=P-D*14.;
        if (Length<Grid-.01)
        {
            const FXY Along=Side(D);
            const double Coord=FXY::DotProduct(Along,WallMid-FXY(Origin));
            WallMid+=Along*((FMath::FloorToDouble(Coord/Grid)+.5)*Grid-Coord);
        }
        Curbs.Add(Bin(WallMid+FXY(24.,24.),48.));
        Border(P,D,true,Length);
        if (Length<Grid-.01) return;
        for (const double Sign : {-1.,1.})
        {
            const FXY Vertex=(P+Side(D)*(Grid*.5*Sign)-FXY(Origin))/Grid;
            const FIntPoint Id(FMath::RoundToInt(Vertex.X),FMath::RoundToInt(Vertex.Y));
            if (const FXY* Other=Ends.Find(Id))
            {
                if (FMath::Abs(FXY::DotProduct(*Other,D))>.1) continue;
                const FXY Joint=FXY(Origin)+FXY(Id.X,Id.Y)*Grid;
                const FXY Bisector=(*Other+D).GetSafeNormal();
                FRandomStream Random(int32(Key(Joint,Salt^0x141u)));
                if (Random.FRand()<=CornerChance)
                {
                    const FXY At=Joint+Bisector*23.;
                    Offer(Random,Pocket,At,Bisector,1,1.07,1.26);
                    Offer(Random,Fan,At-(*Other)*ReturnLength,D,2);
                    Offer(Random,Fan,At-D*ReturnLength,*Other,2);
                }
            }
            else Ends.Add(Id,D);
        }
    });
    Visit(TEXT("HISM_WallCore"),[&](const FTransform& T)
    {
        if (FMath::Abs(T.GetLocation().Z-Origin.Z)>5.) return;
        const FXY D=-FXY(T.GetUnitAxis(EAxis::X));
        const FXY P=FXY(T.GetLocation())+D*80.;
        if (!Curbs.Contains(Bin(P+FXY(24.,24.),48.))) Border(P,D,false,Grid);
    });

    // Concave corners trap material. Test both adjacent faces, never scatter down open seams.
    const auto Corner = [&](FIntPoint C)
    {
        auto Open = [&](FIntPoint N){return Surface.Stone.Contains(N) || Mud.Contains(N);};
        for (int32 X : {-1,1})
        {
            if (Open(C+FIntPoint(X,0))) continue;
            for (int32 Y : {-1,1})
            {
                if (Open(C+FIntPoint(0,Y))) continue;
                const FXY P = FXY(Origin)+FXY(C.X+(X+1)*.5,C.Y+(Y+1)*.5)*Grid;
                FRandomStream Random(int32(Key(P,Salt^0x9a61u)));
                if (Random.FRand()>CornerChance) continue;
                const FXY D=FXY(-X,-Y).GetSafeNormal();
                const bool bTrim = Curbs.Contains(Bin(P-FXY(X*Grid*.5,0.)+FXY(24.,24.),48.))
                    || Curbs.Contains(Bin(P-FXY(0.,Y*Grid*.5)+FXY(24.,24.),48.));
                const FXY At=P+D*(bTrim ? 46. : (Mud.Contains(C) ? 30. : 15.));
                Offer(Random,Pocket,At,D,1,1.13,1.35);
                if (!Mud.Contains(C))
                {
                    Offer(Random,Fan,At+FXY(-X*ReturnLength,0.),FXY(0.,-Y),2);
                    Offer(Random,Fan,At+FXY(0.,-Y*ReturnLength),FXY(-X,0.),2);
                }
            }
        }
    };
    for (const auto& Tile : Paving) Corner(Tile.Key);
    for (FIntPoint Tile : Mud) Corner(Tile);

    // Fair budget across all courts, independent of TMap iteration and HISM insertion order.
    Marks.Sort([](const FMark& A,const FMark& B)
    {
        if (A.Priority!=B.Priority) return A.Priority<B.Priority;
        if (A.Order!=B.Order) return A.Order<B.Order;
        if (A.P.X!=B.P.X) return A.P.X<B.P.X;
        if (A.P.Y!=B.P.Y) return A.P.Y<B.P.Y;
        return A.Kind<B.Kind;
    });
    TArray<FTransform> Groups[KindCount][VariantCount];
    TArray<FXY> SpringCenters;
    Visit(TEXT("HISM_SpringSteps"),[&](const FTransform& T){ SpringCenters.Add(FXY(T.GetLocation())); });
    TArray<FTransform> SpringRills;
    Visit(TEXT("HISM_SpringRillStone"),[&](const FTransform& T){ SpringRills.Add(T); });
    int32 Count=0;
    for (FMark& Mark : Marks)
    {
        if (Count>=Limit) break;
        FTransform Out;
        if (!Surface.Project(Mark,Out)) continue;
        // Trimmed perimeter cells still support brazier litter, but their original
        // grid squares also cover part of the descent. Keep dry drifts off the steps.
        const double MarkPad = Span[Mark.Kind]*Out.GetScale3D().GetAbsMax();
        const double Reach=460.+MarkPad;
        if (SpringCenters.ContainsByPredicate([&](FXY Center)
        {
            const FXY D=FXY(Out.GetLocation())-Center;
            return FMath::Max(FMath::Abs(D.X),FMath::Abs(D.Y))<Reach;
        })) continue;
        // Keep dry leaves off the sunken rectangular reflecting rills in large transition courtyards.
        if (SpringRills.ContainsByPredicate([&](const FTransform& RillTf)
        {
            const FVector Local = RillTf.InverseTransformPosition(Out.GetLocation());
            return FMath::Abs(Local.X) < (242. + MarkPad) && FMath::Abs(Local.Y) < (80. + MarkPad);
        })) continue;
        Groups[Mark.Kind][(Mark.Order>>11)%VariantCount].Add(Out);
        ++Count;
    }
    for (int32 K=0; K<KindCount; ++K)
    {
        for (int32 V=0; V<VariantCount; ++V)
        {
            const auto& Batch=Groups[K][V];
            if (Batch.IsEmpty()) continue;
            const FString Id=FString::Printf(TEXT("leaf_%s%d"),Names[K],V);
            if (FPool* Pool=MakePool(Id,float((*Draw)[K]->AsNumber())))
            {
                Pool->InstancingRandomSeed=int32((Salt^FCrc::StrCrc32(*Id))&0x7fffffffu)|1;
                Pool->bAutoRebuildTreeOnInstanceChanges=false;
                Pool->AddInstances(Batch,false,true,false);
            }
        }
    }
}
}

