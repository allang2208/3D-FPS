#pragma once

#include "CoreMinimal.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"

namespace HedgeMazeGardenArt
{
// All measurements in centimetres. Fwd is directed into the wall. A face
// occupies a half-open interval, with the positive end owning the corner.
struct FWallCuts
{
    static constexpr double FaceInset = 15.7;
    static constexpr double InsideTrim = 24.;
    static constexpr double Reveal = 200.;
    static constexpr double PillarExclusion = 62.;
    TSet<FIntPoint> Sockets;
    // Half-grid keys distinguish the actual two doorway faces from room
    // cells merely touched by the outside of an orthogonal corridor bend.
    TSet<FIntPoint> OpenFaces;
    TMap<FIntPoint,FVector> Returns;
    FVector Origin;
    double Grid;
    FWallCuts(FVector Base, double CellSize) : Origin(Base), Grid(CellSize) {}

    FIntPoint Key(const FVector& P) const
    {
        const FVector V=(P-Origin)*(2./Grid);
        return FIntPoint(FMath::RoundToInt(V.X),FMath::RoundToInt(V.Y));
    }
    void ReserveGate(const FVector& P, const FVector& Fwd, bool bDock)
    {
        const FVector Along(-Fwd.Y,Fwd.X,0.);
        for (double Sign : {-1.,1.})
        {
            const FVector End=P+Along*(Sign*Grid);
            Sockets.Add(Key(End));
            OpenFaces.Add(Key(P+Along*(Sign*.5*Grid)));
            if (!bDock) Returns.Add(Key(End+Fwd*(.5*Grid)),Fwd);
        }
    }
    struct FSpan
    {
        double Start=0., End=0.;
        bool bInner=false, bOuter=false, bKeepClear=false, bReturn=false;
    };
    FSpan Resolve(const TMap<FIntPoint,int32>& Cells, FIntPoint Cell, FIntPoint Dir,
                  const FVector& P, const FVector& Along) const
    {
        const FIntPoint Tangent(-Dir.Y,Dir.X);
        const FVector* Return=Returns.Find(Key(P));
        FSpan Span;
        for(int32 Sign : {-1,1})
        {
            double& Trim=Sign<0 ? Span.Start : Span.End;
            const FVector End=P+Along*(Sign*Grid*.5);
            if(Sockets.Contains(Key(End)))
            {
                Span.bKeepClear=true;
                if(Return && FVector::DotProduct(*Return, Along)*Sign < -.99)
                {
                    Trim=Reveal;
                    Span.bReturn=true;
                }
                continue;
            }
            const FIntPoint Adj=Cell+Tangent*Sign;
            if(!Cells.Contains(Adj))
            {
                Trim=InsideTrim;
                Span.bInner=Sign>0;
                Span.bKeepClear=true;
            }
            else if(Cells.Contains(Adj+Dir))
            {
                // The outside arc bridges the two displaced planes around
                // the empty quadrant. No extra strip lies on either plane.
                if(Sign>0) Span.bOuter=true;
                Span.bKeepClear=true;
            }
        }
        return Span;
    }
};

struct FWallFoliage
{
    using FPool = UHierarchicalInstancedStaticMeshComponent;
    FPool* Leaves[3]={};
    FPool* Curtains[4]={};
    FPool* Crown[2]={};
    int32 Seed=0;
    static void Put(FPool* Pool, const FVector& P, const FRotator& R, const FVector& S)
    {
        if(Pool) Pool->AddInstance(FTransform(R,P,S),true);
    }
    void Bay(const FVector& At,double Angle,double Width,double Height,FIntPoint Cell,
             int32 FaceIndex,bool bRoom,bool bKeepClear,bool bPillar,bool bCrownOnly=false) const
    {
        if(Width<1.) return;
        const FRotator Rot(0.,Angle,0.);
        const FVector Along(-Rot.Vector().Y,Rot.Vector().X,0.);
        const int32 Across=FaceIndex<2 ? Cell.X : Cell.Y;
        const int32 Station=FaceIndex<2 ? Cell.Y : Cell.X;
        const uint32 Line=HashCombineFast(uint32(Seed)^0x46be13u,GetTypeHash(FIntPoint(Across,FaceIndex)));
        FRandomStream Local{int32(HashCombine(Line,GetTypeHash(Station)))};
        const FVector Top=At+FVector(0.,0.,Height);
        const double Phase=double(Line&65535u)*(2.*UE_PI/65536.);
        const double Mass=.5+.32*FMath::Sin(Station*.89+Phase)+.18*FMath::Cos(Station*1.58-Phase);
        const auto Patch=[&](double Mid,double Span)
        {
            if(Span<20.) return;
            const double ScaleY=Span/320.;
            Put(Crown[Local.RandRange(0,1)],Top+Along*Mid,Rot,
                FVector(1.,ScaleY,Local.FRandRange(.82f,1.12f)));
            if(bCrownOnly) return;
            if(Span>68.)
            {
                Put(Leaves[Local.RandRange(0,2)],At+Along*Mid,Rot,
                    FVector(1.,ScaleY,Local.FRandRange(.93f,1.07f)));
            }
            if(Curtains[0] && !bPillar && Span>175. && Mass>(bRoom ? .16 : .28))
            {
                const int32 Shape=bKeepClear ? 2 : Mass>.64 ? (Local.FRand()<.54f?0:3) : Local.RandRange(1,2);
                const FVector Root=Top+Rot.RotateVector(FVector(-21.,Mid+Local.FRandRange(-11.f,11.f),-14.));
                Put(Curtains[Shape],Root,Rot,FVector(bRoom?1.:.84,ScaleY*(bKeepClear?.72:.93),.74+.34*Mass));
            }
        };
        if(bPillar)
        {
            const double Free=Width*.5-FWallCuts::PillarExclusion;
            const double Mid=Width*.5-Free*.5;
            Patch(-Mid,Free);
            Patch(Mid,Free);
        }
        else Patch(0.,Width);
    }
};

// Ivy grows along exposed runs rather than at the centre of each 320 cm grid cell.
// One style is a whole connected spray. Combine the long leader, horizontal
// shelf, trailing fork and small cling at construction time; never tick vines.
struct FVineRuns
{
    using FPool = FWallFoliage::FPool;
    static constexpr int32 Styles=16;
    FPool* Pools[Styles]={};
    int32 Seed=0;
    bool bEnabled=false;
    int32 Placed=0;
    struct FStrip
    {
        int32 Face,Line;
        double Lo,Hi,Top;
        bool bRoom;
    };
    TArray<FStrip> Strips;
    // One compact projected footprint per rooted vine. The receiver's UV0
    // is a column of the eight-wide V49 atlas. Project in the wall basis,
    // independent of room position, gate order or the camera.
    static constexpr int32 NumFootprints=3;
    static constexpr int32 DataStride=5;
    static constexpr int32 DataCount=NumFootprints*DataStride;
    bool bShade=false;
    struct FFootprint
    {
        double Along,Top,Width,Drop;
        int32 Style;
    };
    TMap<FIntVector,TArray<FFootprint>> Lines;
    static FIntVector Plane(const FVector& N,const FVector& Pos)
    {
        return FIntVector(FMath::RoundToInt(N.X),FMath::RoundToInt(N.Y),FMath::RoundToInt(N|Pos));
    }
    void BindShade(FPool* Body,int32 Column) const
    {
        if (!bShade || !Body || Body->GetInstanceCount()==0) return;
        const int32 Count=Body->GetInstanceCount();
        for (int32 I=0;I<Count;++I)
        {
            FTransform T;
            if (!Body->GetInstanceTransform(I,T,true)) continue;
            const FVector N=T.GetRotation().GetForwardVector();
            const auto* Line=Lines.Find(Plane(N,T.GetLocation()));
            if (!Line) continue;
            const double At=T.GetLocation()|FVector(-N.Y,N.X,0.);
            const double Width=T.GetScale3D().Y*(Column<6 ? 320. : 112.);
            const double Height=T.GetScale3D().Z*960.;
            const double Top=T.GetLocation().Z+Height;
            const FFootprint* Best[NumFootprints]={};
            double Area[NumFootprints]={};
            // Bound cost in tightly overgrown stretches. Disjoint walls
            // sharing a plane never contribute to another room's shadow.
            for (const auto& V : *Line)
            {
                const double W=FMath::Min(At+.5*Width,V.Along+.5*V.Width)-FMath::Max(At-.5*Width,V.Along-.5*V.Width);
                if (W<=0.) continue;
                const double H=FMath::Min(Top,V.Top)-FMath::Max(Top-Height,V.Top-V.Drop);
                double Score=W*H;
                if (Score<=Area[NumFootprints-1]) continue;
                const FFootprint* Candidate=&V;
                for (int32 Slot=0;Slot<NumFootprints;++Slot)
                    if (Score>Area[Slot])
                    {
                        Swap(Score,Area[Slot]);
                        Swap(Candidate,Best[Slot]);
                    }
            }
            if (!Best[0]) continue;
            float Packed[DataCount]={};
            for (int32 Slot=0;Slot<NumFootprints && Best[Slot];++Slot)
            {
                const FFootprint& V=*Best[Slot];
                float* D=Packed+Slot*DataStride;
                D[0]=float(8.*Width/V.Width);
                D[1]=float(.5+(At-V.Along-(Column+.5)*Width)/V.Width);
                D[2]=float(Height/V.Drop);
                D[3]=float((V.Top-Top)/V.Drop);
                D[4]=float(V.Style+1);
            }
            Body->SetCustomData(I,TArrayView<const float>(Packed,DataCount),false);
        }
        Body->MarkRenderStateDirty();
    }

