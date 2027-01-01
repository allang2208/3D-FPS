#include "BladeSurfaceDischarge.h"
#include "BladeLightningMagic.h"
#include "../Weapons/Staff/StaffIlluminationProfile.h"
#include "Async/Async.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/MemoryReader.h"

namespace BladeSurfaceDischarge
{
using UE::Geometry::FDynamicMesh3;
using UE::Geometry::FIndex3i;
namespace Fine=BladeLightningMagic::Fine;
constexpr int32 Rows=161, Columns=80;
constexpr int32 Steps[]={32,16,16,8,8,32};
constexpr int32 Strands=UE_ARRAY_COUNT(Steps);
constexpr int32 Jump=Strands-1;
constexpr int32 Lanes=BladeLightningMagic::OrbitCount;
constexpr const TCHAR* MaterialPath=TEXT("/Game/Weapons/ElectrifiedMelee/SurfaceDischarge/M_ElectrifiedSurfaceGlow.M_ElectrifiedSurfaceGlow");
constexpr float LightBase=5.2f;
constexpr float LightFloor=.45f;
constexpr float LightFlash=.90f;
constexpr float ReleaseSeconds=.115f;
constexpr float ContactSpread=2.4f;

// A sample on the outer perimeter of a physical triangle section, not the
// weapon trace or an ellipse. Gap marks the open interval of a pierced blade.
struct FSample
{
    float X,Y;
    int8 NX,NY,NZ;
    uint8 Gap;
};
static_assert(sizeof(FSample)==12);

struct FMap
{
    float StartZ=0,EndZ=0;
    uint32 WideY=0;
    float Perimeter[Rows];
    FSample Samples[Rows][Columns];
};

static TSharedPtr<FMap> ReadMap(const FString& File,const FString& Asset)
{
    TArray<uint8> Bytes;
    if(!FFileHelper::LoadFileToArray(Bytes,*File)||Bytes.Num()<24)return {};
    FMemoryReader In(Bytes);
    uint32 Signature=0,KeyLength=0;
    uint16 NR=0,NC=0;
    auto Map=MakeShared<FMap>();
    In<<Signature<<NR<<NC<<Map->StartZ<<Map->EndZ<<Map->WideY<<KeyLength;
    const FTCHARToUTF8 Key(*Asset);
    if(Signature!=0x34534245u||NR!=Rows||NC!=Columns||KeyLength!=uint32(Key.Length())||
        Map->EndZ<=Map->StartZ||Bytes.Num()!=24+Key.Length()+Rows*int32(sizeof(float)+Columns*sizeof(FSample))||
        FMemory::Memcmp(Bytes.GetData()+24,Key.Get(),KeyLength)!=0)return {};
    In.Seek(24+KeyLength);
    for(int32 I=0;I<Rows;++I)
    {
        In<<Map->Perimeter[I];
        In.Serialize(Map->Samples[I],sizeof(Map->Samples[I]));
    }
    return Map;
}

struct FContact
{
    FVector P,N;
    float Gap;
};

static FContact Project(const FMap& Map,const FTransform& AnchorToBlade,double Height,double Turn)
{
    const double Row=FMath::Clamp(Height,0.,1.)*(Rows-1);
    const double Col=FMath::Frac(Turn)*Columns;
    const int32 R=FMath::Min(Rows-2,FMath::FloorToInt(Row));
    const int32 C=FMath::Clamp(FMath::FloorToInt(Col),0,Columns-1);
    const int32 Next=(C+1)%Columns;
    const FSample& A=Map.Samples[R][C];
    const FSample& B=Map.Samples[R][Next];
    const FSample& D=Map.Samples[R+1][C];
    const FSample& E=Map.Samples[R+1][Next];
    const double U=Col-C,V=Row-R;
    auto Mix=[&](double a,double b,double d,double e)
    {
        return FMath::Lerp(FMath::Lerp(a,b,U),FMath::Lerp(d,e,U),V);
    };
    const FVector Local(Mix(A.X,B.X,D.X,E.X),Mix(A.Y,B.Y,D.Y,E.Y),
        Map.StartZ+(Map.EndZ-Map.StartZ)*Row/(Rows-1));
    const FVector Normal(Mix(A.NX,B.NX,D.NX,E.NX),Mix(A.NY,B.NY,D.NY,E.NY),Mix(A.NZ,B.NZ,D.NZ,E.NZ));
    // Transform the normal by the transpose of the anchor-to-blade matrix.
    const FVector N=(AnchorToBlade.GetRotation().UnrotateVector(Normal)*AnchorToBlade.GetScale3D()).GetSafeNormal();
    return {AnchorToBlade.InverseTransformPosition(Local),N,float(Mix(A.Gap,B.Gap,D.Gap,E.Gap)/255.)};
}

// Generate a correlated, multiscale walk once per flash. Offsets are in cm
// along the edge and around the perimeter. The endpoints never pick new noise
// every frame, so a discharge reads as one living filament until it goes dark.
struct FStroke
{
    FVector2D UV[33];
    struct FSampleStyle
    {
        float Flicker,HalfWidth,Drift;
    };
    FSampleStyle Style[33];
    float Seed=0,Delay=0,Gain=1;

