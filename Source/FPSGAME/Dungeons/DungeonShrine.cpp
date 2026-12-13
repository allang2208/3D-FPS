#include "DungeonRunSubsystem.h"
#include "RandomShrine.h"
#include "../WorldGeneration/ChapelShrine.h"
#include "DungeonRoomSubsystem.h"
#include "AuthoredDungeonGenerator.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "AuthoredDungeonGenerator.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelWorldInteraction.h"
#include "../UI/StatusEffectsComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"

void UDungeonRunSubsystem::InitializeShrine()
{
    if(!ShrineConfig)return;
    const FName Tag(*ShrineConfig->GetStringField(TEXT("actor_tag")));
    for(TActorIterator<AActor> It(GetWorld());It;++It)
        if(It->ActorHasTag(Tag)){ShrineActor=*It;break;}
    if(!ShrineActor.IsValid())return;
    FRandomStream Random=GameplayStream(DungeonRunDomains::ShrineSelection);
    const auto Choice=RandomShrine::Choose(Random,ShrineConfig);
    auto* Component=ShrineActor->FindComponentByClass<UStaticMeshComponent>();
    if(!Component){ShrineActor.Reset();return;}
    Component->UnregisterComponent();
    if(!ApplyShrineChoice(Choice)){Component->RegisterComponent();ShrineActor.Reset();return;}
    // Imported FBX axes are per-asset data; the original +X assumption turned
    // the six -Y Blender fronts sideways after UE's Y reflection.
    double MeshFrontYaw=90.;
    Choice->TryGetNumberField(TEXT("front_local_yaw_deg"),MeshFrontYaw);
    const TArray<TSharedPtr<FJsonValue>>* Exit=nullptr;
    if(ShrineConfig->TryGetArrayField(TEXT("exit_target_cm"),Exit)&&Exit->Num()==3)
    {
        const FVector Target((*Exit)[0]->AsNumber(),(*Exit)[1]->AsNumber(),(*Exit)[2]->AsNumber());
        const FVector Outward=Target+(Generator.IsValid()?Generator->RuntimeOffset():FVector::ZeroVector)-ShrineActor->GetActorLocation();
        if(!Outward.IsNearlyZero())
            ShrineActor->SetActorRotation(FRotator(0.,Outward.Rotation().Yaw-MeshFrontYaw,0.));
    }
    Component->RegisterComponent();
}

bool UDungeonRunSubsystem::ApplyShrineChoice(const TSharedPtr<FJsonObject>& Choice)
{
    if(!Choice||!ShrineActor.IsValid())return false;
    UStaticMesh* Mesh=FindObject<UStaticMesh>(nullptr,*Choice->GetStringField(TEXT("mesh")));
    auto* Chapel=Cast<AChapelShrine>(ShrineActor.Get());
    auto* Component=Chapel?Chapel->GetStatueComponent():ShrineActor->FindComponentByClass<UStaticMeshComponent>();
    if(!Mesh||!Component)return false;
    const bool bRegistered=Component->IsRegistered();
    if(bRegistered)Component->UnregisterComponent();
    Component->SetStaticMesh(Mesh);
    Component->EmptyOverrideMaterials();
    Component->SetCanEverAffectNavigation(HillsShrineWorldId.IsValid());
    if(bRegistered)Component->RegisterComponent();
    ShrineEffects.Reset();ShrineHealFraction=0.;
    ShrineName=Choice->GetStringField(TEXT("name"));
    ShrineBlessingName.Reset();
    Choice->TryGetStringField(TEXT("blessing_name"),ShrineBlessingName);
    ShrineDescription=Choice->GetStringField(TEXT("description"));
    ShrineBlessing=FName(*Choice->GetStringField(TEXT("buff_id")));
    Choice->TryGetNumberField(TEXT("heal_fraction"),ShrineHealFraction);
    const TSharedPtr<FJsonObject>* Effects=nullptr;
    if(Choice->TryGetObjectField(TEXT("effects"),Effects))
        for(const auto& Pair:(*Effects)->Values)if(Pair.Value->Type==EJson::Number)
            ShrineEffects.Add(FName(*Pair.Key),Pair.Value->AsNumber());
    if(HillsShrineWorldId.IsValid())ShrineDescription.ReplaceInline(TEXT("本次地牢"),TEXT("当前丘陵世界"));
    return true;
}