    static FVector Normal(int32 Face)
    {
        switch(Face)
        {
            case 0:return FVector(1.,0.,0.);
            case 1:return FVector(-1.,0.,0.);
            case 2:return FVector(0.,1.,0.);
            default:return FVector(0.,-1.,0.);
        }
    }
    void Collect(const FVector& At, int32 Face, double Width, double Height, bool bRoom, bool bPillar)
    {
        if (!bEnabled || Width<57.) return;
        const FVector N=Normal(Face);
        const int32 Line=FMath::RoundToInt(At | N);
        const double Mid=At | FVector(-N.Y,N.X,0.);
        const double Lo=Mid-.5*Width, Hi=Mid+.5*Width;
        if (!bPillar)
        {
            Strips.Add(FStrip{Face,Line,Lo,Hi,At.Z+Height,bRoom});
            return;
        }
        // Split ~5 cm outside the broadest capital. No adjacent run may grow
        // through the reserved interval, even if the pillar starts on a joint.
        constexpr double Gap=FWallCuts::PillarExclusion;
        Strips.Add(FStrip{Face,Line,Lo,Mid-Gap,At.Z+Height,bRoom});
        Strips.Add(FStrip{Face,Line,Mid+Gap,Hi,At.Z+Height,bRoom});
    }
    // Nominal envelopes in centimetres authored in PlanA50/build.py. All LODs
    // fit inside these limits. Only vary the width moderately on slim reveals.
    void Hang(FRandomStream& Stream, const FVector& Base, double Yaw, double Length, double Centre,
              int32 Family, int32& Previous, double MaxDrop, double Sink)
    {
        static constexpr double Widths[Styles]={164,132,181,149,336,357,304,371,208,255,236,204,72,80,84,70};
        static constexpr double Drops[Styles]={493,382,538,429,179,213,159,232,315,362,294,334,136,169,192,125};
        if (Length<58. || MaxDrop<82.) return;
        if (Length<122.) Family=3;
        else if (Length<190. && Family!=3) Family=0;
        else if (Length<246. && Family==1) Family=2;
        if (MaxDrop<315. && Family==0) Family=(Length>=246.)?1:3;
        int32 Style=4*Family+Stream.RandRange(0,3);
        if (Style==Previous) Style=4*Family+(Style+Stream.RandRange(1,3))%4;
        const double W=FMath::Min(Length-4.,Widths[Style]*Stream.FRandRange(.85f,1.12f));
        const double H=FMath::Min(MaxDrop,Drops[Style]*Stream.FRandRange(.76f,1.13f));
        if (W<.60*Widths[Style] || H<.54*Drops[Style]) return;
        const FRotator Rot(0.,Yaw,0.);
        const double T=FMath::Clamp(Centre,W*.5+2.,Length-W*.5-2.);
        const FVector P=Base+Rot.RotateVector(FVector(Stream.FRandRange(-2.6f,1.2f),T,-Sink));
        FWallFoliage::Put(Pools[Style],P,Rot,FVector(1.,W/Widths[Style],H/Drops[Style]));
        if (bShade)
        {
            const FVector N=Rot.Vector();
            Lines.FindOrAdd(Plane(N,Base)).Add(FFootprint{P|FVector(-N.Y,N.X,0.),P.Z,W,H,Style});
        }
        Previous=Style;
        ++Placed;
    }
    void Dress(const FStrip& S)
    {
        const double Len=S.Hi-S.Lo;
        if (Len<58.) return;
        const FVector N=Normal(S.Face);
        const FVector Along(-N.Y,N.X,0.);
        const FVector P=N*double(S.Line)+Along*S.Lo+FVector(0.,0.,S.Top);
        const double Yaw=N.Rotation().Yaw;
        const uint32 Line=HashCombine(uint32(Seed)^0x508219u,GetTypeHash(FIntPoint(S.Face,S.Line)));
        FRandomStream R{int32(HashCombine(Line,GetTypeHash(FMath::RoundToInt(S.Lo))))};
        int32 Prev[4]={-1,-1,-1,-1};
        const auto Add=[&](int32 Type,double Where,double Z,double Drop)
        {
            Hang(R,P,Yaw,Len,Where,Type,Prev[Type],Drop,Z);
        };
        if (Len<155.)
        {
            Add(3,Len*.5,R.FRandRange(6.f,50.f),211.);
            return;
        }
        // Top mass follows uneven natural intervals. Groups have side shoots
        // which break the outline at a different height from their parent.
        const double Phase=R.FRandRange(0.f,6.28f);
        double Cursor=FMath::Min(Len*.50,double(R.FRandRange(66.f,167.f)));
        const int32 Limit=FMath::Max(1,FMath::CeilToInt(Len/185.));
        int32 LastLong=-3;
        int32 LastType=-1;
        for(int32 J=0;J<Limit && Cursor<Len-24.;++J)
        {
            const double Wave=.50+.30*FMath::Sin(.0073*Cursor+Phase)+.20*FMath::Cos(.0147*Cursor-Phase);
            const bool bRich=Wave>.42;
            const int32 Main=(LastType!=1 && (bRich || R.FRand()<.63f))?1:2;
            const double Shift=R.FRandRange(-.33f,.33f);
            const bool bLong=(J-LastLong>=2 && R.FRand()<(bRich ? .92f:.46f));
            const double Sign=R.FRand()<.5f?-1.:1.;
            Add(Main,Cursor,R.FRandRange(3.f,31.f),351.);
            if (bLong)
            {
                Add(0,Cursor+Sign*R.FRandRange(31.f,108.f),R.FRandRange(12.f,78.f),S.bRoom?565.:478.);
                LastLong=J;
            }
            else if (bRich || R.FRand()<.42f)
                Add(3,Cursor+Sign*R.FRandRange(40.f,127.f),R.FRandRange(59.f,189.f),221.);
            if (bRich && Len>295. && R.FRand()<(S.bRoom ? .74f:.43f))
                Add(2,Cursor-Sign*R.FRandRange(65.f,152.f),R.FRandRange(116.f,243.f),323.);
            LastType=Main;
            Cursor+=FMath::Max(186.,(S.bRoom?270.:302.)+Shift*204.+(bRich?-27.:35.));
        }
        if (Len>310. && Cursor-Len<72.)
            Add(3,Len-R.FRandRange(36.f,89.f),R.FRandRange(8.f,126.f),210.);
    }
    void Portal(const FVector& At,const FVector& Fwd,double Yaw,FIntPoint Cell,bool bClosed,bool bDock)
    {
        if (!bEnabled) return;
        FRandomStream R{int32(HashCombine(uint32(Seed)^0x50ca90u,GetTypeHash(Cell)))};
        const FVector Right(-Fwd.Y,Fwd.X,0.);
        const FVector Top=At+FVector(0.,0.,960.);
        int32 Prev=-1;
        if (bClosed)
        {
            // Stop 50 cm above the arch and the raised grille. No foliage spans an open arch.
            const double U=R.FRandRange(172.f,468.f);
            Hang(R,Top-Right*318.,Yaw,636.,U,1,Prev,253.,7.);
            Hang(R,Top-Right*318.,Yaw,636.,636.-U,2,Prev,306.,50.);
            Hang(R,Top+Fwd*160.+Right*232.,Yaw+180.,464.,R.FRandRange(131.f,335.f),1,Prev,248.,19.);
        }
        for (double Sign:{-1.,1.})
        {
            const FVector Shoulder=Top+Right*(Sign*320.);
            if (!bClosed && !bDock)
            {
                // Fwd distance 68..200 cm measured on the side of the jamb.
                const FVector Begin=Shoulder+Fwd*(Sign>0.?200.:68.);
                Hang(R,Begin,Yaw+Sign*90.,132.,66.,3,Prev,205.,R.FRandRange(9.f,90.f));
            }
            if (R.FRand()<.80f)
            {
                // Adjacent wall face outside both stone caps. Do not touch the lantern sockets.
                const FVector Begin=Shoulder+Right*(Sign>0.?6.:-97.);
                Hang(R,Begin,Yaw,91.,45.,3,Prev,193.,R.FRandRange(207.f,323.f));
            }
        }
    }
    void Finish()
    {
        if (!bEnabled || Strips.IsEmpty())return;
        Strips.Sort([](const FStrip& A,const FStrip& B){
            if(A.Face!=B.Face)return A.Face<B.Face;
            if(A.Line!=B.Line)return A.Line<B.Line;
            return A.Lo<B.Lo;
        });
        FStrip Run=Strips[0];
        for(int32 I=1;I<Strips.Num();++I)
        {
            const FStrip& S=Strips[I];
            if(S.Face==Run.Face && S.Line==Run.Line && S.bRoom==Run.bRoom &&
               FMath::Abs(S.Lo-Run.Hi)<.1 && FMath::Abs(S.Top-Run.Top)<.1)
                Run.Hi=S.Hi;
            else {Dress(Run);Run=S;}
        }
        Dress(Run);
    }
};

// Per-run plant placements. The rigid sleeve, crowns and lantern vine are shared.
// No draw from the layout RNG. Only plants inside one bay are transformed together.
struct FWallCover
{
    using FPool = UHierarchicalInstancedStaticMeshComponent;
    static constexpr int32 NumStyles = 8;
    FPool* Body[NumStyles] = {};
    FPool* Leaf[NumStyles] = {};
    int32 Seed = 0;
    int32 Bays = 0, ShortReturns = 0, Pillars = 0, Turns = 0, Gates = 0, Headers = 0;

