// Only available in the development editor's standalone game process.
#if WITH_EDITOR
#include "ClearwaterSamples.h"
#include "../Dungeons/HedgeMazeDungeonGenerator.h"
#include "../WorldGeneration/ForestVillageRegion.h"
#include "../WorldGeneration/TemperateHillsWorld.h"
#include "../WorldGeneration/RiverPilotFXSubsystem.h"
#include "../FPSWeatherManager.h"
#include "Components/StaticMeshComponent.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Containers/Ticker.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/HUD.h"
#include "HAL/IConsoleManager.h"
#include "Misc/FileHelper.h"
#include "DynamicRHI.h"
#include "RenderTimer.h"
#include "UnrealClient.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/StrongObjectPtr.h"

namespace CWReview
{
struct FPair
{
    TWeakObjectPtr<UStaticMeshComponent> Part;
    TStrongObjectPtr<UMaterialInterface> NewMat,OldMat;
    TStrongObjectPtr<UStaticMesh> NewFlow,OldFlow;
};
struct FView { FVector Eye,Aim; float Angle; };
struct FPass
{
    FString Dir,Stats=TEXT("view,pass,version,frame,wall_ms,game_ms,render_ms,gpu_ms\n"),Log;
    TWeakObjectPtr<ACameraActor> Camera;
    TWeakObjectPtr<UStaticMeshComponent> Surface;
    TArray<FPair> Pairs;
    TArray<FView> Views;
    int32 Frame=0,View=0,Pass=0;
    double Start=FPlatformTime::Seconds(),Prev=0,SettledAt=0;
    bool bCreek=false,bDone=false;
    void Note(const FString& Text)
    {
        Log+=Text+TEXT("\n");
        UE_LOG(LogTemp,Display,TEXT("CW2 %s"),*Text);
        FFileHelper::SaveStringToFile(Log,*(Dir/TEXT("review.txt")));
    }
    void Pair(UStaticMeshComponent* C,const FString& Old,bool bPool=false,bool bJet=false)
    {
        auto* M=C->GetMaterial(0);
        auto* Donor=LoadObject<UMaterialInterface>(nullptr,*Old);
        if(!M||!Donor)return;
        auto& P=Pairs.AddDefaulted_GetRef();
        P.Part=C;P.NewMat.Reset(M);
        if(bPool)
        {
            auto* PrevMat=UMaterialInstanceDynamic::Create(Donor,C);
            if(auto* Live=Cast<UMaterialInstanceDynamic>(M))PrevMat->CopyParameterOverrides(Live);
            P.OldMat.Reset(PrevMat);
        }
        else P.OldMat.Reset(Donor);
        if(bJet)
        {
            P.NewFlow.Reset(C->GetStaticMesh());
            P.OldFlow.Reset(LoadObject<UStaticMesh>(nullptr,TEXT("/Game/Dungeons/HedgeMaze/PlanA40/Meshes/SM_HM_A40_Flow.SM_HM_A40_Flow")));
        }
        Note(C->GetName()+TEXT("  ")+M->GetMaterial()->GetName()+TEXT(" <-> ")+Donor->GetName());
    }
    bool Setup(UWorld* W,APlayerController* PC)
    {
        APawn* Pawn=PC->GetPawn();
        if(!Pawn||!W->GetGameViewport())return false;
        if(bCreek)
        {
            TActorIterator<ATemperateHillsWorld> Hills(W);
            if(!Hills||!Hills->bReady||PC->IsMoveInputIgnored())return false;
            TActorIterator<AForestVillageRegion> It(W);if(!It)return false;
            auto* C=FindObject<UStaticMeshComponent>(*It,TEXT("ForestRiverLakeWater"));
            // bReady is player admission, the streamed water layer can bind much later.
            if(!C||!Cast<UMaterialInstanceDynamic>(C->GetMaterial(0)))return false;
            const FName Bound=C->GetMaterial(0)->GetMaterial()->GetFName();
            if(Bound!=TEXT("M_CW2_Stream")&&Bound!=TEXT("M_CWR_Stream"))return false;
            Surface=C;
            Pair(C,TEXT("/Game/Fluids/RiverPilot20260923/M_RiverPilot.M_RiverPilot"),true);
            Views.Add({{6940,57225,-497},{6070,57685,-681},76.f});
            Views.Add({{6880,57288,-507},{6660,57485,-661},65.f});
            Views.Add({{7550,56760,-113},{5500,57920,-665},72.f});
            Pawn->SetActorLocation(FVector(6810,56730,-389),false,nullptr,ETeleportType::TeleportPhysics);
        }
        else
        {
            TActorIterator<AHedgeMazeDungeonGenerator> It(W);
            if(!It||!It->GeneratedSeed)return false;
            FString Msg;
            if(!It->TeleportPlayerToRoom(PC,TEXT("T3"),false,Msg))return false;
            Note(Msg);
            TInlineComponentArray<UStaticMeshComponent*> Meshes(*It);
            const FString HM=TEXT("/Game/Dungeons/HedgeMaze/PlanA41/Materials/");
            auto Path=[&](const FString& Key){return HM+Key+TEXT(".")+Key;};
            for(auto* C:Meshes)
            {
                if(!C->GetStaticMesh())continue;
                const FString Key=C->GetStaticMesh()->GetName();
                if(Key==TEXT("SM_HM_A40_Pool")){Surface=C;Pair(C,Path(TEXT("MI_HM_A41_Spring")),true);}
                else if(Key==TEXT("SM_HM_A40_Bowl"))Pair(C,Path(TEXT("MI_HM_A41_Cloister")),true);
                else if(Key==TEXT("SM_CW2_Outflow"))Pair(C,Path(TEXT("M_HM_A41_Jets")),false,true);
                else if(Key==TEXT("SM_HM_A41_Autumn"))Pair(C,Path(TEXT("M_HM_A41_Leaves")));
                else if(C->GetName().StartsWith(TEXT("HISM_Spring"))&&C->GetMaterial(0)&&C->GetMaterial(0)->GetMaterial()->GetName()==TEXT("M_CW2_Stone"))
                    Pair(C,Path(TEXT("M_HM_A41_Tideline")));
            }
            if(!Surface.IsValid()){Note(TEXT("Missing T3 pool"));bDone=true;return false;}
            const FVector O=Surface->GetComponentLocation()+FVector(0.,0.,32.1);
            Views.Add({O+FVector(-696.,0.,162.),O+FVector(0.,0.,2.),77.f});
            Views.Add({O+FVector(-282.,-130.,71.),O+FVector(-147.,-8.,8.),61.f});
            Views.Add({O+FVector(-361.,305.,289.),O+FVector(-70.,28.,-29.),69.f});
        }
        for(TActorIterator<AFPSWeatherManager> It(W);It;++It)
        {
            It->RealSecondsPerGameDay=864000.f;
            It->AdvanceGameTime(FMath::Fmod((bCreek?10.5f:16.4f)-24.f*It->NormalizedDayTime+24.f,24.f)+.0001f);
            It->SetWeatherState(EFPSWeatherState::Clear);
        }
        SettledAt=FPlatformTime::Seconds();
        Pawn->SetCanBeDamaged(false);
        Pawn->SetActorHiddenInGame(true);
        auto* Cam=W->SpawnActor<ACameraActor>(Views[0].Eye,(Views[0].Aim-Views[0].Eye).Rotation());
        Camera=Cam;PC->bAutoManageActiveCameraTarget=false;
        PC->SetViewTarget(Cam);
        if(PC->GetHUD())PC->GetHUD()->bShowHUD=false;
        W->GetGameViewport()->RemoveAllViewportWidgets();
        Note(FString::Printf(TEXT("Scene=%s Version=%s pairs=%d resolution=%dx%d"),*W->GetMapName(),*Surface->GetMaterial(0)->GetMaterial()->GetName(),Pairs.Num(),W->GetGameViewport()->Viewport->GetSizeXY().X,W->GetGameViewport()->Viewport->GetSizeXY().Y));
        return true;
    }
    bool Tick(float)
    {
        const double Now=FPlatformTime::Seconds();
        if(bDone||Now-Start>390.){if(!bDone)Note(TEXT("timeout"));FPlatformMisc::RequestExit(false);return false;}
        UWorld* W=GEngine&&GEngine->GameViewport?GEngine->GameViewport->GetWorld():nullptr;
        if(!W||!W->HasBegunPlay())return true;
        auto* PC=W->GetFirstPlayerController();if(!PC)return true;
        if(!Camera.IsValid()&&!Setup(W,PC))return true;
        if(View>=Views.Num())
        {
            if(Frame==0)
            {
                const auto& Shot=Views[1];
                Camera->SetActorLocationAndRotation(Shot.Eye,(Shot.Aim-Shot.Eye).Rotation());
                Camera->GetCameraComponent()->SetFieldOfView(Shot.Angle);
                for(auto& P:Pairs)if(P.Part.IsValid())
                {
                    if(P.NewFlow.IsValid())P.Part->SetStaticMesh(P.NewFlow.Get());
                    P.Part->SetMaterial(0,P.NewMat.Get());
                }
            }
            if(Frame==60||Frame==66)
            {
                auto* FX=W->GetSubsystem<URiverPilotFXSubsystem>();
                const FVector Hit=bCreek?FVector(6660.,57485.,-660.):Surface->GetComponentLocation()+FVector(-229.,-49.,0.);
                bool Valid=false;
                if(FX)Valid=FX->TryBulletCrossing(Hit+FVector(0.,0.,180.),Hit-FVector(0.,0.,220.),32000.f);
                Note(FString::Printf(TEXT("impact hit=%d t=%.3f"),int32(Valid),W->GetTimeSeconds()));
            }
            if(Frame==84)
            {
                auto* M=Cast<UMaterialInstanceDynamic>(Surface->GetMaterial(0));
                FLinearColor Patch=FLinearColor::Transparent;
                if(M)M->GetVectorParameterValue(FMaterialParameterInfo(TEXT("CWField")),Patch);
                Note(FString::Printf(TEXT("impact field=%s"),*Patch.ToString()));
                W->GetGameViewport()->RemoveAllViewportWidgets();
                FScreenshotRequest::RequestScreenshot(Dir/TEXT("Impact.png"),false,false);
            }
            if(++Frame>118&&!FScreenshotRequest::IsScreenshotRequested()){Note(TEXT("complete"));bDone=true;}
            return true;
        }
        const bool New=Pass==1||Pass==2;
        const auto& V=Views[View];
        if(Now-SettledAt<19.){Prev=Now;return true;}
        const int32 Warm=(Pass==0&&View==0)?340:72;
        constexpr int32 Count=72;
        if(Frame==0)
        {
            for(auto& P:Pairs)if(P.Part.IsValid())
            {
                if(P.OldFlow.IsValid())P.Part->SetStaticMesh(New?P.NewFlow.Get():P.OldFlow.Get());
                P.Part->SetMaterial(0,New?P.NewMat.Get():P.OldMat.Get());
            }
            Camera->SetActorLocationAndRotation(V.Eye,(V.Aim-V.Eye).Rotation());
            Camera->GetCameraComponent()->SetFieldOfView(V.Angle);
            Note(FString::Printf(TEXT("view=%d pass=%d V2=%d eye=%s target=%s FOV=%.1f"),View,Pass,int32(New),*V.Eye.ToString(),*V.Aim.ToString(),V.Angle));
        }
        if(PC->GetViewTarget()!=Camera.Get())PC->SetViewTarget(Camera.Get());
        if(Frame>=Warm&&Frame<Warm+Count)
        {
            Stats+=FString::Printf(TEXT("%d,%d,%d,%d,%.4f,%.4f,%.4f,%.4f\n"),View,Pass,int32(New),Frame-Warm,1000.*(Now-Prev),
                FPlatformTime::ToMilliseconds(GGameThreadTime),FPlatformTime::ToMilliseconds(GRenderThreadTime),FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles(0)));
        }
        if(Frame==Warm+Count&&Pass<2)
        {
            W->GetGameViewport()->RemoveAllViewportWidgets();
            FScreenshotRequest::RequestScreenshot(Dir/FString::Printf(TEXT("View%d_%s.png"),View,New?TEXT("new"):TEXT("old")),false,false);
        }
        Prev=Now;
        if(++Frame>=Warm+Count+10&&!FScreenshotRequest::IsScreenshotRequested())
        {
            FFileHelper::SaveStringToFile(Stats,*(Dir/TEXT("frames.csv")));
            Frame=0;
            if(++Pass==4){Pass=0;++View;}
        }
        return true;
    }
};
static FAutoConsoleCommand Capture(TEXT("fps.Test.ClearwaterPair"),TEXT("Review isolated water samples."),
FConsoleCommandDelegate::CreateLambda([]{
    if(!FParse::Param(FCommandLine::Get(),TEXT("CWReview"))||!FApp::IsGame())return;
    auto C=MakeShared<FPass>();
    if(!FParse::Value(FCommandLine::Get(),TEXT("CWOut="),C->Dir))return;
    C->bCreek=FParse::Param(FCommandLine::Get(),TEXT("CWCreek"));
    FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([C](float Delta){return C->Tick(Delta);}));
}));
}
#endif
