#include "ProductionToolComponent.h"
#include "RuneboundHammerTuning.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelItemReadCache.h"
#include "../Weapons/FPSMeleeLightningComponent.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/MagicOcclusion.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

namespace
{
struct FRuneboundJsonMultipliers
{
    double StarOathPhysical=RuneboundHammer::StarOathDefaultAttackMultiplier;
    double StarOathMagic=RuneboundHammer::StarOathDefaultAttackMultiplier;
    double DestructionInt=RuneboundHammer::DestructionDefaultAttributeMultiplier;
    double DestructionWis=RuneboundHammer::DestructionDefaultAttributeMultiplier;
};

const FRuneboundJsonMultipliers& LoadRuneboundJsonMultipliers()
{
    static const FRuneboundJsonMultipliers Cached=[]()
    {
        FRuneboundJsonMultipliers Out;
        FString Text;TSharedPtr<FJsonObject> Root;
        if(!FFileHelper::LoadFileToString(Text,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/runebound-warhammer-gunsmith.json")))||
            !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Root)||!Root)return Out;
        const TArray<TSharedPtr<FJsonValue>>* Columns=nullptr;
        if(!Root->TryGetArrayField(TEXT("columns"),Columns))return Out;
        for(const auto& ColVal:*Columns)
        {
            const auto Col=ColVal?ColVal->AsObject():nullptr;if(!Col)continue;
            const TArray<TSharedPtr<FJsonValue>>* Options=nullptr;
            if(!Col->TryGetArrayField(TEXT("options"),Options))continue;
            for(const auto& OptVal:*Options)
            {
                const auto Opt=OptVal?OptVal->AsObject():nullptr;if(!Opt)continue;
                const FString Id=Opt->GetStringField(TEXT("id"));
                const TSharedPtr<FJsonObject>* Stats=nullptr;
                if(!Opt->TryGetObjectField(TEXT("stats"),Stats)||!Stats||!*Stats)continue;
                if(Id==RuneboundHammer::StarOathHead)
                {
                    (*Stats)->TryGetNumberField(TEXT("physical_attack_mult"),Out.StarOathPhysical);
                    (*Stats)->TryGetNumberField(TEXT("magic_attack_mult"),Out.StarOathMagic);
                }
                else if(Id==TEXT("destruction_mana_rune"))
                {
                    (*Stats)->TryGetNumberField(TEXT("intelligence_mult"),Out.DestructionInt);
                    (*Stats)->TryGetNumberField(TEXT("wisdom_mult"),Out.DestructionWis);
                }
            }
        }
        return Out;
    }();
    return Cached;
}
}

double RuneboundHammer::StarOathPhysicalAttackMultiplier(){return LoadRuneboundJsonMultipliers().StarOathPhysical;}
double RuneboundHammer::StarOathMagicAttackMultiplier(){return LoadRuneboundJsonMultipliers().StarOathMagic;}
double RuneboundHammer::DestructionIntelligenceMultiplier(){return LoadRuneboundJsonMultipliers().DestructionInt;}
double RuneboundHammer::DestructionWisdomMultiplier(){return LoadRuneboundJsonMultipliers().DestructionWis;}

bool RuneboundHammer::HasStarOath(const FColdSteelItem& Item)
{
    if(Item.Definition!=Definition)return false;
    const auto Data=ColdSteelItemData::Read(Item.Data);
    const TSharedPtr<FJsonObject>* Parts=nullptr;FString Head;
    return Data&&Data->TryGetObjectField(TEXT("gunsmith_parts"),Parts)&&
        (*Parts)->TryGetStringField(TEXT("hammer_heads"),Head)&&Head==StarOathHead;
}

double RuneboundHammer::AttackMultiplier(const FColdSteelItem& Item,FName Key)
{
    if(!HasStarOath(Item))return 1.;
    return Key==TEXT("matk")?StarOathMagicAttackMultiplier():StarOathPhysicalAttackMultiplier();
}

