#include "WildlifeSubsystem.h"
#include "WildlifeAnimal.h"
#include "WildlifeLootRoll.h"
#include "../UI/ColdSteelPickup.h"
#include "../Multiplayer/ColdSteelSharedInventorySubsystem.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../WorldGeneration/TemperateHillsWorld.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "Kismet/GameplayStatics.h"

void UWildlifeSubsystem::BeginCorpse(ACharacter& Animal, const FWildlifeSpecies& Species)
{
    if (!Animal.HasAuthority()) return;
    Spawned.RemoveAllSwap([&Animal](const auto& Entry) { return Entry.Get() == &Animal; });
    if (Species.Id == TEXT("grizzly_bear") && Animal.ActorHasTag(TEXT("WildlifeSpawned")))
        GrizzlyDied(Animal);
    Animal.SetLifeSpan(FMath::Max(1.f, Species.CorpseSeconds));
    Animal.ForceNetUpdate();
}

void UWildlifeSubsystem::DropLoot(const ACharacter& Animal, const FWildlifeSpecies& Species, const FVector& Ground)
{
    if (!Animal.HasAuthority()) return;
    float Angle = FMath::FRandRange(0.f, 360.f);
    const float Radius = FMath::Max(40.f, Animal.GetSimpleCollisionRadius() + 35.f);
    if (Species.bOneWeightedDrop)
    {
        // Select once on authority. FlushLoot retries the same item, never the roll.
        if (const auto* Entry=WildlifeLootRoll::WeightedOne(Species))
            PendingLoot.Add({Entry->Item, FMath::RandRange(Entry->Min, Entry->Max), Ground, Radius, Angle, {}});
        else UE_LOG(LogTemp, Error, TEXT("Missing wildlife loot weights for %s"), *Species.Id);
        return;
    }
    for (const FWildlifeLootRow& Entry : Species.Loot)
    {
        if (FMath::FRand() >= Entry.Chance) continue;
        PendingLoot.Add({Entry.Item, FMath::RandRange(Entry.Min, Entry.Max), Ground, Radius, Angle, {}});
        Angle += 137.5f;
    }
    // Pool deaths in the same frame so a herd needs only one save.
}

void UWildlifeSubsystem::QueueMonsterDrop(const FString& ItemId, const FVector& Position, float Yaw, const FString& Map)
{
    if (GetWorld() && GetWorld()->GetNetMode()!=NM_Client && !Map.IsEmpty())
        PendingLoot.Add({ItemId,1,Position,0.f,Yaw,Map});
}

bool UWildlifeSubsystem::FlushPendingLoot(UWorld* World)
{
    auto* Wildlife = World ? World->GetSubsystem<UWildlifeSubsystem>() : nullptr;
    return !Wildlife || Wildlife->FlushLoot();
}

bool UWildlifeSubsystem::FlushLoot()
{
    UWorld* World = GetWorld();
    if (PendingLoot.IsEmpty()) return true;
    if (!World || World->GetNetMode() == NM_Client) return false;
    NextLootAttempt = World->GetTimeSeconds() + 1.;
    const auto* Terrain = FindHills();
    auto* Model = World->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!Model) return false;

    const bool bPrivateWorld = World->GetNetMode() == NM_Standalone;
    const FString Map = UGameplayStatics::GetCurrentLevelName(World, true);
    TArray<FColdSteelItem> Drops;
    const bool TerrainReady=Terrain && Terrain->bSurfaceReady && Terrain->WorldId.IsValid();
    int32 MonsterPickups=0;
    for (const FWildlifeGroundLoot& Roll : PendingLoot)
    {
        if (Roll.MonsterMap.IsEmpty() && !TerrainReady) continue;
        if (!Model->ItemDefinitions().Contains(Roll.Definition))
        {
            UE_LOG(LogTemp, Warning, TEXT("Wildlife loot definition missing: %s"), *Roll.Definition);
            return false;
        }
        if (!Roll.MonsterMap.IsEmpty())
        {
            auto Item=Model->CreateItem(Roll.Definition,1);
            Item.Place=2;
            Item.Cell=Item.BackpackCell=-1;
            Item.Container.Reset();
            Item.HarvestWorldId.Invalidate();
            Item.Map=Roll.MonsterMap;
            Item.Position=Roll.Origin;
            Item.WorldRotation=FRotator(0,Roll.Angle,0);
            Drops.Add(MoveTemp(Item));
            ++MonsterPickups;
            continue;
        }
        int32 Remaining = Roll.Count;
        float Radius = Roll.Radius;
        const FVector Direction = FRotator(0, Roll.Angle, 0).Vector();
        while (Remaining > 0)
        {
            auto Item = Model->CreateItem(Roll.Definition);
            Item.Count = FMath::Min<int64>(Remaining, FMath::Max<int64>(1, Item.StackMax));
            Remaining -= int32(Item.Count);
            const FVector At = Roll.Origin + Direction * Radius;
            FVector Feet(At.X, At.Y, Terrain->Height(At.X, At.Y));
            // Account for a rock, raised floor, or other walkable support near the corpse.
            FHitResult Hit;
            const FVector Top(At.X, At.Y, Roll.Origin.Z + 65.);
            if (World->LineTraceSingleByObjectType(Hit, Top, Feet - FVector(0,0,90),
                FCollisionObjectQueryParams(ECC_WorldStatic)) && Hit.ImpactNormal.Z >= .50f)
                Feet = Hit.ImpactPoint;
            Item.Place = 2;
            Item.Cell = -1;
            Item.Map = Map;
            Item.Position = Feet + FVector(0,0,28);
            Item.WorldRotation = FRotator(0, Roll.Angle + (Radius - Roll.Radius), 0);
            if (bPrivateWorld) Item.HarvestWorldId = Terrain->WorldId;
            Drops.Add(MoveTemp(Item));
            Radius += 26.f;
        }
    }
    if (!Drops.IsEmpty())
    {
        if (bPrivateWorld)
        {
            Model->SyncRuntime();
            auto Profile = Model->Snapshot();
            Profile.Items.Append(Drops);
            if (!Model->CommitState(MoveTemp(Profile))) return false;
            // Normal monster loot must appear immediately after persistence.
            // Harvest drops are independently streamed by ProductionHarvestSubsystem.
            if (MonsterPickups>0 && !World->bIsTearingDown)
            {
                FActorSpawnParameters Params;
                Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
                for(const auto& Item:Drops)
                {
                    if(Item.HarvestWorldId.IsValid())continue;
                    if(auto* Pickup=World->SpawnActor<AColdSteelPickup>(Item.Position,Item.WorldRotation,Params))
                        Pickup->InitializeItem(Item);
                    else UE_LOG(LogTemp,Warning,TEXT("Persisted monster pickup awaiting refresh: %s"),*Item.InstanceId);
                }
            }
        }
        else
        {
            auto* Shared = World->GetSubsystem<UColdSteelSharedInventorySubsystem>();
            if (!Shared || !Shared->AddWorldDrops(Drops)) return false;
        }
    }
    if (TerrainReady) PendingLoot.Reset();
    else PendingLoot.RemoveAll([](const FWildlifeGroundLoot& Roll){return !Roll.MonsterMap.IsEmpty();});
    return PendingLoot.IsEmpty();
}