bool UDungeonRunSubsystem::BindHillsShrine(AActor* Actor,FGuid WorldId,const TSharedPtr<FJsonObject>& Choice)
{
    if(bActive||!IsValid(Actor)||Actor->GetWorld()!=GetWorld()||!WorldId.IsValid())return false;
    HillsShrineWorldId=WorldId;ShrineActor=Actor;
    if(ApplyShrineChoice(Choice))return true;
    UnbindHillsShrine(Actor);return false;
}

void UDungeonRunSubsystem::UnbindHillsShrine(const AActor* Actor)
{
    if(!HillsShrineWorldId.IsValid()||ShrineActor.Get()!=Actor)return;
    HillsShrineWorldId.Invalidate();ShrineActor.Reset();ShrineEffects.Reset();ShrineBlessing=NAME_None;
}

bool UDungeonRunSubsystem::BindExternalDungeonShrine(AActor* Actor,FGuid RunId,int32 InSeed,const TSharedPtr<FJsonObject>& Choice,const TCHAR* RunPrefix)
{
    if(bActive||!IsValid(Actor)||Actor->GetWorld()!=GetWorld()||!RunId.IsValid())return false;
    HillsShrineWorldId.Invalidate();
    ExternalDungeonShrineRunId=RunId;
    const FString Prefix=(RunPrefix&&*RunPrefix)?FString(RunPrefix):FString(TEXT("HedgeMaze."));
    CurrentRunId=Prefix+RunId.ToString(EGuidFormats::Digits);
    Seed=InSeed;
    ShrineActor=Actor;
    if(ApplyShrineChoice(Choice))return true;
    UnbindExternalDungeonShrine(Actor);
    return false;
}

void UDungeonRunSubsystem::UnbindExternalDungeonShrine(const AActor* Actor)
{
    if(!ExternalDungeonShrineRunId.IsValid()||ShrineActor.Get()!=Actor)return;
    ExternalDungeonShrineRunId.Invalidate();CurrentRunId.Reset();Seed=0;
    ShrineActor.Reset();ShrineEffects.Reset();ShrineBlessing=NAME_None;
    ShrineName.Reset();ShrineBlessingName.Reset();ShrineDescription.Reset();ShrineHealFraction=0.;
    bShrineClaimed=false;
}

FString UDungeonRunSubsystem::GetShrineShortEffectText() const
{
    TArray<FString> Parts;
    if(ShrineHealFraction>0.)
        Parts.Add(FString::Printf(TEXT("立即回血 %.0f%%"),ShrineHealFraction*100.));
    auto AddPct=[&](const TCHAR* Key,const TCHAR* Label)
    {
        const double V=ShrineEffects.FindRef(FName(Key));
        if(FMath::Abs(V)>0.01)Parts.Add(FString::Printf(TEXT("%s %s%.0f%%"),Label,V>0.?TEXT("+"):TEXT(""),V));
    };
    auto AddFlat=[&](const TCHAR* Key,const TCHAR* Label,const TCHAR* Unit)
    {
        const double V=ShrineEffects.FindRef(FName(Key));
        if(FMath::Abs(V)>0.01)Parts.Add(FString::Printf(TEXT("%s %s%.0f%s"),Label,V>0.?TEXT("+"):TEXT(""),V,Unit));
    };
    AddPct(TEXT("maxHpPercent"),TEXT("最大生命"));
    AddPct(TEXT("atkPercent"),TEXT("物攻"));
    AddPct(TEXT("matkPercent"),TEXT("魔攻"));
    AddPct(TEXT("defPercent"),TEXT("物防"));
    AddPct(TEXT("mdefPercent"),TEXT("魔防"));
    AddPct(TEXT("moveSpeedPercent"),TEXT("移速"));
    AddPct(TEXT("magicCooldownPercent"),TEXT("魔法冷却"));
    AddFlat(TEXT("hpRegenFlat"),TEXT("回血"),TEXT("/秒"));
    AddFlat(TEXT("mpRegenFlat"),TEXT("回蓝"),TEXT("/秒"));
    AddPct(TEXT("mpRegenPercent"),TEXT("回蓝速度"));
    AddPct(TEXT("staminaRegenPercent"),TEXT("耐力恢复"));
    AddPct(TEXT("eventCheckRateBonusPct"),TEXT("事件判定"));
    return Parts.IsEmpty()?ShrineDescription:FString::Join(Parts,TEXT(" · "));
}

