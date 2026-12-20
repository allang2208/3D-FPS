#include "Engine/DamageEvents.h"
#include "Components/AudioComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace CourtObservation
{
struct FRun
{
    FString Out,Role,Report,Stats=TEXT("room,frame_ms,game_ms,render_ms,gpu_ms\n");
    double Started=FPlatformTime::Seconds(),Deadline=0,Stamp=0,Prev=0,MaxAngle=0.;
    int32 Phase=0,Shot=0,Frames=0,Seeds=500;
    bool Preflight=true;
    bool bServer=false,bClient=false,bPerf=false,bFirstTurn=false,bSwing=false;
    TWeakObjectPtr<ACameraActor> Cam;
    TWeakObjectPtr<AActor> LayoutActor;
    TMap<FString,FVector> Centers;
    FVector2D LastAngle=FVector2D::ZeroVector;
    int32 Steps=0;
    FString Path(const FString& Key) const {return Out/Key;}
    void Write(const FString& Key,const FString& Text)
    {
        FFileHelper::SaveStringToFile(Text,*Path(Key),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    }
    void Note(const FString& Text)
    {
        Report+=FString::Printf(TEXT("%.2f "),FPlatformTime::Seconds()-Started)+Text+LINE_TERMINATOR;
        UE_LOG(LogTemp,Display,TEXT("[CourtClose] %s %s"),*Role,*Text);
        Write(Role+TEXT(".txt"),Report);
    }
    bool End(const TCHAR* Msg,bool bOk=false)
    {
        Note(FString::Printf(TEXT("END %s %s phase=%d"),bOk?TEXT("PASS"):TEXT("FAIL"),Msg,Phase));
        FPlatformMisc::RequestExitWithStatus(false,bOk?0:1);return false;
    }
    bool Has(const TCHAR* File) const {return IFileManager::Get().FileSize(*Path(File))>0;}
    void Signal(const TCHAR* File){Write(File,TEXT("ok"));}
    static int32 Seed(AActor* Gen)
    {
        auto* S=FindFProperty<FIntProperty>(Gen->GetClass(),TEXT("GeneratedSeed"));return S?S->GetPropertyValue_InContainer(Gen):0;
    }
    static bool Roll(AActor* Gen,int32 Id)
    {
        struct {int32 Seed;bool Ok;} P{Id,false};
        Gen->ProcessEvent(Gen->FindFunctionChecked(TEXT("GenerateWithSeed")),&P);
        return P.Ok;
    }
    static bool Locked(AActor* Gen)
    {
        struct {FName Name;bool Ok;} P{TEXT("T7"),false};
        Gen->ProcessEvent(Gen->FindFunctionChecked(TEXT("IsRoomEncounterLocked")),&P);return P.Ok;
    }
    static bool Gate(AActor* Gen,bool Lock)
    {
        if(Lock)
        {
            struct {FName Name;bool Red,Instant,Ok;} P{TEXT("T7"),false,true,false};
            Gen->ProcessEvent(Gen->FindFunctionChecked(TEXT("LockRoomForEncounter")),&P);return P.Ok;
        }
        struct {FName Name;bool Instant,Ok;} P{TEXT("T7"),true,false};
        Gen->ProcessEvent(Gen->FindFunctionChecked(TEXT("UnlockRoomAfterEncounter")),&P);return P.Ok;
    }
    bool Snapshot(AActor* Gen)
    {
        auto* Prop=FindFProperty<FStrProperty>(Gen->GetClass(),TEXT("LayoutManifestJson"));
        auto* Org=FindFProperty<FStructProperty>(Gen->GetClass(),TEXT("DockWorldOrigin"));
        if(!Prop||!Org)return false;
        const FString Json=Prop->GetPropertyValue_InContainer(Gen);
        TSharedPtr<FJsonObject> Layout;
        if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json),Layout))return false;
        int32 Id=Seed(Gen);
        Write(Role+FString::Printf(TEXT("-%d-layout.json"),Id),Json);
        Centers.Empty();
        for(auto& V:Layout->GetArrayField(TEXT("rooms")))
        {
            auto& R=V->AsObject();
            const FString Code=R->GetStringField(TEXT("code"));
            const FVector C=*Org->ContainerPtrToValuePtr<FVector>(Gen)+FVector(
                320.*R->GetNumberField(TEXT("x0"))+160.*R->GetNumberField(TEXT("cells_w")),
                320.*R->GetNumberField(TEXT("y0"))+160.*R->GetNumberField(TEXT("cells_h")),0.);
            Centers.Add(Code,C);
        }
        TInlineComponentArray<UStaticMeshComponent*> Parts;
        Gen->GetComponents(Parts);
        TArray<FString> Lines;int32 Silk=0;
        for(auto* S:Parts)
        {
            if(!IsValid(S)||!S->GetStaticMesh())continue;
            if(S->ComponentHasTag(TEXT("HM.Confluence.Silk")))++Silk;
            auto* H=Cast<UInstancedStaticMeshComponent>(S);
            const FString Mesh=S->GetStaticMesh()->GetName();
            if(!(Mesh.StartsWith(TEXT("SM_BC"))||Mesh.StartsWith(TEXT("SM_BW"))||Mesh.StartsWith(TEXT("SM_TB"))||Mesh.StartsWith(TEXT("SM_HC"))||Mesh.StartsWith(TEXT("SM_WG"))))continue;
            const int32 N=H?H->GetInstanceCount():1;
            for(int32 I=0;I<N;++I)
            {
                FTransform T=S->GetComponentTransform(); if(H)H->GetInstanceTransform(I,T,true);
                const FString Mat=GetNameSafe(S->GetMaterial(0));
                Lines.Add(FString::Printf(TEXT("%s|%s|%s|%s|%s"),*Mesh,S->IsCollisionEnabled()?TEXT("solid"):TEXT("visual"),*T.GetLocation().ToString(),*T.GetRotation().Rotator().ToString(),*Mat));
            }
        }
        Lines.Sort();
        Write(Role+FString::Printf(TEXT("-%d-kits.txt"),Id),FString::Join(Lines,TEXT("\n")));
        Note(FString::Printf(TEXT("seed=%d rooms=%d silk=%d instances=%d"),Id,Centers.Num(),Silk,Lines.Num()));
        return Silk==(Gen->GetWorld()->GetNetMode()==NM_DedicatedServer?0:2);
    }
    static AActor* Find(UWorld* W,const TCHAR* Name)
    {
        for(TActorIterator<AActor> I(W);I;++I)if(I->GetClass()->GetName()==Name)return *I;
        return nullptr;
    }
    static UStaticMeshComponent* Part(AActor* A,const TCHAR* Name)
    {
        if(!A)return nullptr;
        TInlineComponentArray<UStaticMeshComponent*> MM;A->GetComponents(MM);
        for(auto* M:MM)if(M&&M->GetFName()==Name)return M;
        return nullptr;
    }
    void MovePlayers(UWorld* W,const TCHAR* Room)
    {
        const FVector C=Centers.FindChecked(Room);
        for(auto It=W->GetPlayerControllerIterator();It;++It)if(It->IsValid())
        if(APawn* A=It->Get()->GetPawn())
        {
            A->SetCanBeDamaged(false);
            A->SetActorLocation(C+FVector(-390.,It->Get()->IsLocalController()?139.:-134.,112.),false,nullptr,ETeleportType::TeleportPhysics);
            A->ForceNetUpdate();
        }
    }
    static TArray<AActor*> Steles(UWorld* W)
    {
        TArray<AActor*> A;
        for(TActorIterator<AActor> I(W);I;++I)if(I->GetClass()->GetName()==TEXT("HedgeWhisperStele")) A.Add(*I);
        A.Sort([](const AActor& L,const AActor& R){const FVector A=L.GetActorLocation(),B=R.GetActorLocation();return A.X!=B.X?A.X<B.X:A.Y<B.Y;});
        return A;
    }
    static void Turn(AActor* A,bool CW)
    {
        A->ProcessEvent(A->FindFunctionChecked(TEXT("TurnQuarter")),&CW);
    }
    bool HitBell(AActor* Bell,bool bReport)
    {
        UStaticMeshComponent* Shell=Part(Bell,TEXT("Bronze"));
        if(!Shell || !Shell->GetStaticMesh())return false;
        const FVector Aim=Shell->Bounds.Origin;
        for(int Side=0;Side<2;++Side)for(int I=0;I<7;++I)
        {
            FVector Direction=Side?FVector::RightVector:FVector::ForwardVector;
            const FVector Target=Aim+FVector(0,0,(I-3)*19.);
            const FVector Start=Target-Direction*390.;
            FHitResult Hit;
            if(!Bell->ActorLineTraceSingle(Hit,Start,Target+Direction*40.,ECC_Visibility,FCollisionQueryParams::DefaultQueryParam)||Hit.GetComponent()!=Shell)continue;
            Note(FString::Printf(TEXT("Bell contact %s report=%d"),*Hit.ImpactPoint.ToString(),bReport));
            Hit.TraceStart=Start;
            if(bReport)Hit.Component.Reset();
            FPointDamageEvent E;E.HitInfo=Hit;E.Damage=89.f;E.ShotDirection=Direction;
            Bell->TakeDamage(89.f,E,nullptr,nullptr);
            return true;
        }
        return false;
    }
    void Solver(AActor* Gen)
    {
        struct {int32 First,Count;FString Report;} Args{72900,Seeds,{}};
        Gen->ProcessEvent(Gen->FindFunctionChecked(TEXT("VerifySeedsBatchJson")),&Args);
        Write(TEXT("seeds.json"),Args.Report);
        FString Gates;
        Gen->ProcessEvent(Gen->FindFunctionChecked(TEXT("AuditLayoutAndGatesJson")),&Gates);
        Write(TEXT("gates.json"),Gates);
    }

    bool Net(UWorld* W,AActor* G,double Now)
    {
        if(Phase==0)
        {
            if(bClient && (W->GetNetMode()!=NM_Client||Seed(G)!=73112))return true;
            if(!bClient && W->GetNetMode()!=NM_ListenServer && W->GetNetMode()!=NM_DedicatedServer)return true;
            if(!bClient && Seed(G)!=73112 && !Roll(G,73112))return End(TEXT("seed rejected"));
            if(!Snapshot(G)||!Centers.Contains(TEXT("T4"))||!Centers.Contains(TEXT("T5")))return End(TEXT("snapshot"));
            Note(FString::Printf(TEXT("mode=%d"),(int32)W->GetNetMode()));
            if(!bClient)
            {
                if(!Gate(G,true))return End(TEXT("lock"));
                auto A=Steles(W);if(A.Num()!=4)return End(TEXT("initial stele count"));
                Turn(A[0],true);Turn(A[0],false);
            }
            Phase=1;Deadline=W->GetTimeSeconds()+3.5;return true;
        }
        if(!bClient)
        {
            if(Phase==1 && W->GetTimeSeconds()>Deadline)
            {
                Signal(TEXT("ready"));Note(TEXT("T7 locked. T5 first turn completed, opening join window"));Phase=2;
            }
            if(Phase==2)
            {
                for(auto It=W->GetPlayerControllerIterator();It;++It)
                {
                    auto* PC=It->Get();
                    if(PC&&!PC->IsLocalController()&&PC->GetPawn())
                    {
                        MovePlayers(W,TEXT("T5"));Phase=3;Note(TEXT("guest admitted, move to T5"));break;
                    }
                }
            }
            if(Phase==3 && Has(TEXT("late")))
            {
                Turn(Steles(W)[0],false);Phase=4;Note(TEXT("turn -90"));Deadline=W->GetTimeSeconds()+3.;
            }
            if(Phase==4 && Has(TEXT("rest"))&&W->GetTimeSeconds()>Deadline)
            {
                MovePlayers(W,TEXT("T4"));Phase=5;Note(TEXT("move to T4"));
            }
            if(Phase==5 && Has(TEXT("bell")))
            {
                auto* B=Find(W,TEXT("HedgeThornBell"));
                if(!B||!HitBell(B,true))return End(TEXT("missing bronze target"));
                Phase=6;Deadline=W->GetTimeSeconds()+1.15;
            }
            if(Phase==6 && W->GetTimeSeconds()>Deadline)
            {
                auto* B=Find(W,TEXT("HedgeThornBell"));
                if(!B||!HitBell(B,false)||!Gate(G,false))return End(TEXT("strike/unlock"));
                Phase=7;Deadline=W->GetTimeSeconds()+1.;
            }
            if(Phase==7&&Has(TEXT("swing"))&&W->GetTimeSeconds()>Deadline)
            {
                if(!Roll(G,73113)||!Snapshot(G))return End(TEXT("reseed"));
                Phase=8;
            }
            if(Phase==8&&Has(TEXT("done")))return End(TEXT("reseed delivered"),true);
        }
        else
        {
            if(Phase==1||Phase==2)
            {
                auto A=Steles(W);
                if(A.Num()!=4)return true;
                auto* Stone=Part(A[0],TEXT("Oracle"));
                if(!Stone)return true;
                double Yaw=Stone->GetRelativeRotation().Yaw;
                auto* Sound=A[0]->FindComponentByClass<UAudioComponent>();
                if(Phase==1&&Locked(G)&&FMath::Abs(Yaw-90.)<.01)
                {
                    Note(FString::Printf(TEXT("T7 late locked=%d T5 count=%d yaw=%.2f grinding=%d"),Locked(G),A.Num(),Yaw,Sound&&Sound->IsPlaying()));
                    if(Sound&&Sound->IsPlaying())return End(TEXT("late grind"));
                    Roll(G,73111);
                    if(Seed(G)!=73112)return End(TEXT("unauthorised client layout"));
                    Signal(TEXT("late"));Phase=2;
                }
                else if(Phase==2)
                {
                    if(Yaw<87.&&Yaw>2.)++Steps;
                    if(FMath::Abs(Yaw)<.01)
                    {
                        Note(FString::Printf(TEXT("final yaw=%.3f moving frames=%d"),Yaw,Steps));
                        if(Steps<2)return End(TEXT("snapped stele"));
                        Signal(TEXT("rest"));Phase=3;
                    }
                }
            }
            if(Phase==3||Phase==4)
            {
                auto* B=Find(W,TEXT("HedgeThornBell"));
                auto* Shell=Part(B,TEXT("Bronze"));auto* Tongue=Part(B,TEXT("Clapper"));
                if(!Shell||!Tongue)return true;
                if(Phase==3){Signal(TEXT("bell"));Phase=4;Note(TEXT("T4 relevant"));}
                MaxAngle=FMath::Max(MaxAngle,double(FMath::RadiansToDegrees(Shell->GetRelativeRotation().Quaternion().GetAngle())));
                if(!Locked(G)&&MaxAngle>1.)
                {
                    Note(FString::Printf(TEXT("T4 client swing %.3f deg T7 unlocked"),MaxAngle));
                    Signal(TEXT("swing"));Phase=5;
                }
            }
            if(Phase==5 && Seed(G)==73113)
            {
                if(!Snapshot(G)||Locked(G))return End(TEXT("post reroll"));
                Signal(TEXT("done"));return End(TEXT("client"),true);
            }
        }
        return true;
    }
    bool Perf(UWorld* W,AActor* G,double Now)
    {
        static const TCHAR* Rooms[]={TEXT("T2"),TEXT("T4"),TEXT("T5"),TEXT("T7"),TEXT("HM_HubConv")};
        auto* PC=W->GetFirstPlayerController();
        if(!PC||!PC->GetPawn())return true;
        if(Phase==0)
        {
            if(!Roll(G,73112)||!Snapshot(G))return End(TEXT("perf setup"));
            PC->GetPawn()->SetCanBeDamaged(false);
            PC->GetPawn()->SetActorHiddenInGame(true);
            if(auto* Hud=PC->GetHUD())Hud->bShowHUD=false;
            PC->ConsoleCommand(TEXT("r.VSync 0"),false);
            PC->ConsoleCommand(TEXT("r.ScreenPercentage 100"),false);
            PC->ConsoleCommand(TEXT("t.MaxFPS 0"),false);
            Cam=W->SpawnActor<ACameraActor>();
            auto* C=Cam->GetCameraComponent();C->SetAspectRatio(16.f/9.f);C->bConstrainAspectRatio=true;
            Solver(G);Phase=1;
        }
        if(Phase==1)
        {
            const TCHAR* R=Rooms[Shot];const FVector* C=Centers.Find(R);
            if(!C||!Cam.IsValid())return End(TEXT("missing theme"));
            const FVector Eye=*C+FVector(-918.,182.,164.);
            PC->GetPawn()->SetActorLocation(Eye-FVector(0.,0.,60.),false,nullptr,ETeleportType::TeleportPhysics);
            Cam->SetActorLocationAndRotation(Eye,(*C+FVector(0.,0.,221.)-Eye).Rotation());
            Cam->GetCameraComponent()->SetFieldOfView(80.f);
            PC->SetViewTarget(Cam.Get());PC->PlayerCameraManager->SetFOV(80.f);
            PC->PlayerCameraManager->SetGameCameraCutThisFrame();
            Phase=2;Frames=0;Deadline=Now+(Shot==0?11.:3.8);return true;
        }
        if(Now<Deadline)return true;
        if(!Cam.IsValid() || PC->GetViewTarget()!=Cam.Get() || Seed(G)!=73112)
            return End(TEXT("camera or seed changed"));
        if(Preflight)
        {
            if(++Shot>=UE_ARRAY_COUNT(Rooms))
            {
                Preflight=false;Shot=0;Note(TEXT("all five locations warmed"));
            }
            Phase=1;
            return true;
        }
        ++Frames;
        if(Frames>48)
        {
            Stats+=FString::Printf(TEXT("%s,%.4f,%.4f,%.4f,%.4f\n"),Rooms[Shot],1000.*(Now-Prev),FPlatformTime::ToMilliseconds(GGameThreadTime),FPlatformTime::ToMilliseconds(GRenderThreadTime),FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles(0)));
        }
        Prev=Now;
        if(Frames>=228)
        {
            Note(FString::Printf(TEXT("sampled %s"),Rooms[Shot]));Write(TEXT("frames.csv"),Stats);
            if(++Shot>=UE_ARRAY_COUNT(Rooms))return End(TEXT("performance"),true);
            Phase=1;
        }
        return true;
    }
    bool Tick(float)
    {
        const double Now=FPlatformTime::Seconds();
        if(Now-Started>690.||Has(TEXT("abort")))return End(TEXT("timeout"));
        if(!GEngine)return true;
        UWorld* W=nullptr;
        for(auto& C:GEngine->GetWorldContexts())
            if(C.WorldType==EWorldType::Game&&C.World()&&C.World()->HasBegunPlay()&&C.World()->GetMapName().Contains(TEXT("HedgeMaze"))) W=C.World();
        if(!W)return true;
        if(!LayoutActor.IsValid())LayoutActor=Find(W,TEXT("HedgeMazeDungeonGenerator"));
        auto* G=LayoutActor.Get();
        if(!G||Seed(G)==0)return true;
        return bPerf?Perf(W,G,Now):Net(W,G,Now);
    }
};
}
class FCourtObserver final : public IModuleInterface
{
    FTSTicker::FDelegateHandle Handle;
    void StartupModule() override
    {
        auto Run=MakeShared<CourtObservation::FRun>();
        if(!FParse::Value(FCommandLine::Get(),TEXT("HCReport="),Run->Out)||Run->Out.IsEmpty())return;
        FParse::Value(FCommandLine::Get(),TEXT("HCRole="),Run->Role);
        Run->bClient=Run->Role==TEXT("client");Run->bPerf=Run->Role==TEXT("perf");
        IFileManager::Get().MakeDirectory(*Run->Out,true);
        Run->Note(TEXT("START"));
        Handle=FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Run](float Dt){return Run->Tick(Dt);}),0.f);
    }
    void ShutdownModule() override{FTSTicker::GetCoreTicker().RemoveTicker(Handle);}
};
IMPLEMENT_MODULE(FCourtObserver,CourtObserver)
