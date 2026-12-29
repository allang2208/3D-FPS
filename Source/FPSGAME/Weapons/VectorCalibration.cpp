#include "VectorCalibration.h"
#include "PitViperVenomBite.h"
#include "../Skills/ColdSteelSkillTypes.h"
#include "../Skills/IlluminationMarkComponent.h"
#include "Components/SkinnedMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "Net/UnrealNetwork.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "Sound/SoundBase.h"

namespace
{
    bool HasLocalCalibrationAudio(const AActor* Actor)
    {
        if(!Actor||Actor->GetNetMode()==NM_DedicatedServer||IsRunningDedicatedServer())return false;
        const auto* Pawn=Cast<APawn>(Actor);
        const auto* GI=Actor->GetGameInstance();
        return GI&&!GI->IsDedicatedServerInstance()&&Pawn&&Pawn->IsPlayerControlled()&&Pawn->IsLocallyControlled();
    }
}

UVectorCalibrationCharge::UVectorCalibrationCharge()
{
    SetIsReplicatedByDefault(true);
    PrimaryComponentTick.bCanEverTick=false;
}

void UVectorCalibrationCharge::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UVectorCalibrationCharge,Readouts);
    DOREPLIFETIME_CONDITION(UVectorCalibrationCharge,Impulse,COND_OwnerOnly);
}

const FCalibrationReadout* UVectorCalibrationCharge::Find(const FString& Instance) const
{
    return Readouts.FindByPredicate([&Instance](const auto& Row){return Row.Instance==Instance;});
}

void UVectorCalibrationCharge::Weakpoint(AActor* Source,AActor* Target,const FColdSteelSkillShot& Shot,bool bSurvived)
{
    if(!IsValid(Source)||!Source->HasAuthority()||!Shot.bVectorCalibration||Shot.bRicochet||
        Shot.bMelee||Shot.bMeleeStrike||Shot.ItemDefinition!=PitViperVenomBite::Weapon)return;
    const uint8 Stage=bSurvived?UIlluminationMarkComponent::AddCalibration(Target):0;
    if(Shot.ItemInstance.IsEmpty())return;
    auto* State=Source->FindComponentByClass<UVectorCalibrationCharge>();
    if(!State)
    {
        State=NewObject<UVectorCalibrationCharge>(Source);
        Source->AddInstanceComponent(State);
        State->RegisterComponent();
    }
    auto* Readout=State->Readouts.FindByPredicate([&Shot](const auto& Row){return Row.Instance==Shot.ItemInstance;});
    if(!Readout)
    {
        Readout=&State->Readouts.AddDefaulted_GetRef();
        Readout->Instance=Shot.ItemInstance;
    }
    if(Readout->Cells<10)++Readout->Cells;
    Readout->LastHit=Source->GetWorld()->GetTimeSeconds();
    State->OnRep_Readouts();
    // Preserve the latch through the rail travel and main impact. Updates to
    // another target can coalesce on the same network tick. Only the sound
    // notification is gated, never the target counter or the display cells.
    const bool bProtectLatch=State->Impulse.Stage==3 && Stage<3
        && Readout->LastHit-State->Impulse.AcquiredAt<.215f;
    if(Stage && !bProtectLatch)
    {
        State->Impulse.Stage=Stage;
        State->Impulse.AcquiredAt=Readout->LastHit;
        ++State->Impulse.Serial;
        State->OnRep_Impulse();
    }
    if(Source->NetDormancy>DORM_Awake)Source->FlushNetDormancy();
    Source->ForceNetUpdate();
}

void UVectorCalibrationCharge::OnRep_Readouts()
{
    if(auto* Screens=GetOwner()->FindComponentByClass<UVectorCalibrationScreens>())Screens->Refresh();
}

void UVectorCalibrationCharge::OnRep_Impulse()
{
    if(!HasLocalCalibrationAudio(GetOwner())||Impulse.Stage==0||Impulse.Stage>3)return;
    const auto* GS=GetWorld()->GetGameState();
    const double Age=(GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds())-Impulse.AcquiredAt;
    if(Age<-.25||Age>.55)return;
    if(auto* Screens=GetOwner()->FindComponentByClass<UVectorCalibrationScreens>())Screens->PlayImpulse(Impulse.Stage);
}

void UVectorCalibrationScreens::PrepareFeedback()
{
    if(bRequestedFeedback||!HasLocalCalibrationAudio(GetOwner()))return;
    bRequestedFeedback=true;
    CuePaths.SetNum(9);
    TArray<FSoftObjectPath> Available;
    // Load one local bank at equip. No synchronous wave loads on a hit.
    for(int32 I=0;I<9;++I)
    {
        const FString Name=FString::Printf(TEXT("SW_VectorLock_%d_%d"),1+I/3,1+I%3);
        const FString Package=TEXT("/Game/Weapons/PitViper2011/VectorCalibration_R4/Audio/")+Name;
        if(!FPackageName::DoesPackageExist(Package))continue;
        CuePaths[I]=FSoftObjectPath(Package+TEXT(".")+Name);
        Available.Add(CuePaths[I]);
    }
    if(!Available.IsEmpty())
        FeedbackLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(Available,FStreamableDelegate());
}