    void Grow(FRandomStream& R,int32 Count,FVector2D Start,FVector2D End,float Roughness,
        float HalfWidth,bool bFork=false,bool bReuseBend=false)
    {
        if(!bReuseBend){UV[0]=Start;UV[Count]=End;}
        Seed=R.FRandRange(0.f,2.f*PI);
        // A returning discharge inherits the two endpoints and first bend.
        // The smaller breaks are free to take a slightly different route.
        if(bReuseBend)Roughness*=Fine::DetailDecay;
        for(int32 Width=bReuseBend?Count/2:Count;Width>1;Width/=2)
        {
            for(int32 I=0;I<Count;I+=Width)
            {
                const FVector2D D=UV[I+Width]-UV[I];
                const FVector2D Cross(-D.Y,D.X);
                UV[I+Width/2]=UV[I]+D*R.FRandRange(.34f,.66f)+Cross*(Roughness*Fine::Bend(R.FRandRange(-1.f,1.f)));
            }
            Roughness*=Fine::DetailDecay;
        }
        // Cache thickness and lateral drift at strike time. Correlated width
        // changes keep neighbouring segments from becoming a string of beads.
        float Vein=R.FRandRange(.94f,1.05f);
        for(int32 I=0;I<=Count;++I)
        {
            const float T=float(I)/Count;
            const float Flicker=R.FRandRange(.74f,1.08f);
            Vein=FMath::Lerp(Vein,Flicker+.09f,.35f);
            const float Taper=bFork?1.f-.38f*T*T:1.f-.10f*T;
            Style[I]={Flicker,HalfWidth*Vein*Taper,FMath::Sin(11.f*T+Seed)};
        }
    }
};

struct FLane
{
    FStroke Lines[Strands];
    float Born=0,Life=0,Power=0,Lift=0;
    float StrikeAt=0,ReturnAt=0,ReturnPower=0,FlashWidth=0;
    bool bLeap=false,bSparked=false,bReused=false;
    int32 Root[Strands]={};

