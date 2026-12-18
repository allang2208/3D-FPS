#pragma once
#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Tickable.h"
#include "ColdSteelPreviewScene.h"
#include "ColdSteelInventoryTypes.h"
#include "FPSPerformanceMetrics.h"
#include "Styling/SlateBrush.h"
#include "ColdSteelWeaponIcons.generated.h"

DECLARE_MULTICAST_DELEGATE_OneParam(FColdSteelWeaponIconReady, const FString&);
struct FFPSIconTaskState;
struct FColdSteelIconReadback;
struct FStreamableHandle;
/** Presentation-only studio. Never equips a player or changes a profile to render an item. */
UCLASS()
class FPSGAME_API UColdSteelWeaponIcons : public UGameInstanceSubsystem, public FTickableGameObject
{
    GENERATED_BODY()
public:
    virtual void Deinitialize() override;
    virtual void Tick(float DeltaTime) override;
    virtual bool IsTickable() const override {return !IsTemplate()&&(!Queue.IsEmpty()||Capture!=nullptr);}
    virtual TStatId GetStatId() const override {RETURN_QUICK_DECLARE_CYCLE_STAT(UColdSteelWeaponIcons,STATGROUP_Tickables);}
    virtual UWorld* GetTickableGameObjectWorld() const override {return GetWorld();}
    bool Supports(const FColdSteelItem& Item) const;
    FString Key(const FColdSteelItem& Item) const;
    static FString CatalogVariantIcon(const FString& Definition,const TMap<FString,FString>& Installed);
    static TMap<FString,FString> CatalogExportParts(const FColdSteelItem& Item);
    FString Request(const FColdSteelItem& Item,bool bJustModified=false);
    const FSlateBrush* Find(const FColdSteelItem& Item) const;
    const FSlateBrush* FindRecipe(const FString& Recipe) const;
    FColdSteelWeaponIconReady OnReady;
    int32 RenderCount() const {return Completed;}
    bool IsIdle() const {return Queue.IsEmpty();}
    FFPSIconTaskState GetPerformanceState() const;
#if WITH_EDITOR
    /** Author a base catalog PNG with the same assembly and materials as live inventory icons. */
    bool ExportCatalogIcon(const FString& Definition,const FString& Filename,const FString& BladePart=FString(),const TMap<FString,FString>* PartOverrides=nullptr);
#endif
private:
    struct FJob {FColdSteelItem Item;FString Key;double RequestedSeconds=0.0;double LastRequestedSeconds=0.0;int32 DeferredAttempts=0;double RetryAfterSeconds=0.0;bool bJustModified=false;};
    struct FEntry {FSlateBrush Brush;uint64 Use=0;};
    struct FPreparedBounds {FBox Icon{ForceInit};FBox Pickup{ForceInit};};
    TMap<FString,FPreparedBounds> PreparedBoundsCache;
    TArray<FJob> Queue;
    TSet<FString> Pending,Failed;
    TMap<FString,double> FailedRetryAfterSeconds;
    TMap<FString,FString> LastFittingByInstance;
#if WITH_EDITOR
    TMap<FString,FSoftObjectPath> WaitingForMaterialCompile;
    void MaterialCompiled(UMaterialInterface* Material);
#endif
    TArray<FFPSIconFailure> RecentFailures;
    FString FailureReason, FailureResource;
    FName FailureStage;
    static constexpr int32 MaxFailureDetails = 32;
    mutable TMap<FString,FEntry> Cache;
    mutable uint64 Serial=0;
    UPROPERTY(Transient) TMap<FString,TObjectPtr<class UTexture2D>> Textures;
    UPROPERTY(Transient) TObjectPtr<class AFPSGAMECharacter> Rig;
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> MeleeMesh;
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> BowMesh;
    // Production materials (ores, ingots, stone) render through their pickup mesh and
    // per-spec material instance, so the bag image is the object the player picks up.
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> MaterialMesh;
    UPROPERTY(Transient) TObjectPtr<class USceneCaptureComponent2D> Capture;
    UPROPERTY(Transient) TObjectPtr<class UTextureRenderTarget2D> Target;
    UPROPERTY(Transient) TArray<TObjectPtr<class UMeshComponent>> CaptureMeshes;
    UPROPERTY(Transient) TArray<TObjectPtr<class UMaterialInterface>> CaptureMaterials;
    UPROPERTY(Transient) TArray<TObjectPtr<class UTexture>> CaptureTextures;
    TUniquePtr<FColdSteelPreviewScene> Studio;
    TSharedPtr<FStreamableHandle> ResourceLoad;
    TArray<FSoftObjectPath> RequiredResources;
    int32 PrepareStep=0, AttachmentStep=0, BoundsSection=0;
    uint32 BoundsVertex=0;
    bool bBoundsStarted=false;
    FPreparedBounds WorkingBounds;
    FTransform BoundsIconPose, BoundsPickupPose;
    TArray<FMatrix44f> BoundsBoneMatrices;
    FString RigDefinition;
    // Capture canvas width in pixels, derived once per definition from the item's authored
    // inventory footprint at 320 px per grid row; the height stays 320.
    int32 IconCanvasWidth=768;
    // -2: render command pending; -1: ready; >=0: first unready material index.
    TSharedPtr<TAtomic<int32>,ESPMode::ThreadSafe> CaptureMaterialStatus;
    TSharedPtr<FColdSteelIconReadback,ESPMode::ThreadSafe> PendingReadback;
    FName WaitReason;
    FString WaitResource;
    FSoftObjectPath WaitBaseMaterial;
    double WaitStartSeconds=0.0;
    int32 ReadinessPolls=0,CaptureSubmissions=0;
    bool bBoundsCacheHit=false;
    float Warmup=0;
    double AttemptStartSeconds=0.0;
    double StageActiveSeconds=0.0;
    int32 LastPrepareStep=-1, LastAttachmentStep=-1;
    double StudioIdleSince=0.0;
    int32 Stage=0,Completed=0;
    bool bCatalogExport=false;
    int32 JobPriorityTier(const FJob& Job, bool bInventoryOpen, bool bWarehouseOpen) const;
    void PreemptCurrentJob(double Now);
    bool Prepare(const FColdSteelItem& Item);
    void BeginResourceLoad(const FColdSteelItem& Item);
    void ResetPreparation();
    void ReleaseIdleStudioResources();
    bool PrepareMelee(const FColdSteelItem& Item);
    bool PrepareBow(const FColdSteelItem& Item);
    static bool SupersampleBowIcon(const FColdSteelItem& Item) { return Item.Definition==TEXT("bow_frontier_compound"); }
    bool PrepareMaterial(const FColdSteelItem& Item);
    bool PrepareEquipment(const FColdSteelItem& Item);
    void BeginReadback(const FString& Key);
    void PollReadback();
    void CancelReadback();
    void ReadbackPerformanceState(FFPSIconTaskState& State) const;
    bool PublishReadback(const FString& Key, const TArray<FColor>& Pixels, int32 Width, int32 Height, int32 Visible);
    void DeferCurrentJob(double Now);
    void FinishJob(bool bSuccess);
    bool SubmitMaterialReadiness();
    void RequestCaptureTextureMips();
    bool IsCaptureTextureReady(class UTexture* Texture);
    void SetWaitState(FName Reason, const FString& Resource = FString());
};
