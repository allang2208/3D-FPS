#include "TailoringQuality.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelItemReadCache.h"
#include "Serialization/JsonSerializer.h"

namespace ColdSteelTailoringQuality
{
namespace
{
constexpr const TCHAR* Field = TEXT("_tailoringQuality");

bool IsBackpack(const FJsonObject& Data)
{
    FString Slot;
    return Data.TryGetStringField(TEXT("equipSlot"),Slot)&&Slot==TEXT("backpack");
}

void WriteJson(FColdSteelItem& Item, const TSharedPtr<FJsonObject>& Data)
{
    Item.Data.Reset();
    FJsonSerializer::Serialize(
        Data.ToSharedRef(),
        TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Item.Data));
}
} // namespace

double SkillBonus(double Score)
{
    if (!FMath::IsFinite(Score) || Score <= 0.0) return 0.0;
    const double T = FMath::Clamp(Score, 0.0, 100.0) / 100.0;
    // Convex reward curve: rewards genuinely precise master cuts (95+ -> +13.9%..+15.0%)
    return FMath::Pow(T, 1.45) * MaxSkillBonus;
}

double ComputeMultiplier(double MaterialBonus, double Score)
{
    const double Mat = FMath::IsFinite(MaterialBonus) ? FMath::Clamp(MaterialBonus, 0.0, MaxMaterialBonus) : 0.0;
    return 1.0 + Mat + SkillBonus(Score);
}

FString Label(double Score)
{
    if (Score >= 95.0) return TEXT("大师裁制");
    if (Score >= 85.0) return TEXT("精良剪裁");
    if (Score >= 70.0) return TEXT("工整成衣");
    return TEXT("合格裁片");
}

bool Read(const FColdSteelItem& Item, FRecord& OutRecord)
{
    OutRecord = FRecord();
    if (!Item.Data.Contains(Field)) return false;
    const auto Data = ColdSteelItemData::Read(Item.Data);
    const TSharedPtr<FJsonObject>* Q = nullptr;
    if (!Data || !Data->TryGetObjectField(Field, Q) || !Q || !*Q) return false;

    double StoredVer = 0.0;
    double Score = 0.0;
    if (!(*Q)->TryGetNumberField(TEXT("version"), StoredVer) || StoredVer < 1.0) return false;
    if (!(*Q)->TryGetNumberField(TEXT("score"), Score) || !FMath::IsFinite(Score)) return false;

    double MatBonus = 0.0;
    (*Q)->TryGetNumberField(TEXT("materialBonus"), MatBonus);
    double Prec = 0.0;
    (*Q)->TryGetNumberField(TEXT("precision"), Prec);
    double Cov = 0.0;
    (*Q)->TryGetNumberField(TEXT("coverage"), Cov);
    double Lining = 0.0;
    (*Q)->TryGetNumberField(TEXT("liningDefense"), Lining);

    OutRecord.Version = int32(StoredVer);
    OutRecord.Score = FMath::Clamp(Score, 0.0, 100.0);
    OutRecord.Precision = FMath::Clamp(Prec, 0.0, 1.0);
    OutRecord.Coverage = FMath::Clamp(Cov, 0.0, 1.0);
    const bool bRatedOnly=IsBackpack(*Data);
    OutRecord.MaterialBonus = !bRatedOnly && FMath::IsFinite(MatBonus) ? FMath::Clamp(MatBonus, 0.0, MaxMaterialBonus) : 0.0;
    OutRecord.SkillBonus = bRatedOnly ? 0. : SkillBonus(OutRecord.Score);
    OutRecord.Multiplier = bRatedOnly ? 1. : ComputeMultiplier(OutRecord.MaterialBonus, OutRecord.Score);
    OutRecord.LiningDefense = 0;
    (*Q)->TryGetStringField(TEXT("fabric"), OutRecord.FabricId);
    (*Q)->TryGetStringField(TEXT("fabricName"), OutRecord.FabricName);
    (*Q)->TryGetStringField(TEXT("metal"),OutRecord.MetalId);
    (*Q)->TryGetStringField(TEXT("leather"),OutRecord.LeatherId);
    if (!(*Q)->TryGetStringField(TEXT("label"), OutRecord.Label) || OutRecord.Label.IsEmpty())
    {
        OutRecord.Label = Label(OutRecord.Score);
    }
    return true;
}

