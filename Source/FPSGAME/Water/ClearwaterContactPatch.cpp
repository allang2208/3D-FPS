#include "../WorldGeneration/RiverPilotFXSubsystem.h"
#include "ClearwaterSamples.h"
#include "WaterLocalView.h"
#include "ClearwaterRain.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/Material.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/StrongObjectPtr.h"

// Fixed-step damped wave equation, absorbing border. Only the nearest active
// surface receives this secondary response. Other hits retain native rings.
struct FCWContactPatch
{
    static constexpr int32 Side=128;
    static constexpr double Pitch=6., Span=Pitch*Side;
    TStrongObjectPtr<UTexture2D> Map;
    TWeakObjectPtr<UMaterialInstanceDynamic> Target;
    FVector Anchor=FVector::ZeroVector;
    float H[2][Side*Side]={};
    int32 Current=0;
    double Last=0.;
    float Accum=0.f;

    void Stop()
    {
        if(auto* M=Target.Get()) M->SetVectorParameterValue(TEXT("CWField"),FLinearColor::Transparent);
        Target.Reset();
    }
    void Solve()
    {
        const float* A=H[Current];
        float* B=H[1-Current];
        for(int32 Y=1;Y<Side-1;++Y)
        for(int32 X=1;X<Side-1;++X)
        {
            const int32 I=X+Side*Y;
            const int32 D=FMath::Min(FMath::Min(X,Side-X-1),FMath::Min(Y,Side-Y-1));
            const float Lap=A[I-1]+A[I+1]+A[I-Side]+A[I+Side]-4.f*A[I];
            B[I]=(A[I]+.963f*(A[I]-B[I])+.372f*Lap)*FMath::Min(.998f,.78f+.0183f*D);
        }
        Current^=1;
    }
    void Upload()
    {
        if(!Map.IsValid())
        {
            Map.Reset(UTexture2D::CreateTransient(Side,Side,PF_B8G8R8A8));
            if(!Map.IsValid())return;
            Map->SRGB=false;Map->NeverStream=true;Map->Filter=TF_Bilinear;
            Map->AddressX=TA_Clamp;Map->AddressY=TA_Clamp;Map->UpdateResource();
        }
        const float* A=H[Current];
        FColor* Pixels=static_cast<FColor*>(FMemory::Malloc(Side*Side*sizeof(FColor)));
        for(int32 Y=0;Y<Side;++Y)
        for(int32 X=0;X<Side;++X)
        {
            const int32 I=X+Side*Y;
            auto Pack=[](float V){return uint8(FMath::Clamp(int32(128.f+V*104.f),0,255));};
            Pixels[I]=(X==0||Y==0||X==Side-1||Y==Side-1) ? FColor(128,128,0) :
                FColor(Pack(A[I-1]-A[I+1]),Pack(A[I-Side]-A[I+Side]),Pack(A[I]));
        }
        static const FUpdateTextureRegion2D Full(0,0,0,0,Side,Side);
        Map->UpdateTextureRegions(0,1,&Full,Side*4,4,reinterpret_cast<uint8*>(Pixels),
            [](uint8* Data,const FUpdateTextureRegion2D*){FMemory::Free(Data);});
        if(auto* M=Target.Get())
        {
            M->SetTextureParameterValue(TEXT("CWMap"),Map.Get());
            M->SetVectorParameterValue(TEXT("CWField"),FLinearColor(Anchor.X,Anchor.Y,Anchor.Z,float(1./Span)));
        }
    }
};

void URiverPilotFXSubsystem::ExcitePatch(const FFluidWaterContact& Contact,float Strength,float Radius)
{
    auto* M=Contact.Material.Get();
    if(!M||!ClearwaterSamples::Enabled()||!M->GetMaterial())return;
    const FName Key=M->GetMaterial()->GetFName();
    if(Key==TEXT("M_CW2_Stream"))
    {
        // FRL1 river and lake share a mesh. Keep the patch upstream of the delta.
        if(Contact.Position.X<-28600.||Contact.Position.Y<47000.)return;
    }
    else if(Key!=TEXT("M_CW2_Spring")&&Key!=TEXT("M_CW2_Cup")&&!ClearwaterRain::HasPatch(Key))return;
    auto* PC=WaterLocalView::Controller(GetWorld());if(!PC)return;
    FVector Eye;FRotator Rot;PC->GetPlayerViewPoint(Eye,Rot);
    if(FVector::DistSquared(Eye,Contact.Position)>FMath::Square(3000.))return;
    if(!LocalPatch) LocalPatch=MakeShared<FCWContactPatch>();
    auto& P=*LocalPatch;
    const double Now=GetWorld()->GetTimeSeconds();
    if(P.Target.Get()!=M||FVector::DistSquared2D(P.Anchor,Contact.Position)>FMath::Square(290.))
    {
        if(P.Target.IsValid()&&Now-P.Last<.42&&FVector::DistSquared(Eye,P.Anchor)<FVector::DistSquared(Eye,Contact.Position))return;
        P.Stop();P.Target=M;P.Anchor=Contact.Position;
        FMemory::Memzero(P.H);P.Accum=0.f;
    }
    const FVector Offset=(Contact.Position-P.Anchor)/P.Pitch;
    const int32 CX=P.Side/2+FMath::RoundToInt(Offset.X),CY=P.Side/2+FMath::RoundToInt(Offset.Y);
    const float R=FMath::Clamp(Radius/6.f,1.6f,6.f);
    const int32 Ext=FMath::CeilToInt(R*1.65f);
    for(int32 Y=-Ext;Y<=Ext;++Y)
    for(int32 X=-Ext;X<=Ext;++X)
    {
        const float Q=float(X*X+Y*Y)/(R*R);
        float& H=P.H[P.Current][(CY+Y)*P.Side+CX+X];
        H=FMath::Clamp(H+.31f*Strength*(1.f-Q)*FMath::Exp(-1.5f*Q),-1.f,1.f);
    }
    P.Last=Now;
}

void URiverPilotFXSubsystem::StepPatch(const FVector& Eye,float DeltaSeconds)
{
    auto& P=*LocalPatch;
    if(!P.Target.IsValid()||GetWorld()->GetTimeSeconds()-P.Last>3.5||FVector::DistSquared(Eye,P.Anchor)>FMath::Square(3100.))
    {
        P.Stop();LocalPatch.Reset();return;
    }
    P.Accum=FMath::Min(P.Accum+DeltaSeconds,.10f);
    if(P.Accum<.03332f)return;
    do {P.Solve();P.Accum-=1.f/30.f;}while(P.Accum>=.03332f);
    P.Upload();
}
