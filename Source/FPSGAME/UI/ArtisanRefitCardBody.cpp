#include "ArtisanRefitStage.h"
#include "ColdSteelUIStyle.h"
#include "../Weapons/GunsmithModificationTier.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "MeshDescription.h"
#include "StaticMeshAttributes.h"

FLinearColor FArtisanRefitStage::TierFace(EGunsmithModificationTier Tier,bool Hover)
{
    using namespace ColdSteelUI;
    const bool Red=Tier==EGunsmithModificationTier::Legendary;
    const auto Base=Red?(Hover?LegendaryCardHover:LegendaryCard):(Hover?ExclusiveCardHover:ExclusiveCard);
    // Keep the green selection frame out of the bronze/crimson face.
    return FMath::Lerp(Base,Red?LegendaryBorder:ExclusiveBorder,Hover?.17f:.105f).CopyWithNewOpacity(1.f);
}

namespace ArtisanCard
{
constexpr int32 AtlasW=768,AtlasH=288;
constexpr float Width=240.f,Height=80.f,Texels=3.f;
constexpr float Radius=float(FArtisanRefitStage::CornerRadius);

// Atlas top: powder-coated face. Bottom strip: continuous bevel/edge profile.
// A constant signed distance from the *same radius as the mesh* gives the
// gold inlay tangent joins, including both ends of each corner arc.
UTexture2D* Finish(EGunsmithModificationTier Tier)
{
    const bool Tinted=Tier!=EGunsmithModificationTier::Common;
    const FColor Face=Tinted?FArtisanRefitStage::TierFace(Tier).ToFColor(true):FColor(48,48,49);
    TArray<FColor> Pixels;
    Pixels.SetNumUninitialized(AtlasW*AtlasH);
    FRandomStream Grain(42717);
    for(int32 Y=0;Y<AtlasH;++Y)
    {
        for(int32 X=0;X<AtlasW;++X)
        {
            const float U=(X+.5f)/Texels,V=(Y+.5f)/Texels;
            const float EdgeX=FMath::Min(U,Width-U),EdgeY=FMath::Min(V,Height-V);
            const float AX=Radius-EdgeX,AY=Radius-EdgeY;
            const float Inset=Radius-FMath::Sqrt(FMath::Square(FMath::Max(AX,0.f))+FMath::Square(FMath::Max(AY,0.f)))-
                FMath::Min(FMath::Max(AX,AY),0.f);
            auto Fillet=[Inset](float Centre,float Thickness)
            {return 1.f-FMath::SmoothStep(Thickness-.25f,Thickness+.23f,FMath::Abs(Inset-Centre));};
            const float Corners=(1.f-FMath::SmoothStep(19.f,29.f,EdgeX))*(1.f-FMath::SmoothStep(13.f,20.f,EdgeY));
            const float Highlight=FMath::Max(0.f,1.f-FMath::Abs(U-Width*.48f)/61.f);
            float L=39.f+14.f*(1.f-V/Height)+5.f*FMath::Max(0.f,1.f-U/Width)+Grain.FRandRange(-1.55f,1.55f);
            L+=Fillet(.5f,.55f)*(V<Height*.5f?65.f:30.f)-Fillet(3.f,.55f)*13.f;
            L+=Fillet(4.5f,.4f)*10.f;
            float Gold=FMath::Max(Corners*Fillet(1.8f,.86f),V<5.f?.83f*Highlight*Fillet(1.3f,.55f):0.f);
            Gold=FMath::Max(Gold,Corners*.48f*Fillet(4.7f,.42f));
            const float Shine=.77f+.23f*FMath::Max(0.f,1.f-FMath::Abs(EdgeX-EdgeY)/14.f);
            if(Y>=248)
            {
                // Recessed brass thread between two dark steel shoulders.
                const float T=X/float(AtlasW-1);
                L=24.f+78.f*FMath::Square(FMath::Max(0.f,1.f-T*6.f))+42.f*FMath::Max(0.f,1.f-FMath::Abs(T-.87f)*15.f);
                Gold=.85f*FMath::Max(0.f,1.f-FMath::Abs(T-.55f)*8.f);
            }
            const auto Channel=[=](float A,float B){return uint8(FMath::Clamp(FMath::Lerp(A,B*Shine,Gold),0.f,255.f));};
            // Preserve the brass corners, bevel and fine grain independently
            // from the selected option's background colour.
            const float Shade=L-48.f;
            Pixels[Y*AtlasW+X]=Y<248?
                FColor(Channel(Face.R+Shade,241),Channel(Face.G+Shade,204),Channel(Face.B+Shade,130),255):
                FColor(Channel(L,241),Channel(L,204),Channel(L+1.f,130),255);
        }
    }
    auto* Image=UTexture2D::CreateTransient(AtlasW,AtlasH,PF_B8G8R8A8,NAME_None,
        TConstArrayView64<uint8>(reinterpret_cast<const uint8*>(Pixels.GetData()),Pixels.Num()*sizeof(FColor)));
    if(Image)
    {
        Image->SRGB=true;Image->Filter=TF_Bilinear;
        Image->AddressX=TA_Clamp;Image->AddressY=TA_Clamp;
        Image->NeverStream=true;Image->UpdateResource();
    }
    return Image;
}

UStaticMesh* Build(UMaterialInterface* Material)
{
    auto* Mesh=NewObject<UStaticMesh>(GetTransientPackage(),NAME_None,RF_Transient);
    const FName Slot(TEXT("Card"));
    Mesh->GetStaticMaterials().Emplace(Material,Slot);
    FMeshDescription D;
    FStaticMeshAttributes A(D);A.Register();
    A.GetVertexInstanceUVs().SetNumChannels(1);
    const auto Group=D.CreatePolygonGroup();
    A.GetPolygonGroupMaterialSlotNames()[Group]=Slot;
    const auto Vertex=[&](float X,float Y,float Depth)
    {
        const auto P=D.CreateVertex();
        A.GetVertexPositions()[P]=FVector3f(Depth,X/Width-.5f,.5f-Y/Height);
        return P;
    };
    const auto Face=[&](FVertexID P,float Band)
    {
        const auto V=D.CreateVertexInstance(P);
        const auto Pos=A.GetVertexPositions()[P];
        A.GetVertexInstanceNormals()[V]=FVector3f(-1,0,0);
        A.GetVertexInstanceTangents()[V]=FVector3f(0,1,0);
        A.GetVertexInstanceBinormalSigns()[V]=1;
        A.GetVertexInstanceColors()[V]=FVector4f(1,1,1,1);
        const FVector2f Tex=Band<0.f?FVector2f((Pos.Y+.5f)*Width*Texels/AtlasW,(.5f-Pos.Z)*Height*Texels/AtlasH):
            FVector2f(Band,.94f);
        A.GetVertexInstanceUVs().Set(V,0,Tex);
        return V;
    };
    const auto Triangle=[&](FVertexInstanceID V0,FVertexInstanceID V1,FVertexInstanceID V2)
    {
        const FVertexInstanceID Tri[]={V0,V1,V2};
        D.CreateTriangle(Group,MakeArrayView(Tri));
    };
    constexpr int32 Steps=8,N=4*(Steps+1);
    constexpr float Z=float(FArtisanRefitStage::CardDepth);
    struct FProfile { float Depth,Expansion,Band; };
    constexpr FProfile Profile[]={{0,0,.005f},{1.25f,1.1f,.14f},{3,1.1f,.33f},
        {4.2f,.58f,.42f},{5.4f,.58f,.55f},{6.7f,.58f,.68f},{8.8f,1.f,.87f},{Z,-.5f,.995f}};
    FVertexInstanceID Last[N],Front[N];
    for(const auto& P:Profile)
    {
        FVertexInstanceID Ring[N];
        for(int32 I=0;I<N;++I)
        {
            const int32 Corner=I/(Steps+1);
            const float Angle=PI+(Corner+float(I%(Steps+1))/Steps)*.5f*PI;
            const float CX=(Corner==0||Corner==3)?Radius:Width-Radius;
            const float CY=Corner<2?Radius:Height-Radius;
            const auto ID=Vertex(CX+(Radius+P.Expansion)*FMath::Cos(Angle),CY+(Radius+P.Expansion)*FMath::Sin(Angle),P.Depth);
            Ring[I]=Face(ID,P.Band);
            if(P.Depth==0)Front[I]=Face(ID,-1);
        }
        if(P.Depth>0)for(int32 I=0;I<N;++I)
        {
            const int32 J=(I+1)%N;
            Triangle(Last[I],Last[J],Ring[I]);Triangle(Ring[I],Last[J],Ring[J]);
        }
        for(int32 I=0;I<N;++I)Last[I]=Ring[I];
    }
    const auto Top=Face(Vertex(Width*.5f,Height*.5f,0),-1);
    const auto Bottom=Face(Vertex(Width*.5f,Height*.5f,Z),.99f);
    for(int32 I=0;I<N;++I)
    {
        const int32 J=(I+1)%N;
        Triangle(Top,Front[J],Front[I]);Triangle(Bottom,Last[I],Last[J]);
    }
    UStaticMesh::FBuildMeshDescriptionsParams Params;
    Params.bFastBuild=true;Params.bMarkPackageDirty=false;Params.bCommitMeshDescription=false;
    Params.bBuildSimpleCollision=false;
    return Mesh->BuildFromMeshDescriptions({&D},Params)?Mesh:nullptr;
}
}

UTexture2D* FArtisanRefitStage::CardFace(EGunsmithModificationTier Tier)
{
    auto& Face=TierFaces.FindOrAdd(Tier);
    if(!Face.IsValid())Face.Reset(ArtisanCard::Finish(Tier));
    return Face.Get();
}

void FArtisanRefitStage::PrepareCardBody(UMaterialInterface* Parent)
{
    auto* Body=ArtisanCard::Build(Parent);
    auto* Style=CardFace(EGunsmithModificationTier::Common);
    if(Body&&Style)Panels.Add(MakePlane(Body,Parent,Style));
}

void FArtisanRefitStage::SetCardFinish(FCard& C,bool bSelected)
{
    auto* Material=CastChecked<UMaterialInstanceDynamic>(C.Plane->GetMaterial(0));
    auto* Face=CardFace(C.Tier);
    Material->SetTextureParameterValue(TEXT("SlateUI"),Face?Face:CardFace(EGunsmithModificationTier::Common));
    Material->SetVectorParameterValue(TEXT("TintColorAndOpacity"),bSelected?
        FLinearColor(1.32f,1.45f,1.39f,1.f):FLinearColor::White);
    C.bDirty=false;C.bLit=bSelected;
}