    bool Ready() const
    {
        for (int32 I=0; I<NumStyles; ++I)
            if (!Body[I] || !Leaf[I]) return false;
        return true;
    }

    static void Plant(FPool* Pool, const FVector& P, double Yaw, double W, double H=960., double D=1.)
    {
        FWallFoliage::Put(Pool,P,FRotator(0.,Yaw,0.),FVector(D,W,H/960.));
    }

    // Narrow forms are actually grown 112 cm wide, including outer leaf tips.
    void Flank(const FVector& P,double Yaw,double Width,uint32 Salt,double Height=960.) const
    {
        Plant(Leaf[6+(Salt&1u)],P,Yaw,Width/112.,Height);
    }

    void Wall(const FVector& At, double Yaw, double Width, FIntPoint Cell, int32 Face,
              const FWallCuts::FSpan& Cut, bool bPillar, bool bNear)
    {
        const int32 Across=Face<2 ? Cell.X : Cell.Y;
        const int32 Along=Face<2 ? Cell.Y : Cell.X;
        const uint32 Line=HashCombineFast(uint32(Seed)^0x9d714b3u,GetTypeHash(FIntPoint(Across,Face)));
        // Station numbers are consecutive. Avalanche them before taking high bits
        // for plant selection, otherwise many neighbours share the same pattern.
        const uint32 Hash=HashCombine(Line,GetTypeHash(Along));
        // Alternate disjoint sets of three, so adjacent full panels cannot repeat.
        const int32 I=Width<185. ? 6+int32(Hash&1u)
            : 3*int32((uint32(Along)^Line)&1u)+int32((Hash>>3)%3u);
        const FVector Axis=FRotator(0.,Yaw,0.).RotateVector(FVector::RightVector);
        const double Scale=Width/(I<6 ? 320. : 112.);
        Plant(Body[I],At,Yaw,Scale);
        ++Bays;
        if (Cut.bReturn) ++ShortReturns;
        if (bPillar)
        {
            ++Pillars;
            const double Free=Width*.5-FWallCuts::PillarExclusion;
            const double Mid=Width*.5-Free*.5;
            Flank(At-Axis*Mid,Yaw,Free,Hash);
            Flank(At+Axis*Mid,Yaw,Free,Hash^1u);
            return;
        }
        // A short, irregular overlap on the tangent of a continuous plane. Only
        // leaves move: the structural endpoints and vertex displacement pins stay put.
        // These meshes have an inset of 7-12 cm on each side before scaling.
        const bool bContinuous = !bNear && !Cut.bKeepClear && Width>=319.;
        const double Minus = bContinuous ? 8.+double((Hash>>6)%26u) : 0.;
        const double Plus = bContinuous ? 8.+double((Hash>>15)%26u) : 0.;
        const FVector PlantAt = At + Axis*((Plus-Minus)*.5);
        const double PlantWidth = Scale*(Width+Minus+Plus)/Width;
        const double Height = 938.+double((Hash>>21)%53u);
        Plant(Leaf[I],PlantAt,Yaw,PlantWidth,Height);
        if (Cut.bInner || Cut.bOuter)
        {
            // Dress just the positive end. Keep the rounded corner intact and stay
            // within its trimmed face. Never bridge a right angle with a flat card.
            ++Turns;
            if (Width>=180.)
                Flank(At+Axis*(Width*.5-42.)+FVector(0.,0.,140.+double((Hash>>9)%175u)),Yaw,70.,Hash^1u,505.);
        }
        else if (bContinuous && (Hash>>9)%7u==0u)
        {
            // Only the owner of the positive station grows across a plain seam.
            // A neighbouring plinth starts 98 cm from the seam, beyond these 38 cm.
            Flank(At+Axis*(Width*.5)+FVector(0.,0.,38.+double((Hash>>9)%267u)),Yaw,76.,Hash,542.);
        }
    }

