#include "ColdSteelSkillTree.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace ColdSteelSkillTree
{
namespace
{
    TArray<FRequirement> ParseRequirements(const TSharedPtr<FJsonObject>& Owner)
    {
        TArray<FRequirement> Out;
        const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
        if(!Owner->TryGetArrayField(TEXT("requires"), List)) return Out;
        for(const auto& Value : *List)
        {
            const auto Object = Value->AsObject(); if(!Object) continue;
            FRequirement R; double Number = 0; FString Text;
            if(Object->TryGetStringField(TEXT("skill"), Text)) { R.Kind = EReqKind::Skill; R.Skills.Add(*Text); }
            else if(const TArray<TSharedPtr<FJsonValue>>* Any = nullptr; Object->TryGetArrayField(TEXT("anyOf"), Any))
            { R.Kind = EReqKind::AnyOf; for(const auto& Id : *Any) R.Skills.Add(*Id->AsString()); }
            else if(Object->TryGetNumberField(TEXT("characterLevel"), Number)) { R.Kind = EReqKind::CharacterLevel; R.Level = FMath::Max(1, int32(Number)); Out.Add(R); continue; }
            else if(Object->TryGetNumberField(TEXT("pointsInvested"), Number)) { R.Kind = EReqKind::PointsInvested; R.Level = FMath::Max(0, int32(Number)); Out.Add(R); continue; }
            else continue;
            if(Object->TryGetNumberField(TEXT("level"), Number)) R.Level = FMath::Max(1, int32(Number));
            Object->TryGetBoolField(TEXT("crossBranch"), R.bCrossBranch);
            if(R.Skills.Num()) Out.Add(MoveTemp(R));
        }
        return Out;
    }
    FTree Load()
    {
        FTree T; FString Json; TSharedPtr<FJsonObject> Root;
        if(!FFileHelper::LoadFileToString(Json, *(FPaths::ProjectContentDir() / TEXT("ColdSteelData/skill-tree.json"))) ||
           !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Root) || !Root) return T;
        const TArray<TSharedPtr<FJsonValue>>* Array = nullptr;
        if(Root->TryGetArrayField(TEXT("columns"), Array)) for(const auto& V : *Array) T.Columns.Add(V->AsString());
        if(Root->TryGetArrayField(TEXT("groups"), Array)) for(const auto& V : *Array)
        {
            const auto O = V->AsObject(); if(!O) continue;
            FGroup G; G.Id = *O->GetStringField(TEXT("id")); G.Name = O->GetStringField(TEXT("name"));
            const TArray<TSharedPtr<FJsonValue>>* B = nullptr;
            if(O->TryGetArrayField(TEXT("branches"), B)) for(const auto& Id : *B) G.Branches.Add(*Id->AsString());
            T.Groups.Add(MoveTemp(G));
        }
        const TSharedPtr<FJsonObject>* Object = nullptr;
        if(Root->TryGetObjectField(TEXT("branches"), Object))
            for(const auto& Pair : (*Object)->Values)
            {
                const auto O = Pair.Value->AsObject(); if(!O) continue;
                FBranch B; B.Id = *Pair.Key; B.Name = O->GetStringField(TEXT("name"));
                O->TryGetStringField(TEXT("note"), B.Note); double Lanes = 1; O->TryGetNumberField(TEXT("lanes"), Lanes); B.Lanes = FMath::Clamp(int32(Lanes), 1, 8);
                T.Branches.Add(MoveTemp(B));
            }
        if(Root->TryGetObjectField(TEXT("skills"), Object))
            for(const auto& Pair : (*Object)->Values)
            {
                const auto O = Pair.Value->AsObject(); if(!O) continue;
                FNode N; N.Id = *Pair.Key; N.Branch = *O->GetStringField(TEXT("branch"));
                double V = 0; O->TryGetNumberField(TEXT("lane"), V); N.Lane = FMath::Clamp(int32(V), 0, 8);
                V = 0; O->TryGetNumberField(TEXT("column"), V); N.Column = FMath::Clamp(int32(V), 0, 3);
                N.Tier = (N.Branch == TEXT("general") || N.Branch == TEXT("life")) ? 0 : N.Column + 1;
                O->TryGetStringField(TEXT("kind"), N.Kind); O->TryGetBoolField(TEXT("active"), N.bActive);
                N.Requires = ParseRequirements(O);
                T.Nodes.Add(MoveTemp(N));
            }
        if(Root->TryGetObjectField(TEXT("specializations"), Object))
            for(const auto& Pair : (*Object)->Values)
            {
                const auto O = Pair.Value->AsObject(); if(!O) continue;
                FSpec S; S.Skill = *Pair.Key; O->TryGetStringField(TEXT("title"), S.Title);
                if(O->TryGetArrayField(TEXT("columns"), Array)) for(const auto& V : *Array) S.Columns.Add(V->AsString());
                if(O->TryGetArrayField(TEXT("rows"), Array)) for(const auto& V : *Array)
                { const auto R = V->AsObject(); if(!R) continue; FSpecRow Row; Row.Id = *R->GetStringField(TEXT("id")); Row.Name = R->GetStringField(TEXT("name")); R->TryGetStringField(TEXT("note"), Row.Note); S.Rows.Add(MoveTemp(Row)); }
                const TSharedPtr<FJsonObject>* Inherit = nullptr;
                if(O->TryGetObjectField(TEXT("inherit"), Inherit))
                {
                    S.InheritFrom = *(*Inherit)->GetStringField(TEXT("from")); double Scale = 0; (*Inherit)->TryGetNumberField(TEXT("scale"), Scale); S.InheritScale = FMath::Clamp(float(Scale), 0.f, 1.f);
                    const TArray<TSharedPtr<FJsonValue>>* Ids = nullptr; if((*Inherit)->TryGetArrayField(TEXT("nodes"), Ids)) for(const auto& Id : *Ids) S.InheritNodes.Add(*Id->AsString());
                }
                if(O->TryGetArrayField(TEXT("nodes"), Array)) for(const auto& V : *Array)
                {
                    const auto N = V->AsObject(); if(!N) continue;
                    FSpecNode Node; Node.Id = *N->GetStringField(TEXT("id")); Node.Row = *N->GetStringField(TEXT("row"));
                    FString Exclusive; if(N->TryGetStringField(TEXT("exclusiveGroup"), Exclusive) && !Exclusive.IsEmpty()) Node.ExclusiveGroup = *Exclusive;
                    double D = 0; N->TryGetNumberField(TEXT("column"), D); Node.Column = FMath::Clamp(int32(D), 0, 3);
                    D = 1; N->TryGetNumberField(TEXT("maxRank"), D); Node.MaxRank = FMath::Clamp(int32(D), 1, 20);
                    D = 1; N->TryGetNumberField(TEXT("cost"), D); Node.Cost = FMath::Clamp(int32(D), 1, 20);
                    N->TryGetStringField(TEXT("name"), Node.Name); N->TryGetStringField(TEXT("glyph"), Node.Glyph);
                    N->TryGetStringField(TEXT("icon"), Node.Icon);
                    N->TryGetStringField(TEXT("tone"), Node.Tone); N->TryGetStringField(TEXT("text"), Node.Text);
                    Node.Requires = ParseRequirements(N);
                    const TSharedPtr<FJsonObject>* Effect = nullptr;
                    if(N->TryGetObjectField(TEXT("effect"), Effect))
                    {
                        (*Effect)->TryGetStringField(TEXT("stat"), Node.Stat);
                        double Per = 0; (*Effect)->TryGetNumberField(TEXT("perRank"), Per); Node.PerRank = FMath::IsFinite(Per) ? float(Per) : 0.f;
                        (*Effect)->TryGetBoolField(TEXT("implemented"), Node.bImplemented);
                        for(const auto& Field : (*Effect)->Values) if(Field.Value.IsValid() && Field.Value->Type == EJson::Number) Node.Params.Add(*Field.Key, float(Field.Value->AsNumber()));
                    }
                    S.Nodes.Add(MoveTemp(Node));
                }
                const FName Key = S.Skill; T.Specs.Add(Key, MoveTemp(S));
            }
        T.bLoaded = T.Nodes.Num() > 0;
        return T;
    }
    bool IsFreshProfile(const FColdSteelProfile& P)
    {
        if(P.Level > 1 || P.Experience > 0 || P.Kills > 0) return false;
        for(const auto& Pair : P.Skills) if(Pair.Value.Level > 1 || Pair.Value.Experience > 0) return false;
        return true;
    }
}