    void Reseed(FRandomStream& R,float Now,float Span,float Circumference,int32 Index,bool First)
    {
        Life=R.FRandRange(Fine::MinLife,Fine::MaxLife);
        Born=Now-(First?Life*(.14f+.29f*Index):0.f);
        StrikeAt=R.FRandRange(.17f,.25f);
        FlashWidth=R.FRandRange(.126f,.176f);
        ReturnAt=StrikeAt+R.FRandRange(.30f,.51f);
        ReturnPower=R.FRand()<Fine::SingleFlashChance?0.f:R.FRandRange(.30f,.67f);
        bLeap=R.FRand()<.36f;
        bSparked=false;
        Lift=FMath::Clamp(R.FRandRange(.085f,.22f)*Circumference,1.1f,4.8f);
        Power=R.FRandRange(.56f,1.15f);
        bReused=!First&&!bReused&&R.FRand()<Fine::ReuseBendChance;
        FVector2D Reach;
        if(bReused)Reach=Lines[0].UV[Steps[0]]-Lines[0].UV[0];
        else
        {
            const float Travel=FMath::Clamp(R.FRandRange(.085f,.225f)*Span,3.5f,21.f);
            Reach=FVector2D(R.RandRange(0,1)?Travel:-Travel,
                FMath::Clamp(R.FRandRange(-.58f,.58f)*Travel,-.24f*Circumference,.24f*Circumference));
        }
        const float Run=float(FMath::Abs(Reach.X));
        const float Dir=Reach.X>0?1.f:-1.f;
        Lines[0].Grow(R,Steps[0],Reach*(-.47),Reach*.53,Fine::MainRoughness,.52f*Fine::MainScale,false,bReused);
        // Three real bifurcations and a secondary hair from the first fork.
        Root[1]=R.RandRange(5,11);Root[2]=R.RandRange(12,20);
        Root[3]=R.RandRange(21,27);Root[4]=R.RandRange(6,11);
        Root[Jump]=R.RandRange(8,23);
        const float FirstSide=R.RandRange(0,1)?1.f:-1.f;
        for(int32 J=1;J<Jump;++J)
        {
            const int32 Parent=J==4?1:0;
            const FStroke& Stem=Lines[Parent];
            const int32 K=Root[J];
            const FVector2D Start=Stem.UV[K];
            // Fork relative to the local tangent, including on the secondary
            // hair. Main forks fan out; short tips can break to either side.
            const FVector2D Tangent=(Stem.UV[K+1]-Stem.UV[K-1]).GetSafeNormal();
            const float Side=J==1?FirstSide:(J==2?-FirstSide:(R.RandRange(0,1)?1.f:-1.f));
            const float Size=Run*(J<=2?R.FRandRange(.21f,.50f):R.FRandRange(.10f,.255f));
            float SinAngle,CosAngle;
            FMath::SinCos(&SinAngle,&CosAngle,Side*R.FRandRange(.36f,1.31f));
            FVector2D Branch=(Tangent*CosAngle+FVector2D(-Tangent.Y,Tangent.X)*SinAngle)*Size;
            Branch.Y=FMath::Clamp(Branch.Y,-.21*Circumference,.21*Circumference);
            FStroke& Fork=Lines[J];
            Fork.Delay=Stem.Delay+.093f*float(K)/Steps[Parent]+R.FRandRange(.035f,.105f);
            Fork.Gain=R.FRandRange(.65f,1.04f)*(J<=2?1.f:.79f);
            if(J>=3&&R.FRand()<.29f){Fork.Gain=0.f;continue;}
            const float Width=J<=2?.36f*Fine::ForkScale:.255f*Fine::HairScale;
            Fork.Grow(R,Steps[J],Start,Start+Branch,Fine::ForkRoughness,Width,true);
        }
        const FVector2D Start=Lines[0].UV[Root[Jump]];
        const FVector2D Land=Start+FVector2D(Dir*Run*R.FRandRange(.44f,.93f),
            R.FRandRange(-.13f,.13f)*Circumference);
        Lines[Jump].Grow(R,Steps[Jump],Start,Land,Fine::JumpRoughness,.63f*Fine::MainScale);
    }
};

// Fixed, camera-facing ribbons. Reuse one section, including the two small
// contact glints per lane. Only positions and the emissive envelope change.
static void Allocate(FDynamicMesh3& Mesh)
{
    Mesh.EnableAttributes();
    auto* Attr=Mesh.Attributes();
    Attr->SetNumUVLayers(2);
    auto Triangle=[&](int32 A,int32 B,int32 C)
    {
        const FIndex3i V(A,B,C);
        const int32 ID=Mesh.AppendTriangle(V);
        Attr->PrimaryNormals()->SetTriangle(ID,V);
        Attr->PrimaryUV()->SetTriangle(ID,V);
        Attr->GetUVLayer(1)->SetTriangle(ID,V);
    };
    for(int32 I=0;I<Lanes;++I)
    for(int32 J=0;J<Strands+2;++J)
    {
        const int32 Count=J<Strands?Steps[J]:1;
        const int32 Base=Mesh.VertexCount();
        for(int32 K=0;K<=Count;++K)
        for(int32 Edge=0;Edge<2;++Edge)
        {
            Mesh.AppendVertex(FVector3d(K,Edge,0));
            Attr->PrimaryNormals()->AppendElement(FVector3f(0,0,1));
            Attr->PrimaryUV()->AppendElement(FVector2f(float(K)/Count,float(Edge)));
            Attr->GetUVLayer(1)->AppendElement(FVector2f(0,0));
        }
        for(int32 K=0;K<Count;++K)
        {
            const int32 A=Base+2*K;
            Triangle(A,A+1,A+2);Triangle(A+1,A+3,A+2);
        }
    }
}

struct FWriter
{
    FDynamicMesh3& Mesh;
    FVector Eye;
    int32 ID=0;