    void Portal(const FVector& P, const FVector& Fwd, double Yaw, FIntPoint Cell, bool bClosed, bool bDock)
    {
        ++Gates;
        const FVector Right(-Fwd.Y,Fwd.X,0.);
        const uint32 H=HashCombineFast(uint32(Seed)^0x79c11u,GetTypeHash(Cell));
        for (double Side : {-1.,1.})
        {
            const uint32 S=H^(Side<0.?1u:0u);
            if (!bDock && !bClosed)
            {
                // Open portal blends into the corridor at 68 cm. The ordinary
                // return starts at 200. Keep the lantern column and the arch clear.
                Flank(P+Fwd*134.+Right*(Side*320.),Yaw+Side*90.,124.,S);
            }
            if (bClosed)
            {
                // On the room side the rigid cheeks extend from 251 to 320 cm.
                Flank(P+Right*(Side*292.)+FVector(0.,0.,349.),Yaw,53.,S,587.);
            }
        }
        if (bClosed)
        {
            ++Headers;
            // Both sides of the fitted lintel. The underside stays above 5.55 m.
            for (double Side : {-1.,1.})
            {
                const uint32 J=H+(Side>0.?1u:0u);
                Plant(Leaf[J%6],P+Right*(Side*157.)+FVector(0.,0.,555.),Yaw,.975,408.);
                Plant(Leaf[(J+3)%6],P+Fwd*160.+Right*(Side*118.)+FVector(0.,0.,555.),Yaw+180.,.73,408.);
            }
        }
    }
};

// Separate, nonblocking render pools; samples depend only on the run, cell and face.
// X points out of the walkable area, Y along a wall. No random draws from the room solver.
struct FWallLayers
{
    using FPool = UHierarchicalInstancedStaticMeshComponent;

