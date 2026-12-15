#include "ArtisanRefitWall.h"
#include "ArtisanRefitProbe.h"
#include "Components/DynamicMeshComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "Engine/Texture2D.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "PreviewScene.h"

namespace RefitRelief
{
using namespace UE::Geometry;
constexpr int32 Side=20;
constexpr int32 Ring=4*Side;
constexpr double Half=Side*.5;
constexpr float Tau=2.f*PI;
constexpr float Bevel=.015f;
// Double the moving stroke without raising the resting face or shifting the seams.
constexpr float TravelScale=2.f;
constexpr TCHAR SatinPath[]=TEXT("/Game/UI/GunsmithWorkbench/ArtisanRefit/M_ArtisanTileSatinR8.M_ArtisanTileSatinR8");
constexpr TCHAR WavePath[]=TEXT("/Game/UI/GunsmithWorkbench/ArtisanRefit/M_ArtisanTileWaveR20.M_ArtisanTileWaveR20");

// Counter-clockwise room coordinates. Increasing column 19 on one wall leads
// directly into column 0 of the next, without reversing the propagation phase.
FVector Point(int32 Wall,double U,double Z,double Lift)
{
    const double X=Half-Lift,Y=U-Half;
    switch(Wall)
    {
        case 0:return FVector( X, Y,Z-Half);
        case 1:return FVector(-Y, X,Z-Half);
        case 2:return FVector(-X,-Y,Z-Half);
        default:return FVector(Y,-X,Z-Half);
    }
}

FVector2f Matte(float Value,float Row)
{
    return FVector2f(FMath::Clamp(Value/180.f,.02f,.98f),Row);
}

// The studio uses an unlit, exposure-independent surface for its interior.
// One immutable lookup texture provides dry graphite grain and warm brass.
// Vertex UVs select tone, including the moving contact shadow below a high tile.
UTexture2D* MakeFinish()
{
    constexpr int32 W=512,H=256;
    TArray<FColor> Pixels;
    Pixels.SetNumUninitialized(W*H);
    FRandomStream Noise(15307);
    for(int32 Y=0;Y<H;++Y)
    {
        for(int32 X=0;X<W;++X)
        {
            const float Ramp=float(X)/(W-1);
            const float Grain=Noise.FRandRange(-2.8f,2.8f);
            const float L=180.f*Ramp+Grain;
            const float Metal=74.f+176.f*Ramp+Grain;
            Pixels[Y*W+X]=Y<200?
                FColor(uint8(FMath::Max(0.f,L)),uint8(FMath::Max(0.f,L)),uint8(FMath::Max(0.f,L+1.f)),255):
                FColor(uint8(Metal),uint8(.83f*Metal),uint8(.56f*Metal),255);
        }
    }
    auto* Finish=UTexture2D::CreateTransient(W,H,PF_B8G8R8A8,NAME_None,
        TConstArrayView64<uint8>(reinterpret_cast<const uint8*>(Pixels.GetData()),Pixels.Num()*sizeof(FColor)));
    if(Finish)
    {
        Finish->SRGB=true;
        Finish->Filter=TF_Bilinear;
        Finish->AddressX=TA_Clamp;
        Finish->AddressY=TA_Clamp;
        Finish->NeverStream=true;
        Finish->UpdateResource();
    }
    return Finish;
}

struct FBuilder
{
    FDynamicMesh3 Mesh;
    FDynamicMeshUVOverlay* UV;
    FDynamicMeshUVOverlay* Grid;
    FDynamicMeshUVOverlay* Shape;
    FDynamicMeshUVOverlay* Steps;
    FDynamicMeshNormalOverlay* Normals;