int32 FSpec::TotalCost() const
{
    int32 Sum = 0;
    TMap<FName, int32> GroupMax;
    for(const auto& N : Nodes)
    {
        const int32 NodeCost = N.MaxRank * N.Cost;
        if(N.ExclusiveGroup.IsNone()) Sum += NodeCost;
        else
        {
            int32& Best = GroupMax.FindOrAdd(N.ExclusiveGroup);
            Best = FMath::Max(Best, NodeCost);
        }
    }
    for(const auto& Pair : GroupMax) Sum += Pair.Value;
    return Sum;
}
const FSpecNode* FSpec::Find(FName Node) const { return Nodes.FindByPredicate([Node](const FSpecNode& N) { return N.Id == Node; }); }
const FNode* FTree::Find(FName Id) const { return Nodes.FindByPredicate([Id](const FNode& N) { return N.Id == Id; }); }
const FBranch* FTree::FindBranch(FName Id) const { return Branches.FindByPredicate([Id](const FBranch& B) { return B.Id == Id; }); }

const FTree& Get() { static const FTree Tree = Load(); return Tree; }
bool InTree(FName Skill) { return Get().Find(Skill) != nullptr; }
bool IsLifeSkill(FName Skill)
{
    const FNode* N = Get().Find(Skill);
    return N && N->Kind == TEXT("life");
}

