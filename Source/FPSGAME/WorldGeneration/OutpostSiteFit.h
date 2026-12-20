#pragma once
#include "CoreMinimal.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"
#include "Components/SkeletalMeshComponent.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"

namespace OutpostSite
{
    inline constexpr TCHAR Log[] = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/SiteFit/A_Site_CarryLog.A_Site_CarryLog");
    inline constexpr TCHAR Stone[] = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/SiteFit/A_Site_CarryStone.A_Site_CarryStone");
    inline constexpr TCHAR Mine[] = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/SiteFit/A_Site_PickaxeMine.A_Site_PickaxeMine");
    inline constexpr TCHAR Axe[] = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/SiteFit/SW_Site_Axe.SW_Site_Axe");
    inline constexpr TCHAR Split[] = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/SiteFit/SW_Site_Split.SW_Site_Split");
    inline constexpr TCHAR Pull[] = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/SiteFit/SW_Site_Pull.SW_Site_Pull");
    inline constexpr TCHAR Push[] = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/SiteFit/SW_Site_Push.SW_Site_Push");
    inline constexpr TCHAR Pick[] = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/SiteFit/SW_Site_Pick.SW_Site_Pick");
    inline constexpr float Bark = 36.f/80.f;
    inline constexpr float SplitA = 38.7f/80.f;
    inline constexpr float SplitB = 39.1f/80.f;
    inline constexpr float Draw = 16.f/78.f;
    inline constexpr float Return = 64.f/78.f;
    inline constexpr float Seam = 40.f/80.f;
    inline constexpr int32 Count = 5;
    // The clothed forearm body also contains covered lower-body sections. Hide those
    // draw calls at hydration, including while the masked shader is warming up.
    inline void MaskUnderClothes(USkeletalMeshComponent* Body, USkeletalMesh* Rig)
    {
        const auto* Data = Rig->GetResourceForRendering();
        if (!Data) return;
        for (int32 L=0; L<Data->LODRenderData.Num(); ++L)
        {
            const auto& Sections = Data->LODRenderData[L].RenderSections;
            for (int32 S=0; S<Sections.Num(); ++S)
            {
                const int32 M = Sections[S].MaterialIndex;
                if (!Rig->GetMaterials().IsValidIndex(M)) continue;
                const FName Slot = Rig->GetMaterials()[M].MaterialSlotName;
                if (Slot != TEXT("SkinHands") && Slot != TEXT("SkinArms"))
                    Body->ShowMaterialSection(M,S,false,L);
            }
        }
    }
    inline bool Crossed(float Last, float Phase, float Mark, double Dt)
    {
        if (Last < 0.f || Dt <= 0. || Dt > .23) return false;
        const float Advance = FMath::Frac(1.f + Phase - Last);
        const float Age = FMath::Frac(1.f + Phase - Mark);
        return Advance < .4f && Age < Advance && Age < .16f;
    }
    inline double ListenerSquared(UWorld* World,const FVector& Point)
    {
        double MinSq = 1.e14;
        for (auto It = World->GetPlayerControllerIterator(); It; ++It)
        {
            const APlayerController* PC = It->Get();
            if (!PC || !PC->IsLocalController()) continue;
            FVector Eye;
            FRotator Rot;
            PC->GetPlayerViewPoint(Eye,Rot);
            MinSq = FMath::Min(MinSq, FVector::DistSquared(Eye,Point));
        }
        return MinSq;
    }
    inline UInstancedStaticMeshComponent* MakePool(AActor* Owner, UStaticMesh* Mesh)
    {
        if (!Mesh) return nullptr;
        auto* Pool = NewObject<UInstancedStaticMeshComponent>(Owner,NAME_None,RF_Transient);
        Pool->SetupAttachment(Owner->GetRootComponent());
        Pool->SetAbsolute(true,true,true);
        Pool->SetMobility(EComponentMobility::Movable);
        Pool->SetStaticMesh(Mesh);
        Pool->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Pool->SetGenerateOverlapEvents(false);
        Pool->SetCanEverAffectNavigation(false);
        Pool->SetCastShadow(false);
        Pool->SetVisibleInRayTracing(false);
        Pool->SetReceivesDecals(false);
        Pool->bAffectDistanceFieldLighting = false;
        Pool->bAffectDynamicIndirectLighting = false;
        Pool->SetVisibility(false);
        TArray<FTransform> Instances;
        Instances.Init(FTransform::Identity, Count);
        Pool->AddInstances(Instances,false,false,false);
        Pool->RegisterComponent();
        return Pool;
    }
    inline void Stop(UInstancedStaticMeshComponent* Pool, double& Start)
    {
        if (Pool && Pool->IsVisible()) Pool->SetVisibility(false);
        Start = -1.;
    }
    inline void Update(UInstancedStaticMeshComponent* Pool, double& Start, double Now, float Yaw, bool bSaw)
    {
        const double Age = Now - Start;
        if (!Pool || !Pool->GetStaticMesh() || Age < 0. || Age >= .26)
        {
            Stop(Pool,Start);
            return;
        }
        const auto Bounds = Pool->GetStaticMesh()->GetBounds();
        FTransform Transforms[Count];
        for (int32 I=0; I<Count; ++I)
        {
            const double T = FMath::Min(1., Age / (.26 - (I%3)*.022));
            const double Sign = (I&1) ? 1. : -1.;
            const double Radius = (bSaw ? .26 : .76) * (1.+.12*(I%4)) * (1.-FMath::SmoothStep(.63,1.,T));
            const double Theta = Yaw + Sign*(28.+10.*I);
            FVector Offset = FRotator(0.,Theta,0.).Vector() * ((bSaw ? 11. : 19.) + I*2.) * T;
            Offset.Z = (bSaw ? 5. : 13.)*4.*T*(1.-T) - 10.*T;
            const FQuat Spin = FRotator(47.*I+450.*Age,Theta+400.*Age,Sign*230.*Age).Quaternion();
            const FVector Scale = FVector(.78,.55,1.12) * (Radius / FMath::Max(1.,Bounds.BoxExtent.GetMax()));
            Transforms[I] = FTransform(Spin,Offset-Spin.RotateVector(Bounds.Origin*Scale),Scale);
        }
        Pool->BatchUpdateInstancesTransforms(0,MakeArrayView(Transforms),false,true,true);
        if (!Pool->IsVisible()) Pool->SetVisibility(true);
    }
    inline void Trace(const TCHAR* Job, float Phase, float Mark, bool bAudio, bool bDebris, double RangeSq)
    {
#if WITH_EDITOR
        if (FParse::Param(FCommandLine::Get(),TEXT("WorkerFitPeer")) && FParse::Param(FCommandLine::Get(),TEXT("WFSite")))
            UE_LOG(LogTemp,Display,TEXT("SITEHIT job=%s phase=%.5f mark=%.5f sound=%d chips=%d cm=%.1f"), Job,Phase,Mark,int32(bAudio),int32(bDebris),FMath::Sqrt(RangeSq));
#endif
    }
}
