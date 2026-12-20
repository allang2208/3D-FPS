#pragma once

#include "CoreMinimal.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "TimerManager.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "HedgeCourtSilkRest.inl"

// Client-only narrow cloth. Two hem rails per panel, eight stations on the authored pleats.
// Rendering interpolates offsets on UV2, so the simulation does not replace the 4K weave or folds.
namespace HedgeConfluenceSilk
{
    static const FName SilkTag(TEXT("HM.Confluence.Silk"));
    constexpr int32 Stations=8;
    constexpr int32 PointsPerStrip=Stations*2;
    constexpr double Step=1./60.;

    struct FPanel
    {
        struct FLink
        {
            int32 A, B;
            double Rest, Stiffness;
        };
        int32 Strip=0;
        TArray<FLink,TInlineAllocator<72>> Links;
        FVector P[PointsPerStrip];
        FVector Prev[PointsPerStrip];
        int32 Param[PointsPerStrip]={};
        FVector Sent[PointsPerStrip];

        const FVector& Rest(int32 Index) const { return HedgeCourtBind::Points[Strip][Index]; }
        void Reset()
        {
            for(int32 I=0; I<PointsPerStrip; ++I) P[I]=Prev[I]=Rest(I);
        }
        void Bind(int32 Id,UMaterialInstanceDynamic* M)
        {
            Strip=Id;
            Reset();
            for(FVector& Last:Sent)Last=FVector::ZeroVector;
            auto Link=[this](int32 A,int32 B,double Stiffness)
            {
                Links.Add(FLink{A,B,FVector::Distance(Rest(A),Rest(B)),Stiffness});
            };
            for(int32 Row=1;Row<Stations;++Row)
            {
                const int32 A=Row*2;
                Link(A,A+1,.93);
                for(int32 E=0;E<2;++E)
                {
                    Link(A+E,A+E-2,.98);                  // Warp
                    Link(A+E,A-2+1-E,.40);                // Bias
                    if(Row>=2)Link(A+E,A+E-4,.135);       // Bending
                    const FName Key(*FString::Printf(TEXT("HC_Rail%d_%02d"),Strip%2,A+E));
                    Param[A+E]=INDEX_NONE;
                    M->InitializeVectorParameterAndGetIndex(Key,FLinearColor::Black,Param[A+E]);
                }
            }
        }
        void Advance(double Time,const FVector& Wind)
        {
            const double Phase=1.72*Strip;
            const double Pressure=FMath::Clamp(Wind.Size()/70.,.23,1.35);
            for(int32 I=2;I<PointsPerStrip;++I)
            {
                const int32 Row=I/2;
                const double Fraction=double(Row)/(Stations-1);
                const double S=Time-Fraction*.34;
                const double Edge=(I%2==0?-1.:1.);
                const double Puff=FMath::PerlinNoise1D(float(S*.84+Phase+3.15));
                const double Eddy=FMath::PerlinNoise1D(float(S*1.86+2.47*Strip+4.19));
                // Differences in pressure across the width twist the loose cloth around its warp.
                FVector Air=Wind*(.82+.34*Puff+.19*Eddy);
                Air.X+=Pressure*(29.*Eddy+12.*Puff+Edge*17.*FMath::Sin(6.5*S+Phase)*Fraction);
                Air.Y+=Pressure*(21.*Puff-16.*Eddy);
                Air.Z+=Pressure*(14.*Eddy+6.*FMath::Sin(4.1*S+Phase));
                const FVector V=(P[I]-Prev[I])/Step;
                const FVector Rel=Air-V;
                const double Drag=FMath::Clamp(4.2+.029*Rel.Size(),4.2,12.);
                const FVector Restore=(Rest(I)-P[I])*(1.1+6.*FMath::Square(1.-Fraction));
                const FVector Force=FVector(0.,0.,-564.)+Rel*Drag+Restore;
                Prev[I]=P[I];
                P[I]+=(V*.976+Force*Step).GetClampedToMaxSize(260.)*Step;
            }
            for(int32 Pass=0;Pass<6;++Pass)
            {
                for(const FLink& L:Links)
                {
                    const FVector D=P[L.B]-P[L.A];
                    const double Len=D.Size();
                    if(Len<.00001)continue;
                    const FVector Adjust=D*((Len-L.Rest)*L.Stiffness/Len);
                    if(L.B<2)P[L.A]+=Adjust;
                    else { P[L.A]+=.5*Adjust; P[L.B]-=.5*Adjust; }
                }
                for(int32 I=2;I<PointsPerStrip;++I)
                {
                    // Prevent folding back through the casting or springing out behind the upper hoop.
                    const double Span=FVector::Distance(Rest(I),Rest(I%2));
                    P[I]=Rest(I)+(P[I]-Rest(I)).GetClampedToMaxSize(.55*Span);
                    const double Radius=FMath::Sqrt(FMath::Square(P[I].Y)+FMath::Square(P[I].Z-432.));
                    if(Radius>=156. && Radius<=172. && P[I].Z>300.)
                        P[I].X=FMath::Min(P[I].X,-3.6);
                    const double Side=Strip<2?-1.:1.;
                    const double Half=FMath::Clamp(98.-.148*(P[I].Z-66.),20.,98.);
                    P[I].Y=Side*FMath::Max(Side*P[I].Y,Half+7.);
                }
            }
        }
        void Upload(UMaterialInstanceDynamic* M)
        {
            for(int32 I=2;I<PointsPerStrip;++I)
            {
                if(Param[I]==INDEX_NONE)continue;
                const FVector Delta=P[I]-Rest(I);
                if (Sent[I].Equals(Delta,.018)) continue;
                if (M->SetVectorParameterByIndex(Param[I],FLinearColor(float(Delta.X),float(Delta.Y),float(Delta.Z),1.f)))
                    Sent[I]=Delta;
            }
        }
    };