bool IsLearned(const FColdSteelProfile& P, FName Skill)
{
    if(!InTree(Skill)) return true;
    // Before the one-time migration runs (e.g. a profile still being loaded) nothing is revoked.
    return P.SkillTreeVersion < 1 || P.LearnedSkills.Contains(Skill);
}
int32 SkillLevel(const FColdSteelProfile& P, FName Skill)
{
    if(!IsLearned(P, Skill)) return 0;
    const auto* Progress = P.Skills.Find(Skill); return Progress ? Progress->Level : 0;
}
bool RequirementMet(const FColdSteelProfile& P, const FRequirement& R)
{
    switch(R.Kind)
    {
    case EReqKind::CharacterLevel: return P.Level >= R.Level;
    case EReqKind::Skill: return R.Skills.Num() && SkillLevel(P, R.Skills[0]) >= R.Level;
    case EReqKind::AnyOf: for(FName Id : R.Skills) if(SkillLevel(P, Id) >= R.Level) return true; return false;
    default: return false;
    }
}
FString RequirementText(const FRequirement& R)
{
    auto Name = [](FName Id) { return Id.ToString(); };
    switch(R.Kind)
    {
    case EReqKind::CharacterLevel: return FString::Printf(TEXT("角色等级 %d"), R.Level);
    case EReqKind::PointsInvested: return FString::Printf(TEXT("已投入 %d 点"), R.Level);
    case EReqKind::AnyOf: { FString S; for(FName Id : R.Skills) S += (S.IsEmpty() ? TEXT("") : TEXT(" / ")) + Name(Id); return FString::Printf(TEXT("%s 任一 Lv%d"), *S, R.Level); }
    default: return FString::Printf(TEXT("%s Lv%d"), R.Skills.Num() ? *Name(R.Skills[0]) : TEXT("?"), R.Level);
    }
}
bool CanLearn(const FColdSteelProfile& P, FName Skill, FString* Reason)
{
    const FNode* N = Get().Find(Skill);
    if(!N) { if(Reason) *Reason = TEXT("不在技能树中"); return false; }
    if(IsLearned(P, Skill)) { if(Reason) *Reason = TEXT("已习得"); return false; }
    if(Skill==TEXT("holyLight")) { if(Reason) *Reason=TEXT("前往教堂，向修女学习圣光"); return false; }
    for(const auto& R : N->Requires) if(!RequirementMet(P, R)) { if(Reason) *Reason = TEXT("前置条件未满足"); return false; }
    return true;
}

