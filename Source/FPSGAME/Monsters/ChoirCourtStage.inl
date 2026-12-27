// Temporary in-memory court for the commandlet only. No map changes and no game saves.
namespace ChoirReview
{
struct FStage
{
    UWorld* World=nullptr;
    UTextureRenderTarget2D* Texture=nullptr;
    USceneCaptureComponent2D* Capture=nullptr;
    int32 W=0,H=0;
    UStaticMeshComponent* Stone(const TCHAR* Path,FVector Center,FVector Size,FRotator Rotation=FRotator::ZeroRotator)
    {
        auto* Asset=LoadObject<UStaticMesh>(nullptr,Path);
        if(!Asset)return nullptr;
        auto* Actor=World->SpawnActor<AStaticMeshActor>();
        auto* C=Actor->GetStaticMeshComponent();C->SetMobility(EComponentMobility::Movable);
        C->SetStaticMesh(Asset);C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetCanEverAffectNavigation(false);
        const auto Bounds=Asset->GetBounds();
        FVector Scale=Size/(Bounds.BoxExtent*2.);
        Actor->SetActorScale3D(Scale);Actor->SetActorLocationAndRotation(Center-Rotation.RotateVector(Bounds.Origin*Scale),Rotation);
        return C;
    }
    void Build(UWorld* Wld,int32 Width)
    {
        World=Wld;W=Width;H=Width*9/16;
        auto* Floor=Stone(TEXT("/Engine/BasicShapes/Cube.Cube"),FVector(0,0,-21),FVector(12500,12500,40));
        Floor->SetMaterial(0,LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dungeons/HedgeMaze/Materials/M_HM_V6_FlagstoneRelief.M_HM_V6_FlagstoneRelief")));
        const TCHAR* Obelisk=TEXT("/Game/Dungeons/HedgeMaze/ConfluenceObeliskR2/SM_HC_Obelisk.SM_HC_Obelisk");
        const TCHAR* Hedge=TEXT("/Game/Dungeons/HedgeMaze/MeshesV7/SM_HM_V7_HedgePanel_320x320_A.SM_HM_V7_HedgePanel_320x320_A");
        for(int k=-5;k<=5;++k)
        {
            Stone(Hedge,FVector(-1440,416*k,269),FVector(138,435,542));
            Stone(Hedge,FVector(410*k,-1600,269),FVector(138,432,542),FRotator(0,90,0));
            Stone(Hedge,FVector(410*k,1600,269),FVector(138,432,542),FRotator(0,-90,0));
        }
        auto* Owner=World->SpawnActor<AActor>();
        for(int j=-2;j<=2;++j)
        {
            for(const FVector P:{FVector(-1260,j*559,320),FVector(j*565,-1430,320),FVector(j*565,1430,320)})
            {
                Stone(Obelisk,P,FVector(162,162,640));
                auto* Lamp=NewObject<UPointLightComponent>(Owner);Owner->AddInstanceComponent(Lamp);
                Lamp->SetMobility(EComponentMobility::Movable);Lamp->SetCastShadows(false);
                Lamp->SetWorldLocation(P*.87f-FVector(0,0,225));Lamp->SetLightColor(FLinearColor(1.f,.27f,.049f));
                Lamp->SetIntensityUnits(ELightUnits::Candelas);Lamp->SetIntensity(59.f);
                Lamp->SetAttenuationRadius(468.f);Lamp->RegisterComponent();
            }
        }
        auto* Mist=NewObject<UExponentialHeightFogComponent>(Owner);Owner->AddInstanceComponent(Mist);
        Mist->SetMobility(EComponentMobility::Movable);Mist->SetFogDensity(.026f);Mist->SetFogHeightFalloff(.1f);
        Mist->SetFogInscatteringColor(FLinearColor(.037f,.064f,.123f));Mist->SetWorldLocation(FVector(0,0,190));
        Mist->RegisterComponent();
        auto* Fill=NewObject<UPointLightComponent>(Owner);Owner->AddInstanceComponent(Fill);
        Fill->SetMobility(EComponentMobility::Movable);Fill->SetCastShadows(false);
        Fill->SetWorldLocation(FVector(380,241,298));Fill->SetIntensityUnits(ELightUnits::Candelas);
        Fill->SetIntensity(54.f);Fill->SetAttenuationRadius(1060.f);
        Fill->SetLightColor(FLinearColor(.77f,.83f,1.f));Fill->RegisterComponent();
        auto* Bounce=NewObject<UPointLightComponent>(Owner);Owner->AddInstanceComponent(Bounce);
        Bounce->SetMobility(EComponentMobility::Movable);Bounce->SetCastShadows(false);
        Bounce->SetWorldLocation(FVector(665,265,312));Bounce->SetIntensityUnits(ELightUnits::Candelas);
        Bounce->SetIntensity(35.f);Bounce->SetAttenuationRadius(814.f);
        Bounce->SetLightColor(FLinearColor(.64f,.73f,1.f));Bounce->RegisterComponent();
        auto* Sky=NewObject<USkyLightComponent>(Owner);Owner->AddInstanceComponent(Sky);
        Sky->SourceType=SLS_SpecifiedCubemap;Sky->SetMobility(EComponentMobility::Movable);
        Sky->SetCubemap(LoadObject<UTextureCube>(nullptr,TEXT("/Engine/MapTemplates/Sky/DaylightAmbientCubemap.DaylightAmbientCubemap")));
        Sky->SetLightColor(FLinearColor(.47f,.62f,1));Sky->SetIntensity(.85f);Sky->RegisterComponent();
        USkyLightComponent::UpdateSkyCaptureContents(World);
        auto* Key=NewObject<UDirectionalLightComponent>(Owner);Owner->AddInstanceComponent(Key);
        Key->SetMobility(EComponentMobility::Movable);Key->SetIntensity(4.2f);
        Key->SetLightColor(FLinearColor(1,.795f,.585f));Key->SetWorldRotation(FRotator(-48,-147,0));Key->RegisterComponent();
        for(int j:{1,-1})
        {
            auto* Rim=NewObject<UPointLightComponent>(Owner);Owner->AddInstanceComponent(Rim);
            Rim->SetMobility(EComponentMobility::Movable);Rim->SetCastShadows(false);
            Rim->SetWorldLocation(FVector(-144,j*175,329));Rim->SetIntensityUnits(ELightUnits::Candelas);
            Rim->SetIntensity(115.f);Rim->SetAttenuationRadius(530);
            Rim->SetLightColor(j>0?FLinearColor(.28f,.67f,1.):FLinearColor(.98f,.21f,.065f));Rim->RegisterComponent();
        }
        Texture=NewObject<UTextureRenderTarget2D>();Texture->AddToRoot();Texture->RenderTargetFormat=RTF_RGBA8;
        Texture->ClearColor=FLinearColor(.023f,.032f,.067f,1.f);
        Texture->InitAutoFormat(W,H);Texture->UpdateResourceImmediate(true);
        Capture=NewObject<USceneCaptureComponent2D>(Owner);Owner->AddInstanceComponent(Capture);
        Capture->bAlwaysPersistRenderingState=true;Capture->bCaptureEveryFrame=false;Capture->bCaptureOnMovement=false;
        Capture->TextureTarget=Texture;Capture->CaptureSource=SCS_FinalColorLDR;Capture->FOVAngle=48;
        Capture->ShowFlags.SetTemporalAA(false);Capture->ShowFlags.SetMotionBlur(false);
        Capture->ShowFlags.SetAtmosphere(false);Capture->ShowFlags.SetFog(true);
        auto& PP=Capture->PostProcessSettings;
        PP.bOverride_AutoExposureMethod=true;PP.AutoExposureMethod=AEM_Manual;
        PP.bOverride_AutoExposureApplyPhysicalCameraExposure=true;PP.AutoExposureApplyPhysicalCameraExposure=false;
        PP.bOverride_AutoExposureBias=true;PP.AutoExposureBias=.78f;
        PP.bOverride_BloomIntensity=true;PP.BloomIntensity=.49f;
        PP.bOverride_VignetteIntensity=true;PP.VignetteIntensity=.39f;
        PP.AmbientCubemap=Sky->Cubemap;PP.bOverride_AmbientCubemapIntensity=true;PP.AmbientCubemapIntensity=.42f;
        Capture->RegisterComponent();
    }
    void Angle(int32 I)
    {
        static const FVector Positions[]={{605,699,284},{380,-842,308},{775,1250,358},{806,1118,528},{718,1059,426},{1042,1232,690},{1118,1604,819},{992,539,346}};
        static const FVector Looks[]={{53,0,175},{97,0,165},{433,0,167},{161,0,142},{264,0,163},{451,0,130},{236,0,230},{126,0,181}};
        Capture->SetWorldLocationAndRotation(Positions[I],(Looks[I]-Positions[I]).Rotation());
    }
    bool Shot(const FString& File)
    {
        World->SendAllEndOfFrameUpdates();
        Capture->CaptureScene();FlushRenderingCommands();
        if(File.IsEmpty())return true;
        TArray<FColor> Pixels;
        if(!Texture->GameThread_GetRenderTargetResource()->ReadPixels(Pixels)||Pixels.Num()!=W*H)return false;
        for(auto& Pixel:Pixels)Pixel.A=255;
        TArray64<uint8> PNG;FImageUtils::PNGCompressImageArray(W,H,Pixels,PNG);
        return FFileHelper::SaveArrayToFile(PNG,*File);
    }
    ~FStage(){if(Texture)Texture->RemoveFromRoot();}
};
}
