#include "TurretFlightBench.h"
#include "TurretFlightTrace.h"
#include "../WorldGeneration/VillageSmartTurret.h"
#include "../WorldGeneration/TurretShotBudget.h"
#include "../Weapons/WeaponStatEvaluation.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/StaticMesh.h"
#include "Engine/DirectionalLight.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Engine/NetDriver.h"
#include "Engine/NetConnection.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/SpectatorPawn.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "Misc/FileHelper.h"
#include "Misc/CommandLine.h"
#include "DynamicRHI.h"
#include "RenderTimer.h"
#include "UnrealClient.h"

namespace TurretFlightTrace
{
#if WITH_EDITOR
bool Active=false;
int32 Probe=0;
static TArray<FString> Probes;
struct FEvent
{
    double Time;
    int32 Id,Phase,Mask;
    TCHAR Type;
    FVector Value,Aux;
};
struct FFrame
{
    double Time,Wall,Game,Draw,GPU;
    int32 ActiveCount;
    double WorldMS;
    int32 OutBytes,OutLost;
};
struct FVisible
{
    int32 Id,Phase,Samples=0;
    FVector Last;
    float RenderStamp=0.f;
    bool bRendered=false;
};
static TArray<FEvent> Events;
static TArray<FFrame> Frames;
static TMap<const UStaticMeshComponent*,FVisible> Slots;
static int32 CurrentPhase=0;
static FString Output,BenchRole,StageTimes;
static double Sample=6.,Warm=3.;
static double TickStart=0.,WorldMS=0.;
static bool bMoving=false;
static bool bScreenshot=false;
static void Emit(TCHAR Kind,int32 Id,int32 Phase,int32 Mask,FVector V,FVector Aux=FVector::ZeroVector)
{
    Events.Add({FPlatformTime::Seconds(),Id,Phase,Mask,Kind,V,Aux});
}
void Shot(AActor* Gun,uint8 Phase,int32 Mask,const FVector& Start,const FVector& Dir)
{
    Emit('S',CastChecked<AVillageSmartTurret>(Gun)->GetSectionId(),Phase,Mask,Start,Dir);
}
void Sent(AActor* Gun,uint8 Phase)
{
    Emit('N',CastChecked<AVillageSmartTurret>(Gun)->GetSectionId(),Phase,0,FVector::ZeroVector);
}
void Incoming(AActor* Gun,uint8 Phase,float Age)
{
    Emit('I',CastChecked<AVillageSmartTurret>(Gun)->GetSectionId(),Phase,FMath::RoundToInt(Age*1000.f),FVector::ZeroVector);
}
void Cue(AActor* Gun,uint8 Phase,int32 Mask,const FVector& End)
{
    CurrentPhase=Phase;
    Emit('C',CastChecked<AVillageSmartTurret>(Gun)->GetSectionId(),Phase,Mask,End);
}
void Confirm(AActor* Gun,uint8 Phase,const FVector& End,bool Retry)
{
    CurrentPhase=Phase;
    Emit(Retry?'Q':'R',CastChecked<AVillageSmartTurret>(Gun)->GetSectionId(),Phase,0,End);
}
void Flight(AActor* Gun,uint32 Sequence,bool Stop,const FVector& Point,bool HitPlate)
{
    CurrentPhase=uint8(Sequence+Gun->GetUniqueID());
    if(Stop)Emit('H',CastChecked<AVillageSmartTurret>(Gun)->GetSectionId(),CurrentPhase,HitPlate?1:0,Point);
}
void Open(AActor* Gun,UStaticMeshComponent* Mesh)
{
    int32 Id=CastChecked<AVillageSmartTurret>(Gun)->GetSectionId();
    FVisible V{Id,CurrentPhase,0,FVector::ZeroVector,Mesh->GetLastRenderTimeOnScreen(),false};
    Slots.Add(Mesh,V);
    Emit('O',Id,CurrentPhase,0,FVector::ZeroVector);
}
void Draw(UStaticMeshComponent* Mesh)
{
    if(auto* V=Slots.Find(Mesh))
    {
        if(!Mesh->IsVisible()||!Mesh->IsRegistered())return;
        ++V->Samples;
        V->Last=Mesh->GetComponentTransform().TransformPosition(FVector(0,0,50));
        V->bRendered|=Mesh->GetLastRenderTimeOnScreen()>V->RenderStamp;
    }
}
void Close(UStaticMeshComponent* Mesh)
{
    FVisible V;
    if(Slots.RemoveAndCopyValue(Mesh,V))
    {
        V.bRendered|=Mesh->GetLastRenderTimeOnScreen()>V.RenderStamp;
        Emit('D',V.Id,V.Phase,V.Samples,V.Last,FVector(V.bRendered?1.:0.,0.,0.));
    }
}
static bool Enabled()
{
    return FParse::Value(FCommandLine::Get(),TEXT("PulseBenchDir="),Output) &&
        FParse::Param(FCommandLine::Get(),TEXT("TurretFlightBench"));
}
static void Save(const FString& File,const FString& Text)
{
    FFileHelper::SaveStringToFile(Text,*(Output/File),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}
static bool Has(const FString& File){return IFileManager::Get().FileExists(*(Output/File));}
static AStaticMeshActor* Box(UWorld* W,FVector Loc,FVector Scale,bool Collision)
{
    auto* A=W->SpawnActor<AStaticMeshActor>(Loc,FRotator::ZeroRotator);
    if(!A)return nullptr;
    auto* Mesh=A->GetStaticMeshComponent();
    Mesh->SetMobility(EComponentMobility::Movable);
    Mesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube")));
    Mesh->SetWorldScale3D(Scale);
    Mesh->SetCollisionProfileName(Collision?TEXT("BlockAllDynamic"):TEXT("NoCollision"));
    return A;
}
#endif
}

ATurretFlightPlate::ATurretFlightPlate()
{
    bReplicates=true;
    bAlwaysRelevant=true;
    SetCanBeDamaged(true);
    AutoPossessAI=EAutoPossessAI::Disabled;
    Tags.Add(TEXT("PulsePlate"));
    auto* Hull=CreateDefaultSubobject<UBoxComponent>(TEXT("Plate"));
    SetRootComponent(Hull);
    Hull->SetBoxExtent(FVector(40.,1150.,1100.));
    Hull->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Hull->SetCollisionObjectType(ECC_Pawn);
    Hull->SetCollisionResponseToAllChannels(ECR_Ignore);
    Hull->SetCollisionResponseToChannel(ECC_Visibility,ECR_Block);
    CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("TargetCombat"));
}
float ATurretFlightPlate::TakeDamage(float Amount,const FDamageEvent& Event,AController* InstigatorController,AActor* Causer)
{
    return HasAuthority()?Amount:0.f;
}

