// Opt-in inventory display review in a standalone editor-target game, using a disposable profile.
// Uses the game's item data, inspection scene and opacity mask. Never sets the display shader.
#if WITH_EDITOR
#include "../UI/M4GunsmithWidget.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/TransitLoadingSubsystem.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/PolymerMagazine.h"
#include "../Weapons/QBZ191Obsidian.h"
#include "AssetCompilingManager.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "Containers/Ticker.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "ImageUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Math/OrthoMatrix.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "RenderingThread.h"
#include "Serialization/JsonSerializer.h"
#include "ShaderCompiler.h"
#include "UnrealClient.h"
#include "UObject/UObjectIterator.h"
#include "UObject/StrongObjectPtr.h"

namespace PolymerDisplayReview
{
struct FSession
{
    FString Profile,Out,Key;
    const bool bRims=FParse::Param(FCommandLine::Get(),TEXT("PolymerRims"));
    double Start=FPlatformTime::Seconds(),Next=0.;
    int32 Case=0,Angle=0,Stage=0,Expected=0,Limit=0;
    uint64 Frame=0;
    TStrongObjectPtr<UM4GunsmithWidget> Panel;
    FColdSteelItem Item;
    TMap<FString,double> Widths;

    bool Stop(const FString& Reason)
    {
        if(Panel.IsValid())Panel->CloseStandalonePreview();
        Panel.Reset();
        if(Reason.IsEmpty()){UE_LOG(LogTemp,Display,TEXT("POLY_REVIEW complete: %s"),*Out);}
        else {UE_LOG(LogTemp,Error,TEXT("POLY_REVIEW %d / %d: %s"),Case,Angle,*Reason);}
        FPlatformMisc::RequestExitWithStatus(false,Reason.IsEmpty()?0:3);
        return false;
    }
    static bool Save(UTextureRenderTarget2D* Colour,UTextureRenderTarget2D* Mask,const FString& File)
    {
        FlushRenderingCommands();
        TArray<FFloat16Color> Lit;
        TArray<FColor> Alpha,Pixels;
        if(!Colour->GameThread_GetRenderTargetResource()->ReadFloat16Pixels(Lit)
           ||!Mask->GameThread_GetRenderTargetResource()->ReadPixels(Alpha)||Lit.Num()!=Alpha.Num())return false;
        int32 Solid=0;
        const FLinearColor BG(FColor(76,82,91));
        Pixels.Reserve(Lit.Num());
        for(int32 I=0;I<Lit.Num();++I)
        {
            const float A=1.f-Alpha[I].A/255.f;
            if(A>.8f)++Solid;
            FLinearColor Value=FMath::Lerp(BG,FLinearColor(Lit[I]),A);
            Value.A=1.f;
            Pixels.Add(Value.ToFColorSRGB());
        }
        if(Solid<2000)return false;
        TArray64<uint8> Png;
        FImageUtils::PNGCompressImageArray(Colour->SizeX,Colour->SizeY,Pixels,Png);
        return FFileHelper::SaveArrayToFile(Png,*File);
    }
    bool Photo()
    {
        auto* Mat=Cast<UMaterialInstanceDynamic>(Panel->StandaloneBrush()->GetResourceObject());
        if(!Mat)return false;
        auto* Colour=Cast<UTextureRenderTarget2D>(Mat->K2_GetTextureParameterValue(TEXT("PreviewTexture")));
        auto* Mask=Cast<UTextureRenderTarget2D>(Mat->K2_GetTextureParameterValue(TEXT("PreviewCoverage")));
        if(!Colour||!Mask)return false;
        USceneCaptureComponent2D *Camera=nullptr,*Coverage=nullptr;
        for(TObjectIterator<USceneCaptureComponent2D> It;It;++It)
        {
            if(!It->IsRegistered())continue;
            if(It->TextureTarget.Get()==Colour)Camera=*It;
            if(It->TextureTarget.Get()==Mask)Coverage=*It;
        }
        if(!Camera||!Coverage||!Camera->bUseCustomProjectionMatrix)return false;
        UStaticMeshComponent* Part=nullptr;
        for(const auto& Weak:Camera->ShowOnlyComponents)
        {
            auto* Mesh=Cast<UStaticMeshComponent>(Weak.Get());
            if(Mesh&&Mesh->GetStaticMesh()&&Mesh->GetStaticMesh()->GetName().StartsWith(TEXT("SM_Polymer_")))
            {Part=Mesh;break;}
        }
        if(!Part){UE_LOG(LogTemp,Error,TEXT("POLY_REVIEW missing mesh: %s"),*Key);return false;}
        const auto& Data=Part->GetCustomPrimitiveData().Data;
        const int32 Actual=Data.IsValidIndex(PolymerMagazine::DataIndex)?
            FMath::RoundToInt(64.f*Data[PolymerMagazine::DataIndex]):-1;
        const FString Asset=Part->GetStaticMesh()->GetName();
        const FString ExpectedAsset=FString::Printf(TEXT("SM_Polymer_%s_%s"),Case>=6?TEXT("201"):TEXT("191"),(Case/3)%2?TEXT("Long"):TEXT("Standard"));
        UE_LOG(LogTemp,Display,TEXT("POLY_REVIEW %s angle=%d asset=%s item=%d primitive=%d capacity=%d"),*Key,Angle,*Asset,Expected,Actual,Limit);
        if(Actual!=Expected||Asset!=ExpectedAsset||PolymerMagazine::Capacity(Part)!=Limit)return false;
        if(Angle==0&&Case%3==0)
        {
            if(!Save(Colour,Mask,Out/(Key+TEXT("_context.png"))))return false;
        }
        const FTransform LocalView=Part->GetComponentTransform().GetRelativeTransform(Camera->GetComponentTransform());
        const FBox B=Part->GetStaticMesh()->GetBoundingBox().TransformBy(LocalView);
        const FVector Aim=B.GetCenter();
        constexpr int32 W=1440,H=1440;
        if(Colour->SizeX!=W||Colour->SizeY!=H)
        {
            Colour->ResizeTarget(W,H);Mask->ResizeTarget(W,H);
            FlushRenderingCommands();
        }
        const FString FrameKey=Asset+FString::FromInt(Angle);
        double& Half=Widths.FindOrAdd(FrameKey);
        if(Half<=0.)Half=FMath::Max(B.GetExtent().Y,B.GetExtent().Z)*1.20;
        FMatrix Projection=FReversedZOrthoMatrix(Half,Half,1.f/1999.9f,-.1f);
        Projection.M[3][0]=-Aim.Y/Half;
        Projection.M[3][1]=-Aim.Z/Half;
        TGuardValue<FMatrix> A(Camera->CustomProjectionMatrix,Projection);
        TGuardValue<FMatrix> BGuard(Coverage->CustomProjectionMatrix,Projection);
        Camera->GetWorld()->SendAllEndOfFrameUpdates();
        for(int32 I=0;I<2;++I){Coverage->CaptureScene();Camera->CaptureScene();FlushRenderingCommands();}
        return Save(Colour,Mask,Out/(Key+(Angle==0?TEXT("_side.png"):Angle==1?TEXT("_angle.png"):TEXT("_reverse.png"))));
    }
    bool Tick(float)
    {
        const double Now=FPlatformTime::Seconds();
        if(Now-Start>360.)return Stop(TEXT("Timed out waiting for the game"));
        if(Now<Next||GFrameCounter<Frame)return true;
        UWorld* World=nullptr;
        if(GEngine)for(const auto& C:GEngine->GetWorldContexts())
            if(C.WorldType==EWorldType::Game&&C.World()&&C.World()->GetFirstPlayerController()){World=C.World();break;}
        if(!World||!World->GetGameInstance())return true;
        auto* PC=World->GetFirstPlayerController();
        auto* P=World->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
        auto* G=World->GetGameInstance()->GetSubsystem<UGunsmithSystem>();
        if(!PC->GetPawn()||!G||!P)return true;
        if(!P->IsAudit()||P->ProfileSlot()!=TEXT("ColdSteel_")+Profile)return Stop(TEXT("Unexpected profile"));
        if(auto* Loading=World->GetGameInstance()->GetSubsystem<UTransitLoadingSubsystem>();Loading&&Loading->IsHoldingGameplayInput())
            Loading->ReleaseToGameplay();
        if(World->IsPaused())PC->SetPause(false);
        if(Stage==0)
        {
            const bool b201=Case>=6,bLong=(Case/3)%2==1;
            if(Case%3==0)
            {
                if(Panel.IsValid())Panel->CloseStandalonePreview();
                Panel.Reset(CreateWidget<UM4GunsmithWidget>(PC,UM4GunsmithWidget::StaticClass()));
                if(!Panel.IsValid())return Stop(TEXT("No game inspection widget"));
                Item=P->CreateItem(b201?TEXT("ue_lmg201"):TEXT("ue_qbz191"));
                TSharedPtr<FJsonObject> Root;
                if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data),Root)||!Root.IsValid())
                    return Stop(TEXT("Missing item definition"));
                auto Parts=MakeShared<FJsonObject>();
                Parts->SetStringField(TEXT("magazine"),bLong?PolymerMagazine::Extended:PolymerMagazine::Standard);
                if(!b201)Parts->SetStringField(TEXT("body"),QBZ191Obsidian::Id);
                Root->SetObjectField(TEXT("gunsmith_parts"),Parts);
                Item.Data.Reset();
                FJsonSerializer::Serialize(Root.ToSharedRef(),TJsonWriterFactory<>::Create(&Item.Data));
                const auto Installed=G->Installed(Item);
                Limit=G->CalculateItem(Item,Installed).Capacity;
                if(Limit!=(b201?40:30)+(bLong?10:0))return Stop(FString::Printf(TEXT("Unexpected capacity %d"),Limit));
            }
            Expected=Case%3==0?Limit:Case%3==1?Limit/2:0;
            Item.Magazine=Expected;
            Key=FString::Printf(TEXT("%s_%s_%02d"),b201?TEXT("201"):TEXT("191"),bLong?TEXT("long"):TEXT("std"),Expected);
            Panel->SetStandaloneItem(Item);
            if(!Panel->HasWorkbenchCapture())return Stop(TEXT("Inspection did not initialize"));
            Panel->SetSidePreview(true);
            Angle=0;
            if(bRims)Panel->RotatePreview(FVector2D(-171.,0.));
        }
        else if(Stage==1)
        {
            Panel->SetSidePreview(true);
            if(bRims)Panel->RotatePreview(FVector2D(Angle==1?-257.14:257.14,0.));
            else Panel->RotatePreview(FVector2D(Angle==1?86.:469.,Angle==1?-14.:12.));
        }
        else
        {
            Panel->TickStandalonePreview(.3f,nullptr);
            if(!Photo())return Stop(TEXT("Capture or readback failed"));
            if(++Angle<3)Stage=1;
            else{Stage=0;if(++Case==12)return Stop(FString());}
            return true;
        }
        Panel->TickStandalonePreview(.3f,nullptr);
        if(!Angle&&Case%3==0)
        {
            FAssetCompilingManager::Get().FinishAllCompilation();
            if(GShaderCompilingManager)GShaderCompilingManager->FinishAllCompilation();
            FlushRenderingCommands();
            Panel->TickStandalonePreview(.3f,nullptr);
        }
        Stage=2;Frame=GFrameCounter+(!Angle&&Case%3==0?32:5);
        Next=FPlatformTime::Seconds()+(!Angle&&Case%3==0?1.8:.15);
        return true;
    }
};
static FAutoConsoleCommand CaptureCommand(TEXT("fps.PolymerDisplayReview"),TEXT("Capture the game inventory preview on an isolated polymer review profile."),
    FConsoleCommandDelegate::CreateLambda([]()
    {
        if(GIsEditor||IsRunningCommandlet()||!FApp::CanEverRender())return;
        auto Run=MakeShared<FSession>();
        if(!FParse::Value(FCommandLine::Get(),TEXT("ColdSteelProfile="),Run->Profile)
            ||!Run->Profile.StartsWith(TEXT("PolymerPortraitAudit_"))
            ||!FParse::Value(FCommandLine::Get(),TEXT("PolymerOutput="),Run->Out))return;
        IFileManager::Get().MakeDirectory(*Run->Out,true);
        FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Run](float D){return Run->Tick(D);}));
    }));
}
#endif