    FBuilder()
    {
        Mesh.EnableAttributes();
        Mesh.Attributes()->SetNumUVLayers(4);
        UV=Mesh.Attributes()->PrimaryUV();
        Grid=Mesh.Attributes()->GetUVLayer(1);
        Shape=Mesh.Attributes()->GetUVLayer(2);
        Steps=Mesh.Attributes()->GetUVLayer(3);
        Normals=Mesh.Attributes()->PrimaryNormals();
    }
    void Vertex(FVector P,FVector3f Normal,FVector2f Tex,float Band=0.f)
    {
        // All four overlay indices follow the vertex ID. The local grain
        // coordinates stay fixed when the height and neighbour data change.
        Mesh.AppendVertex(P);
        UV->AppendElement(Tex);
        const float U=float(P.X*Normal.Y-P.Y*Normal.X+Half);
        Grid->AppendElement(FVector2f(Normal.Y==0.f?U:U-Side,float(P.Z+Half)));
        Shape->AppendElement(FVector2f(0.f,Band));
        Steps->AppendElement(FVector2f::ZeroVector);
        Normals->AppendElement(Normal);
    }
    void Triangle(int32 A,int32 B,int32 C)
    {
        const FIndex3i Indices(A,B,C);
        const int32 ID=Mesh.AppendTriangle(Indices);
        UV->SetTriangle(ID,Indices);
        Grid->SetTriangle(ID,Indices);
        Shape->SetTriangle(ID,Indices);
        Steps->SetTriangle(ID,Indices);
        Normals->SetTriangle(ID,Indices);
    }
    void Face(int32 V)
    {
        // Same inward-facing winding as the room's -X quad.
        Triangle(V,V+2,V+1);
        Triangle(V+1,V+2,V+3);
    }

    // Four pairs of front vertices give the top shadow a soft falloff. The
    // second ring forms the bevel, the third stays seated against the wall.
    int32 Block(int32 Wall,int32 Col,int32 Row,float Tone)
    {
        const int32 Start=Mesh.VertexCount();
        const FVector3f Normal(Point(Wall,0,0,1)-Point(Wall,0,0,0));
        const double L=Col+(Col==0?.038:.0045);
        const double R=Col+1.-(Col==Side-1?.038:.0045);
        for(int32 Band=0;Band<3;++Band)
        {
            const double Inset=Band==0?Bevel:0.;
            const double H=Band==2?0.:(Band==0?.05:.05-Bevel);
            const double Levels[]={.9955-Inset,.885,.665,.0045+Inset};
            for(int32 I=0;I<4;++I)
            {
                const auto Tex=Matte(Band==2?15.f:Tone,.06f+I*.20f);
                Vertex(Point(Wall,L+Inset,Row+Levels[I],H),Normal,Tex,float(Band));
                Vertex(Point(Wall,R-Inset,Row+Levels[I],H),Normal,Tex,float(Band));
            }
        }
        for(int32 I=0;I<3;++I)Face(Start+2*I);
        constexpr int32 Loop[]={0,2,4,6,7,5,3,1,0};
        for(int32 Band=0;Band<2;++Band)
            for(int32 I=0;I<8;++I)
            {
                const int32 A=Start+Band*8+Loop[I],B=Start+Band*8+Loop[I+1];
                Triangle(B,A,A+8);
                Triangle(B,A+8,B+8);
            }
        return Start;
    }

    int32 BrassLip(int32 Wall,int32 Col,int32 Row)
    {
        const int32 Start=Mesh.VertexCount();
        const FVector3f Normal(Point(Wall,0,0,1)-Point(Wall,0,0,0));
        for(double Level:{.041,.021})
            for(double X:{.037,.963})
                Vertex(Point(Wall,Col+X,Row+Level,.053),Normal,FVector2f(.6f,.91f));
        Face(Start);
        return Start;
    }
};
}