ATurretFlightBenchMode::ATurretFlightBenchMode()
{
    DefaultPawnClass=ASpectatorPawn::StaticClass();
    HUDClass=nullptr;
}
void ATurretFlightBenchMode::BeginPlay()
{
    Super::BeginPlay();
#if WITH_EDITOR
    if(!TurretFlightTrace::Enabled())return;
    GetWorld()->SpawnActor<ATurretFlightPlate>(FVector(3100.,0.,1600.),FRotator::ZeroRotator);
    GetWorld()->SpawnActor<ATurretFlightBench>();
    UE_LOG(LogTemp,Display,TEXT("PULSE_BENCH_HOST_READY mode=%d"),int32(GetNetMode()));
#endif
}

ATurretFlightBench::ATurretFlightBench()
{
    PrimaryActorTick.bCanEverTick=true;
    PrimaryActorTick.TickGroup=TG_PostUpdateWork;
    bReplicates=true;
    bAlwaysRelevant=true;
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("BenchRoot")));
}
void ATurretFlightBench::BeginPlay()
{
    Super::BeginPlay();
#if WITH_EDITOR
    using namespace TurretFlightTrace;
    if(!Enabled()){SetActorTickEnabled(false);return;}
    Started=Previous=FPlatformTime::Seconds();
    FWorldDelegates::OnWorldTickStart.AddWeakLambda(this,[this](UWorld* World,ELevelTick,float)
    {
        if(World==GetWorld())TickStart=FPlatformTime::Seconds();
    });
    FWorldDelegates::OnWorldTickEnd.AddWeakLambda(this,[this](UWorld* World,ELevelTick,float)
    {
        if(World==GetWorld() && TickStart>0.)WorldMS=(FPlatformTime::Seconds()-TickStart)*1000.;
    });
    BenchRole=GetNetMode()==NM_Client?TEXT("client"):TEXT("host");
    Slots.Reset(); Events.Reset(100000); Frames.Reset(20000);
    StageTimes=TEXT("stage,towers,begin,end\n");
    FString ProbeList;
    FParse::Value(FCommandLine::Get(),TEXT("PulseProbes="),ProbeList,false);
    ProbeList.ParseIntoArray(Probes,TEXT(","));
    Probe=FParse::Param(FCommandLine::Get(),TEXT("PulseNoPath"))?1:0;
    FString Stages=TEXT("0,1,8,24,48,96");
    FParse::Value(FCommandLine::Get(),TEXT("PulseLevels="),Stages,false);
    TArray<FString> Parts;
    Stages.ParseIntoArray(Parts,TEXT(","));
    for(auto& Part:Parts)Levels.Add(FMath::Clamp(FCString::Atoi(*Part),0,128));
    float Seconds=6.f;FParse::Value(FCommandLine::Get(),TEXT("PulseSeconds="),Seconds);
    Sample=FMath::Clamp(Seconds,1.f,30.f);
    bMoving=FParse::Param(FCommandLine::Get(),TEXT("PulseMoving"));
    bScreenshot=FParse::Param(FCommandLine::Get(),TEXT("PulseCapture"));
    if(GetNetMode()!=NM_DedicatedServer)
    {
        GetWorld()->SpawnActor<ADirectionalLight>(FVector(0,0,4000),FRotator(-47,55,0));
        Box(GetWorld(),FVector(3145.,0.,1600.),FVector(1.6,23.,22.),false);
        Box(GetWorld(),FVector(1450,0,130),FVector(54.,54.,.5),false);
    }
    if(bMoving)Occluder=Box(GetWorld(),FVector(1550.,-260.,1600.),FVector(.5,3.,19.),true);
    Active=true;
    UE_LOG(LogTemp,Display,TEXT("PULSE_BENCH_BEGIN role=%s net=%d rhi=%s"),*BenchRole,int32(GetNetMode()),GDynamicRHI?GDynamicRHI->GetName():TEXT("none"));
#endif
}
void ATurretFlightBench::SetLevel(int32 Count)
{
#if WITH_EDITOR
    using namespace TurretFlightTrace;
    auto* W=GetWorld();
    auto* Catalog=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(Probes.IsValidIndex(Index))
    {
        Probe=FCString::Atoi(*Probes[Index]);
        Save(TEXT("probe"),Probes[Index]);
    }
    FString Gun=TEXT("ue_m249"); FParse::Value(FCommandLine::Get(),TEXT("PulseWeapon="),Gun);
    while(Towers.Num()<Count)
    {
        const int32 I=Towers.Num();
        const int32 Cell=(I*37+42)%96;
        const FVector Pos(0,(Cell%12-5.5)*206.,1455.+(Cell/12-3.5)*218.);
        FActorSpawnParameters Params;
        Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        auto* T=W->SpawnActor<AVillageSmartTurret>(Pos,FRotator::ZeroRotator,Params);
        if(!T||!Catalog){UE_LOG(LogTemp,Error,TEXT("PULSE_BENCH_SPAWN_FAILED"));Finish();return;}
        T->SectionId=I+1;
        auto& Item=T->MountedWeapon;
        Item.Definition=Gun;
        Item.Data=Catalog->ItemDefinitions().FindRef(Gun);
        Item.InstanceId=FString::Printf(TEXT("PulseBench_%03d"),I+1);
        Item.Magazine=100;
        ColdSteelWeaponStats::RefreshLongGun(Item,Catalog->ItemDefinitions());
        T->bWeaponStatsCached=false;
        const auto Stats=T->GetCurrentWeaponStats();
        if(!Stats.bValid)
        {
            UE_LOG(LogTemp,Error,TEXT("PULSE_BENCH_STATS_INVALID defs=%d data=%d"),Catalog->ItemDefinitions().Num(),Item.Data.Len());
            Finish();return;
        }
        T->MaxAmmo=T->CurrentAmmo=Stats.ExpandedCapacity;
        T->SetNetDormancy(DORM_Awake);
        T->OnRep_MountedWeapon();
        T->ForceNetUpdate();
        T->SetActorTickEnabled(true);
        Towers.Add(T);
        if(!I)UE_LOG(LogTemp,Display,TEXT("PULSE_BENCH_WEAPON %s speed=%.1f period=%.4f mag=%d mesh=%d"),
            *Gun,Stats.BulletSpeedCm,Stats.FireInterval,T->MaxAmmo,int32(T->bHasMuzzleInWeapon));
    }
    for(int32 I=0;I<Towers.Num();++I)
    {
        if(auto* T=Towers[I].Get())
        {
            T->CurrentAmmo=T->MaxAmmo; T->bReloading=false;
            T->NextFireTime=W->GetTimeSeconds()+(I<Count?.8:100000.);
            T->SetActorTickEnabled(I<Count);
            // Separate visual cost from shooting on the very same actors (listen server only).
            if(!Probes.IsEmpty() && T->MountedGunMesh)
            {
                if(Probe==5)T->MountedGunMesh->SetVisibility(false,true);
                if(Probe==4)
                {
                    TInlineComponentArray<UPrimitiveComponent*> Meshes(T);
                    for(auto* Mesh:Meshes)
                        if(Mesh==T->MountedGunMesh || Mesh->IsAttachedTo(T->MountedGunMesh) ||
                           Mesh==T->YawMesh || Mesh==T->CradleMesh || Mesh==T->SlideMesh)
                            Mesh->SetCastShadow(false);
                }
            }
            T->ForceNetUpdate();
        }
    }
    StageStart=FPlatformTime::Seconds();
    if(bMoving)Warm=3.;
    UNetDriver* Net=W->GetNetDriver();
    UE_LOG(LogTemp,Display,TEXT("PULSE_BENCH_STAGE %d towers=%d rate=%d"),Index,Count,
        Net && Net->ClientConnections.Num()?Net->ClientConnections[0]->CurrentNetSpeed:0);
#endif
}
void ATurretFlightBench::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
#if WITH_EDITOR
    using namespace TurretFlightTrace;
    if(bFinished||!Active)return;
    UWorld* W=GetWorld();
    const double Now=FPlatformTime::Seconds();
    if(Now-Started>300.){Finish();return;}
    if(!Camera.IsValid()&&GetNetMode()!=NM_DedicatedServer)
    {
        auto* PC=W->GetFirstPlayerController();
        if(!PC || !PC->IsLocalController())return;
        PC->bAutoManageActiveCameraTarget=false;
        const FVector Eye(1400.,FParse::Param(FCommandLine::Get(),TEXT("PulseFar"))?-7200.:-3850.,2160.);
        Camera=W->SpawnActor<ACameraActor>(Eye,(FVector(1450.,0.,1600.)-Eye).Rotation());
        if(!Camera.IsValid())return;
        Camera->GetCameraComponent()->SetFieldOfView(77.f);
        Camera->GetCameraComponent()->bConstrainAspectRatio=false;
        PC->SetViewTarget(Camera.Get());
    }
    if(Camera.IsValid())
    {
        if(auto* PC=W->GetFirstPlayerController();PC && PC->GetViewTarget()!=Camera.Get())
            PC->SetViewTarget(Camera.Get());
    }
    if(Occluder.IsValid())
    {
        const double Clock=W->GetGameState()?W->GetGameState()->GetServerWorldTimeSeconds():W->GetTimeSeconds();
        Occluder->SetActorLocation(FVector(1550.,540.*FMath::Sin(4.9*Clock),1600.));
    }
    if(!bReady)
    {
        if(Now-Started<(FParse::Param(FCommandLine::Get(),TEXT("nullrhi"))?4.:15.))return;
        if(HasAuthority() && GetNetMode()!=NM_Standalone && !Has(TEXT("client.ready")))return;
        bReady=true;
        Save(BenchRole+TEXT(".ready"),FString::Printf(TEXT("%d"),int32(GetNetMode())));
        Previous=Now;
        if(HasAuthority()){Index=0;SetLevel(Levels[0]);}
    }
    if(Now>Previous)
    {
        const bool Graphics=GetNetMode()!=NM_DedicatedServer && !FParse::Param(FCommandLine::Get(),TEXT("nullrhi"));
        UNetDriver* Driver=W->GetNetDriver();
        UNetConnection* Link=Driver && Driver->ClientConnections.Num()?Driver->ClientConnections[0].Get():nullptr;
        Frames.Add({Now,(Now-Previous)*1000.,FPlatformTime::ToMilliseconds(GGameThreadTime),
            Graphics?FPlatformTime::ToMilliseconds(GRenderThreadTime):0.,
            Graphics?FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles(0)):0.,Slots.Num(),WorldMS,
            Link?Link->OutTotalBytes:0,Link?Link->OutTotalPacketsLost:0});
    }
    Previous=Now;
    if(!HasAuthority() && !Probes.IsEmpty() && (GFrameCounter&15u)==0)
    {
        FString Value;
        if(FFileHelper::LoadFileToString(Value,*(Output/TEXT("probe"))))Probe=FCString::Atoi(*Value);
    }
    if(HasAuthority())
    {
        if(Index==Levels.Num())
        {
            // A graphics hitch can last longer than eight client frames. Keep
            // the connection alive until its telemetry has actually been saved.
            if(GetNetMode()==NM_Standalone || Has(TEXT("client.done")) || Now>StageStart+15.)Finish();
            return;
        }
        if(Now-StageStart>=Warm+Sample)
        {
            StageTimes+=FString::Printf(TEXT("%d,%d,%.6f,%.6f\n"),Index,Levels[Index],StageStart+Warm,Now);
            ++Index;
            if(Index<Levels.Num())SetLevel(Levels[Index]);
            else
            {
                StageStart=Now;
                for(auto& Weak:Towers)if(auto* T=Weak.Get())T->NextFireTime=W->GetTimeSeconds()+10000.;
                Save(TEXT("stages.csv"),StageTimes);
            }
        }
    }
    else if((GFrameCounter&7u)==0 && Has(TEXT("stages.csv")))Finish();
    if(bScreenshot && (GFrameCounter&7u)==0 && Slots.Num()>=3 && Has(BenchRole+TEXT(".capture")))
    {
        bScreenshot=false;
        if(auto* PC=W->GetFirstPlayerController())
            UE_LOG(LogTemp,Display,TEXT("PULSE_BENCH_VIEW eye=%s paths=%d"),*PC->PlayerCameraManager->GetCameraLocation().ToString(),Slots.Num());
        FScreenshotRequest::RequestScreenshot(Output/(BenchRole+TEXT(".png")),false,false);
    }
