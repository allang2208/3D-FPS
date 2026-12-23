#include "BowPartComponent.h"
#include "BowFlexMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"

namespace
{
    /** 视模通用口径：不碰撞、不投影、只本人可见。 */
    void ConfigureViewmodelPiece(UStaticMeshComponent* Piece, UStaticMesh* Mesh)
    {
        Piece->SetStaticMesh(Mesh);
        Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Piece->SetCanEverAffectNavigation(false);
        Piece->SetCastShadow(false);
        Piece->SetOnlyOwnerSee(true);
        Piece->SetVisibleInRayTracing(false);
        Piece->SetAffectDynamicIndirectLighting(false);
        Piece->SetAffectDistanceFieldLighting(false);
        Piece->bReceivesDecals = false;
        Piece->SetVisibility(false);
    }

    /**
     * 细杆摆放：占位圆柱（轴向 +Z、长 100、半径 50）按半径与长度拉伸；
     * 正式网格按自身包围盒取轴与长度，粗细保持作者尺寸，
     * 否则 76 cm 的箭会被压成拉距的一半。
     */
    void PlaceRod(UStaticMeshComponent* Rod, UStaticMesh* Placeholder, const FVector& From, const FVector& To, float RadiusCM)
    {
        const FVector Delta = To - From;
        const float Length = Delta.Size();
        if (Length <= KINDA_SMALL_NUMBER)
        {
            Rod->SetVisibility(false);
            return;
        }
        UStaticMesh* Mesh = Rod->GetStaticMesh();
        const bool bPlaceholder = !Mesh || Mesh == Placeholder;
        const bool bAlongX = !bPlaceholder && Mesh->GetBounds().BoxExtent.X > Mesh->GetBounds().BoxExtent.Z;
        const FVector Axis = bAlongX ? FVector::XAxisVector : FVector::ZAxisVector;
        const float Authored = bPlaceholder ? 100.f
            : (bAlongX ? Mesh->GetBounds().BoxExtent.X : Mesh->GetBounds().BoxExtent.Z) * 2.f;
        const float Thickness = bPlaceholder ? FMath::Max(.01f, RadiusCM) / 50.f : 1.f;
        const float LongScale = Authored > KINDA_SMALL_NUMBER ? Length / Authored : Length / 100.f;
        const FVector Scale = bAlongX ? FVector(LongScale, Thickness, Thickness)
                                     : FVector(Thickness, Thickness, LongScale);
        const FQuat Rotation = FQuat::FindBetweenNormals(Axis, Delta.GetSafeNormal());
        // Preserve the authored shaft axis: asymmetric fletching must not shift
        // the nock away from the string merely because its bounds are off-centre.
        const FVector Centre = Mesh ? Axis * FVector::DotProduct(Mesh->GetBounds().Origin, Axis) : FVector::ZeroVector;
        const FVector Location = (From + To) * .5f - Rotation.RotateVector(Centre * Scale);
        Rod->SetRelativeTransform(FTransform(Rotation, Location, Scale));
        Rod->SetVisibility(true);
    }
}

void UBowPartComponent::InitializeAsPart(AActor* Owner, const FName& InSlot, USceneComponent* Parent)
{
    if (!Owner)
    {
        UE_LOG(LogTemp, Warning, TEXT("弓部件 %s 初始化时缺 Owner"), *InSlot.ToString());
        return;
    }
    SlotName = InSlot;
    Owner->AddInstanceComponent(this);
    if (Parent) SetupAttachment(Parent);
    RodMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
    // 先注册挂点，再建实体子件：子件挂在已注册的父件上才拿得到正确的世界变换。
    RegisterComponent();
    if (!Visual)
    {
        Visual = NewObject<UStaticMeshComponent>(Owner, MakeUniqueObjectName(Owner,
            UStaticMeshComponent::StaticClass(), *FString::Printf(TEXT("%sMesh"), *InSlot.ToString())));
        Owner->AddInstanceComponent(Visual);
        Visual->SetupAttachment(this);
        Visual->RegisterComponent();
    }
    ConfigureViewmodelPiece(Visual, RodMesh);
    SetPartVisible(false);
}

void UBowPartComponent::SetMesh(UStaticMesh* Mesh)
{
    RestoreBeamFilament();
    if(FlexVisual){FlexVisual->SetVisibility(false);FlexVisual->SetFlexMesh(nullptr);}
    PartMesh = Mesh;
    if (Visual)
    {
        Visual->EmptyOverrideMaterials();
        Visual->SetStaticMesh(Mesh);
        Visual->SetVisibility(bPartVisible && Mesh && Rods.IsEmpty());
    }
    for (const auto& Rod : Rods) if (Rod) Rod->EmptyOverrideMaterials();
}