void FArtisanRefitWall::Create(FPreviewScene& Scene,UMaterialInterface& Parent)
{
    using namespace RefitRelief;
#if WITH_EDITOR
    bRequestWave=!(IsRunningCommandlet()&&FParse::Param(FCommandLine::Get(),TEXT("RefitCpuWall")));
#endif
    FinishLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(
        FSoftObjectPath(bRequestWave?WavePath:SatinPath));
    auto* Texture=MakeFinish();
    if(!Texture)return;
    FBuilder Builder;
    Tiles.Reserve(Ring*Side);
    FRandomStream Random(121206);
    for(int32 Row=0;Row<Side;++Row)
    {
        for(int32 K=0;K<Ring;++K)
        {
            const int32 Wall=K/Side,Col=K%Side;
            const float U=(Col+.5f)/Side,V=(Row+.5f)/Side;
            const float Margin=FMath::Min(U,1.f-U);
            const float Weight=FMath::SmoothStep(.05f,.338f,Margin);
            const float Seed=Random.FRand();
            // Broad left-hand wash, darker right return. The two narrow bands
            // next to the displayed corner are quiet behind the centre item.
            const float Spot=FMath::Max(0.f,1.f-FMath::Square((U-.74f)/.46f)-FMath::Square((V-.33f)/.39f));
            const float Base=(Wall%2)?58.f+51.f*Spot*Spot:43.f+24.f*(1.f-U)+11.f*V;
            auto& Tile=Tiles.AddDefaulted_GetRef();
            Tile.Shade=Base+Random.FRandRange(-4.f,4.f);
            const float High=FMath::SmoothStep(.4f,.97f,Seed);
            Tile.Rest=.022f+Weight*(.004f+.219f*High);
            Tile.Gain=(.009f+.135f*Weight)*(.34f+.66f*Seed);
            if(Col==0||Col==Side-1)Tile.Gain=0.f;
            // Eight crests wind around the perimeter. Precompute the spatial
            // part once; only two trigonometric evaluations per time step.
            const float Offset=Tau*(8.f*(K+.5f)/Ring-.92f*V)+.16f*(Seed-.5f);
            FMath::SinCos(&Tile.WaveY,&Tile.WaveX,Offset);
            Tile.First=Builder.Block(Wall,Col,Row,Tile.Shade);
            if(Weight>.27f&&Seed>.52f&&Row>0&&Random.FRand()<.115f)
                Tile.Strip=Builder.BrassLip(Wall,Col,Row);
        }
    }

    Surface=NewObject<UDynamicMeshComponent>(GetTransientPackage(),NAME_None,RF_Transient);
    Surface->SetMobility(EComponentMobility::Movable);
    Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Surface->SetGenerateOverlapEvents(false);
    Surface->SetTransientDeferCollisionUpdates(true);
    Surface->SetCanEverAffectNavigation(false);
    Surface->SetEnableRaytracing(false);
    Surface->SetVisibleInRayTracing(false);
    Surface->bAffectDistanceFieldLighting=false;
    Surface->SetCastShadow(false);
    Surface->SetReceivesDecals(false);
    Surface->SetTangentsType(EDynamicMeshComponentTangentsMode::NoTangents);
    auto* Mat=UMaterialInstanceDynamic::Create(&Parent,Surface);
    Mat->SetTextureParameterValue(TEXT("SlateUI"),Texture);
    Mat->SetVectorParameterValue(TEXT("TintColorAndOpacity"),FLinearColor::White);
    Mat->SetScalarParameterValue(TEXT("OpacityFromTexture"),1.f);
    Surface->SetMaterial(0,Mat);
    Surface->SetMesh(MoveTemp(Builder.Mesh));
    Scene.AddComponent(Surface,FTransform::Identity);
}

UPrimitiveComponent* FArtisanRefitWall::Primitive() const
{
    return Surface;
}