double Multiplier(const FColdSteelItem& Item)
{
    FRecord Rec;
    return Read(Item, Rec) ? Rec.Multiplier : 1.0;
}

double BonusLiningDefense(const FColdSteelItem& Item)
{
    // Tailoring quality exclusively scales equipment defense / enhancement-varying stats; backpacks never gain extra armor.
    (void)Item;
    return 0.0;
}

bool Apply(FColdSteelItem& Item, double Score, double Precision, double Coverage,
           double MaterialBonus, FName FabricId, const FString& FabricName, int32 LiningDefense,FName Metal,FName Leather)
{
    if (!FMath::IsFinite(Score) || !FMath::IsFinite(MaterialBonus)) return false;
    TSharedPtr<FJsonObject> Data;
    if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data), Data) || !Data) return false;

    const double ClampedScore = FMath::RoundToDouble(FMath::Clamp(Score, 0.0, 100.0)*10.)/10.;
    const bool bRatedOnly=IsBackpack(*Data);
    const double ClampedMat = bRatedOnly ? 0. : FMath::Clamp(MaterialBonus, 0.0, MaxMaterialBonus);
    const double Sk = bRatedOnly ? 0. : SkillBonus(ClampedScore);
    const double Mul = 1.0 + ClampedMat + Sk;

    auto Q = MakeShared<FJsonObject>();
    Q->SetNumberField(TEXT("version"), Version);
    Q->SetNumberField(TEXT("score"), ClampedScore);
    Q->SetNumberField(TEXT("precision"), FMath::Clamp(Precision, 0.0, 1.0));
    Q->SetNumberField(TEXT("coverage"), FMath::Clamp(Coverage, 0.0, 1.0));
    Q->SetNumberField(TEXT("materialBonus"), ClampedMat);
    Q->SetNumberField(TEXT("skillBonus"), Sk);
    Q->SetNumberField(TEXT("multiplier"), Mul);
    Q->SetStringField(TEXT("fabric"), FabricId.ToString());
    Q->SetStringField(TEXT("fabricName"), FabricName);
    if(!Metal.IsNone())Q->SetStringField(TEXT("metal"),Metal.ToString());
    if(!Leather.IsNone())Q->SetStringField(TEXT("leather"),Leather.ToString());
    Q->SetStringField(TEXT("label"), Label(ClampedScore));
    (void)LiningDefense;

    Data->SetObjectField(Field, Q);
    WriteJson(Item, Data);
    return true;
}

void PreserveAuthoritative(TArray<FColdSteelItem>& Incoming, const TArray<FColdSteelItem>& Authority)
{
    TMap<FString, const FColdSteelItem*> ById;
    ById.Reserve(Authority.Num());
    for (const auto& Item : Authority) ById.Add(Item.InstanceId, &Item);

    for (auto& Item : Incoming)
    {
        const auto* Found = ById.Find(Item.InstanceId);
        if (!Found) continue;
        const auto& Known = **Found;
        if (!Known.Data.Contains(Field) && !Item.Data.Contains(Field)) continue;

        const auto Before = ColdSteelItemData::Read(Known.Data);
        const auto After = ColdSteelItemData::Read(Item.Data);
        if (!Before || !After) continue;

        const auto Trusted = Before->TryGetField(Field);
        const auto Uploaded = After->TryGetField(Field);
        if ((!Trusted && !Uploaded) || (Trusted && Uploaded && FJsonValue::CompareEqual(*Trusted, *Uploaded))) continue;

        TSharedPtr<FJsonObject> Editable;
        if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data), Editable) || !Editable) continue;
        if (Trusted) Editable->SetField(Field, Trusted);
        else Editable->RemoveField(Field);
        WriteJson(Item, Editable);
    }
}
} // namespace ColdSteelTailoringQuality