void UVectorCalibrationScreens::PlayImpulse(uint8 Stage)
{
    if(Stage<1||Stage>3||!HasLocalCalibrationAudio(GetOwner()))return;
    // A remote pawn mesh can be bound before local possession arrives.
    if(!bRequestedFeedback)PrepareFeedback();
    if(!FeedbackLoad)return;
    if(!FeedbackLoad->HasLoadCompleted())
    {
        // Never replay earlier steps when a delayed load finishes. Preserve
        // only a fresh final lock, and skip past the elapsed rail movement.
        if(Stage==3)
        {
            const double Started=GetWorld()->GetTimeSeconds();
            FeedbackLoad->BindCompleteDelegate(FStreamableDelegate::CreateWeakLambda(this,[this,Started]()
            {
                if(!GetWorld()||!HasLocalCalibrationAudio(GetOwner()))return;
                const float Age=float(GetWorld()->GetTimeSeconds()-Started);
                if(Age>=0.f&&Age<.105f)PlayLoadedCue(3,Age);
            }));
        }
        return;
    }
    PlayLoadedCue(Stage,0.f);
}

void UVectorCalibrationScreens::PlayLoadedCue(uint8 Stage,float Offset)
{
    int32& Last=LastTake[Stage-1];
    const int32 Take=Last<0?FMath::RandHelper(3):(Last+1+FMath::RandHelper(2))%3;
    const auto& Path=CuePaths[(Stage-1)*3+Take];
    if(Path.IsNull())return;
    if(auto* Cue=Cast<USoundBase>(Path.ResolveObject()))
    {
        Last=Take;
        UGameplayStatics::PlaySound2D(this,Cue,1.f,FMath::FRandRange(.989f,1.011f),Offset);
    }
}

UVectorCalibrationScreens::UVectorCalibrationScreens()
{
    PrimaryComponentTick.bCanEverTick=false;
}

void UVectorCalibrationScreens::Bind(AActor* Source,USkinnedMeshComponent* Mesh,const FString& Instance)
{
    if(!Source||!Mesh||Source->GetNetMode()==NM_DedicatedServer||IsRunningDedicatedServer())return;
    if(!PitViperVenomBite::IsVector(Cast<USkeletalMesh>(Mesh->GetSkinnedAsset())))return;
    auto* Screens=Source->FindComponentByClass<UVectorCalibrationScreens>();
    if(!Screens)
    {
        Screens=NewObject<UVectorCalibrationScreens>(Source);
        Source->AddInstanceComponent(Screens);
        Screens->RegisterComponent();
    }
    Screens->PrepareFeedback();
    auto& List=Screens->Displays;
    List.RemoveAllSwap([](const FDisplay& D){return !D.Mesh.IsValid();},EAllowShrinking::No);
    auto* Display=List.FindByPredicate([Mesh](const FDisplay& D){return D.Mesh.Get()==Mesh;});
    if(!Display)Display=&List.AddDefaulted_GetRef();
    if(Display->Mesh.Get()==Mesh&&Display->Instance==Instance){Screens->Refresh();return;}
    Display->Mesh=Mesh;
    Display->Instance=Instance;
    Display->ShownAt=-2.f;
    Screens->Refresh();
}

void UVectorCalibrationScreens::Refresh()
{
    const auto* State=GetOwner()->FindComponentByClass<UVectorCalibrationCharge>();
    const float Now=GetWorld()->GetTimeSeconds();
    const auto* GS=GetWorld()->GetGameState();
    const float ServerNow=GS?GS->GetServerWorldTimeSeconds():Now;
    for(auto& Display:Displays)
    {
        auto* Mesh=Display.Mesh.Get();
        if(!Mesh||!PitViperVenomBite::IsVector(Cast<USkeletalMesh>(Mesh->GetSkinnedAsset())))continue;
        const auto* Row=State?State->Find(Display.Instance):nullptr;
        const float HitTime=Row?Row->LastHit:-1.f;
        const uint8 Cells=Row?Row->Cells:0;
        if(HitTime==Display.ShownAt && Cells==Display.ShownCells)continue;
        Display.ShownCells=Cells;
        Display.ShownAt=HitTime;
        // CPD belongs to this mesh, never the shared material. Do not replay stale flashes on equip.
        Mesh->SetCustomPrimitiveDataFloat(25,Row?float(Row->Cells):0.f);
        Mesh->SetCustomPrimitiveDataFloat(26,Row?FMath::Max(0.f,Now-FMath::Max(0.f,ServerNow-HitTime)):0.f);
    }
}