FString UDungeonRunSubsystem::HillsShrineReceipt() const
{
    return TEXT("HillsShrine.")+HillsShrineWorldId.ToString(EGuidFormats::Digits);
}

bool UDungeonRunSubsystem::IsShrine(const AActor* Actor) const
{return (bActive||HillsShrineWorldId.IsValid()||ExternalDungeonShrineRunId.IsValid())&&IsValid(Actor)&&Actor==ShrineActor.Get()&&!ShrineBlessing.IsNone();}

FString UDungeonRunSubsystem::ShrinePrompt() const
{
    if(const auto* Shrine=Cast<AChapelShrine>(ShrineActor.Get()))
    {
        if(Shrine->IsDormant())return ShrineName+TEXT(" · 赐福中断，黎明恢复");
        return ShrineName+FString::Printf(TEXT(" · 耐久 %.0f / %.0f\n"),Shrine->Durability,Shrine->MaxDurability)
            +(HasShrineBlessing()?TEXT("已获赐福（当前丘陵世界）"):TEXT("祈求赐福 · ")+ShrineDescription);
    }
    return ShrineName+(HasShrineBlessing()?TEXT(" · 已获赐福（")+ShrineLifetimeText()+TEXT("）"):TEXT(" · 祈求赐福\n")+ShrineDescription);
}

bool UDungeonRunSubsystem::ShrineAvailable() const
{
    const auto* Shrine=Cast<AChapelShrine>(ShrineActor.Get());
    return !Shrine||!Shrine->IsDormant();
}

bool UDungeonRunSubsystem::HasShrineBlessing(const APawn* Viewer) const
{
    if(HillsShrineWorldId.IsValid())
    {
        const auto* M=Viewer?ColdSteelAuthority::ForPawn(Viewer):StatusModel();
        return ShrineActor.IsValid()&&ShrineAvailable()&&M&&M->Snapshot().CampfireWorldReceipts.Contains(HillsShrineReceipt());
    }
    if(UDungeonRoomSubsystem::Supports(GetWorld()))
    {
        const APawn* LocalViewer=Viewer?Viewer:UGameplayStatics::GetPlayerPawn(GetWorld(),0);
        if(!UDungeonRoomSubsystem::IsDungeonPawn(LocalViewer))return false;
    }
    const auto* M=Viewer?ColdSteelAuthority::ForPawn(Viewer):StatusModel();
    return (bActive||ExternalDungeonShrineRunId.IsValid())&&M&&M->Snapshot().DungeonRun.RunId==CurrentRunId&&M->Snapshot().DungeonRun.Claimed.Contains(TEXT("start_shrine"));
}
double UDungeonRunSubsystem::ShrineEffect(FName Key,const APawn* Viewer) const
{return HasShrineBlessing(Viewer)?ShrineEffects.FindRef(Key):0.;}

double UDungeonRunSubsystem::ShrineEffectForProfile(FName Key,const FColdSteelProfile& Profile) const
{
    if(ShrineBlessing.IsNone()||!ShrineAvailable())return 0.;
    if(HillsShrineWorldId.IsValid())
        return ShrineActor.IsValid()&&Profile.CampfireWorldReceipts.Contains(HillsShrineReceipt())?ShrineEffects.FindRef(Key):0.;
    if((bActive||ExternalDungeonShrineRunId.IsValid())&&!CurrentRunId.IsEmpty()
        &&Profile.DungeonRun.RunId==CurrentRunId&&Profile.DungeonRun.Claimed.Contains(TEXT("start_shrine")))
        return ShrineEffects.FindRef(Key);
    return 0.;
}