#endif
}
void ATurretFlightBench::Finish()
{
#if WITH_EDITOR
    using namespace TurretFlightTrace;
    if(bFinished)return;
    bFinished=true;Active=false;
    FString Rows=TEXT("t,wall_ms,game_ms,draw_ms,gpu_ms,live,world_ms,out_bytes,out_lost\n");
    for(const auto& F:Frames)
        Rows+=FString::Printf(TEXT("%.6f,%.4f,%.4f,%.4f,%.4f,%d,%.4f,%d,%d\n"),F.Time,F.Wall,F.Game,F.Draw,F.GPU,F.ActiveCount,F.WorldMS,F.OutBytes,F.OutLost);
    Save(BenchRole+TEXT("-frames.csv"),Rows);
    Rows=TEXT("t,event,tower,phase,mask,x,y,z,a,b,c\n");
    for(const auto& E:Events)
        Rows+=FString::Printf(TEXT("%.6f,%c,%d,%d,%d,%.3f,%.3f,%.3f,%.6f,%.6f,%.6f\n"),
            E.Time,E.Type,E.Id,E.Phase,E.Mask,E.Value.X,E.Value.Y,E.Value.Z,E.Aux.X,E.Aux.Y,E.Aux.Z);
    Save(BenchRole+TEXT("-events.csv"),Rows);
    Save(BenchRole+TEXT(".done"),FString::Printf(TEXT("frames=%d events=%d"),Frames.Num(),Events.Num()));
    UE_LOG(LogTemp,Display,TEXT("PULSE_BENCH_COMPLETE %s frames=%d events=%d"),*BenchRole,Frames.Num(),Events.Num());
    FPlatformMisc::RequestExit(false);
#endif
}