    struct FPair
    {
        TWeakObjectPtr<UStaticMeshComponent> Mesh;
        TWeakObjectPtr<UMaterialInstanceDynamic> Material;
        FVector Wind=FVector::ZeroVector;
        FVector Target=FVector::ZeroVector;
        FPanel Panels[2];
        double LastTime=0.,Remainder=0.,NextCheck=0.,NextWind=0.,DistanceSq=0.;
        bool bAwake=false;
        void Update()
        {
            UStaticMeshComponent* S=Mesh.Get();
            UMaterialInstanceDynamic* M=Material.Get();
            if(!S || !M || !S->IsRegistered())return;
            UWorld* W=S->GetWorld();
            if(!W)return;
            const double Now=W->GetTimeSeconds();
            if(Now>=NextCheck)
            {
                NextCheck=Now+.24;
                DistanceSq=DBL_MAX;
                for(FConstPlayerControllerIterator It=W->GetPlayerControllerIterator();It;++It)
                {
                    APlayerController* PC=It->Get();
                    if(!PC || !PC->IsLocalController())continue;
                    FVector Eye; FRotator Rotation;
                    PC->GetPlayerViewPoint(Eye,Rotation);
                    DistanceSq=FMath::Min(DistanceSq,FVector::DistSquared(Eye,S->GetComponentLocation()));
                }
                const bool bNear=DistanceSq<FMath::Square(4100.) && S->WasRecentlyRendered(.65f);
                if(bNear && !bAwake){LastTime=Now-Step;Remainder=0.;}
                bAwake=bNear;
            }
            if(!bAwake || Now-LastTime<(DistanceSq>FMath::Square(2100.)?.032:.011))return;
            if(Now>=NextWind)
            {
                NextWind=Now+.20;
                Target=FVector::ZeroVector;
                if(UFluidPresentationSubsystem* Fields=W->GetSubsystem<UFluidPresentationSubsystem>())
                    Target=Fields->WindAt(S->GetComponentLocation()+FVector(-62.,0.,0.));
                // The open sightline to the east portal admits a weak draught in still weather.
                Target+=FVector(10.+9.*FMath::PerlinNoise1D(float(Now*.53)),3.,0.);
                Target=Target.GetClampedToMaxSize(84.);
            }
            Remainder=FMath::Min(Remainder+FMath::Max(0.,Now-LastTime),4.*Step);
            LastTime=Now;
            while(Remainder>=Step)
            {
                Wind+=(Target-Wind)*.048;
                for(FPanel& Panel:Panels)Panel.Advance(Now-Remainder,Wind);
                Remainder-=Step;
            }
            for(FPanel& Panel:Panels)Panel.Upload(M);
        }
    };

    static void Install(AActor* Owner, UStaticMesh* Asset, const FVector& Center, int32 Side)
    {
        if(!Asset || !Owner || !Owner->GetWorld() || Owner->GetNetMode()==NM_DedicatedServer)return;
        UStaticMeshComponent* Silk=NewObject<UStaticMeshComponent>(Owner,NAME_None,RF_Transient);
        Silk->SetupAttachment(Owner->GetRootComponent());
        Silk->SetMobility(EComponentMobility::Movable);
        Silk->SetStaticMesh(Asset);
        Silk->SetWorldLocation(Center+HedgeCourtBind::Anchor[Side]);
        Silk->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Silk->SetGenerateOverlapEvents(false);
        Silk->SetReceivesDecals(false);
        Silk->SetCanEverAffectNavigation(false);
        Silk->SetCastShadow(true);
        Silk->SetCullDistance(6500.f);
        Silk->SetBoundsScale(2.25f);
        Silk->bAffectDistanceFieldLighting=false;
        Silk->bVisibleInRayTracing=false;
        Silk->ComponentTags.Add(SilkTag);
        Silk->RegisterComponent();
        if(!Owner->GetWorld()->IsGameWorld())return;
        UMaterialInstanceDynamic* M=Silk->CreateDynamicMaterialInstance(0);
        if(!M)return;
        TSharedRef<FPair> Pair=MakeShared<FPair>();
        Pair->Mesh=Silk;
        Pair->Material=M;
        for(int32 I=0;I<2;++I)Pair->Panels[I].Bind(2*Side+I,M);
        FTimerHandle Handle;
        FTimerManagerTimerParameters Params;
        Params.bLoop=true;
        Params.bMaxOncePerFrame=true;
        Owner->GetWorld()->GetTimerManager().SetTimer(Handle,
            FTimerDelegate::CreateWeakLambda(Silk,[Pair](){Pair->Update();}),float(Step),Params);
    }
    static void Release(AActor* Owner)
    {
        TInlineComponentArray<UStaticMeshComponent*> All;
        Owner->GetComponents(All);
        for(UStaticMeshComponent* S:All)
        {
            if(!IsValid(S)||!S->ComponentHasTag(SilkTag))continue;
            if(UWorld* World=S->GetWorld()) World->GetTimerManager().ClearAllTimersForObject(S);
            S->DestroyComponent();
        }
    }
}