bool FArtisanRefitWall::InstallWave(UMaterialInterface& Material)
{
    using namespace RefitRelief;
    // One immutable float4 per tile. Bake the idle offset and gain in the same
    // units as the original animation so only a common phase changes per tick.
    TArray<FVector4f> Coefficients;
    Coefficients.Reserve(Tiles.Num());
    for(const auto& T:Tiles)
        Coefficients.Emplace(T.Rest+.1f*T.Gain,.9f*TravelScale*T.Gain,T.WaveX,T.WaveY);
    auto* Data=UTexture2D::CreateTransient(Tiles.Num(),1,PF_A32B32G32R32F,NAME_None,
        TConstArrayView64<uint8>(reinterpret_cast<const uint8*>(Coefficients.GetData()),Coefficients.Num()*sizeof(FVector4f)));
    if(!Data)return false;
    Data->SRGB=false;
    Data->Filter=TF_Nearest;
    Data->NeverStream=true;
    Data->UpdateResource();
    auto* MID=UMaterialInstanceDynamic::Create(&Material,Surface);
    if(!MID)return false;
    MID->SetTextureParameterValue(TEXT("ReliefData"),Data);

    // The async fallback may already have moved the mesh. Restore the design
    // plane once. UV1 (physical grain) is left intact. The back ring never moves.
    auto& Mesh=*Surface->GetMesh();
    auto* Tone=Mesh.Attributes()->PrimaryUV();
    auto* Meta=Mesh.Attributes()->GetUVLayer(2);
    auto* Axis=Mesh.Attributes()->GetUVLayer(3);
    for(int32 I=0;I<Tiles.Num();++I)
    {
        const auto& T=Tiles[I];
        const int32 Wall=(I%Ring)/Side;
        const int32 Component=Wall&1;
        const float Outward=Wall<2?1.f:-1.f;
        FVector2f Inward=FVector2f::ZeroVector;
        Inward[Component]=-Outward;
        const float Base=FMath::Lerp(88.f,90.f+T.Shade-(Component?58.f:43.f),.11f);
        const auto Vertex=[&](int32 ID,int32 Band,float Lift,FVector2f Tex)
        {
            FVector3d P=Mesh.GetVertex(ID);
            P[Component]=Outward*(Half-Lift);
            Mesh.SetVertex(ID,P,false);
            Tone->SetElement(ID,Tex);
            Meta->SetElement(ID,FVector2f(float(I),float(Band)));
            Axis->SetElement(ID,Band==2?FVector2f::ZeroVector:Inward);
        };
        for(int32 K=0;K<24;++K)
        {
            const int32 Band=K/8;
            Vertex(T.First+K,Band,Band==2?0.f:Band==1?.05f-Bevel:.05f,
                Matte(Band==2?15.f:Base,.06f+.20f*((K%8)/2)));
        }
        if(T.Strip!=INDEX_NONE)
            for(int32 K=0;K<4;++K)
                Vertex(T.Strip+K,3,.053f,FVector2f(K<2?1.f:.86f,.91f));
    }
    Mesh.UpdateChangeStamps(true,false);
    Surface->FastNotifyPositionsUpdated(false,false,true);
    Surface->SetMaterial(0,MID);
    WaveMaterial=MID;
    LastUpdate=-1.;
    return true;
}

void FArtisanRefitWall::SetPitch(const FQuat& Rotation,double Pitch)
{
    const auto World=[&](FVector Axis)
    {
        const FVector V=Rotation.RotateVector(Axis)*Pitch;
        return FLinearColor(float(V.X),float(V.Y),float(V.Z),0.f);
    };
    WaveMaterial->SetVectorParameterValue(TEXT("PitchX"),World(FVector::ForwardVector));
    WaveMaterial->SetVectorParameterValue(TEXT("PitchY"),World(FVector::RightVector));
}