    FPool* Bank[2] = {};
    FPool* Climber[2] = {};

    FPool* Skirt = nullptr;
    FPool* Windfall = nullptr;
    int32 LastGardenX = 1;
    int32 Seed = 0;

    // Longitudinal progression follows the solved hub-to-hub distance, not the
    // shuffled identities of the six courts. The vault retains a formal approach.
    float Age(int32 X) const
    {
        return FMath::SmoothStep(4.f, float(FMath::Max(LastGardenX, 5)), float(X));
    }

    FRandomStream Stream(FIntPoint Cell, int32 Face, uint32 Salt) const
    {
        return FRandomStream(int32(HashCombineFast(HashCombineFast(GetTypeHash(Cell), uint32(Seed)), Salt+uint32(Face))));
    }

    void Wall(FIntPoint Cell, int32 Face, FVector Origin, double Yaw, bool bSoil, bool bNearGate, bool bHub) const
    {
        FRandomStream R = Stream(Cell, Face, 0xb78631u);
        const float Depth = Age(Cell.X);
        const FRotator Rot(0., Yaw, 0.);
        auto Layer = [&](FPool* Pool, double Inset, double Y, double Z, FVector Scale)
        {
            if (Pool)
            {
                Pool->AddInstance(FTransform(Rot, Origin + Rot.RotateVector(FVector(Inset,Y,Z)), Scale),true);
            }
        };

        if (bSoil && !bNearGate)
        {
            const float Size=R.FRandRange(.92f,1.40f);
            Layer(Bank[R.RandRange(0,1)],-88.,R.FRandRange(-37.f,37.f),10.,FVector(1.16,Size,Size));
        }

        FRandomStream Detail = Stream(Cell, Face, 0x721b00u);
        if (bNearGate) return;
        // One occasional falling leaf per selected bed, driven by a shared
        // vertex shader. The mesh's authored bounds include the full descent.
        FRandomStream Air = Stream(Cell, Face, 0x2022fu);
        if (bSoil && Windfall && Air.FRand() < (bHub ? .31f : .10f + Depth*.15f))
        {
            const float Shift = Air.FRandRange(-52.f,52.f);
            // Use a translation-only matrix. The vertex shader can then recover the
            // anchor exactly from world position minus undeformed mesh position.
            Windfall->AddInstance(FTransform(Origin+Rot.RotateVector(FVector(-122.,Shift,226.))),true);
        }
        if (bSoil)
        {
            const double Spread = Detail.FRandRange(.82f,1.28f);
            const double PatchHeight = Detail.FRandRange(.72f,1.12f);
            Layer(Skirt,-216.,Detail.FRandRange(-40.f,40.f),9.,FVector(1.,Spread,PatchHeight));
        }
        const int32 Along = Face < 2 ? Cell.Y : Cell.X;
        const bool bReveal = bHub && Face == 0;
        if (bReveal ? (Along==-3 || Along==2) : Detail.FRand() < (bSoil ? .17f+.32f*Depth : .06f+.10f*Depth))
        {
            const int32 Type = bReveal ? (Along < 0 ? 0 : 1) : Detail.RandRange(0,1);
            const double HeightScale = bReveal && Along == -3 ? 1.16 : Detail.FRandRange(.64f,1.11f);
            const double Width = bSoil ? Detail.FRandRange(.8f,1.12f) : .66;
            Layer(Climber[Type],0.,Detail.FRandRange(-38.f,38.f),bSoil ? 6. : 0.,FVector(bSoil ? 1. : .60,Width,HeightScale));
        }
    }
};
}
