#include "CoreMinimal.h"
#include "Modules/ModuleManager.h"
#include "Containers/Ticker.h"
#include "Engine/Engine.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/HUD.h"
#include "Misc/FileHelper.h"
#include "Misc/CommandLine.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UObject/UnrealType.h"
#include "UnrealClient.h"

namespace CourtObservation
{
struct FRoom
{
    FString Lane, Slot;
    FVector At=FVector::ZeroVector, Half=FVector::ZeroVector;
    int32 Count=0, Art=0;
};
struct FView
{
    const TCHAR* Name;
    FVector Eye, Target;
    float Lens, Width, Height;
};
// Mirror Blender Y. Sensor fit is horizontal on each of these 36 mm cameras.
static const FView Views[]={
    {TEXT("01_DuskCourt"),{-620,697,170},{17,7,236.5},26,2240,1344},
    {TEXT("05_InSitu"),{-244,510,202},{2,33,191},42,1800,1280},
    {TEXT("07_Threshold"),{-1020,170,165},{0,-25,233},30,1920,1152},
    {TEXT("03_Chapter"),{-137,405,462},{40,97,271},59,1920,1440},
    {TEXT("04_Arcade"),{-329,325,145},{-40,75,106},55,1920,1240},
    {TEXT("08_Gate"),{548,120,165},{1280,0,362},23,1920,1152}
};
static const TCHAR* Ids[]={TEXT("Ossuary"),TEXT("BriarCloister"),TEXT("SunkenFountain"),TEXT("ThornBell"),TEXT("WhisperGarden"),TEXT("ObsidianSundial")};
static const TCHAR* Markers[]={TEXT("HISM_OssuaryPavilion"),TEXT("HISM_CloisterFont"),TEXT("HISM_SpringFont"),TEXT("HISM_RuneMonument"),TEXT("HISM_WeatheredStele"),TEXT("HISM_ObsidianSundial")};
static const int32 Expected[]={1,1,1,2,4,1};
struct FRun
{
    FString Out, LastShot, Report;
    int32 Seeds[6]={9496338,73109,32861,381107,2048971,7654321};
    int32 S=0, K=0, CameraIndex=0, Phase=0, Count=6, Fail=0;
    int32 Settle=0;
    FRoom Rooms[6];
    double After=0, Started=FPlatformTime::Seconds(), Sent=0;
    float Hour=18.25f;
    TWeakObjectPtr<ACameraActor> Cam;
    void Record(const FString& Line)
    {
        UE_LOG(LogTemp,Display,TEXT("[Court47] %s"),*Line);
        Report+=Line+LINE_TERMINATOR;
        FFileHelper::SaveStringToFile(Report,*(Out/TEXT("run.txt")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    }
    bool End(const TCHAR* Reason)
    {
        Record(FString::Printf(TEXT("FINISH reason=%s failures=%d"),Reason,Fail));
        FPlatformMisc::RequestExitWithStatus(false,Fail?1:0);
        return false;
    }
    void Clock(UWorld* World)
    {
        for(TActorIterator<AActor> I(World);I;++I)
        {
            auto* P=FindFProperty<FFloatProperty>(I->GetClass(),TEXT("NormalizedDayTime"));
            if(!P)continue;
            auto* Rate=FindFProperty<FFloatProperty>(I->GetClass(),TEXT("RealSecondsPerGameDay"));
            auto* Skip=I->FindFunction(TEXT("AdvanceGameTime"));
            if(!Rate || !Skip)continue;
            float Delta=FMath::Fmod(Hour+24.f-24.f*P->GetPropertyValue_InContainer(*I),24.f)+.0001f;
            Rate->SetPropertyValue_InContainer(*I,864000.f);
            I->ProcessEvent(Skip,&Delta);
            Record(FString::Printf(TEXT("CLOCK %s %.3f"),*I->GetName(),P->GetPropertyValue_InContainer(*I)*24.f));
            break;
        }
    }
    bool Read(AActor* Gen)
    {
        auto* P=FindFProperty<FStrProperty>(Gen->GetClass(),TEXT("LayoutManifestJson"));
        if(!P)return false;
        FString Manifest=P->GetPropertyValue_InContainer(Gen);
        TSharedPtr<FJsonObject> Data;
        auto Reader=TJsonReaderFactory<>::Create(Manifest);
        if(!FJsonSerializer::Deserialize(Reader,Data)||!Data.IsValid()||Data->GetIntegerField(TEXT("seed"))!=Seeds[S])return false;
        FFileHelper::SaveStringToFile(Manifest,*(Out/FString::Printf(TEXT("%d.json"),Seeds[S])),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
        FVector Origin(4660,0,0);
        if(auto* O=FindFProperty<FStructProperty>(Gen->GetClass(),TEXT("DockWorldOrigin")))Origin=*O->ContainerPtrToValuePtr<FVector>(Gen);
        for(auto& R:Rooms)R=FRoom();
        bool Valid=Data->GetBoolField(TEXT("all_reachable")) && Data->GetIntegerField(TEXT("overlaps"))==0;
        TSet<FString> Used;
        for(auto& V:Data->GetArrayField(TEXT("rooms")))
        {
            auto J=V->AsObject();
            FString Code=J->GetStringField(TEXT("code"));
            if(Code.Len()!=2 || Code[0]!='T' || Code[1]<'1'||Code[1]>'6') continue;
            const int32 Index=int32(Code[1]-'1');
            auto& R=Rooms[Index]; ++R.Count;
            R.Lane=J->GetStringField(TEXT("branch"));R.Slot=J->GetStringField(TEXT("role"));
            Valid&=J->GetStringField(TEXT("theme_id"))==FString(TEXT("HM_Theme_"))+Ids[Index];
            Used.Add(R.Lane+R.Slot);
            R.Half=FVector(J->GetNumberField(TEXT("cells_w"))*160.,J->GetNumberField(TEXT("cells_h"))*160.,0.);
            R.At=Origin+FVector(J->GetNumberField(TEXT("x0"))*320.,J->GetNumberField(TEXT("y0"))*320.,0.)+R.Half;
        }
        TInlineComponentArray<UInstancedStaticMeshComponent*> Comps(Gen);
        for(int32 I=0;I<6;++I)
        {
            auto& R=Rooms[I];
            for(auto* C:Comps)
            {
                if(!C->GetName().StartsWith(Markers[I]) || !C->GetStaticMesh() || !C->IsVisible()) continue;
                if(I==5 && !C->GetStaticMesh()->GetName().Contains(TEXT("A47_ObsidianSundial")))continue;
                for(int32 M=0;M<C->GetInstanceCount();++M)
                {
                    FTransform T;
                    if(C->GetInstanceTransform(M,T,true)&&FVector::Dist2D(T.GetLocation(),R.At)<400.)++R.Art;
                }
            }
            Valid&=R.Count==1 && R.Art==Expected[I];
            Record(FString::Printf(TEXT("ROOM %d T%d %s %s count=%d art=%d/%d %.0f %.0f"),Seeds[S],I+1,*R.Lane,*R.Slot,R.Count,R.Art,Expected[I],R.At.X,R.At.Y));
        }
        Valid&=Used.Num()==6;
        if(!Valid)++Fail;
        Record(FString::Printf(TEXT("LAYOUT %d valid=%d slots=%d"),Seeds[S],int32(Valid),Used.Num()));
        return true;
    }
    FString Query()const
    {
        if(K==12)return TEXT("T6l");
        return FString::Printf(TEXT("T%d%s"),K%6+1,K>=6?TEXT(" center"):TEXT(""));
    }
    void Photo(const FString& File)
    {
        LastShot=Out/(File+TEXT(".png"));
        FScreenshotRequest::RequestScreenshot(LastShot,false,false);
        Record(TEXT("SHOT ")+File);
    }
    bool Ready()const{return IFileManager::Get().FileSize(*LastShot)>0;}
    bool Tick(float)
    {
        const double Now=FPlatformTime::Seconds();
        if(Now-Started>480.) { ++Fail;return End(TEXT("timeout")); }
        if(!GEngine||Now<After)return true;
        UWorld* W=nullptr;
        for(const FWorldContext& C:GEngine->GetWorldContexts())if(C.WorldType==EWorldType::Game && C.World() && C.World()->HasBegunPlay())W=C.World();
        if(!W||W->GetNetMode()!=NM_Standalone)return true;
        auto* PC=W->GetFirstPlayerController();
        auto* A=PC?Cast<ACharacter>(PC->GetPawn()):nullptr;
        if(!A)return true;
        AActor* Gen=nullptr;
        for(TActorIterator<AActor> I(W);I;++I)
            if(I->GetClass()->GetName().Contains(TEXT("HedgeMazeDungeonGenerator"))){Gen=*I;break;}
        if(!Gen)return true;
        if(Phase==0)
        {
            Record(TEXT("GAME ")+W->GetMapName()+TEXT(" pawn=")+A->GetName());
            A->SetCanBeDamaged(false);
            if(auto* H=PC->GetHUD())H->bShowHUD=false;
            PC->ConsoleCommand(TEXT("DisableAllScreenMessages"),false);
            After=Now+5.;Phase=1;
        }
        else if(Phase==1)
        {
            if(S==0)
            {
                if(W->IsPaused() || PC->IsMoveInputIgnored()){After=Now+.35;return true;}
                Clock(W);
                Record(FString::Printf(TEXT("READY seconds=%.2f movement=%d"),W->GetTimeSeconds(),int32(A->GetCharacterMovement()->MovementMode)));
            }
            PC->ConsoleCommand(FString::Printf(TEXT("fps.HedgeMaze.RerollSeed %d"),Seeds[S]),false);
            After=FPlatformTime::Seconds()+1.45;Phase=2;K=0;
        }
        else if(Phase==2)
        {
            if(!Read(Gen)){++Fail;return End(TEXT("manifest"));}Phase=3;
        }
        else if(Phase==3)
        {
            PC->ConsoleCommand(TEXT("fps.HedgeMaze.TeleportRoom ")+Query(),false);
            Sent=FPlatformTime::Seconds();After=Sent+((S==0 && K<6)?2.2:(K==5?1.65:.44));Phase=4;
        }
        else if(Phase==4)
        {
            int32 Index=K==12?5:K%6;
            auto& R=Rooms[Index];
            const FVector Pos=A->GetActorLocation(),D=Pos-R.At;
            const auto* M=A->GetCharacterMovement();
            bool Ground=M->IsMovingOnGround() && !M->CurrentFloor.HitResult.bStartPenetrating;
            if(!Ground && Now-Sent<1.65)return true;
            bool Near=K>=6 && K!=12 ? D.Size2D()<315. : FMath::Abs(D.X+R.Half.X-240.)<65. && FMath::Abs(D.Y)<65.;
            bool Ok=R.Count==1 && Ground && Near && FMath::Abs(D.X)<R.Half.X && FMath::Abs(D.Y)<R.Half.Y && D.Z>-60. && D.Z<250.;
            Record(FString::Printf(TEXT("LAND %d %s | %.1f %.1f %.1f ground=%d near=%d ok=%d"),Seeds[S],*Query(),Pos.X,Pos.Y,Pos.Z,int32(Ground),int32(Near),int32(Ok)));
            if(!Ok)
            {
                Record(FString::Printf(TEXT("DETAIL world=%.2f paused=%d movement=%d collision=%d embedded=%d"),W->GetTimeSeconds(),int32(W->IsPaused()),int32(M->MovementMode),int32(A->GetActorEnableCollision()),int32(M->CurrentFloor.HitResult.bStartPenetrating)));
                ++Fail;
            }
            Phase=5;
            if((S==0 && K<6)||(K==5 && S>0))
            {
                Photo(FString::Printf(TEXT("Seed%d_T%d"),Seeds[S],Index+1));After=Now+.29;
            }
            else LastShot.Empty();
        }
        else if(Phase==5)
        {
            if(!LastShot.IsEmpty() && !Ready())return true;
            if(++K<13)Phase=3;
            else if(S==0)
            {
                Cam=W->SpawnActor<ACameraActor>();
                A->SetActorHiddenInGame(true);
                Phase=6;
            }
            else
            {
                if(++S>=Count)return End(TEXT("complete"));
                Phase=1;
            }
        }
        else if(Phase==6)
        {
            if(!Cam.IsValid()){++Fail;return End(TEXT("camera"));}
            const auto& V=Views[CameraIndex];
            const FVector Eye=Rooms[5].At+V.Eye;
            Cam->SetActorLocationAndRotation(Eye,(V.Target-V.Eye).Rotation());
            auto* L=Cam->GetCameraComponent();
            L->SetAspectRatio(V.Width/V.Height);L->bConstrainAspectRatio=true;
            L->SetFieldOfView(2.f*FMath::RadiansToDegrees(FMath::Atan(18.f/V.Lens)));
            if(auto* LP=PC->GetLocalPlayer())LP->AspectRatioAxisConstraint=AspectRatio_MaintainXFOV;
            PC->SetViewTarget(Cam.Get());
            PC->PlayerCameraManager->SetFOV(L->FieldOfView);
            Settle=0;After=Now+(CameraIndex?2.4:5.);Phase=7;
        }
        else if(Phase==7)
        {
            if(++Settle<5)return true;
            APlayerCameraManager* Manager=PC->PlayerCameraManager;
            Record(FString::Printf(TEXT("CAM %s FOV=%.3f pos=%s rot=%s"),Views[CameraIndex].Name,Manager->GetFOVAngle(),*(Manager->GetCameraLocation()-Rooms[5].At).ToString(),*Manager->GetCameraRotation().ToString()));
            Photo(Views[CameraIndex].Name);After=Now+.38;Phase=8;
        }
        else if(Phase==8 && Ready())
        {
            if(++CameraIndex<UE_ARRAY_COUNT(Views))Phase=6;
            else
            {
                PC->PlayerCameraManager->UnlockFOV();
                PC->SetViewTarget(A);A->SetActorHiddenInGame(false);Cam->Destroy();
                if(++S>=Count)return End(TEXT("complete"));
                Phase=1;
            }
        }
        return true;
    }
};
}
class FCourtObserver final : public IModuleInterface
{
    FTSTicker::FDelegateHandle Handle;
    void StartupModule() override
    {
        auto Run=MakeShared<CourtObservation::FRun>();
        if(!FParse::Value(FCommandLine::Get(),TEXT("CourtOutput="),Run->Out)||Run->Out.IsEmpty())return;
        FParse::Value(FCommandLine::Get(),TEXT("CourtHour="),Run->Hour);
        if(FParse::Param(FCommandLine::Get(),TEXT("CourtShort")))Run->Count=1;
        IFileManager::Get().MakeDirectory(*Run->Out,true);
        Run->Record(TEXT("START ")+FPaths::ProjectDir());
        Handle=FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Run](float Dt){return Run->Tick(Dt);}),.066f);
    }
    void ShutdownModule() override{FTSTicker::GetCoreTicker().RemoveTicker(Handle);}
};
IMPLEMENT_MODULE(FCourtObserver,CourtObserver)