void FArtisanRefitWall::Position(const FQuat& Rotation,const FVector& Origin,double SideLength,double Seconds)
{
    using namespace RefitRelief;
    if(!Surface)return;
    bool NewWave=false;
    if(FinishLoad&&FinishLoad->HasLoadCompleted())
    {
        auto* Finish=Cast<UMaterialInterface>(FinishLoad->GetLoadedAsset());
        if(bRequestWave)
        {
            NewWave=Finish&&InstallWave(*Finish);
        }
        else if(Finish)
        {
            Surface->SetMaterial(0,Finish);
            bSatin=true;
            LastUpdate=-1.;
        }
        FinishLoad.Reset();
        if(bRequestWave&&!NewWave)
        {
            bRequestWave=false;
            FinishLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(FSoftObjectPath(SatinPath));
        }
    }
    const FTransform Placement(Rotation,Origin,FVector(SideLength/Side));
    const bool Moved=!Surface->GetComponentTransform().Equals(Placement,.0001);
    if(Moved)Surface->SetWorldTransform(Placement);
    if(WaveMaterial&&(Moved||NewWave))SetPitch(Rotation,SideLength/Side);
    if(LastUpdate>=0.&&FMath::Abs(Seconds-LastUpdate)<1./30.-.0001)return;
    LastUpdate=Seconds;

    float S,C;
    FMath::SinCos(&S,&C,float(Seconds/Period)*Tau);
    const float Breath=.5f-.5f*(C*C-S*S);
    if(WaveMaterial)
    {
        WaveMaterial->SetVectorParameterValue(TEXT("WaveCSB"),FLinearColor(C,S,.2f*Breath,0.f));
        return;
    }
    for(auto& Tile:Tiles)
    {
        const float Crest=.5f+.5f*(Tile.WaveY*C-Tile.WaveX*S);
        Tile.Glow=.8f*Crest*Crest+.2f*Breath;
        Tile.Height=Tile.Rest+Tile.Gain*(.1f+.9f*TravelScale*Tile.Glow);
    }

    // Fixed topology, no body setup or scene proxy rebuild. Height changes on
    // just one axis of each tile, leaving the grid spacing and bevel intact.
    auto& Mesh=*Surface->GetMesh();
    auto* UV=Mesh.Attributes()->PrimaryUV();
    auto* Shape=Mesh.Attributes()->GetUVLayer(2);
    auto* Steps=Mesh.Attributes()->GetUVLayer(3);
    for(int32 I=0;I<Tiles.Num();++I)
    {
        const auto& Tile=Tiles[I];
        const int32 Wall=(I%Ring)/Side;
        const int32 Axis=Wall&1;
        const double Sign=Wall<2?1.:-1.;
        const double Front=Sign*(Half-Tile.Height);
        const auto Lift=[&](int32 ID,double Position)
        {
            FVector3d P=Mesh.GetVertex(ID);
            P[Axis]=Position;
            Mesh.SetVertex(ID,P,false);
        };
        const auto Shade=[&](int32 ID,float Tone,float V)
        {
            UV->SetElement(ID,Matte(Tone,V));
        };
        const float Above=Tiles.IsValidIndex(I+Ring)?Tiles[I+Ring].Height:0.f;
        const float Overhang=FMath::Clamp((Above-Tile.Height)*4.8f,0.f,1.f);
        const float Light=Tile.Shade+Tile.Gain*(Tile.Glow-.5f)*42.f;
        const int32 FirstInWall=(I/Side)*Side;
        const int32 LastInWall=FirstInWall+Side-1;
        const FVector2f Neighbours(
            Tiles[FMath::Max(FirstInWall,I-1)].Height-Tile.Height,
            Tiles[FMath::Min(LastInWall,I+1)].Height-Tile.Height);
        const float LocalTone=90.f+Tile.Shade-((Wall%2)?58.f:43.f);
        const float Tone[]={
            Light*(1.f-.53f*Overhang)+2.f,
            Light*(1.f-.28f*Overhang*Overhang),
            Light,
            Light*.963f
        };
        for(int32 Row=0;Row<4;++Row)
        {
            const float V=.06f+.20f*Row;
            const int32 A=Tile.First+2*Row,B=A+1;
            Lift(A,Front);Lift(B,Front);
            Lift(A+8,Front+Sign*Bevel);Lift(B+8,Front+Sign*Bevel);
            if(bSatin)
            {
                const float T=FMath::Lerp(88.f,LocalTone,.11f)+Tile.Height*13.f;
                for(int32 ID:{A,B,A+8,B+8})
                {
                    Shade(ID,T,V);
                    Shape->SetElement(ID,FVector2f(Above-Tile.Height,ID>=Tile.First+8?1.f:0.f));
                    Steps->SetElement(ID,Neighbours);
                }
            }
            else
            {
                Shade(A,Tone[Row]+1.4f,V);Shade(B,Tone[Row]-1.4f,V);
                const float Lip=Row==0?Tone[0]+16.f:Row==3?Light*.49f:Light*.74f;
                Shade(A+8,Lip+3.f,V);Shade(B+8,Lip-3.f,V);
            }
        }
        if(Tile.Strip!=INDEX_NONE)
        {
            const float Energy=.29f+.68f*Tile.Glow;
            for(int32 K=0;K<4;++K)
            {
                const int32 ID=Tile.Strip+K;
                Lift(ID,Front-Sign*.0025);
                UV->SetElement(ID,FVector2f(Energy*(K<2?1.f:.86f),.91f));
            }
        }
    }
#if WITH_EDITOR
    const double NotifyBegin=FArtisanRefitProbe::Active?FPlatformTime::Seconds():0.;
#endif
    Mesh.UpdateChangeStamps(true,false);
    Surface->FastNotifyPositionsUpdated(false,false,true);
#if WITH_EDITOR
    if(auto* Probe=FArtisanRefitProbe::Active)Probe->NotifyMs+=(FPlatformTime::Seconds()-NotifyBegin)*1000.;
#endif
}