bool Migrate(FColdSteelProfile& P)
{
    if(P.SkillTreeVersion >= CurrentVersion || !Get().bLoaded) return false;
    if(P.SkillTreeVersion < 1)
    {
        const bool bFresh = IsFreshProfile(P);
        for(const auto& N : Get().Nodes)
            if(!bFresh || (N.Id!=TEXT("holyLight")&&N.Requires.IsEmpty())) P.LearnedSkills.AddUnique(N.Id);
    }
    if(P.SkillTreeVersion < 2)
    {
        // v1 -> v2 (2026-11-25): melee tree split into twoHandedMastery + oneHandedMastery roots.
        // Legacy saves that already learned or trained swordMastery/bluntMastery receive
        // twoHandedMastery Lv = Clamp(Max(swordLv, bluntLv), 1, 3) so sub-masteries stay valid.
        P.LearnedSkills.AddUnique(TEXT("twoHandedMastery"));
        P.LearnedSkills.AddUnique(TEXT("oneHandedMastery"));
        const auto* Sword = P.Skills.Find(TEXT("swordMastery"));
        const auto* Blunt = P.Skills.Find(TEXT("bluntMastery"));
        const bool bHadTwoHanded = P.LearnedSkills.Contains(TEXT("swordMastery")) || P.LearnedSkills.Contains(TEXT("bluntMastery"))
            || (Sword && (Sword->Level > 1 || Sword->Experience > 0))
            || (Blunt && (Blunt->Level > 1 || Blunt->Experience > 0));
        if(bHadTwoHanded)
        {
            const int32 MaxSub = FMath::Max(Sword ? Sword->Level : 1, Blunt ? Blunt->Level : 1);
            auto& TwoHand = P.Skills.FindOrAdd(TEXT("twoHandedMastery"));
            TwoHand.Level = FMath::Max(TwoHand.Level, FMath::Clamp(MaxSub, 1, 3));
        }
    }
    // v2 -> v3 (2026-11-29): dedicated shield branch opens with shieldMastery root (no prerequisites).
    if(P.SkillTreeVersion < 3) P.LearnedSkills.AddUnique(TEXT("shieldMastery"));
    // v3 -> v4 (2026-12-07): independent life skill cooking (厨艺) opens at Lv.1 root.
    if(P.SkillTreeVersion < 4) P.LearnedSkills.AddUnique(TEXT("cooking"));
    P.SkillTreeVersion = CurrentVersion;
    return true;
}
bool ReconcileSpecs(FColdSteelProfile& P)
{
    if(!Get().bLoaded) return false;
    bool bChanged = false;
    for(auto It = P.SkillSpecs.CreateIterator(); It; ++It)
    {
        const FSpec* S = FindSpec(It.Key());
        if(!S) continue; // retired spec trees are kept and ignored by Validate
        bool bHasNegative = false;
        for(auto Rank = It.Value().Ranks.CreateIterator(); Rank; ++Rank)
        {
            if(Rank.Value() < 0) { bHasNegative = true; continue; } // keep corrupt negative ranks for Validate to reject
            const FSpecNode* Node = S->Find(Rank.Key());
            if(!Node || Rank.Value() == 0)
            {
                UE_LOG(LogTemp, Display, TEXT("ColdSteelSkillTree: removing retired/zero spec %s.%s (rank=%d)"),
                    *It.Key().ToString(), *Rank.Key().ToString(), Rank.Value());
                Rank.RemoveCurrent();
                bChanged = true;
                continue;
            }
            if(Rank.Value() > Node->MaxRank)
            {
                UE_LOG(LogTemp, Display, TEXT("ColdSteelSkillTree: clamping rebalanced spec %s.%s rank %d -> %d"),
                    *It.Key().ToString(), *Rank.Key().ToString(), Rank.Value(), Node->MaxRank);
                Rank.Value() = Node->MaxRank;
                bChanged = true;
            }
        }
        if(bHasNegative) continue;
        // Enforce mutual exclusion within any ExclusiveGroup (keep the first node in definition order).
        {
            TSet<FName> KeptGroups;
            for(const FSpecNode& DefNode : S->Nodes)
            {
                if(DefNode.ExclusiveGroup.IsNone()) continue;
                const int32* FoundRank = It.Value().Ranks.Find(DefNode.Id);
                if(!FoundRank || *FoundRank <= 0) continue;
                if(KeptGroups.Contains(DefNode.ExclusiveGroup))
                {
                    UE_LOG(LogTemp, Display, TEXT("ColdSteelSkillTree: removing conflicting exclusive spec %s.%s (group=%s)"),
                        *It.Key().ToString(), *DefNode.Id.ToString(), *DefNode.ExclusiveGroup.ToString());
                    It.Value().Ranks.Remove(DefNode.Id);
                    bChanged = true;
                }
                else
                {
                    KeptGroups.Add(DefNode.ExclusiveGroup);
                }
            }
        }
        // Prune dependent nodes whose prerequisites or invested-point thresholds became unmet after a rebalance.
        for(bool bPruned = true; bPruned;)
        {
            bPruned = false;
            for(auto Rank = It.Value().Ranks.CreateIterator(); Rank; ++Rank)
            {
                const FSpecNode* Node = S->Find(Rank.Key());
                if(!Node) continue;
                const int32 OtherSpent = SpecPointsSpent(P, It.Key()) - Rank.Value() * Node->Cost;
                bool bMet = true;
                for(const auto& R : Node->Requires)
                {
                    if(R.Kind == EReqKind::PointsInvested)
                    {
                        if(OtherSpent < R.Level) { bMet = false; break; }
                    }
                    else if(!SpecRequirementMet(P, It.Key(), R))
                    {
                        bMet = false; break;
                    }
                }
                if(!bMet)
                {
                    UE_LOG(LogTemp, Display, TEXT("ColdSteelSkillTree: refunding spec %s.%s (requirement unmet after rebalance)"),
                        *It.Key().ToString(), *Rank.Key().ToString());
                    Rank.RemoveCurrent();
                    bChanged = true;
                    bPruned = true;
                }
            }
        }
        const auto* Progress = P.Skills.Find(It.Key());
        const int32 Earned = Progress ? FMath::Max(0, Progress->Level) : 0;
        const int32 Spent = SpecPointsSpent(P, It.Key());
        if(Spent > Earned)
        {
            UE_LOG(LogTemp, Display, TEXT("ColdSteelSkillTree: resetting over-budget spec %s (spent=%d > level=%d after cost rebalance)"),
                *It.Key().ToString(), Spent, Earned);
            It.Value().Ranks.Reset();
            bChanged = true;
        }
        if(It.Value().Ranks.IsEmpty())
        {
            It.RemoveCurrent();
            bChanged = true;
        }
    }
    return bChanged;
}
bool Validate(const FColdSteelProfile& P, FString& Reason)
{
    if(P.SkillTreeVersion < 0 || P.SkillTreeVersion > CurrentVersion || P.LearnedSkills.Num() > 128 || P.SkillSpecs.Num() > 64) { Reason = TEXT("技能树存档无效"); return false; }
    for(const auto& Pair : P.SkillSpecs)
    {
        const FSpec* S = FindSpec(Pair.Key);
        if(!S) continue; // retired spec trees are kept but ignored
        int32 Spent = 0;
        TSet<FName> SeenExclusiveGroups;
        for(const auto& Rank : Pair.Value.Ranks)
        {
            const FSpecNode* Node = S->Find(Rank.Key);
            if(Rank.Value < 0 || (Node && Rank.Value > Node->MaxRank)) { Reason = TEXT("专精等级无效"); return false; }
            if(Rank.Value > 0 && Node && !Node->ExclusiveGroup.IsNone())
            {
                if(SeenExclusiveGroups.Contains(Node->ExclusiveGroup)) { Reason = TEXT("互斥核心专精不可同时激活"); return false; }
                SeenExclusiveGroups.Add(Node->ExclusiveGroup);
            }
            Spent += Node ? Rank.Value * Node->Cost : 0;
        }
        const auto* Progress = P.Skills.Find(Pair.Key);
        if(Spent > (Progress ? Progress->Level : 0)) { Reason = TEXT("专精点数超出技能等级"); return false; }
    }
    return true;
}