bool UDungeonRunSubsystem::ClaimShrine(APlayerController* Controller,AActor* Target)
{
    if(!Controller||!IsShrine(Target)||!ShrineAvailable()||HasShrineBlessing(Controller->GetPawn())
        ||ColdSteelWorldInteraction::TraceTarget(Controller)!=Target)return false;
    if(Controller->GetNetMode()==NM_Client)
    {auto* PS=Controller->GetPlayerState<AColdSteelPlayerState>();return PS&&PS->RequestInventoryAction(EColdSteelInventoryAction::Shrine,FString(),Target);}
    APawn* Pawn=Controller->GetPawn();
    auto* Health=Pawn?Pawn->FindComponentByClass<UFPSCombatHealthComponent>():nullptr;
    UColdSteelStatusModel* Model=ColdSteelAuthority::ForPawn(Pawn);
    if(!Model||!Health||Health->IsDead())return false;
    Model->SyncRuntime();auto Profile=Model->Snapshot();
    const float BaseMaxHp=Model->Derived(TEXT("maxHp"));
    const double MaxHpPct=ShrineEffects.FindRef(TEXT("maxHpPercent"));
    const float TargetMaxHp=FMath::Max(1.f,FMath::FloorToFloat(BaseMaxHp*FMath::Max(0.1f,1.f+float(MaxHpPct)/100.f)));
    const float HealBonus=float(TargetMaxHp*FMath::Clamp(ShrineHealFraction,0.,1.));
    if(HillsShrineWorldId.IsValid())
    {
        const FString Receipt=HillsShrineReceipt();
        if(Profile.CampfireWorldReceipts.Contains(Receipt))return false;
        auto* PS=Pawn->GetPlayerState<AColdSteelPlayerState>();
        if(!Controller->IsLocalController()&&!PS)return false;
        // PersistState automatically adds EffectiveMaxHp(Next) - EffectiveMaxHp(Current); only add explicit HealBonus here.
        if(HealBonus>0.f)Profile.Health=FMath::Min(TargetMaxHp,Profile.Health+HealBonus);
        // The existing transaction receipt survives travel/reconnect without touching DungeonRun.
        if(!Model->CommitCampfireState(MoveTemp(Profile),Receipt,Controller->IsLocalController()?FString():PS->CampfireGuestSlot()))return false;
        const float UpdatedMax=Model->Derived(TEXT("maxHp"));
        Health->MaxHealth=UpdatedMax;
        Health->Health=FMath::Clamp(Model->Snapshot().Health,0.f,UpdatedMax);
        Pawn->ForceNetUpdate();
        UStatusEffectsComponent::Notify(Pawn);Model->NotifyChanged();return true;
    }
    static const FName Receipt(TEXT("start_shrine"));
    if(Profile.DungeonRun.RunId!=CurrentRunId)
    {Profile.DungeonRun={};Profile.DungeonRun.RunId=CurrentRunId;Profile.DungeonRun.Seed=Seed;}
    if(Profile.DungeonRun.Claimed.Contains(Receipt))return false;
    Profile.DungeonRun.Claimed.Add(Receipt);
    if(HealBonus>0.f)Profile.Health=FMath::Min(TargetMaxHp,Profile.Health+HealBonus);
    // The receipt and max-HP/heal adjustment are committed together. A failed save never consumes the shrine.
    auto* PS=Pawn->GetPlayerState<AColdSteelPlayerState>();
    if(GetWorld()->GetNetMode()==NM_Standalone){if(!Model->CommitState(MoveTemp(Profile)))return false;}
    else if(!Model->CommitCampfireState(MoveTemp(Profile),TEXT("Shrine"),Controller->IsLocalController()?FString():PS->CampfireGuestSlot()))return false;
    const float UpdatedMax=Model->Derived(TEXT("maxHp"));
    Health->MaxHealth=UpdatedMax;
    Health->Health=FMath::Clamp(Model->Snapshot().Health,0.f,UpdatedMax);
    Pawn->ForceNetUpdate();
    bShrineClaimed=true;ShrineRecipient=Pawn;
    UStatusEffectsComponent::Notify(Pawn);Model->NotifyChanged();
    if(Controller->IsLocalController())
    {
        const FString NoticeTitle=ShrineBlessingName.IsEmpty()?ShrineName:FString::Printf(TEXT("%s · %s"),*ShrineName,*ShrineBlessingName);
        Model->PostNotice(NoticeTitle,ShrineDescription,TEXT("✦"),3.6f,EColdSteelNoticeTone::Success);
    }
    return true;
}