double RuneboundHammer::AttackMultiplier(const FColdSteelProfile& State,FName Key)
{
    const auto* Item=State.Items.FindByPredicate([&](const FColdSteelItem& I)
        {return I.Place==1&&I.Cell==State.ActiveWeaponSlot;});
    return Item?AttackMultiplier(*Item,Key):1.;
}

void UProductionToolComponent::QueueRuneboundDetonation(const FHitResult& Hit,const FColdSteelSkillShot& Shot)
{
    auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    const auto* Profile=Pawn?ColdSteelAuthority::ForPawn(Pawn):nullptr;
    const auto* Item=Profile?Profile->ActiveProductionTool():nullptr;
    if(!Pawn||!Pawn->HasAuthority()||!Item||!RuneboundHammer::HasStarOath(*Item))return;
    const float Damage=Profile->Derived(TEXT("matk"))*RuneboundHammer::DetonationMagicAttackScale*
        (RuneboundHammer::HasDestructionRune(*Item)?RuneboundHammer::DestructionAwakeningMultiplier:1.);
    const FVector Origin=Hit.ImpactPoint;
    const TWeakObjectPtr<AActor> Direct=Hit.GetActor();
    const float Penetration=Shot.MagicPenetration;
    const float MagicBonus=FMath::Max(0.,(1.+Profile->SetEffect(TEXT("magicDamage")))*
        ColdSteelMelee::EquippedModifiers(Profile).MagicDamage)-1.;
    // The impact commits one independent magic hit per victim. Defer until the
    // original weapon transaction has unwound, so it cannot train, charge, crit
    // or trigger another enchant through that contact's thread-local scope.
    GetWorld()->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this,
        [this,Origin,Direct,Damage,Penetration,MagicBonus]()
    {
        auto* Source=Cast<AFPSGAMECharacter>(GetOwner());
        if(!Source||!Source->HasAuthority()||!GetWorld())return;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(StarOathTargets),false,Source);
        TArray<FOverlapResult> Overlaps;
        GetWorld()->OverlapMultiByObjectType(Overlaps,Origin,FQuat::Identity,
            FCollisionObjectQueryParams(ECC_Pawn),FCollisionShape::MakeSphere(RuneboundHammer::DetonationRadiusCM),Query);
        TArray<AActor*,TInlineAllocator<16>> Targets;
        if(Direct.IsValid())Targets.AddUnique(Direct.Get());
        for(const auto& Contact:Overlaps)if(auto* Target=Contact.GetActor())
            if(UFPSMeleeLightningComponent::IsEnemy(Target,Source))Targets.AddUnique(Target);
        FCollisionQueryParams Sight(SCENE_QUERY_STAT(StarOathExposure),true,Source);
        for(auto* Target:Targets)Sight.AddIgnoredActor(Target);
        CombatFormulaRuntime::MagicHit Context;Context.Penetration=Penetration;Context.DamageBonus=MagicBonus;
        TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit,&Context);
        for(auto* Target:Targets)
        {
            if(!UFPSMeleeLightningComponent::IsEnemy(Target,Source))continue;
            if(Target!=Direct.Get()&&!MagicOcclusion::HasExposure(GetWorld(),Target,Origin,Sight,Source))continue;
            auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();
            FHitResult MagicHit(Target,Cast<UPrimitiveComponent>(Target->GetRootComponent()),Target->GetActorLocation(),FVector::UpVector);
            MagicHit.ImpactPoint=Target->GetActorLocation();MagicHit.TraceStart=Origin;MagicHit.bBlockingHit=true;
            const FVector Direction=(MagicHit.ImpactPoint-Origin).GetSafeNormal(UE_SMALL_NUMBER,FVector::UpVector);
            auto Apply=[&](){return UGameplayStatics::ApplyPointDamage(Target,Damage,Direction,MagicHit,
                Source->GetController(),Source,UStatusMagicDamage::StaticClass());};
            if(Combat)Combat->ApplyHitWithToughnessScale(0.f,Apply);else Apply();
        }
    }));
}
