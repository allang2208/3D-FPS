#include "HedgeThornBell.h"
#include "../Monsters/BelltailSerpentLord.h"
#include "GameFramework/Controller.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/DamageEvents.h"
#include "Engine/World.h"
#include "Sound/SoundWave.h"
#include "Sound/SoundAttenuation.h"
#include "Net/UnrealNetwork.h"
#include "Kismet/GameplayStatics.h"
#include "TimerManager.h"

AHedgeThornBell::AHedgeThornBell()
{
    bReplicates=true;
    SetNetUpdateFrequency(20);
    PrimaryActorTick.bCanEverTick=true;
    PrimaryActorTick.bStartWithTickEnabled=false;
    SetCanBeDamaged(true);
    Frame=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("StoneArch"));
    SetRootComponent(Frame);
    Shell=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Bronze"));
    Shell->SetupAttachment(Frame);
    Tongue=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Clapper"));
    Tongue->SetupAttachment(Shell);
    for(auto* Part:{Frame.Get(),Shell.Get(),Tongue.Get()})
    {
        Part->SetMobility(EComponentMobility::Movable);
        Part->SetCollisionProfileName(TEXT("BlockAllDynamic"));
        Part->SetGenerateOverlapEvents(false);
        Part->SetVisibleInRayTracing(false);
        Part->bAffectDistanceFieldLighting=false;
        Part->SetReceivesDecals(false);
        Part->SetCullDistance(Part==Frame.Get()?16500.f:12800.f);
        Part->SetCanEverAffectNavigation(Part==Frame.Get());
        if(Part!=Frame.Get())Part->SetCollisionResponseToChannel(ECC_Pawn,ECR_Ignore);
    }
}

void AHedgeThornBell::BeginPlay()
{
    Super::BeginPlay();
    Frame->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Game/Dungeons/HedgeMaze/ThornBellR1/SM_TB_Frame.SM_TB_Frame")));
    Shell->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Game/Dungeons/HedgeMaze/ThornBellR1/SM_TB_Bell.SM_TB_Bell")));
    Tongue->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Game/Dungeons/HedgeMaze/ThornBellR1/SM_TB_Clapper.SM_TB_Clapper")));
    if(const UStaticMesh* Mesh=Frame->GetStaticMesh())
    {
        const FVector Extent=Mesh->GetBounds().BoxExtent;
        bAlongY=Extent.Y>Extent.X;
        SetActorRotation(FRotator(0,bAlongY?0:90,0));
    }
    Shell->SetRelativeLocation(FVector(0,0,532.896));
    Display=Angles;
    Pose();
    if(HasAuthority() && GetOwner() && GetWorld()->IsGameWorld())
        GetWorldTimerManager().SetTimer(EncounterTimer,this,&AHedgeThornBell::PollEncounter,.2f,true);
    if(GetNetMode()!=NM_DedicatedServer)
    {
        Toll=LoadObject<USoundWave>(nullptr,TEXT("/Game/Dungeons/HedgeMaze/ThornBellR1/SW_ThornBell.SW_ThornBell"));
        Attenuation=NewObject<USoundAttenuation>(this);
        auto& A=Attenuation->Attenuation;
        A.bAttenuate=true;
        A.bSpatialize=true;
        A.AttenuationShapeExtents=FVector(650,0,0);
        A.FalloffDistance=4650;
    }
}

void AHedgeThornBell::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AHedgeThornBell,Angles);
}

void AHedgeThornBell::OnRep_Angles()
{
    SetActorTickEnabled(true);
}

void AHedgeThornBell::Pose()
{
    const FVector Axis=bAlongY?FVector::RightVector:FVector::ForwardVector;
    Shell->SetRelativeRotation(FQuat(Axis,Display.X));
    // Mesh origin is inside the casting. Keep the visible neck pinned at the cut.
    const FQuat R(Axis,Display.Y);
    Tongue->SetRelativeLocationAndRotation(FVector(0,0,-277.672)+R.RotateVector(FVector(0,0,190.808)),R);
}

void AHedgeThornBell::Ring_Implementation(float Strength)
{
    if(Toll && Attenuation)
        UGameplayStatics::PlaySoundAtLocation(this,Toll,Shell->GetComponentLocation()-FVector(0,0,215),
            FRotator::ZeroRotator,Strength,0.98f+0.025f*Strength,0.f,Attenuation);
}

void AHedgeThornBell::Sound(float Strength)
{
    const double Now=GetWorld()->GetTimeSeconds();
    if(Now-LastSound<.46)return;
    LastSound=Now;
    Ring(Strength);
}

bool AHedgeThornBell::IsBronzeContact(const UPrimitiveComponent* Part) const
{
    return Part && (Part==Shell.Get() || Part==Tongue.Get());
}