void Sanitize(FColdSteelProfile& P)
{
    if(!Get().bLoaded) return;
    if(P.SkillTreeVersion < 1) return; // legacy upload: migrated by the shadow's next persist
    if(P.SkillTreeVersion < CurrentVersion) Migrate(P);
    P.SkillTreeVersion = CurrentVersion;
    // A skill that already has training beyond Lv1 counts as learned (same rule as the migration).
    // Otherwise keep it only if every requirement is met; repeat until stable because learning chains.
    TArray<FName> Claimed = MoveTemp(P.LearnedSkills); P.LearnedSkills.Reset();
    for(FName Id : Claimed)
    {
        const FNode* Node = Get().Find(Id); if(!Node) continue;
        const auto* Progress = P.Skills.Find(Id);
        if(Node->Requires.IsEmpty() || (Progress && (Progress->Level > 1 || Progress->Experience > 0))) P.LearnedSkills.AddUnique(Id);
    }
    for(bool bChanged = true; bChanged;)
    {
        bChanged = false;
        for(FName Id : Claimed)
            if(!P.LearnedSkills.Contains(Id) && InTree(Id))
            {
                bool bMet = true; for(const auto& R : Get().Find(Id)->Requires) bMet &= RequirementMet(P, R);
                if(bMet) { P.LearnedSkills.Add(Id); bChanged = true; }
            }
    }
    for(auto It = P.SkillSpecs.CreateIterator(); It; ++It)
    {
        const FSpec* S = FindSpec(It.Key());
        if(!S || !IsLearned(P, It.Key())) { It.RemoveCurrent(); continue; }
        TSet<FName> SeenExclusiveGroups;
        for(auto Rank = It.Value().Ranks.CreateIterator(); Rank; ++Rank)
        {
            const FSpecNode* N = S->Find(Rank.Key());
            if(!N || !N->bImplemented || Rank.Value() <= 0) { Rank.RemoveCurrent(); continue; }
            Rank.Value() = FMath::Min(Rank.Value(), N->MaxRank);
            if(!N->ExclusiveGroup.IsNone())
            {
                if(SeenExclusiveGroups.Contains(N->ExclusiveGroup)) { Rank.RemoveCurrent(); continue; }
                SeenExclusiveGroups.Add(N->ExclusiveGroup);
            }
        }
        if(SpecPointsSpent(P, It.Key()) > SpecPointsEarned(P, It.Key())) It.Value().Ranks.Reset();
    }
}