    void Pair(const FVector& P,const FVector& Offset,float Energy,float Role)
    {
        auto* UV=Mesh.Attributes()->GetUVLayer(1);
        Mesh.SetVertex(ID,P-Offset);
        Mesh.SetVertex(ID+1,P+Offset);
        UV->SetElement(ID,FVector2f(Energy,Role));
        UV->SetElement(ID+1,FVector2f(Energy,Role));
        ID+=2;
    }

    void Glint(const FVector& Center,float Radius,float Energy)
    {
        // SurfaceGlow keeps the original luminous point inside the larger halo.
        Radius*=ContactSpread;
        FVector Side,Up;
        (Eye-Center).GetSafeNormal().FindBestAxisVectors(Side,Up);
        Pair(Center-Side*Radius,Up*Radius,Energy,3);
        Pair(Center+Side*Radius,Up*Radius,Energy,3);
    }
};
}

struct FBladeSurfaceState
{
    TFuture<TSharedPtr<BladeSurfaceDischarge::FMap>> Pending;
    TSharedPtr<BladeSurfaceDischarge::FMap> Map;
    TSharedPtr<FStreamableHandle> MaterialLoad;
    TWeakObjectPtr<UDynamicMeshComponent> Ribbon;
    TWeakObjectPtr<UPointLightComponent> Lamp;
    TWeakObjectPtr<USplineComponent> SparkPath;
    TWeakObjectPtr<UNiagaraComponent> Spark;
    BladeSurfaceDischarge::FLane Lane[BladeSurfaceDischarge::Lanes];
    FRandomStream Random;
    float NextDraw=0,RetryMaterial=0,SparkAge=-1;
    float LastLightAge=-1.f,Charge=0.f,LightAlong=0.f;
};