void AHedgeThornBell::Strike(const FHitResult& Hit,const FVector& Direction,float Damage,APawn* Striker)
{
    if(GetNetMode()==NM_Client||!HasAuthority()||!FMath::IsFinite(Damage)||Damage<=0||Hit.ImpactPoint.ContainsNaN()||Direction.ContainsNaN())return;
    const double Now=GetWorld()->GetTimeSeconds();
    const UPrimitiveComponent* Part=Hit.GetComponent();
    if(!Part)
    {
        // Remote hit reports carry the contact point but no component.
        if(Hit.TraceStart.ContainsNaN()||Hit.TraceStart.Equals(Hit.ImpactPoint,.01))return;
        FHitResult Contact;
        const FVector Ray=(Hit.ImpactPoint-Hit.TraceStart).GetSafeNormal();
        if(!ActorLineTraceSingle(Contact,Hit.TraceStart,Hit.ImpactPoint+Ray*42,ECC_Visibility,FCollisionQueryParams::DefaultQueryParam)
            ||FVector::DistSquared(Contact.ImpactPoint,Hit.ImpactPoint)>FMath::Square(65.))return;
        Part=Contact.GetComponent();
    }
    if(!IsBronzeContact(Part))return;
    // Physical swing/sound debouncing must not eat a valid teammate's hit
    // just inside the timing window. Only direct bronze contacts can counter.
    const bool bCounter=bSealed&&!bCleared&&Lord.IsValid()&&Lord->CounterDrum(this,Striker);
    if(Now-LastHit<.09&&!bCounter)return;
    if(bCounter)
    {
        // One confirmed cue per beat, including the clapper. A preceding glancing
        // strike must not mute it. Stamp before ApplyImpact to suppress its duplicate.
        LastSound=Now;
        Ring(1.f);
    }
    ApplyImpact(Part==Shell.Get(),Direction,FMath::Clamp(.44+Damage*.004,.45,1.));
}

void AHedgeThornBell::ApplyImpact(bool bShell,const FVector& Direction,double Power)
{
    LastHit=GetWorld()->GetTimeSeconds();
    const double Sign=FVector::DotProduct(Direction,SwingDirection())>=0?1.:-1.;
    const double Kick=Sign*Power;
    Speed=FMath::Clamp(Speed+Kick*(bShell?.83:.42),-1.05,1.05);
    RelativeSpeed=FMath::Clamp(RelativeSpeed+Kick*(bShell?-2.6:3.8),-5.,5.);
    if(bShell)Sound(Power);
    else if(FMath::Abs(RelativeSpeed)<2.25)RelativeSpeed=Sign*2.25;
    SetActorTickEnabled(true);
    ForceNetUpdate();
}

float AHedgeThornBell::TakeDamage(float Amount,const FDamageEvent& Event,AController* Attacker,AActor* Causer)
{
    if(Event.IsOfType(FPointDamageEvent::ClassID))
    {
        const auto& Point=static_cast<const FPointDamageEvent&>(Event);
        Strike(Point.HitInfo,Point.ShotDirection,Amount,Attacker?Attacker->GetPawn().Get():Cast<APawn>(Causer));
    }
    return 0;
}

void AHedgeThornBell::Tick(float Dt)
{
    Super::Tick(Dt);
    if(GetNetMode()==NM_Client || !HasAuthority())
    {
        Display+=(Angles-Display)*FMath::Min(1.,18.*Dt);
        if(Display.Equals(Angles,.0001)){Display=Angles;SetActorTickEnabled(false);}
        Pose();
        return;
    }
    // Two hinged masses. Relative clapper acceleration includes the moving support.
    const int32 Steps=FMath::Clamp(FMath::CeilToInt(Dt*120),1,24);
    const double H=FMath::Min(.2f,Dt)/Steps;
    const double G=FMath::Abs(GetWorld()->GetGravityZ())*.01;
    for(int32 I=0;I<Steps;++I)
    {
        const double Acc=-G/2.14*FMath::Sin(Angles.X)-.65*Speed;
        const double RelAcc=-G/.35*FMath::Sin(Angles.X+Angles.Y)-Acc*(1+2.78/.35*FMath::Cos(Angles.Y))
            -2.78/.35*Speed*Speed*FMath::Sin(Angles.Y)-1.32*RelativeSpeed;
        Speed+=Acc*H;
        RelativeSpeed+=RelAcc*H;
        Angles.X+=Speed*H;
        Angles.Y+=RelativeSpeed*H;
        if(FMath::Abs(Angles.X)>.38){Angles.X=FMath::Clamp(Angles.X,-.38,.38);Speed*=-.24;}
        if(FMath::Abs(Angles.Y)>.28)
        {
            const double Impact=FMath::Abs(RelativeSpeed);
            if(Impact>.55)Sound(FMath::Clamp(Impact*.22,.19,.88));
            Angles.Y=FMath::Clamp(Angles.Y,-.28,.28);
            Speed+=.023*RelativeSpeed;
            RelativeSpeed*=-.42;
        }
    }
    if(Angles.SizeSquared()<.00001 && FMath::Abs(Speed)+FMath::Abs(RelativeSpeed)<.009)
    {
        Angles=FVector2D::ZeroVector;
        Speed=RelativeSpeed=0;
        SetActorTickEnabled(false);
        ForceNetUpdate();
    }
    Display=Angles;
    Pose();
}
