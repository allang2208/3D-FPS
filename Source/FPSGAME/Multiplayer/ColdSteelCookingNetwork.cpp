#include "ColdSteelPlayerState.h"

#include "../FPSGAMECharacter.h"
#include "../Building/CookingSystem.h"
#include "../Building/VoxelBuildPrefabActor.h"
#include "../Building/VoxelBuildWorld.h"
#include "../FPSGAMECharacter.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelWorldInteraction.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"

namespace
{
TMap<TWeakObjectPtr<const AColdSteelPlayerState>, double> GLastCookingSubmitTime;

bool ValidateCookingStationProximity(const AColdSteelPlayerState* PS, const AActor* Station, FString& OutReason)
{
    if (!PS || !ColdSteelWorldInteraction::IsCookingBench(Station))
    {
        OutReason = TEXT("厨台不可用");
        return false;
    }
    const auto* Piece = Cast<AVoxelBuildPrefabActor>(Station);
    const auto* BuildWorld = Piece ? Cast<AVoxelBuildWorld>(Piece->GetOwner()) : nullptr;
    if (!Piece || Piece->IsFalling() || !BuildWorld || !BuildWorld->HasPrefabAt(Piece->AnchorCell()))
    {
        OutReason = TEXT("厨台已移除或未稳固");
        return false;
    }
    const APawn* Pawn = PS->GetPawn();
    const auto* Health = Pawn ? Pawn->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    if (!Pawn || (Health && Health->IsDead()))
    {
        OutReason = TEXT("角色当前无法操作厨台");
        return false;
    }
    if (FVector::DistSquared(Pawn->GetActorLocation(), Station->GetActorLocation()) > FMath::Square(460.f))
    {
        OutReason = TEXT("请靠近厨台后再操作");
        return false;
    }
    return true;
}
} // namespace

void AColdSteelPlayerState::ServerSubmitCooking_Implementation(AActor* Station, FName RecipeId, int32 FinalScore, uint32 Sequence)
{
    FString Reason;
    if (!HasAuthority()) return;
    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
    if (GLastCookingSubmitTime.Num() > 16)
    {
        for (auto It = GLastCookingSubmitTime.CreateIterator(); It; ++It)
        {
            if (!It.Key().IsValid()) It.RemoveCurrent();
        }
    }
    if (const double* Prev = GLastCookingSubmitTime.Find(this); Prev && (Now - *Prev) < 1.5)
    {
        ClientCookingResult(Sequence, false, 0, 0, TEXT("出锅请求过于频繁，请稍候"));
        return;
    }
    if (!ValidateCookingStationProximity(this, Station, Reason))
    {
        ClientCookingResult(Sequence, false, 0, 0, Reason);
        return;
    }
    auto* GI = GetGameInstance();
    auto* Cooking = GI ? GI->GetSubsystem<UColdSteelCookingSystem>() : nullptr;
    UColdSteelStatusModel* Operator = GetShadowModel();
    if (!Operator && GetOwner() && GetWorld() && GetWorld()->GetFirstPlayerController() == GetOwner())
        Operator = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr;
    if (!Cooking || !Operator)
    {
        ClientCookingResult(Sequence, false, 0, 0, TEXT("服务端烹饪系统或档案未就绪"));
        return;
    }
    if (ShadowModel && Operator == ShadowModel && (!IsGuestInitialized() || SlotName.IsEmpty() || Operator->RuntimePawn() != GetPawn()))
    {
        ClientCookingResult(Sequence, false, 0, 0, TEXT("客机档案正在同步，请稍后再试"));
        return;
    }
    GLastCookingSubmitTime.Add(this, Now);
    int32 QualityTier = 0, NewXp = 0;
    const bool bOk = Cooking->ExecuteAuthoritativeCook(Operator, RecipeId, FinalScore, QualityTier, NewXp, Reason, Station);
    if (bOk && ShadowModel && Operator == ShadowModel)
    {
        bServerDirty = true;
        ServerSaveTimer = FMath::Min(ServerSaveTimer, 5.f);
        bForceOwnerMirror = true;
        ShadowMirrorTimer = 3.f;
        TickShadowMirror(0.f);
        ForceNetUpdate();
    }
    ClientCookingResult(Sequence, bOk, QualityTier, NewXp, Reason);
}

void AColdSteelPlayerState::ServerUnlockCookingRecipe_Implementation(AActor* Station, FName RecipeId, uint32 Sequence)
{
    FString Reason;
    if (!HasAuthority()) return;
    if (!ValidateCookingStationProximity(this, Station, Reason))
    {
        ClientCookingResult(Sequence, false, 0, 0, Reason);
        return;
    }
    auto* GI = GetGameInstance();
    auto* Cooking = GI ? GI->GetSubsystem<UColdSteelCookingSystem>() : nullptr;
    UColdSteelStatusModel* Operator = GetShadowModel();
    if (!Operator && GetOwner() && GetWorld() && GetWorld()->GetFirstPlayerController() == GetOwner())
        Operator = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr;
    if (!Cooking || !Operator)
    {
        ClientCookingResult(Sequence, false, 0, 0, TEXT("服务端烹饪系统或档案未就绪"));
        return;
    }
    if (ShadowModel && Operator == ShadowModel && (!IsGuestInitialized() || SlotName.IsEmpty() || Operator->RuntimePawn() != GetPawn()))
    {
        ClientCookingResult(Sequence, false, 0, 0, TEXT("客机档案正在同步，请稍后再试"));
        return;
    }
    const bool bOk = Cooking->ExecuteAuthoritativeUnlock(Operator, RecipeId, Reason);
    if (bOk && ShadowModel && Operator == ShadowModel)
    {
        bServerDirty = true;
        ServerSaveTimer = FMath::Min(ServerSaveTimer, 5.f);
        bForceOwnerMirror = true;
        ShadowMirrorTimer = 3.f;
        TickShadowMirror(0.f);
        ForceNetUpdate();
    }
    ClientCookingResult(Sequence, bOk, 0, Cooking->ChefXpFor(Operator), Reason);
}

void AColdSteelPlayerState::ClientCookingResult_Implementation(uint32 Sequence, bool bSuccess, int32 QualityTier, int32 NewCookingXp, const FString& Message)
{
    if (auto* GI = GetGameInstance())
        if (auto* Cooking = GI->GetSubsystem<UColdSteelCookingSystem>())
            Cooking->HandleNetworkCookingResult(Sequence, bSuccess, QualityTier, NewCookingXp, Message);
}