namespace BladeSurfaceDischarge
{
static void Begin(FBladeSurfaceState& S,UStaticMesh* Blade)
{
    S.Random.Initialize(int32(FPlatformTime::Cycles()^Blade->GetUniqueID()));
    const FString File=FPaths::ProjectContentDir()/TEXT("ColdSteelData/ElectrifiedSurfacesV4")/(Blade->GetName()+TEXT(".ebs"));
    const FString Asset=Blade->GetPathName();
    // The worker owns only strings and plain geometry. A weapon swap can
    // drop the future without a callback into the old pawn or any live UObject.
    S.Pending=Async(EAsyncExecution::ThreadPool,[File,Asset](){return ReadMap(File,Asset);});
    S.MaterialLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(FSoftObjectPath(MaterialPath),FStreamableDelegate());
}

static void Attach(AActor* Owner,USceneComponent& Anchor,USceneComponent* Part)
{
    Owner->AddInstanceComponent(Part);
    Part->ComponentTags.AddUnique(TEXT("WeaponTransientFX"));
    Part->SetMobility(EComponentMobility::Movable);
    Part->SetupAttachment(&Anchor);
    if(auto* Primitive=Cast<UPrimitiveComponent>(Part))
    {
        Primitive->SetOnlyOwnerSee(true);
        Primitive->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Primitive->SetGenerateOverlapEvents(false);
        Primitive->SetCanEverAffectNavigation(false);
        Primitive->SetCastShadow(false);
        Primitive->SetReceivesDecals(false);
        Primitive->SetVisibleInRayTracing(false);
        Primitive->bAffectDistanceFieldLighting=false;
        if(const auto* Host=Cast<UPrimitiveComponent>(Anchor.GetAttachParent()))
            Primitive->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
    }
    Part->RegisterComponent();
}

static void CreateVisual(FBladeSurfaceState& S,AActor* Owner,USceneComponent& Anchor,UMaterialInterface* Material)
{
    auto* Ribbon=NewObject<UDynamicMeshComponent>(Owner);
    Ribbon->SetTangentsType(EDynamicMeshComponentTangentsMode::NoTangents);
    Ribbon->SetMaterial(0,Material);
    Attach(Owner,Anchor,Ribbon);
    S.Ribbon=Ribbon;
    auto* Glow=NewObject<UPointLightComponent>(Owner);
    // One short, elongated fill light. A point at a contact a millimetre from
    // the metal can end up on the wrong face or light only a pinprick.
    Glow->SetMobility(EComponentMobility::Movable);
    Glow->SetUseInverseSquaredFalloff(false);
    Glow->SetIntensityUnits(ELightUnits::Unitless);
    Glow->SetLightFalloffExponent(7.f);
    Glow->SetInverseExposureBlend(.76f);
    Glow->SetCastShadows(false);
    Glow->SetUseTemperature(false);
    Glow->SetLightColor(FLinearColor(.42f,.28f,1.f));
    Glow->SetSourceRadius(4.f);
    Glow->SetSoftSourceRadius(9.f);
    Glow->SetSpecularScale(.50f);
    Glow->SetAttenuationRadius(145.f);
    Glow->SetMaxDrawDistance(500.f);
    Glow->SetMaxDistanceFadeRange(90.f);
    if(const auto* Host=Cast<UPrimitiveComponent>(Anchor.GetAttachParent()))
        Glow->SetLightingChannels(true,Host->LightingChannels.bChannel1,Host->LightingChannels.bChannel2);
    Glow->SetVolumetricScatteringIntensity(0);
    Glow->SetIndirectLightingIntensity(0);
    Glow->SetIntensity(LightBase*LightFloor);
    Attach(Owner,Anchor,Glow);
    S.Lamp=Glow;
    S.LastLightAge=-1.f;
    S.NextDraw=0;
}

static float Pulse(float T,float Center,float Width)
{
    return FMath::Exp(-FMath::Square((T-Center)/Width));
}

struct FPeak
{
    FVector Position=FVector::ZeroVector;
    float Power=0;
    FVector Points[33];
    float JumpPower=0;
};

static void DrawLane(FWriter& W,const FMap& Map,const FTransform& Frame,FLane& Lane,FRandomStream& R,
    int32 Index,float Age,float Span,float Scale,FPeak& Peak)
{
    // Recover the V3 orbit's axial position, roll and wobble in blade space.
    // Those moving points drive the walk; no circular geometry is rendered.
    const FTransform Guide=BladeLightningMagic::Orbit(Age,1.f,Index);
    const FVector Axis=Frame.TransformVector(Guide.GetRotation().RotateVector(FVector::RightVector));
    const float Turn=float(FMath::Atan2(Axis.Y,Axis.X)/(2.*PI))-(Map.WideY?.25f:0.f);
    const float Center=float(Guide.GetLocation().X)+.028f*FMath::Sin(Age*4.4f+Index*2.3f);
    const int32 Row=FMath::Clamp(FMath::RoundToInt(Center*(Rows-1)),0,Rows-1);
    const float Perimeter=FMath::Max(1.f,Map.Perimeter[Row]*Scale);
    if(Lane.Life<=0.f||Age>=Lane.Born+Lane.Life)
        Lane.Reseed(R,Age,Span,Perimeter,Index,Lane.Life<=0.f);
    const float Beat=FMath::Clamp((Age-Lane.Born)/Lane.Life,0.f,1.f);
    const float Echo=Lane.ReturnPower>0.f?Lane.ReturnPower*Pulse(Beat,Lane.ReturnAt,.072f):0.f;
    const float Flash=Lane.Power*(.085f+.975f*Pulse(Beat,Lane.StrikeAt,Lane.FlashWidth)+Echo)
        *FMath::SmoothStep(0.f,.073f,Beat)*(1.f-FMath::SmoothStep(.70f,.97f,Beat));
    const float JumpFlash=Lane.bLeap?Lane.Power*(Pulse(Beat,Lane.StrikeAt+.135f,.128f)+.82f*Echo):0.f;
    const float Crawl=Turn+.030f*FMath::Sin(Age*7.1f+Index*2.f);
    const float Squirm=.0025f*FMath::Sin(Age*32.f+Index);
    FVector Nodes[Strands][33];
    for(int32 J=0;J<Strands;++J)
    {
        const FStroke& Line=Lane.Lines[J];
        const int32 Count=Steps[J];
        const bool bAir=J==Jump;
        const bool bFork=J!=0&&!bAir;
        const float Delay=bAir?.18f:Line.Delay;
        float Power=bAir?JumpFlash:Flash;
        if(bFork)
        {
            Power=0.f;
            if(Line.Gain>0.f)
            {
                const float Late=Lane.ReturnPower>0.f?Lane.ReturnPower*
                    Pulse(Beat,Lane.ReturnAt+Delay*.38f,.075f):0.f;
                Power=Line.Gain*(.34f+.18f*FMath::Sin(Line.Seed+Beat*13.f))*Lane.Power*
                    (Pulse(Beat,Lane.StrikeAt+Delay*.75f,.134f)+Late);
            }
        }
        const float Role=bAir||J==0?0.f:(J<=2?1.f:2.f);
        FVector* P=Nodes[J];
        if(Power<.002f)
        {
            // Child roots may still use the parent even after its light fades.
            if(bAir||J>=2)
            {
                for(int32 K=0;K<=Count;++K)W.Pair(Nodes[0][Lane.Root[J]],FVector::ZeroVector,0,Role);
                if(bAir){P[0]=Nodes[0][Lane.Root[J]];P[Count]=P[0];}
                continue;
            }
        }
        for(int32 K=0;K<=Count;++K)
        {
            if(J!=0&&K==0){P[K]=Nodes[J==4?1:0][Lane.Root[J]];continue;}
            const float T=float(K)/Count;
            const FVector2D UV=Line.UV[K];
            const double H=Center+UV.X/Span+Squirm*Line.Style[K].Drift;
            const double V=Crawl+UV.Y/Perimeter+.0035f*FMath::Sin(19.f*T+Age*37.f+Line.Seed);
            const FContact Hit=Project(Map,Frame,H,V);
            // Neighbouring contact normals rise off bevels, settle onto flats
            // and lift through openings instead of drawing on empty metal.
            const float Film=.065f+.035f*Line.Style[K].Flicker;
            const float Arch=bAir?Lane.Lift*FMath::Sin(PI*T)*(.86f+.16f*Line.Style[K].Flicker):0.f;
            P[K]=Hit.P+Hit.N*(Film+Arch+Hit.Gap*.84f);
        }
        FVector PreviousSide=FVector::ZeroVector;
        for(int32 K=0;K<=Count;++K)
        {
            const FVector Tangent=P[FMath::Min(Count,K+1)]-P[FMath::Max(0,K-1)];
            FVector Side=FVector::CrossProduct(Tangent,W.Eye-P[K]).GetSafeNormal();
            if(Side.IsNearlyZero())Side=PreviousSide;
            if(FVector::DotProduct(PreviousSide,Side)<0.)Side=-Side;
            PreviousSide=Side;
            const float T=float(K)/Count;
            const float Head=FMath::SmoothStep(Delay+.093f*T,Delay+.093f*T+.065f,Beat);
            const float Flow=.8f+.2f*FMath::Sin(T*16.f-Beat*12.f+Line.Seed);
            W.Pair(P[K],Side*Line.Style[K].HalfWidth,Power*Line.Style[K].Flicker*Head*Flow,Role);
        }
    }
    const FVector* Air=Nodes[Jump];
    const bool bLanding=Lane.bLeap&&Beat>.30f;
    const FVector& Hit=bLanding?Air[Steps[Jump]]:Nodes[0][Steps[0]-2];
    W.Glint(Nodes[0][Lane.Root[Jump]],1.05f,.22f*Flash+.54f*JumpFlash);
    W.Glint(Hit,bLanding?1.65f:.88f,bLanding?JumpFlash*.81f:Flash*.23f);
    const float Energy=FMath::Max(JumpFlash,Flash);
    if(Energy>Peak.Power){Peak.Power=Energy;Peak.Position=Hit;}
    if(bLanding&&!Lane.bSparked&&JumpFlash>.34f&&JumpFlash>Peak.JumpPower)
    {
        for(int32 K=0;K<=Steps[Jump];++K)Peak.Points[K]=Air[K];
        Peak.JumpPower=JumpFlash;
        Lane.bSparked=true;
    }
}

static void Illuminate(FBladeSurfaceState& S,const FTransform& Frame,const FVector& Eye,
                       const FPeak& Peak,float Age,float Span)
{
    auto* Glow=S.Lamp.Get();
    if(!Glow)return;
    const FVector Axis=Frame.InverseTransformVector(FVector::UpVector).GetSafeNormal();
    const bool bInitial=S.LastLightAge<0.f;
    const float Dt=bInitial?0.f:FMath::Max(0.f,Age-S.LastLightAge);
    if(bInitial)
    {
        Glow->SetSourceLength(FMath::Min(60.f,Span*.55f));
        Glow->SetRelativeRotation(FQuat::FindBetweenNormals(FVector::UpVector,Axis));
    }

    // Follow the hottest lane a short distance along the blade, but always
    // place the source beyond the visible side of the measured cross section.
    const FMap& Map=*S.Map;
    const double Z=Frame.TransformPosition(Peak.Position).Z;
    const float HitT=FMath::Clamp(float((Z-Map.StartZ)/(Map.EndZ-Map.StartZ)),0.f,1.f);
    const float Target=.48f+.32f*(HitT-.48f);
    S.LightAlong=bInitial?Target:FMath::FInterpTo(S.LightAlong,Target,Dt,13.f);
    const FVector A=Project(Map,Frame,S.LightAlong,0.).P;
    const FVector B=Project(Map,Frame,S.LightAlong,.5).P;
    const FVector Center=(A+B)*.5;
    FVector Facing=FVector::VectorPlaneProject(Eye-Center,Axis).GetSafeNormal();
    if(Facing.IsNearlyZero())Facing=(A-Center).GetSafeNormal();
    const float Clearance=FMath::Clamp(Span*.19f,8.f,15.f);
    const FVector Source=Center+Facing*(.5*FVector::Distance(A,B)+Clearance);
    Glow->SetRelativeLocation(Source);

    // The three live lanes already contain their own second strikes. Retain
    // V3's floor, peak ratio and linear release without squaring the pulse.
    S.Charge=FMath::Max(FMath::Clamp(Peak.Power,0.f,1.f),S.Charge-Dt/ReleaseSeconds);
    S.LastLightAge=Age;
    Glow->SetIntensity(LightBase*(LightFloor+LightFlash*S.Charge));
    UStaffIlluminationProfile::UpdateOutdoorDaytimeExposure(Glow,.76f,.46f);
}

// A restrained echo of the existing lightning spell travels on the strongest
// airborne branch. It shares its endpoints and follows the physical blade.
static void Spark(FBladeSurfaceState& S,UActorComponent& Driver,USceneComponent& Anchor,
    UNiagaraSystem* Magic,float Age,const FPeak& Peak)
{
    if(!Magic)return;
    if(Peak.JumpPower>0.f&&Age-S.SparkAge>.105f&&Magic->IsReadyToRun())
    {
        if(!S.Spark.IsValid())
        {
            auto* Path=NewObject<USplineComponent>(Driver.GetOwner());
            Attach(Driver.GetOwner(),Anchor,Path);
            auto* FX=NewObject<UNiagaraComponent>(Driver.GetOwner());
            FX->SetAutoActivate(false);
            Attach(Driver.GetOwner(),*Path,FX);
            BladeLightningMagic::Bind(*FX,Magic,*Path,Anchor,.005f,false);
            FX->AddTickPrerequisiteComponent(&Driver);
            S.SparkPath=Path;
            S.Spark=FX;
        }
        if(auto* Path=S.SparkPath.Get())
        {
            Path->ClearSplinePoints(false);
            for(int32 K=0;K<=Steps[Jump];++K)
            {
                Path->AddSplinePoint(Peak.Points[K],ESplineCoordinateSpace::Local,false);
                Path->SetSplinePointType(K,ESplinePointType::Linear,false);
            }
            Path->UpdateSpline();
            S.Spark->SetVariableFloat(TEXT("User._Brightness"),9.f);
            BladeLightningMagic::Strike(*S.Spark,*Path);
            S.SparkAge=Age;
        }
    }
    if(auto* FX=S.Spark.Get();FX&&FX->IsActive())
    {
        const float T=Age-S.SparkAge;
        if(T>=.086f)FX->DeactivateImmediate();
        else FX->SetVariableFloat(TEXT("User._Brightness"),9.f*FMath::Exp(-T*39.f));
    }
}

bool Update(TSharedPtr<FBladeSurfaceState>& State,UActorComponent& Driver,
    USceneComponent& Anchor,UStaticMesh* Blade,UNiagaraSystem* Magic,float Age,float Length)
{
    if(!Blade||Length<1.f||!Anchor.GetAttachSocketName().IsNone())return false;
    if(!State)
    {
        State=MakeShared<FBladeSurfaceState>();
        Begin(*State,Blade);
    }
    FBladeSurfaceState& S=*State;
    if(!S.Map)
    {
        if(!S.Pending.IsValid()||!S.Pending.IsReady())return false;
        S.Map=S.Pending.Get();
        if(!S.Map)return false;
    }
    bool bCreate=false;
    if(!S.Ribbon.IsValid())
    {
        if(S.MaterialLoad&&!S.MaterialLoad->WasCanceled()&&!S.MaterialLoad->HasLoadCompleted())return false;
        auto* Material=Cast<UMaterialInterface>(FSoftObjectPath(MaterialPath).ResolveObject());
        if(!Material)
        {
            if(Age>=S.RetryMaterial)
            {
                S.RetryMaterial=Age+1.;
                S.MaterialLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(FSoftObjectPath(MaterialPath),FStreamableDelegate());
            }
            return false;
        }
        CreateVisual(S,Driver.GetOwner(),Anchor,Material);
        bCreate=true;
    }
    if(!bCreate&&Age<S.NextDraw)return true;
    S.NextDraw=Age+1.f/60.f-.0005f;
    const FTransform& ToBlade=Anchor.GetRelativeTransform();
    const float Span=FMath::Max(1.f,float(ToBlade.InverseTransformVector(FVector(0,0,S.Map->EndZ-S.Map->StartZ)).Size()));
    const float Scale=FMath::Max(.001f,float(ToBlade.InverseTransformVector(FVector::ForwardVector).Size()));
    const auto* Pawn=Cast<APawn>(Driver.GetOwner());
    const auto* Controller=Pawn?Cast<APlayerController>(Pawn->GetController()):nullptr;
    const FVector View=Controller&&Controller->PlayerCameraManager?
        Controller->PlayerCameraManager->GetCameraLocation():Driver.GetOwner()->GetActorLocation();
    TOptional<FDynamicMesh3> Initial;
    if(bCreate)Allocate(Initial.Emplace());
    FDynamicMesh3& Mesh=bCreate?Initial.GetValue():*S.Ribbon->GetMesh();
    FWriter Writer{Mesh,Anchor.GetComponentTransform().InverseTransformPosition(View)};
    FPeak Peak;
    for(int32 I=0;I<Lanes;++I)DrawLane(Writer,*S.Map,ToBlade,S.Lane[I],S.Random,I,Age,Span,Scale,Peak);
    if(bCreate)S.Ribbon->SetMesh(MoveTemp(Initial.GetValue()));
    else S.Ribbon->FastNotifyPositionsUpdated(false,false,true);
    Illuminate(S,ToBlade,Writer.Eye,Peak,Age,Span);
    Spark(S,Driver,Anchor,Magic,Age,Peak);
    return true;
}

void Clear(TSharedPtr<FBladeSurfaceState>& State)
{
    if(!State)return;
    if(State->MaterialLoad&&!State->MaterialLoad->HasLoadCompleted())State->MaterialLoad->CancelHandle();
    auto Remove=[](USceneComponent* Part)
    {
        if(!IsValid(Part))return;
        if(auto* Actor=Part->GetOwner())Actor->RemoveInstanceComponent(Part);
        Part->DestroyComponent();
    };
    if(auto* FX=State->Spark.Get())FX->DeactivateImmediate();
    Remove(State->Spark.Get());Remove(State->SparkPath.Get());
    Remove(State->Ribbon.Get());Remove(State->Lamp.Get());
    State.Reset();
}
}