void UBowPartComponent::RestoreBeamFilament()
{
    if (BeamFilamentSlot == INDEX_NONE) return;
    for (int32 LOD = 0; LOD < FlexVisual->GetNumLODs(); ++LOD)
        FlexVisual->ShowMaterialSection(BeamFilamentSlot, INDEX_NONE, true, LOD);
    for (const auto& Rod : Rods)
        if (Rod)
        {
            Rod->EmptyOverrideMaterials();
            Rod->SetCustomPrimitiveDataFloat(0, 0.f);
            Rod->SetVisibility(false);
        }
    BeamFilamentSlot = INDEX_NONE;
}

void UBowPartComponent::SetSkeletalMesh(USkeletalMesh* Mesh, bool bFitBeamToCams)
{
    RestoreBeamFilament();
    StringCharges=INDEX_NONE;
    for(const auto& Rod:Rods)if(Rod)Rod->SetVisibility(false);
    PartMesh=nullptr;if(Visual){Visual->SetStaticMesh(nullptr);Visual->SetVisibility(false);}
    if(!FlexVisual&&Mesh)
    {
        FlexVisual=NewObject<UBowFlexMeshComponent>(GetOwner());GetOwner()->AddInstanceComponent(FlexVisual);
        FlexVisual->SetupAttachment(this);FlexVisual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        FlexVisual->SetCanEverAffectNavigation(false);FlexVisual->SetCastShadow(false);FlexVisual->SetOnlyOwnerSee(true);
        FlexVisual->SetVisibleInRayTracing(false);FlexVisual->SetAffectDynamicIndirectLighting(false);
        FlexVisual->SetAffectDistanceFieldLighting(false);FlexVisual->bReceivesDecals=false;
        FlexVisual->RegisterComponent();
    }
    if(FlexVisual){FlexVisual->EmptyOverrideMaterials();FlexVisual->SetFlexMesh(Mesh);FlexVisual->SetVisibility(bPartVisible&&Mesh);}
    if (bFitBeamToCams && Mesh && RodMesh && Rods.Num() >= 2 && Rods[0] && Rods[1])
    {
        static const FName FilamentName(TEXT("M_Highland_BeamString_Light"));
        const int32 Slot = FlexVisual->GetMaterialIndex(FilamentName);
        if (Slot != INDEX_NONE)
            if (UMaterialInterface* Light = FlexVisual->GetMaterial(Slot))
            {
                BeamFilamentSlot = Slot;
                for (int32 LOD = 0; LOD < FlexVisual->GetNumLODs(); ++LOD)
                    FlexVisual->ShowMaterialSection(Slot, INDEX_NONE, false, LOD);
                for (int32 I = 0; I < 2; ++I)
                {
                    Rods[I]->SetStaticMesh(RodMesh);
                    Rods[I]->SetMaterial(0, Light);
                }
            }
    }
}
bool UBowPartComponent::HasMesh() const{return PartMesh||(FlexVisual&&FlexVisual->GetSkinnedAsset());}
void UBowPartComponent::ApplyStringLoad(const FVector& NockCM,const FVector& BraceCM,float Distribution,float RingDegrees,const FVector* FullDrawOverrideCM)
{if(FlexVisual)FlexVisual->ApplyStringLoad(NockCM,BraceCM,Distribution,RingDegrees,FullDrawOverrideCM);}
bool UBowPartComponent::FlexTips(FVector& Upper,FVector& Lower) const{return FlexVisual&&FlexVisual->Tips(Upper,Lower);}
bool UBowPartComponent::PoseString(const FVector& Upper,const FVector& Nock,const FVector& Lower,int32 Charges)
{
    if (!FlexVisual) return false;
    if (BeamFilamentSlot != INDEX_NONE)
    {
        const FVector TopAxis = (Upper - Nock).GetSafeNormal();
        const FVector BottomAxis = (Nock - Lower).GetSafeNormal();
        const FVector ServingAxis = (TopAxis + BottomAxis).GetSafeNormal(UE_DOUBLE_SMALL_NUMBER, FVector::UpVector);
        const FVector Axes[] = {TopAxis, ServingAxis, BottomAxis};
        if (!FlexVisual->PoseString(Upper, Nock, Lower, Axes)) return false;
        // Match the inset ends of the authored beam and the asymmetric centre serving (cm).
        constexpr double FerruleInset = 1.15, ServingTop = 1.93, ServingBottom = 3.93;
        constexpr float FilamentRadius = .076f;
        StretchRod(0, Upper - TopAxis * FerruleInset, Nock + ServingAxis * ServingTop, FilamentRadius);
        StretchRod(1, Lower + BottomAxis * FerruleInset, Nock - ServingAxis * ServingBottom, FilamentRadius);
        if (Charges != StringCharges)
            for (int32 I = 0; I < 2; ++I) Rods[I]->SetCustomPrimitiveDataFloat(0, float(Charges));
    }
    else
    {
        if (!FlexVisual->PoseString(Upper, Nock, Lower)) return false;
        for (const auto& Rod : Rods) if (Rod && Rod->IsVisible()) Rod->SetVisibility(false);
    }
    if (Charges != StringCharges)
    {
        StringCharges = Charges;
        FlexVisual->SetCustomPrimitiveDataFloat(0, float(Charges));
    }
    return true;
}