const FSpec* FindSpec(FName Skill) { return Get().Specs.Find(Skill); }
int32 SpecRank(const FColdSteelProfile& P, FName Skill, FName Node)
{
    const auto* Spec = P.SkillSpecs.Find(Skill); if(!Spec) return 0;
    return Spec->Ranks.FindRef(Node);
}
int32 SpecPointsSpent(const FColdSteelProfile& P, FName Skill)
{
    const FSpec* S = FindSpec(Skill); const auto* Spec = P.SkillSpecs.Find(Skill);
    if(!S || !Spec) return 0;
    int32 Sum = 0; for(const auto& Pair : Spec->Ranks) if(const FSpecNode* N = S->Find(Pair.Key)) Sum += Pair.Value * N->Cost;
    return Sum;
}
int32 SpecPointsEarned(const FColdSteelProfile& P, FName Skill) { return SkillLevel(P, Skill); }
bool SpecRequirementMet(const FColdSteelProfile& P, FName Skill, const FRequirement& R)
{
    switch(R.Kind)
    {
    case EReqKind::PointsInvested: return SpecPointsSpent(P, Skill) >= R.Level;
    case EReqKind::Skill: return R.Skills.Num() && SpecRank(P, Skill, R.Skills[0]) >= R.Level;
    case EReqKind::AnyOf: for(FName Id : R.Skills) if(SpecRank(P, Skill, Id) >= R.Level) return true; return false;
    default: return RequirementMet(P, R);
    }
}
FName ExclusiveConflict(const FColdSteelProfile& P, FName Skill, const FSpecNode& Node)
{
    if(Node.ExclusiveGroup.IsNone()) return NAME_None;
    const FSpec* S = FindSpec(Skill);
    if(!S) return NAME_None;
    for(const FSpecNode& Other : S->Nodes)
        if(Other.Id != Node.Id && Other.ExclusiveGroup == Node.ExclusiveGroup && SpecRank(P, Skill, Other.Id) > 0)
            return Other.Id;
    return NAME_None;
}
bool CanInvest(const FColdSteelProfile& P, FName Skill, FName NodeId, FString* Reason)
{
    auto Fail = [Reason](const TCHAR* Text) { if(Reason) *Reason = Text; return false; };
    const FSpec* S = FindSpec(Skill); const FSpecNode* N = S ? S->Find(NodeId) : nullptr;
    if(!N) return Fail(TEXT("专精不存在"));
    if(!IsLearned(P, Skill)) return Fail(TEXT("技能尚未习得"));
    if(!N->bImplemented) return Fail(TEXT("该专精仍在开发中"));
    if(SpecRank(P, Skill, NodeId) >= N->MaxRank) return Fail(TEXT("已满级"));
    if(const FName Conflict = ExclusiveConflict(P, Skill, *N); !Conflict.IsNone())
    {
        const FSpecNode* Other = S->Find(Conflict);
        if(Reason) *Reason = FString::Printf(TEXT("已选互斥核心「%s」，需先重置专精才能切换"), Other ? *Other->Name : *Conflict.ToString());
        return false;
    }
    for(const auto& R : N->Requires) if(!SpecRequirementMet(P, Skill, R)) return Fail(TEXT("前置条件未满足"));
    if(SpecPointsEarned(P, Skill) - SpecPointsSpent(P, Skill) < N->Cost) return Fail(TEXT("专精点不足"));
    return true;
}
float SpecStat(const FColdSteelProfile& P, FName Skill, const TCHAR* Stat)
{
    const FSpec* S = FindSpec(Skill); if(!S || !IsLearned(P, Skill)) return 0.f;
    float Sum = 0.f;
    for(const auto& N : S->Nodes) if(N.bImplemented && N.Stat == Stat) Sum += N.PerRank * SpecRank(P, Skill, N.Id);
    return Sum;
}
float InheritedFireStat(const FColdSteelProfile& P, const TCHAR* Stat)
{
    const FSpec* Arrow = FindSpec(TEXT("elementalArrow")); const FSpec* From = Arrow ? FindSpec(Arrow->InheritFrom) : nullptr;
    if(!From || Arrow->InheritScale <= 0.f || !IsLearned(P, From->Skill)) return 0.f;
    float Sum = 0.f;
    for(const auto& N : From->Nodes)
        if(N.bImplemented && N.Stat == Stat && Arrow->InheritNodes.Contains(N.Id)) Sum += N.PerRank * SpecRank(P, From->Skill, N.Id);
    return Sum * Arrow->InheritScale;
}
}
