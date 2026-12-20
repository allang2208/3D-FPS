#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/GameViewportClient.h"
#include "DynamicRHI.h"
#include "RHIStats.h"
#include "Misc/PackageName.h"
#include "Animation/AnimSequence.h"
#include "Materials/MaterialInterface.h"
#include "AssetCompilingManager.h"
#include "ShaderCompiler.h"
#include "UnrealClient.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "ContentStreaming.h"
#include "cast_frames.inl"
namespace LordFrames
{
bool Enabled(){return FParse::Param(FCommandLine::Get(),TEXT("LordFrames"));}
void Step(UWorld* World)
{
    static FString Out,Rows=TEXT("view,block,variant,frame,wall_ms,gt_ms,rt_ms,gpu_ms,calls,primitives,spell_ms\n");
    static int32 Tick=-1;
    static USkeletalMeshComponent* Actor[2][3]{};
    static ACameraActor* Cam;
    static FSpell Spell[3];
    static double T=0;
    auto* PC=World->GetFirstPlayerController();
    static int First=0;if(First++<35)return;
    if(First==36)UE_LOG(LogTemp,Display,TEXT("LORD_FRAME_PC %s VP=%s"),*GetNameSafe(PC),*GetNameSafe(World->GetGameViewport()));
    if(First>4050){FPlatformMisc::RequestExit(false);return;}
    if(!PC||!World->GetGameViewport()||!World->GetGameViewport()->Viewport)return;
    static FString Capture;
    if(Tick<0)
    {
        FParse::Value(FCommandLine::Get(),TEXT("LordRun="),Out);
        auto Receive=[](int32 X,int32 Y,const TArray<FColor>& Pixel)
        {
            if(!Capture.IsEmpty()&&Pixel.Num()==X*Y)
            {
                FFileHelper::SaveArrayToFile(TArrayView<const uint8>(reinterpret_cast<const uint8*>(Pixel.GetData()),Pixel.Num()*4),*Capture);
                UE_LOG(LogTemp,Display,TEXT("LORD_CAPTURE %s %dx%d"),*Capture,X,Y);
                Capture.Reset();
            }
        };
        UGameViewportClient::OnScreenshotCaptured().AddLambda(Receive);
        FScreenshotRequest::OnScreenshotCaptured().AddLambda(Receive);
        FString Prev;FParse::Value(FCommandLine::Get(),TEXT("LordOld="),Prev);
        FPackageName::RegisterMountPoint(TEXT("/PreOpt/"),Prev+TEXT("/"));
        Cam=World->SpawnActor<ACameraActor>();
        auto* CC=Cam->GetCameraComponent();CC->bConstrainAspectRatio=false;CC->SetFieldOfView(47.f);
        auto& PP=CC->PostProcessSettings;
        PP.bOverride_AutoExposureMethod=true;PP.AutoExposureMethod=AEM_Manual;
        PP.bOverride_AutoExposureApplyPhysicalCameraExposure=true;PP.AutoExposureApplyPhysicalCameraExposure=false;
        PP.bOverride_AutoExposureBias=true;PP.AutoExposureBias=0;
        PP.bOverride_MotionBlurAmount=true;PP.MotionBlurAmount=0;
        PC->SetViewTarget(Cam);PC->SetPause(false);
        for(int I=0;I<3;++I)
        {
            auto* Lamp=NewObject<UDirectionalLightComponent>(Cam);
            Cam->AddInstanceComponent(Lamp);
            Lamp->SetMobility(EComponentMobility::Movable);
            Lamp->SetWorldRotation(FRotator(-26,I==0?38:I==1?-62:164,0));
            Lamp->SetLightColor(I==1?FLinearColor(.71f,.85f,1.f):FLinearColor(1.f,.91f,.81f));
            Lamp->SetIntensity(I==0?3.2f:I==1?1.85f:5.f);
            Lamp->SetCastShadows(I==0);Lamp->RegisterComponent();
        }
        const FString Sub=TEXT("Monsters/MineZombies/ShadowWidow/");
        auto* Idle=LoadObject<UAnimSequence>(nullptr,*(TEXT("/Game/")+Sub+TEXT("Animations/A_SW_Idle.A_SW_Idle")));
        for(int V=0;V<2;++V)
        {
            const FString Prefix=(V?TEXT("/Game/"):TEXT("/PreOpt/"))+Sub;
            auto* Skel=LoadObject<USkeletalMesh>(nullptr,*(Prefix+TEXT("Meshes/SK_ShadowWidow.SK_ShadowWidow")));
            check(Skel&&Idle);
            for(int N=0;N<3;++N)
            {
                auto* A=World->SpawnActor<AActor>();
                auto* C=NewObject<USkeletalMeshComponent>(A);
                A->SetRootComponent(C);A->AddInstanceComponent(C);C->SetMobility(EComponentMobility::Movable);
                C->SetSkeletalMeshAsset(Skel);C->SetForcedLOD(1);
                C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                C->SetWorldLocationAndRotation(FVector(0,N==0?0:N==1?258:-258,0),FRotator(0,90,0));
                C->RegisterComponent();
                C->PlayAnimation(Idle,true);C->SetPosition(.73f);C->SetPlayRate(0);
                if(!V)for(int I=0;I<C->GetNumMaterials();++I)
                {
                    auto* Mat=C->GetMaterial(I);if(!Mat)continue;
                    const FString Label=Mat->GetName();
                    auto* Original=LoadObject<UMaterialInterface>(nullptr,*(Prefix+TEXT("Materials/")+Label+TEXT(".")+Label));
                    check(Original);C->SetMaterial(I,Original);
                }
                C->PrestreamTextures(240.f,true);
                Actor[V][N]=C;if(!V)Spell[N].Setup(A);
            }
        }
        Tick=0;
    }
    const double Begin=FPlatformTime::Seconds();
    constexpr int32 Block=145;
    int32 Phase=Tick/Block,I=Tick%Block;
    const int32 View=Phase>=18?2:Phase>=10?1:0;
    const int32 Variant=(Phase%4==1||Phase%4==2);
    if(!I)
    {
        if(Phase==2)
        {
            FAssetCompilingManager::Get().FinishAllCompilation();
            if(GShaderCompilingManager)GShaderCompilingManager->FinishAllCompilation();
            IStreamingManager::Get().BlockTillAllRequestsFinished();
        }
        const FVector Eye(View?-990.:-289.,0.,View?121.:144.);
        Cam->SetActorLocationAndRotation(Eye,(FVector(0.,0.,View?110.:145.)-Eye).Rotation());
        PC->SetViewTarget(Cam);PC->SetPause(false);
        for(int V=0;V<2;++V)for(int N=0;N<3;++N)Actor[V][N]->SetVisibility(V==Variant&&(View||!N));
        UE_LOG(LogTemp,Display,TEXT("LORD_FRAME_BLOCK %d variant=%d view=%d"),Phase,Variant,View);
    }
    const double StartSpell=FPlatformTime::Seconds();
    if(View==2||Phase<2)for(auto& D:Spell)D.Draw(I/50.,Variant!=0);
    else if(I==0)for(auto& D:Spell){D.Gold->SetVisibility(false);D.Ink->SetVisibility(false);}
    const double SpellMs=(FPlatformTime::Seconds()-StartSpell)*1000.;
    if(Phase>=2&&I>=25)
    {
        Rows+=FString::Printf(TEXT("%d,%d,%d,%d,%.6f,%.6f,%.6f,%.6f,%d,%d,%.6f\n"),View,Phase,Variant,I,(Begin-T)*1000.,FPlatformTime::ToMilliseconds(GGameThreadTime),FPlatformTime::ToMilliseconds(GRenderThreadTime),FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()),GNumDrawCallsRHI[0],GNumPrimitivesDrawnRHI[0],SpellMs);
    }
    if(I==Block-1||(View==2&&I==94))
    {
        if(Phase==5||Phase==7||Phase==13||Phase==15||((Phase==21||Phase==23)&&I==94))
        {
            Capture=Out/FString::Printf(TEXT("view%d_%d.bgra"),View,Variant);
            FScreenshotRequest::RequestScreenshot(false,true);
        }
        FFileHelper::SaveStringToFile(Rows,*(Out/TEXT("frames.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    }
    T=Begin;
    if(++Tick==Block*26)FPlatformMisc::RequestExit(false);
}
}