int32 UBowPartComponent::AddRod(const TCHAR* Label)
{
    AActor* Owner = GetOwner();
    if (!Owner) return INDEX_NONE;
    auto* Rod = NewObject<UStaticMeshComponent>(Owner,
        MakeUniqueObjectName(Owner, UStaticMeshComponent::StaticClass(), Label));
    Owner->AddInstanceComponent(Rod);
    Rod->SetupAttachment(this);
    ConfigureViewmodelPiece(Rod, RodMesh);
    Rod->RegisterComponent();
    if (Visual) Visual->SetVisibility(false);
    return Rods.Add(Rod);
}

void UBowPartComponent::StretchRod(int32 Index, const FVector& From, const FVector& To, float RadiusCM)
{
    auto* Rod = Rods.IsValidIndex(Index) ? Rods[Index].Get() : nullptr;
    if (!Rod) return;
    if (!bPartVisible)
    {
        Rod->SetVisibility(false);
        return;
    }
    // 一个槽只有一个网格来源：细杆用本部件的网格，没给就退回占位圆柱。
    UStaticMesh* Wanted = PartMesh ? PartMesh.Get() : RodMesh.Get();
    if (Rod->GetStaticMesh() != Wanted) Rod->SetStaticMesh(Wanted);
    PlaceRod(Rod, RodMesh, From, To, RadiusCM);
}

void UBowPartComponent::SetPartVisible(bool bInVisible)
{
    bPartVisible = bInVisible;
    // 子件跟着父挂点走：这里只切部件本身，细杆的可见性由 StretchRod 自己按长度判定。
    SetVisibility(bInVisible);
    if (Visual) Visual->SetVisibility(bInVisible && PartMesh && Rods.IsEmpty());
    if(FlexVisual)FlexVisual->SetVisibility(bInVisible&&FlexVisual->GetSkinnedAsset());
    if (!bInVisible) for (const auto& Rod : Rods) if (Rod) Rod->SetVisibility(false);
}

void UBowPartComponent::SetMount(const FVector& Location, const FRotator& Rotation, float Scale)
{
    SetRelativeLocation(Location);
    SetRelativeRotation(Rotation.Clamp());
    SetRelativeScale3D(FVector(Scale));
}

int32 UBowPartComponent::FindMaterialSlot(const FString& InSlotName) const
{
    UStaticMesh* Mesh = GetMesh();
    if (InSlotName.IsEmpty()) return 0;
    if(FlexVisual&&FlexVisual->GetSkinnedAsset())return InSlotName.IsNumeric()?FCString::Atoi(*InSlotName):FlexVisual->GetMaterialIndex(FName(*InSlotName));
    if (!Mesh) return INDEX_NONE;
    if (InSlotName.IsNumeric()) return FCString::Atoi(*InSlotName);
    return Mesh->GetMaterialIndex(FName(*InSlotName));
}

bool UBowPartComponent::SetMaterialOverride(const FString& InSlotName, UMaterialInterface* Material)
{
    if (!Visual || !Material) return false;
    const int32 Index = FindMaterialSlot(InSlotName);
    if (Index == INDEX_NONE) return false;
    Visual->SetMaterial(Index, Material);
    if(FlexVisual)FlexVisual->SetMaterial(Index,Material);
    for (const auto& Rod : Rods) if (Rod) Rod->SetMaterial(Index, Material);
    return true;
}
