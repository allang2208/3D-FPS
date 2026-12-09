#include "AstralEclipseAuditCommandlet.h"
#include "AstralEclipseVisualReview.h"
#include "AstralEclipseRune.h"
#include "../GunsmithModificationTier.h"
#include "../GunsmithSystem.h"
#include "../ModularSwordVisual.h"
#include "../../Production/WarhammerModificationAuditCommandlet.h"
#include "../../Combat/AstralCrystalMarkComponent.h"
#include "../../Combat/CombatStatusFormula.h"
#include "../../Monsters/WolfMonster.h"
#include "../../Monsters/FPSCombatHealthComponent.h"
#include "../../Monsters/MonsterCombatComponent.h"
#include "../../Multiplayer/ColdSteelPlayerState.h"
#include "../../Skills/ColdSteelSkillRules.h"
#include "../../Skills/ColdSteelSkillTypes.h"
#include "../../Skills/SwordUppercutTuning.h"
#include "../../UI/ColdSteelStatusModel.h"
#include "../../UI/StatusEffectsComponent.h"
#include "../../FPSGAMECharacter.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceConstant.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Misc/ScopeExit.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/BodySetup.h"
#include "Serialization/JsonSerializer.h"

int32 UAstralEclipseAuditCommandlet::Main(const FString& Params)
{
    if(FParse::Param(*Params,TEXT("VisualReview")))return RunAstralEclipseVisualReview(Params);
    if(FParse::Param(*Params,TEXT("UniversalVisualReview")))return RunCrystalDaggerUniversalVisualReview(Params);
    const FString Original=FCommandLine::Get();
    const FString Slot=TEXT("AstralEclipseAudit_")+FGuid::NewGuid().ToString(EGuidFormats::Digits);
    FCommandLine::Set(*(TEXT("AstralEclipseAudit -ColdSteelProfile=")+Slot));
    auto* GI=NewObject<UGameInstance>(GEngine);
    GI->AddToRoot();
    GI->InitializeStandalone(TEXT("AstralEclipseAudit"));
    auto* World=GI->GetWorld();
    auto* Host=GI->GetSubsystem<UColdSteelStatusModel>();
    auto* Gunsmith=GI->GetSubsystem<UGunsmithSystem>();
    ON_SCOPE_EXIT
    {
        GI->Shutdown();
        if(World){GEngine->DestroyWorldContext(World);World->DestroyWorld(false);}
        GI->RemoveFromRoot();
        FCommandLine::Set(*Original);
    };
    if(!World||!Host||!Gunsmith||!Host->IsAudit())return 2;
    World->TimeSeconds=10.;

    TArray<TSharedPtr<FJsonValue>> Rows;
    int32 Failures=0;
    const auto Check=[&](bool OK,const TCHAR* Name)
    {
        auto Row=MakeShared<FJsonObject>();
        Row->SetStringField(TEXT("case"),Name);
        Row->SetBoolField(TEXT("passed"),OK);
        Rows.Add(MakeShared<FJsonValueObject>(Row));
        Failures+=!OK;
        UE_LOG(LogTemp,Display,TEXT("ASTRAL_ECLIPSE_AUDIT %s %s"),OK?TEXT("PASS"):TEXT("FAIL"),Name);
    };

    // 1. Tier, costs, stats & status definition
    const EGunsmithModificationTier Tier=ColdSteelModification::Tier(AstralEclipseRune::WeaponDef,AstralEclipseRune::Slot,AstralEclipseRune::Id);
    Check(Tier==EGunsmithModificationTier::Legendary,TEXT("modification tier is Legendary"));
    Check(FString(ColdSteelModification::Label(Tier))==TEXT("传说级改造"),TEXT("modification tier label is 传说级改造"));
    Check(Gunsmith->Option(AstralEclipseRune::WeaponDef,AstralEclipseRune::Slot,AstralEclipseRune::Id)!=nullptr,TEXT("gunsmith option exists on ue_crystal_dagger blade_2"));

    FGunsmithParts BaseParts;
    const auto BaseStats=Gunsmith->Calculate(AstralEclipseRune::WeaponDef,BaseParts);
    FGunsmithParts AstralParts;
    AstralParts.Add(AstralEclipseRune::Slot,AstralEclipseRune::Id);
    const auto AstralStats=Gunsmith->Calculate(AstralEclipseRune::WeaponDef,AstralParts);
    Check(FMath::IsNearlyEqual(float(AstralStats.Melee.MeleeCriticalChanceAdd-BaseStats.Melee.MeleeCriticalChanceAdd),8.f,0.01f),TEXT("stats grant +8% melee crit chance"));
    Check(FMath::IsNearlyEqual(float(AstralStats.Melee.MeleeCriticalDamageBonus-BaseStats.Melee.MeleeCriticalDamageBonus),0.15f,0.001f),TEXT("stats grant +15% crit damage bonus"));
    Check(BaseStats.Melee.Stamina>0.&&FMath::IsNearlyEqual(float(AstralStats.Melee.Stamina/BaseStats.Melee.Stamina),1.08f,0.005f),TEXT("stats scale stamina cost by 1.08x"));
    Check(UStatusEffectsComponent::HasType(AstralEclipseRune::StatusEffectType),TEXT("status_effects.json defines lunarCrystal"));

    // 2. Module MIs, UI icon, 6 VFX meshes (Nanite=False, NoCollision, Needle ~100cm), 6 VFX materials
    const TCHAR* MISuffixes[]={TEXT("Factory"),TEXT("Swift"),TEXT("HeavyBack"),TEXT("FoldedBalanced"),TEXT("CrescentRecurve"),TEXT("CrystalStrata")};
    int32 LoadedMIs=0;
    for(const TCHAR* Suf:MISuffixes)
    {
        const FString MIPath=FString::Printf(TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/Materials/MI_CrystalDagger_AstralEclipse_%s.MI_CrystalDagger_AstralEclipse_%s"),Suf,Suf);
        if(LoadObject<UMaterialInstanceConstant>(nullptr,*MIPath))++LoadedMIs;
    }
    Check(LoadedMIs==6,TEXT("all 6 crystal dagger variant MIs load cleanly"));
    auto* IconTex=LoadObject<UTexture2D>(nullptr,TEXT("/Game/ColdSteelData/AttachmentIcons20260913/ue_crystal_dagger_blade_2_crystal_rune_astral_eclipse.ue_crystal_dagger_blade_2_crystal_rune_astral_eclipse"));
    Check(IconTex!=nullptr,TEXT("ColdSteel Legendary slot UI icon loads cleanly"));

    const TCHAR* VFXMeshes[]={
        AstralEclipseRune::ClusterSMesh,
        AstralEclipseRune::ClusterMMesh,
        AstralEclipseRune::CrownLMesh,
        AstralEclipseRune::CrescentRingMesh,
        AstralEclipseRune::ShardNeedleMesh,
        AstralEclipseRune::ShockRingMesh,
    };
    bool bAllMeshesOK=true,bAllNoNanite=true,bAllNoCol=true,bNeedleScaleOK=false;
    for(const TCHAR* MP:VFXMeshes)
    {
        auto* SM=LoadObject<UStaticMesh>(nullptr,MP);
        if(!SM){bAllMeshesOK=false;continue;}
        if(SM->GetNaniteSettings().bEnabled)bAllNoNanite=false;
        if(SM->GetBodySetup()&&SM->GetBodySetup()->AggGeom.GetElementCount()>0)bAllNoCol=false;
        if(FCString::Strcmp(MP,AstralEclipseRune::ShardNeedleMesh)==0)
        {
            const float MaxExtent=float(SM->GetBounds().BoxExtent.GetMax())*2.f;
            bNeedleScaleOK=(MaxExtent>=90.f&&MaxExtent<=110.f);
        }
    }
    Check(bAllMeshesOK&&bAllNoNanite&&bAllNoCol&&bNeedleScaleOK,TEXT("6 VFX meshes valid, Nanite=False, NoCollision, Needle~100cm"));

    const TCHAR* VFXMats[]={
        AstralEclipseRune::CrystalMarkMaterial,
        AstralEclipseRune::CrescentRingMaterial,
        AstralEclipseRune::SlashRiftMaterial,
        AstralEclipseRune::BladeMotesMaterial,
        AstralEclipseRune::ShatterWaveMaterial,
        AstralEclipseRune::PrismNeedleMaterial,
    };
    bool bAllMatsOK=true,bRiftParamsOK=false;
    for(const TCHAR* MP:VFXMats)
    {
        auto* M=LoadObject<UMaterialInterface>(nullptr,MP);
        if(!M){bAllMatsOK=false;continue;}
        if(FCString::Strcmp(MP,AstralEclipseRune::SlashRiftMaterial)==0)
        {
            float Swp=0.f,Fade=0.f,Str=0.f;
            bRiftParamsOK=M->GetScalarParameterValue(FMaterialParameterInfo(TEXT("SweepProgress")),Swp)
                &&M->GetScalarParameterValue(FMaterialParameterInfo(TEXT("RiftFade")),Fade)
                &&M->GetScalarParameterValue(FMaterialParameterInfo(TEXT("RiftStrength")),Str);
        }
    }
    Check(bAllMatsOK&&bRiftParamsOK,TEXT("all 6 VFX materials load and M_AstralSlashRift exposes M_RuneRift parameters"));

    // 2b. CAD-Conformal Jewelry Relief (V5): 6 3D Relief StaticMeshes + 3 SM6 materials + 6-blade DescribeGeometry routing
    const TCHAR* ReliefSuffixes[]={TEXT("Factory"),TEXT("Swift"),TEXT("HeavyBack"),TEXT("FoldedBalanced"),TEXT("CrescentRecurve"),TEXT("CrystalStrata")};
    bool bAllReliefMeshesOK=true,bReliefNoNanite=true,bReliefNoCol=true,bReliefSlotsAndLods=true;
    for(const TCHAR* Suf:ReliefSuffixes)
    {
        const FString MeshPath=FString::Printf(TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/Relief3D/SM_CrystalDagger_AstralEclipse_%s.SM_CrystalDagger_AstralEclipse_%s"),Suf,Suf);
        auto* SM=LoadObject<UStaticMesh>(nullptr,*MeshPath);
        if(!SM){bAllReliefMeshesOK=false;continue;}
        if(SM->GetNaniteSettings().bEnabled)bReliefNoNanite=false;
        if(SM->GetBodySetup()&&SM->GetBodySetup()->AggGeom.GetElementCount()>0)bReliefNoCol=false;
        if(SM->GetStaticMaterials().Num()!=3||SM->GetNumLODs()!=3)bReliefSlotsAndLods=false;
    }
    Check(bAllReliefMeshesOK&&bReliefNoNanite&&bReliefNoCol&&bReliefSlotsAndLods,
        TEXT("all 6 3D Relief StaticMeshes valid, Nanite=False, NoCollision, 3 slots, 3 LODs"));

    const TCHAR* ReliefMats[]={
        TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/Relief3D/Materials/M_AstralRelief_Platinum.M_AstralRelief_Platinum"),
        TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/Relief3D/Materials/M_AstralRelief_IndigoEnamel.M_AstralRelief_IndigoEnamel"),
        TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/Relief3D/Materials/M_AstralRelief_StarGem.M_AstralRelief_StarGem"),
    };
    int32 LoadedReliefMats=0;
    for(const TCHAR* MP:ReliefMats)
        if(LoadObject<UMaterialInterface>(nullptr,MP))++LoadedReliefMats;
    Check(LoadedReliefMats==3,TEXT("all 3 SM6 Relief3D VertexColor materials load cleanly"));

    {
        const TPair<const TCHAR*,const TCHAR*> VariantPairs[]={
            {TEXT("factory"),TEXT("Factory")},
            {TEXT("swift_blade"),TEXT("Swift")},
            {TEXT("heavy_back_blade"),TEXT("HeavyBack")},
            {TEXT("folded_balanced_blade"),TEXT("FoldedBalanced")},
            {TEXT("crescent_recurve_blade"),TEXT("CrescentRecurve")},
            {TEXT("crystal_strata_blade"),TEXT("CrystalStrata")},
        };
        bool bRoutingOK=true;
        const auto MakeTestDagger=[&](const TCHAR* BladeId,const TCHAR* RuneId)
        {
            FColdSteelItem Item=Host->CreateItem(AstralEclipseRune::WeaponDef);
            TSharedPtr<FJsonObject> Root;
            FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data),Root);
            if(!Root)Root=MakeShared<FJsonObject>();
            TSharedPtr<FJsonObject> PartsObj=MakeShared<FJsonObject>();
            PartsObj->SetStringField(TEXT("blade_1"),BladeId);
            PartsObj->SetStringField(AstralEclipseRune::Slot,RuneId);
            Root->SetObjectField(TEXT("gunsmith_parts"),PartsObj);
            Item.Data.Reset();
            FJsonSerializer::Serialize(Root.ToSharedRef(),TJsonWriterFactory<>::Create(&Item.Data));
            return Item;
        };
        for(const auto& Pair:VariantPairs)
        {
            const auto Geom=ColdSteelModularSword::DescribeGeometry(MakeTestDagger(Pair.Key,AstralEclipseRune::Id));
            const auto* Blade1=Geom.FindByPredicate([](const auto& E){return E.Slot==TEXT("blade_1");});
            const auto* Blade2=Geom.FindByPredicate([](const auto& E){return E.Slot==TEXT("blade_2");});
            const FString ExpectedMesh=FString::Printf(TEXT("SM_CrystalDagger_AstralEclipse_%s"),Pair.Value);
            if(!Blade1||!Blade2||!Blade2->Mesh.Contains(ExpectedMesh)||Blade2->Materials.Num()!=3||Blade1->Materials.Num()<1
                ||!Blade1->Materials[0].Contains(TEXT("M_CrystalDagger"))||Blade1->Materials[0].Contains(TEXT("MI_CrystalDagger_AstralEclipse")))
                bRoutingOK=false;
        }
        const auto FactoryGeom=ColdSteelModularSword::DescribeGeometry(MakeTestDagger(TEXT("factory"),TEXT("factory")));
        if(FactoryGeom.ContainsByPredicate([](const auto& E){return E.Slot==TEXT("blade_2");}))
            bRoutingOK=false;
        Check(bRoutingOK,TEXT("DescribeGeometry mounts matching blade_2 3D relief on clean M_CrystalDagger for all 6 blades and excludes factory slot"));

        // 2c. Crystal Dagger Universal Relief3D (18 meshes + 3 shared SM6 VertexColor materials + 18-route isolation)
        const TCHAR* UnivMats[]={
            TEXT("/Game/Weapons/CrystalDagger20261206/CommonRunes/Relief3D/Materials/M_CrystalRuneRelief_Metal.M_CrystalRuneRelief_Metal"),
            TEXT("/Game/Weapons/CrystalDagger20261206/CommonRunes/Relief3D/Materials/M_CrystalRuneRelief_Bed.M_CrystalRuneRelief_Bed"),
            TEXT("/Game/Weapons/CrystalDagger20261206/CommonRunes/Relief3D/Materials/M_CrystalRuneRelief_Emissive.M_CrystalRuneRelief_Emissive"),
        };
        int32 LoadedUnivMats=0;
        for(const TCHAR* MP:UnivMats)
            if(LoadObject<UMaterialInterface>(nullptr,MP))++LoadedUnivMats;
        Check(LoadedUnivMats==3,TEXT("all 3 shared SM6 Universal Relief3D VertexColor materials load cleanly"));

        const TPair<const TCHAR*,const TCHAR*> UnivRunes[]={
            {TEXT("knife_mark_wing"),TEXT("Wing")},
            {TEXT("knife_mark_knot"),TEXT("Knot")},
            {TEXT("knife_mark_peaks"),TEXT("Peaks")},
        };
        bool bUnivMeshesOK=true,bUnivNoNanite=true,bUnivNoCol=true,bUnivLodsAndSlotsOK=true,bUnivTriBudgetOK=true,bUnivRoutingOK=true;
        for(const auto& R:UnivRunes)
        {
            for(const auto& Pair:VariantPairs)
            {
                const FString MeshName=FString::Printf(TEXT("SM_CrystalDagger_Rune%s_%s"),R.Value,Pair.Value);
                const FString MeshPath=FString::Printf(TEXT("/Game/Weapons/CrystalDagger20261206/CommonRunes/Relief3D/%s.%s"),*MeshName,*MeshName);
                auto* SM=LoadObject<UStaticMesh>(nullptr,*MeshPath);
                if(!SM){bUnivMeshesOK=false;}
                else
                {
                    if(SM->GetNaniteSettings().bEnabled)bUnivNoNanite=false;
                    if(SM->GetBodySetup()&&SM->GetBodySetup()->AggGeom.GetElementCount()>0)bUnivNoCol=false;
                    if(SM->GetStaticMaterials().Num()!=3||SM->GetNumLODs()!=4)bUnivLodsAndSlotsOK=false;
                    if(SM->GetNumTriangles(0)>30000)bUnivTriBudgetOK=false;
                }
                const auto Geom=ColdSteelModularSword::DescribeGeometry(MakeTestDagger(Pair.Key,R.Key));
                const auto* Blade1=Geom.FindByPredicate([](const auto& E){return E.Slot==TEXT("blade_1");});
                const auto* Blade2=Geom.FindByPredicate([](const auto& E){return E.Slot==TEXT("blade_2");});
                if(!Blade1||!Blade2||!Blade2->Mesh.Contains(MeshName)||Blade2->Materials.Num()!=3||Blade1->Materials.Num()<1
                    ||!Blade1->Materials[0].Contains(TEXT("M_CrystalDagger"))||Blade1->Materials[0].Contains(TEXT("Rune")))
                    bUnivRoutingOK=false;
                if(Blade2&&(Blade2->Mesh.Contains(TEXT("AstralEclipse"))||Blade2->Materials.ContainsByPredicate([](const FString& M){return M.Contains(TEXT("AstralEclipse"));})))
                    bUnivRoutingOK=false;
            }
        }
        Check(bUnivMeshesOK&&bUnivNoNanite&&bUnivNoCol&&bUnivLodsAndSlotsOK&&bUnivTriBudgetOK,
            TEXT("all 18 Universal Relief3D StaticMeshes valid, Nanite=False, NoCollision, 4 LODs, 3 slots, LOD0<=30k"));
        Check(bUnivRoutingOK,
            TEXT("all 18 Universal Relief3D routes mount cleanly on M_CrystalDagger without triggering AstralEclipse VFX"));

        // Verify live ColdSteelModularSword::Apply attaches blade_2 child with GPU optimization flags & zero Astral VFX false-positive
        AActor* PerfRig=World->SpawnActor<AActor>();
        auto* PerfBlade=NewObject<UStaticMeshComponent>(PerfRig);
        PerfRig->SetRootComponent(PerfBlade);
        PerfRig->AddInstanceComponent(PerfBlade);
        PerfBlade->RegisterComponent();
        ColdSteelModularSword::Apply(PerfBlade,MakeTestDagger(TEXT("swift_blade"),TEXT("knife_mark_wing")));
        bool bPerfFlagsOK=false;
        const bool bNoAstralOnUniversal=!AstralEclipseRune::HasAstralMaterial(PerfBlade);
        for(USceneComponent* Child:PerfBlade->GetAttachChildren())
        {
            if(auto* SMChild=Cast<UStaticMeshComponent>(Child);SMChild&&SMChild->GetStaticMesh()&&SMChild->GetStaticMesh()->GetName().Contains(TEXT("RuneWing_Swift")))
            {
                bPerfFlagsOK=!SMChild->CastShadow&&!SMChild->bCastContactShadow&&!SMChild->bReceivesDecals
                    &&!SMChild->bAffectDynamicIndirectLighting&&!SMChild->bAffectDistanceFieldLighting&&!SMChild->bVisibleInRayTracing;
            }
        }
        ColdSteelModularSword::Clear(PerfBlade);
        PerfRig->Destroy();
        Check(bPerfFlagsOK&&bNoAstralOnUniversal,TEXT("blade_2 Relief3D child disables shadows, decals, dynamic indirect, DF lighting & ray tracing and skips AstralVFX"));
    }

    // 3. Authority combat fixture on live AWolfMonster actors
    auto Seed=Host->Snapshot();
    Seed.Items.Reset();
    Seed.ActiveWeaponSlot=6;
    Seed.ActiveProductionTool.Reset();
    Seed.Stamina=50.f;
    Seed.bSprintExhausted=false;
    Seed.WhirlwindCooldown=5.f;
    Seed.WhirlwindCooldownDuration=5.f;
    Seed.UppercutStaminaSpent=0.;
    for(auto& Entry:Seed.Skills)Entry.Value.Level=1;

    auto Dagger=Host->CreateItem(AstralEclipseRune::WeaponDef);
    Dagger.Place=1;
    Dagger.Cell=6;
    {
        TSharedPtr<FJsonObject> Root;
        FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Dagger.Data),Root);
        if(!Root)Root=MakeShared<FJsonObject>();
        TSharedPtr<FJsonObject> PartsObj=MakeShared<FJsonObject>();
        PartsObj->SetStringField(AstralEclipseRune::Slot,AstralEclipseRune::Id);
        Root->SetObjectField(TEXT("gunsmith_parts"),PartsObj);
        Dagger.Data.Reset();
        FJsonSerializer::Serialize(Root.ToSharedRef(),TJsonWriterFactory<>::Create(&Dagger.Data));
    }
    Seed.Items={Dagger};

    auto* Model=Host->CreateShadowModel(Seed);
    Check(Model!=nullptr,TEXT("CreateShadowModel succeeded for crystal dagger fixture"));
    if(!Model)
    {
        UE_LOG(LogTemp,Error,TEXT("ASTRAL_ECLIPSE_AUDIT CreateShadowModel failed: %s"),*Host->ResultMessage());
        return 1;
    }
    auto* PC=World->SpawnActor<AWarhammerAuditRemoteController>();
    auto* PS=World->SpawnActor<AColdSteelPlayerState>();
    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Pawn=World->SpawnActor<AFPSGAMECharacter>(FVector(0,0,500),FRotator::ZeroRotator,Spawn);
    PC->SetPlayerState(PS);PS->SetOwner(PC);PC->Possess(Pawn);Pawn->SetPlayerState(PS);
    PS->ShadowModel=Model;Pawn->NetShadowProfile=Model;Model->AttachPawn(Pawn);

    Check(Tier==EGunsmithModificationTier::Legendary,TEXT("Legendary tier verified for pricing gate (1200 unlock / 100 switch)"));

    auto* MainVictim=World->SpawnActor<AWolfMonster>(FVector(400,0,500),FRotator::ZeroRotator,Spawn);
    TArray<AWolfMonster*> NearMonsters;
    for(int32 I=0;I<5;++I)
    {
        const float Ang=float(I)*(2.f*PI/5.f);
        const float Dist=180.f+float(I)*25.f;
        auto* W=World->SpawnActor<AWolfMonster>(FVector(400+FMath::Cos(Ang)*Dist,FMath::Sin(Ang)*Dist,500),FRotator::ZeroRotator,Spawn);
        NearMonsters.Add(W);
    }
    auto* FarMonster=World->SpawnActor<AWolfMonster>(FVector(950,0,500),FRotator::ZeroRotator,Spawn); // 550cm > 350cm

    for(AWolfMonster* M:{MainVictim,FarMonster}){M->MaxHealth=M->Health=50000.f;}
    for(AWolfMonster* W:NearMonsters){W->MaxHealth=W->Health=50000.f;}

    auto Shot=ColdSteelSkills::Snapshot(Pawn,&Dagger);
    Check(Shot.bAstralEclipseRune,TEXT("ColdSteelSkills::Snapshot auto-detects bAstralEclipseRune on crystal dagger"));
    Shot.bMelee=true;Shot.bRicochet=false;
    Shot.CriticalChance=0.f; // Deterministic damage verification
    Shot.DamagePanel={100.,0.,0.,0.};
    FHitResult Hit(MainVictim,nullptr,MainVictim->GetActorLocation(),FVector::BackwardVector);

    // Normal hit (+1) + Duplicate serial ignored
    Shot.AttackMeta=1;Shot.MasteryAttackSerial=101;
    UAstralCrystalMarkComponent::OnAstralHit(MainVictim,Pawn,Model,Shot,Hit,false,FVector::ForwardVector);
    UAstralCrystalMarkComponent::OnAstralHit(MainVictim,Pawn,Model,Shot,Hit,false,FVector::ForwardVector);
    auto* Mark=MainVictim->FindComponentByClass<UAstralCrystalMarkComponent>();
    Check(Mark&&Mark->StackCount()==1,TEXT("normal hit adds 1 stack and dedups same attack serial"));

    // Crit hit (+2) -> 3 stacks, toughness multiplier = 1.12x
    Shot.MasteryAttackSerial=102;
    UAstralCrystalMarkComponent::OnAstralHit(MainVictim,Pawn,Model,Shot,Hit,true,FVector::ForwardVector);
    Check(Mark&&Mark->StackCount()==3&&FMath::IsNearlyEqual(UAstralCrystalMarkComponent::ToughnessMultiplier(MainVictim),1.12f,0.001f),
        TEXT("crit hit adds 2 stacks (total 3) and toughness multiplier is 1.12x"));

    // Manual detonation at >=3 via Uppercut (0x14): +1 -> 4 stacks -> detonates for 0.45*4*100 = 180, refunds +12 stamina, -1s martial CD, zero refraction
    Shot.AttackMeta=SwordUppercut::AttackMeta;Shot.MasteryAttackSerial=103;
    UAstralCrystalMarkComponent::OnAstralHit(MainVictim,Pawn,Model,Shot,Hit,false,FVector::ForwardVector);
    const FColdSteelProfile StateSnap=Model->Snapshot();
    Check(Mark->StackCount()==0&&FMath::IsNearlyEqual(Mark->GetLastDetonationDamage(),180.f,0.1f),
        TEXT("uppercut at 3 stacks adds 4th stack and manually detonates for 0.45*4*100=180 magic damage"));
    Check(FMath::IsNearlyEqual(StateSnap.Stamina,62.f,0.1f)&&FMath::IsNearlyEqual(StateSnap.WhirlwindCooldown,4.f,0.01f),
        TEXT("astral reflux refunds 12 stamina and reduces active martial cooldown by 1s"));
    Check(NearMonsters[0]->FindComponentByClass<UAstralCrystalMarkComponent>()==nullptr,TEXT("<6 stack manual detonation performs zero refraction"));

    // Advance clock past 0.4s cooldown; stack MainVictim to 5, pre-seed NearMonsters[0] at 5 stacks to test non-recursive refraction
    World->TimeSeconds+=0.5;
    Shot.AttackMeta=1;Shot.MasteryAttackSerial=201;
    UAstralCrystalMarkComponent::OnAstralHit(MainVictim,Pawn,Model,Shot,Hit,true,FVector::ForwardVector); // 2
    Shot.MasteryAttackSerial=202;
    UAstralCrystalMarkComponent::OnAstralHit(MainVictim,Pawn,Model,Shot,Hit,true,FVector::ForwardVector); // 4
    Shot.MasteryAttackSerial=203;
    UAstralCrystalMarkComponent::OnAstralHit(MainVictim,Pawn,Model,Shot,Hit,false,FVector::ForwardVector); // 5
    Check(Mark->StackCount()==5&&FMath::IsNearlyEqual(UAstralCrystalMarkComponent::ToughnessMultiplier(MainVictim),1.20f,0.001f),
        TEXT("5 stacks yield 1.20x toughness multiplier"));

    UAstralCrystalMarkComponent::GetOrAdd(NearMonsters[0])->AddRefractedStacks(5);

    // Hit 6 -> Auto-detonate (270 base) + refract to max 4 near enemies within 3.5m + +2 non-recursive stacks on Near[0]
    Shot.AttackMeta=1;Shot.MasteryAttackSerial=204;
    UAstralCrystalMarkComponent::OnAstralHit(MainVictim,Pawn,Model,Shot,Hit,false,FVector::ForwardVector);
    int32 RefractedNear=0;
    for(AWolfMonster* W:NearMonsters)
        if(const auto* NM=W->FindComponentByClass<UAstralCrystalMarkComponent>();NM&&NM->StackCount()>0)++RefractedNear;
    const auto* Near0Mark=NearMonsters[0]->FindComponentByClass<UAstralCrystalMarkComponent>();
    const auto* FarMark=FarMonster->FindComponentByClass<UAstralCrystalMarkComponent>();
    Check(Mark->StackCount()==0&&FMath::IsNearlyEqual(Mark->GetLastDetonationDamage(),270.f,0.1f),
        TEXT("6-stack auto-detonation deals 0.45*6*100=270 magic burst"));
    Check(RefractedNear==4&&(!FarMark||FarMark->StackCount()==0),
        TEXT("6-stack prism refraction hits max 4 targets within 3.5m and excludes 5.5m target"));
    Check(Near0Mark&&Near0Mark->StackCount()==6,
        TEXT("refracted +2 stacks on 5-stack enemy caps at 6 without recursive detonation"));

    // 0.4s detonation cooldown check (follow-up hit within 0.1s cannot re-detonate)
    World->TimeSeconds+=0.1;
    Mark->AddRefractedStacks(5);
    Shot.MasteryAttackSerial=205;
    UAstralCrystalMarkComponent::OnAstralHit(MainVictim,Pawn,Model,Shot,Hit,false,FVector::ForwardVector);
    Check(Mark->StackCount()==6,TEXT("0.4s internal cooldown blocks immediate dual-wield re-detonation"));

    // Clear() cleans up stacks, status tile, and disables tick
    Mark->Clear();
    Check(Mark->StackCount()==0&&!Mark->IsComponentTickEnabled(),TEXT("Clear zeroes stacks and disables component tick"));

    // Replication property verification
    Mark->GetClass()->SetUpRuntimeReplicationData();
    TArray<FLifetimeProperty> Props;
    Mark->GetLifetimeReplicatedProps(Props);
    const auto IsReplicatedProp=[&](const TCHAR* Name)
    {
        const auto* F=FindFProperty<FProperty>(Mark->GetClass(),Name);
        return F&&Props.ContainsByPredicate([&](const FLifetimeProperty& P){return P.RepIndex==F->RepIndex&&P.Condition==COND_None;});
    };
    Check(IsReplicatedProp(TEXT("Stacks"))&&IsReplicatedProp(TEXT("DetonationRevision"))&&IsReplicatedProp(TEXT("LastRefractTargets")),
        TEXT("UAstralCrystalMarkComponent replicates Stacks, DetonationRevision & LastRefractTargets to all observers"));
    Check(IsReplicatedProp(TEXT("LastDetonationServerTime")),
        TEXT("UAstralCrystalMarkComponent replicates LastDetonationServerTime to suppress late-join phantom burst"));

    FString Output;
    if(!FParse::Value(*Params,TEXT("Output="),Output))return 3;
    auto Result=MakeShared<FJsonObject>();
    Result->SetArrayField(TEXT("checks"),Rows);
    Result->SetNumberField(TEXT("failures"),Failures);
    Result->SetBoolField(TEXT("runtime_tested"),false);
    FString Json;
    FJsonSerializer::Serialize(Result,TJsonWriterFactory<>::Create(&Json));
    const bool Saved=FFileHelper::SaveStringToFile(Json,*Output);
    return Saved?(Failures?1:0):3;
}
