#include "CookingManualFlowAuditCommandlet.h"
#include "CookingManualLayout.h"
#include "ColdSteelCookingBookWidget.h"
#include "ColdSteelPreviewScene.h"
#include "ColdSteelStatusModel.h"
#include "StatusEffectsComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Building/AlchemyManualGeometry.h"
#include "../Building/BookLeafComponent.h"
#include "../Building/CookingManualArtwork.h"
#include "../Building/CookingManualComponent.h"
#include "../Building/CookingSystem.h"
#include "../Items/FoodSpoilage.h"
#include "../NPC/VillageTavernChef.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "../Tasks/ChefApprenticeship.h"
#include "../WorldGeneration/HillsTavernCookingStation.h"
#include "Kismet/GameplayStatics.h"
#include "Async/TaskGraphInterfaces.h"
#include "Slate/WidgetRenderer.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VerticalBox.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/LocalPlayer.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "ImageUtils.h"
#include "InputCoreTypes.h"
#include "Materials/Material.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Misc/ScopeExit.h"
#include "RenderingThread.h"
#include "TextureResource.h"
#include "Tickable.h"
#include "UObject/StrongObjectPtr.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "Interfaces/ISlateRHIRendererModule.h"
#include "Modules/ModuleManager.h"
#include "ShaderCompiler.h"
#endif

int32 UCookingManualFlowAuditCommandlet::Main(const FString& Params)
{
#if WITH_EDITOR
    if (!FSlateApplication::IsInitialized())
    {
        auto& Module = FModuleManager::LoadModuleChecked<ISlateRHIRendererModule>(TEXT("SlateRHIRenderer"));
        FSlateApplication::InitializeAsStandaloneApplication(Module.CreateSlateRHIRenderer());
    }
#else
    return 2;
#endif

    FString Report;
    int32 Checks = 0, Failures = 0;
    const auto Check = [&](bool Pass, const FString& Label)
    {
        ++Checks;
        Failures += !Pass;
        const FString Line = (Pass ? TEXT("PASS ") : TEXT("FAIL ")) + Label;
        Report += Line + TEXT("\n");
        UE_LOG(LogTemp, Display, TEXT("COOK_MANUAL_FLOW %s"), *Line);
        return Pass;
    };

    FString Output = FPaths::ProjectSavedDir() / TEXT("CookingManualFlowAudit/report.txt");
    FParse::Value(*Params, TEXT("Output="), Output);
    FString DumpDir;
    FParse::Value(*Params, TEXT("DumpDir="), DumpDir);
    if (!DumpDir.IsEmpty()) IFileManager::Get().MakeDirectory(*DumpDir, true);

    const auto ReadRT = [&](UTextureRenderTarget2D* RT, TArray<FColor>& OutPixels, FIntPoint& OutSz, bool bLinearToSRGB = false) -> bool
    {
        if (!RT) return false;
        FlushRenderingCommands();
        auto* Res = RT->GameThread_GetRenderTargetResource();
        if (!Res) return false;
        OutSz = Res->GetSizeXY();
        if (OutSz.X <= 0 || OutSz.Y <= 0) return false;
        if (RT->RenderTargetFormat == RTF_RGBA16f)
        {
            TArray<FLinearColor> Linear;
            if (!Res->ReadLinearColorPixels(Linear) || Linear.Num() != OutSz.X * OutSz.Y) return false;
            OutPixels.SetNumUninitialized(Linear.Num());
            for (int32 I = 0; I < Linear.Num(); ++I)
            {
                const FLinearColor C = Linear[I];
                OutPixels[I] = bLinearToSRGB
                    ? C.ToFColor(true)
                    : FColor(
                        FMath::Clamp(FMath::RoundToInt(C.R * 255.f), 0, 255),
                        FMath::Clamp(FMath::RoundToInt(C.G * 255.f), 0, 255),
                        FMath::Clamp(FMath::RoundToInt(C.B * 255.f), 0, 255),
                        FMath::Clamp(FMath::RoundToInt(C.A * 255.f), 0, 255));
            }
        }
        else
        {
            if (!Res->ReadPixels(OutPixels) || OutPixels.Num() != OutSz.X * OutSz.Y) return false;
        }
        return true;
    };

    const auto SaveRT = [&](UTextureRenderTarget2D* RT, const FString& FileName, bool bLinearToSRGB = false) -> bool
    {
        if (DumpDir.IsEmpty() || !RT) return false;
        TArray<FColor> Pixels;
        FIntPoint Sz;
        if (!ReadRT(RT, Pixels, Sz, bLinearToSRGB)) return false;
        for (FColor& C : Pixels) C.A = 255;
        TArray64<uint8> PNG;
        FImageUtils::PNGCompressImageArray(Sz.X, Sz.Y, Pixels, PNG);
        return FFileHelper::SaveArrayToFile(PNG, *(DumpDir / FileName));
    };

    const auto SaveComposited = [&](UTextureRenderTarget2D* ColorRT, UTextureRenderTarget2D* MaskRT, const FString& FileName) -> bool
    {
        if (DumpDir.IsEmpty() || !ColorRT || !MaskRT) return false;
        TArray<FColor> ColPx, MaskPx;
        FIntPoint ColSz, MaskSz;
        if (!ReadRT(ColorRT, ColPx, ColSz, true) || !ReadRT(MaskRT, MaskPx, MaskSz, false) || ColSz != MaskSz) return false;
        // Mirrors M_WeaponPreviewResolved: Opacity = 1 - PreviewCoverage.A (SCS_SceneColorHDR writes 0 on hit geometry, 1 on clear background!)
        // Composite onto soft dark reader backdrop RGB(18,22,28) to inspect exact in-game cutout + anti-aliased edges!
        TArray<FColor> Comp;
        Comp.SetNumUninitialized(ColPx.Num());
        for (int32 I = 0; I < ColPx.Num(); ++I)
        {
            const float Alpha = FMath::Clamp(1.f - (float(MaskPx[I].A) / 255.f), 0.f, 1.f);
            Comp[I] = FColor(
                FMath::Clamp(FMath::RoundToInt(FMath::Lerp(18.f, float(ColPx[I].R), Alpha)), 0, 255),
                FMath::Clamp(FMath::RoundToInt(FMath::Lerp(22.f, float(ColPx[I].G), Alpha)), 0, 255),
                FMath::Clamp(FMath::RoundToInt(FMath::Lerp(28.f, float(ColPx[I].B), Alpha)), 0, 255),
                255);
        }
        TArray64<uint8> PNG;
        FImageUtils::PNGCompressImageArray(ColSz.X, ColSz.Y, Comp, PNG);
        return FFileHelper::SaveArrayToFile(PNG, *(DumpDir / FileName));
    };

    ON_SCOPE_EXIT
    {
        Report += FString::Printf(TEXT("checks=%d failures=%d\n"), Checks, Failures);
        FFileHelper::SaveStringToFile(Report, *Output);
        UE_LOG(LogTemp, Display, TEXT("COOK_MANUAL_FLOW COMPLETE checks=%d failures=%d"), Checks, Failures);
    };

    const FString OriginalCommandLine = FCommandLine::Get();
    const FString Profile = TEXT("CookingManualFlowAudit_") + FGuid::NewGuid().ToString(EGuidFormats::Digits);
    FCommandLine::Set(*(OriginalCommandLine + TEXT(" -ColdSteelProfile=") + Profile));
    auto* GI = NewObject<UGameInstance>(GEngine);
    GI->AddToRoot();
    GI->InitializeStandalone(TEXT("CookingManualFlowAuditWorld"));
    auto* World = GI->GetWorld();
    ON_SCOPE_EXIT
    {
        GI->Shutdown();
        GEngine->DestroyWorldContext(World);
        World->DestroyWorld(false);
        GI->RemoveFromRoot();
        FCommandLine::Set(*OriginalCommandLine);
    };

    auto* Model = GI->GetSubsystem<UColdSteelStatusModel>();
    auto* Cooking = GI->GetSubsystem<UColdSteelCookingSystem>();
    if (!Check(Model && Model->IsAudit() && Cooking, TEXT("isolated audit profile and cooking system"))) return 2;

    auto* Player = NewObject<ULocalPlayer>(GEngine);
    GI->AddLocalPlayer(Player, FPlatformUserId::CreateFromInternalId(0));
    auto* Controller = World->SpawnActor<APlayerController>();
    Controller->Player = Player;
    Player->PlayerController = Controller;
    World->AddController(Controller);
    if (!Check(FLocalPlayerContext(Player, World).IsValid(), TEXT("temporary world registers valid UI player context"))) return 2;

    const auto& Recipes = Cooking->Recipes();
    if (!Check(Recipes.Num() >= 4, FString::Printf(TEXT("loaded %d real cooking recipes"), Recipes.Num()))) return 2;
    {
        const bool bHasCrystal = Recipes.ContainsByPredicate([](const FCookingRecipe& R)
        {
            return R.Id == TEXT("cook_crystal_dumplings") && R.Output == TEXT("dish_crystal_dumplings") && R.MethodLabel == TEXT("蒸煮");
        });
        Check(bHasCrystal, TEXT("loaded cook_crystal_dumplings steaming recipe"));
    }

    TStrongObjectPtr<UColdSteelCookingBookPreviewWidget> Reader(CreateWidget<UColdSteelCookingBookPreviewWidget>(GI));
    if (!Check(Reader.IsValid(), TEXT("construct real UColdSteelCookingBookPreviewWidget"))) return 2;
    const TSharedRef<SWidget> ReaderSlate = Reader->TakeWidget();
    ON_SCOPE_EXIT
    {
        Reader->ReleasePreview(true);
        Reader->ReleaseSlateResources(true);
        FlushRenderingCommands();
        Reader.Reset();
    };

    const FGeometry Geometry = FGeometry::MakeRoot(FVector2D(1480.f, 1100.f), FSlateLayoutTransform());
    const auto Pump = []()
    {
        FlushAsyncLoading();
        FTickableGameObject::TickObjects(nullptr, LEVELTICK_All, false, 0.02f);
        FTaskGraphInterface::Get().ProcessThreadUntilIdle(ENamedThreads::GameThread);
        ++GFrameCounter;
    };

    Reader->Configure(Cooking, Model, NAME_None, true);
    for (int32 I = 0; I < 60 && (!Reader->Manual || !Reader->Manual->Ready()); ++I) Pump();
    if (!Check(Reader->Manual && Reader->Manual->Ready(), TEXT("async load completes and CookingManual is ready"))) return 1;

#if WITH_EDITOR
    // Finish ALL async StaticMesh & SM6 SkeletalMesh/StaticMesh shader compilations before the very first D3D12 capture!
    FAssetCompilingManager::Get().FinishAllCompilation();
    if (GShaderCompilingManager) GShaderCompilingManager->FinishAllCompilation();
#endif
    FlushRenderingCommands();

    {
        auto* DumpTex = Cast<UTexture2D>(CookingManualArtwork::ForItemOrKey(TEXT("dish_crystal_dumplings")).TryLoad());
        Check(DumpTex && DumpTex->GetSizeX() == 1024 && DumpTex->GetSizeY() == 1024 && DumpTex->CompressionSettings == TC_EditorIcon,
            FString::Printf(TEXT("T_CookIllust_dish_crystal_dumplings lossless 1024x1024: %dx%d comp=%d"),
                DumpTex ? DumpTex->GetSizeX() : 0, DumpTex ? DumpTex->GetSizeY() : 0,
                DumpTex ? int32(DumpTex->CompressionSettings) : -1));

        auto* FlourTex = Cast<UTexture2D>(CookingManualArtwork::ForItemOrKey(TEXT("flour")).TryLoad());
        Check(FlourTex && FlourTex->GetSizeX() == 512 && FlourTex->GetSizeY() == 512 && FlourTex->CompressionSettings == TC_EditorIcon,
            FString::Printf(TEXT("T_CookIllust_flour lossless 512x512: %dx%d comp=%d"),
                FlourTex ? FlourTex->GetSizeX() : 0, FlourTex ? FlourTex->GetSizeY() : 0,
                FlourTex ? int32(FlourTex->CompressionSettings) : -1));
    }

    // Verify StaticMesh binding Z clearance & SkeletalMesh material flags BEFORE rendering
    if (Reader->Manual->Parts.IsValidIndex(0) && Reader->Manual->Parts[0] && Reader->Manual->Parts[0]->GetStaticMesh())
    {
        const FBox B = Reader->Manual->Parts[0]->GetStaticMesh()->GetBoundingBox();
        Check(B.Max.Z <= 3.01f, FString::Printf(TEXT("SM_CookingManual_Binding Max.Z=%.3f <= 3.01 cm (below LeafHeight=3.05)"), B.Max.Z));
    }
    for (int32 I = 0; I < Reader->Manual->Leaves.Num(); ++I)
    {
        auto* Leaf = Reader->Manual->Leaves[I].Get();
        Check(Leaf && Leaf->SkinCacheUsage.IsValidIndex(0) && Leaf->SkinCacheUsage[0] == ESkinCacheUsage::Disabled && !Leaf->bVisibleInRayTracing && !Leaf->CastShadow,
            FString::Printf(TEXT("leaf %d disables skin cache, RT and shadows"), I));
        for (int32 Face = 0; Face < 2; ++Face)
        {
            auto* Mid = Reader->Manual->PaperMaterials[I * 2 + Face].Get();
            UMaterial* BaseMat = Mid ? Mid->GetBaseMaterial() : nullptr;
            Check(BaseMat && BaseMat->GetName() == TEXT("M_CookingManual_Paper") && BaseMat->GetUsageByFlag(MATUSAGE_SkeletalMesh),
                FString::Printf(TEXT("leaf %d face %d uses M_CookingManual_Paper with SkeletalMesh usage"), I, Face));
        }
    }

    // VERY FIRST NativeTick (Frame 0 capture!) -> immediately inspect for any Frame-0 left-page black voids!
    Reader->NativeTick(Geometry, 0.04f);
    FlushRenderingCommands();
    Check(Reader->bPrepared, TEXT("reader enters prepared state on first tick"));
    SaveRT(Reader->Target.Get(), TEXT("00_toc_frame0_capture.png"), true);

    // Inspect Frame-0 Coverage Mask over left & right folio interiors (no black holes allowed on frame 0!)
    auto VerifyFolioCoverage = [&](const FString& Label)
    {
        TArray<FColor> ColPx, MaskPx;
        FIntPoint Sz, MSz;
        if (!ReadRT(Reader->Target.Get(), ColPx, Sz, true) || !ReadRT(Reader->Mask.Get(), MaskPx, MSz, false) || Sz != MSz)
        {
            Check(false, Label + TEXT(" readback succeeded"));
            return;
        }
        auto CheckRegion = [&](float X0, float X1, float Y0, float Y1, const FString& SideName)
        {
            int32 Total = 0, Covered = 0, NonBlack = 0, WarmParchment = 0;
            const int32 IX0 = FMath::RoundToInt(X0 * Sz.X), IX1 = FMath::RoundToInt(X1 * Sz.X);
            const int32 IY0 = FMath::RoundToInt(Y0 * Sz.Y), IY1 = FMath::RoundToInt(Y1 * Sz.Y);
            for (int32 Y = IY0; Y < IY1; Y += 2)
            {
                for (int32 X = IX0; X < IX1; X += 2)
                {
                    ++Total;
                    const FColor& M = MaskPx[Y * Sz.X + X];
                    const FColor& C = ColPx[Y * Sz.X + X];
                    if (M.A < 128) ++Covered;
                    if (C.R > 25 || C.G > 25 || C.B > 25) ++NonBlack;
                    // Real warm parchment has R > B (WorldGridMaterial grey checkerboard has R == G == B!)
                    if (int32(C.R) - int32(C.B) >= 12 && C.R > 80) ++WarmParchment;
                }
            }
            const float CovPct = Total > 0 ? (100.f * Covered / Total) : 0.f;
            const float LitPct = Total > 0 ? (100.f * NonBlack / Total) : 0.f;
            const float WarmPct = Total > 0 ? (100.f * WarmParchment / Total) : 0.f;
            int32 VeryDark = 0;
            for (int32 Y = IY0; Y < IY1; Y += 2)
                for (int32 X = IX0; X < IX1; X += 2)
                {
                    const FColor& C = ColPx[Y * Sz.X + X];
                    if ((int32(C.R) + int32(C.G) + int32(C.B)) / 3 < 48) ++VeryDark;
                }
            const float DarkPct = Total > 0 ? (100.f * VeryDark / Total) : 0.f;
            Check(CovPct >= 98.f && LitPct >= 95.f && WarmPct >= 60.f && DarkPct < 2.0f,
                FString::Printf(TEXT("%s %s coverage=%.1f%% lit=%.1f%% warm=%.1f%% dark<48=%.1f%%"),
                    *Label, *SideName, CovPct, LitPct, WarmPct, DarkPct));
        };
        CheckRegion(0.12f, 0.45f, 0.22f, 0.88f, TEXT("LEFT_PAGE"));
        CheckRegion(0.55f, 0.88f, 0.22f, 0.88f, TEXT("RIGHT_PAGE"));
    };

    VerifyFolioCoverage(TEXT("Frame0_TOC"));

    auto SettleAndDump = [&](const FString& BaseTag, bool bCheckPages = true)
    {
        for (int32 S = 0; S < 4; ++S)
        {
            Pump();
            Reader->SettleRemaining = 0.5f;
            Reader->CaptureClock = 1.f;
            Reader->NativeTick(Geometry, 0.05f);
            FlushRenderingCommands();
        }
        SaveRT(Reader->Target.Get(), BaseTag + TEXT("_capture.png"), true);
        SaveRT(Reader->Mask.Get(), BaseTag + TEXT("_mask.png"), false);
        SaveComposited(Reader->Target.Get(), Reader->Mask.Get(), BaseTag + TEXT("_composited.png"));
        if (Reader->Manual->PageTargets.IsValidIndex(Reader->Manual->CurrentTarget))
        {
            auto* PageRT = Reader->Manual->PageTargets[Reader->Manual->CurrentTarget].Get();
            SaveRT(PageRT, BaseTag + TEXT("_page_rt.png"), false);
            TArray<FColor> Px;
            FIntPoint Sz;
            if (ReadRT(PageRT, Px, Sz, false))
            {
                int32 NonBlack = 0;
                for (int32 I = 0; I < Px.Num(); I += 16)
                {
                    if (Px[I].R > 20 || Px[I].G > 20 || Px[I].B > 20) ++NonBlack;
                }
                const float Pct = 100.f * NonBlack / FMath::Max(1, Px.Num() / 16);
                Check(Pct > 80.f, FString::Printf(TEXT("%s PageRT non-black=%.1f%%"), *BaseTag, Pct));
            }
        }
        if (bCheckPages) VerifyFolioCoverage(BaseTag);
    };

    // 1. Settled TOC Spread
    SettleAndDump(TEXT("01_toc"));

    // 2. Every Recipe Spread (Tomato & Eggs, Vegetable Meat Soup, etc.)
    for (int32 EIdx = 0; EIdx < Reader->IndexEntries.Num(); ++EIdx)
    {
        const auto& Entry = Reader->IndexEntries[EIdx];
        Reader->TurnTo(Entry.TargetSpread);
        Reader->NativeTick(Geometry, 1.f);
        FlushRenderingCommands();
        const FString Tag = FString::Printf(TEXT("02_recipe_%02d_%s"), EIdx + 1, *Entry.RecipeId.ToString());
        SettleAndDump(Tag);
    }

    // 3. Mid-Turn 3D Physical Leaf Captures (28% and 62% drag progress from spread 1 -> spread 2!)
    if (Reader->Contents.Num() >= 3)
    {
        Reader->TurnTo(1);
        Reader->NativeTick(Geometry, 1.f);
        FlushRenderingCommands();
        if (Check(Reader->Manual->BeginPageDrag(Reader->ReaderView(2), 1), TEXT("begin physical forward page drag")))
        {
            Reader->Manual->DragPage(0.28f);
            SettleAndDump(TEXT("03_midturn_28pct"), false);
            Reader->Manual->DragPage(0.62f);
            SettleAndDump(TEXT("04_midturn_62pct"), false);
            Reader->Manual->ReleasePage(true);
            Reader->NativeTick(Geometry, 1.f);
            FlushRenderingCommands();
            SettleAndDump(TEXT("05_postturn_landed"));
        }
    }

    // 4. Reverse Turn & Bookmark Jumps
    Reader->TurnToLast();
    Reader->NativeTick(Geometry, 1.f);
    FlushRenderingCommands();
    Check(Reader->RequestedPage == Reader->Contents.Num() - 1, TEXT("TurnToLast jumps to final spread"));

    Reader->TurnToContents();
    Reader->NativeTick(Geometry, 1.f);
    FlushRenderingCommands();
    Check(Reader->RequestedPage == 0, TEXT("TurnToContents returns cleanly to TOC"));
    SettleAndDump(TEXT("06_return_toc"));

    // 5. Real D3D12 Clarity Resolution + Slate-over-3D Tutorial Gold Hover Frame Verification
    {
        if (Reader->Manual && Reader->Manual->PageTargets.IsValidIndex(Reader->Manual->CurrentTarget))
        {
            auto* PageRT = Reader->Manual->PageTargets[Reader->Manual->CurrentTarget].Get();
            Check(PageRT && PageRT->SizeX == 3072 && PageRT->SizeY == 2304 && PageRT->bAutoGenerateMips,
                FString::Printf(TEXT("PageRT 3K clarity + mips: %dx%d autoMips=%d"),
                    PageRT ? PageRT->SizeX : 0, PageRT ? PageRT->SizeY : 0, PageRT ? int32(PageRT->bAutoGenerateMips) : 0));
        }
        Check(Reader->Target && Reader->Target->SizeX >= 2220 && Reader->Target->SizeY >= 1650 && Reader->Target->bAutoGenerateMips,
            FString::Printf(TEXT("Capture Target 1.5x 1:1 supersample + mips: %dx%d autoMips=%d"),
                Reader->Target ? Reader->Target->SizeX : 0, Reader->Target ? Reader->Target->SizeY : 0,
                Reader->Target ? int32(Reader->Target->bAutoGenerateMips) : 0));

        FWidgetRenderer HoverRenderer(true, true);
        UTextureRenderTarget2D* SlateRT = FWidgetRenderer::CreateTargetFor(FVector2D(1480.f, 1100.f), TF_Bilinear, false);
        ON_SCOPE_EXIT
        {
            if (SlateRT) SlateRT->ReleaseResource();
        };
        auto TestHoverCapture = [&](int32 BmIdx, int32 RowIdx, const FString& FileTag, const FString& Label)
        {
            Reader->HoveredBookmark = BmIdx;
            Reader->HoveredContentsRow = RowIdx;
            Reader->UpdateBookmarks();
            Reader->SettleRemaining = 0.25f;
            Reader->CaptureClock = 1.f;
            Reader->NativeTick(Geometry, 0.05f);
            FlushRenderingCommands();

            FVector2D RMin = FVector2D::ZeroVector, RMax = FVector2D::ZeroVector;
            bool bIsBm = false;
            const bool bHasRect = Reader->GetActiveHoverRect(FVector2D(1480.f, 1100.f), RMin, RMax, bIsBm);
            Check(bHasRect && (RMax.X - RMin.X) > 40.f && (RMax.Y - RMin.Y) > 40.f && bIsBm == (BmIdx != INDEX_NONE),
                FString::Printf(TEXT("%s hover rect valid [%.0f,%.0f..%.0f,%.0f]"), *Label, RMin.X, RMin.Y, RMax.X, RMax.Y));

            if (SlateRT && Reader->BookHostWidget.IsValid())
            {
                HoverRenderer.DrawWidget(SlateRT, Reader->BookHostWidget.ToSharedRef(), FVector2D(1480.f, 1100.f), 0.f);
                FlushRenderingCommands();
                SaveRT(SlateRT, FileTag + TEXT(".png"), false);

                TArray<FColor> Px;
                FIntPoint Sz;
                if (ReadRT(SlateRT, Px, Sz, false) && bHasRect)
                {
                    int32 GoldEdgeHits = 0;
                    const int32 X0 = FMath::Clamp(FMath::RoundToInt(RMin.X), 0, Sz.X - 1);
                    const int32 X1 = FMath::Clamp(FMath::RoundToInt(RMax.X), 0, Sz.X - 1);
                    const int32 Y0 = FMath::Clamp(FMath::RoundToInt(RMin.Y), 0, Sz.Y - 1);
                    const int32 Y1 = FMath::Clamp(FMath::RoundToInt(RMax.Y), 0, Sz.Y - 1);
                    auto SampleBand = [&](int32 SX, int32 SY)
                    {
                        for (int32 DY = -2; DY <= 2; ++DY)
                        {
                            const int32 YY = FMath::Clamp(SY + DY, 0, Sz.Y - 1);
                            const FColor& C = Px[YY * Sz.X + SX];
                            // Covers full breathing sine range [HUDGold..GoldHot] on both parchment & dark backdrop
                            if (C.R >= 140 && C.G >= 100 && C.R > C.B + 35) { ++GoldEdgeHits; return; }
                        }
                    };
                    for (int32 X = X0; X <= X1; X += 4) { SampleBand(X, Y0); SampleBand(X, Y1); }
                    Check(GoldEdgeHits >= 12, FString::Printf(TEXT("%s rendered tutorial gold border pixels=%d"), *Label, GoldEdgeHits));
                }
            }
        };

        TestHoverCapture(INDEX_NONE, 0, TEXT("07_hover_toc_row0"), TEXT("Hover TOC Row0"));
        TestHoverCapture(0, INDEX_NONE, TEXT("08_hover_bookmark_home"), TEXT("Hover Left Bookmark (Home/TOC)"));
        TestHoverCapture(1, INDEX_NONE, TEXT("09_hover_bookmark_last"), TEXT("Hover Right Bookmark (Last)"));
        Reader->HoveredBookmark = INDEX_NONE;
        Reader->HoveredContentsRow = INDEX_NONE;
        Reader->UpdateBookmarks();
    }

    // 6. Town Global Warehouse vs Out-of-Town Backpack-Only Pantry Audit (fresh vs expired vs split bag+warehouse + visual + deduction!)
    {
        auto P = Model->Snapshot();
        P.Items.Reset();
        P.LearnedSkills.AddUnique(TEXT("cooking"));
        const FFoodClockSample NowClock = ColdSteelFood::Clock(Model);
        int32 NextBagCell = 0;
        int32 NextWhCell = 0;
        auto AddTestItem = [&](const TCHAR* Def, int64 Cnt, int32 Place, bool bExpired)
        {
            FColdSteelItem It = Model->CreateItem(Def, Cnt);
            It.Place = Place;
            It.Container.Reset();
            It.Cell = (Place == 4) ? NextWhCell : NextBagCell;
            if (Place == 4) NextWhCell += FMath::Max(1, It.Width);
            else NextBagCell += FMath::Max(1, It.Width);
            if (ColdSteelFood::LifetimeDays(It) > 0.)
            {
                const double Age = bExpired ? (ColdSteelFood::LifetimeDays(It) + 2.0) : 0.1;
                ColdSteelFood::Stamp(It, NowClock, Age);
            }
            P.Items.Add(MoveTemp(It));
        };
        // Split perishable egg (spoilDays=5): 1 fresh in bag, 2 fresh in main warehouse, 5 EXPIRED in warehouse (must be excluded!)
        AddTestItem(TEXT("egg"), 1, 0, false);
        AddTestItem(TEXT("egg"), 2, 4, false);
        AddTestItem(TEXT("egg"), 5, 4, true);
        // Tomato + seasonings ONLY in main warehouse!
        AddTestItem(TEXT("tomato"), 2, 4, false);
        AddTestItem(TEXT("seasoning_oil"), 1, 4, false);
        AddTestItem(TEXT("seasoning_salt"), 1, 4, false);
        const bool bCommitted = Model->CommitState(MoveTemp(P));
        Check(bCommitted, FString::Printf(TEXT("pantry test profile committed items=%d"), Model->Items().Num()));

        const FName EggRecipe(TEXT("cook_tomato_scrambled_eggs"));
        FString ReasonTown, ReasonWild;
        const int64 EggTown = Cooking->FreshIngredientCount(Model, TEXT("egg"), true);
        const int64 EggWild = Cooking->FreshIngredientCount(Model, TEXT("egg"), false);
        const int64 EggWh   = Cooking->FreshWarehouseIngredientCount(Model, TEXT("egg"));
        const int64 TomTown = Cooking->FreshIngredientCount(Model, TEXT("tomato"), true);
        const int64 TomWild = Cooking->FreshIngredientCount(Model, TEXT("tomato"), false);
        const bool bCanTown = Cooking->CanCook(Model, EggRecipe, ReasonTown, true);
        const bool bCanWild = Cooking->CanCook(Model, EggRecipe, ReasonWild, false);

        Check(EggTown == 3 && EggWild == 1 && EggWh == 2,
            FString::Printf(TEXT("pantry split+expiry: egg town=%lld wild=%lld wh=%lld (expected 3/1/2)"), EggTown, EggWild, EggWh));
        Check(TomTown == 2 && TomWild == 0,
            FString::Printf(TEXT("pantry warehouse-only: tomato town=%lld wild=%lld (expected 2/0)"), TomTown, TomWild));
        Check(bCanTown && !bCanWild,
            FString::Printf(TEXT("CanCook town=%d wild=%d (expected 1/0)"), int32(bCanTown), int32(bCanWild)));

        // Spawn a real Tavern cooking station to verify IsLocationInTownSupplyZone, live UI town rendering & bag-first->warehouse deduction!
        AHillsTavernCookingStation* TavernStation = World->SpawnActor<AHillsTavernCookingStation>();
        if (TavernStation)
        {
            TavernStation->Configure(FName(TEXT("cooking_workbench")), FIntVector::ZeroValue, 0, nullptr, nullptr, nullptr);
        }
        Check(TavernStation != nullptr && Cooking->CanUseWarehouseSupply(TavernStation),
            TEXT("AHillsTavernCookingStation enables town global warehouse supply"));
        if (TavernStation)
        {
            const bool bOpened = Cooking->OpenSession(TavernStation);
            Check(bOpened && Cooking->CanUseWarehouseSupply(), TEXT("OpenSession binds TavernStation with town global supply"));
            Reader->Configure(Cooking, Model, NAME_None, true);
            Reader->RefreshPantryState();
            SettleAndDump(TEXT("10_toc_town_warehouse"));
            // Jump to Tomato Scrambled Eggs spread (spread index 2) and dump Town Warehouse PageRT!
            Reader->TurnTo(2);
            Reader->NativeTick(Geometry, 1.f);
            FlushRenderingCommands();
            SettleAndDump(TEXT("11_recipe_town_warehouse"));

            int32 OutQuality = 0, OutNewXp = 0;
            FString CookMsg;
            const bool bCooked = Cooking->ExecuteAuthoritativeCook(Model, EggRecipe, 88, OutQuality, OutNewXp, CookMsg, TavernStation);
            int64 SpoiledWhLeft = 0;
            int64 DishCount = 0;
            for (const auto& It : Model->Items())
            {
                if (It.Place == 4 && It.Container.IsEmpty()
                    && (It.Definition == TEXT("spoiled_food") || It.Definition == TEXT("egg")))
                {
                    SpoiledWhLeft += It.Count;
                }
                if (It.Definition == TEXT("dish_tomato_scrambled_eggs") && It.Place == 0) DishCount += It.Count;
            }
            const int64 FreshTomAfter = Cooking->FreshIngredientCount(Model, TEXT("tomato"), true);
            const int64 FreshEggAfter = Cooking->FreshIngredientCount(Model, TEXT("egg"), true);
            Check(bCooked && FreshTomAfter == 0 && FreshEggAfter == 0 && SpoiledWhLeft == 5 && DishCount == 1,
                FString::Printf(TEXT("town authoritative cook deduction: ok=%d freshTom=%lld freshEgg=%lld spoiledWhLeft=%lld dish=%lld (%s)"),
                    int32(bCooked), FreshTomAfter, FreshEggAfter, SpoiledWhLeft, DishCount, *CookMsg));
            Cooking->CloseSession();
            TavernStation->Destroy();
        }
    }

    // 7. Dynamic Real Stat Effect Display Audit (zero invented buff jargon across recipes, TOC & active HUD buffs!)
    {
        static const TCHAR* const ForbiddenJargon[] = {
            TEXT("劲力"), TEXT("轻步"), TEXT("灵韵"), TEXT("舒气"), TEXT("强体"), TEXT("回气")
        };
        auto ContainsJargon = [&](const FString& Text) -> bool
        {
            for (const TCHAR* Term : ForbiddenJargon)
            {
                if (Text.Contains(Term)) return true;
            }
            return false;
        };

        bool bAllRecipesClean = true;
        for (const FCookingRecipe& R : Cooking->Recipes())
        {
            for (const FCookingBuffPreview& B : R.Buffs)
            {
                const FString Canonical = UColdSteelCookingSystem::StatEffectDisplayName(B.StatKey);
                const FString Formatted = UColdSteelCookingSystem::FormatBuffEffectText(B.StatKey, B.Magnitude);
                if (B.DisplayName != Canonical || ContainsJargon(B.DisplayName) || ContainsJargon(Formatted))
                {
                    bAllRecipesClean = false;
                    UE_LOG(LogTemp, Warning, TEXT("COOK_MANUAL_FLOW buff jargon/mismatch recipe=%s stat=%s disp=%s fmt=%s"),
                        *R.Id.ToString(), *B.StatKey.ToString(), *B.DisplayName, *Formatted);
                }
            }
        }
        Check(bAllRecipesClean, TEXT("all loaded recipes derive real stat display names with zero invented jargon"));

        bool bAllTocClean = true;
        for (const auto& Entry : Reader->IndexEntries)
        {
            if (ContainsJargon(Entry.Meta))
            {
                bAllTocClean = false;
                UE_LOG(LogTemp, Warning, TEXT("COOK_MANUAL_FLOW TOC jargon recipe=%s meta=%s"),
                    *Entry.RecipeId.ToString(), *Entry.Meta);
            }
        }
        Check(bAllTocClean && Reader->IndexEntries.Num() >= 4,
            FString::Printf(TEXT("TOC entries (%d) display real stat effects with zero invented jargon"), Reader->IndexEntries.Num()));

        const auto* CrystalToc = Reader->IndexEntries.FindByPredicate([](const FCookingManualContentsEntry& E)
        {
            return E.RecipeId == TEXT("cook_crystal_dumplings");
        });
        Check(CrystalToc && CrystalToc->Meta.Contains(TEXT("蒸煮")) && CrystalToc->Meta.Contains(TEXT("物理伤害")) && CrystalToc->Meta.Contains(TEXT("暴击率")),
            FString::Printf(TEXT("TOC includes cook_crystal_dumplings cleanly: meta=[%s] folio=%d"),
                CrystalToc ? *CrystalToc->Meta : TEXT("MISSING"), CrystalToc ? CrystalToc->FirstFolio : 0));

        // Verify exact formatting for existing AND future dynamic stat keys!
        const FString FmtStamMax  = UColdSteelCookingSystem::FormatBuffEffectText(TEXT("maxStaminaPercent"), 12.f);
        const FString FmtStamRec  = UColdSteelCookingSystem::FormatBuffEffectText(TEXT("staminaRecoveryPercent"), 14.f);
        const FString FmtPhysAtk  = UColdSteelCookingSystem::FormatBuffEffectText(TEXT("physicalAttackPercent"), 8.f);
        const FString FmtPhysDmg  = UColdSteelCookingSystem::FormatBuffEffectText(TEXT("physicalDamagePercent"), 10.f);
        const FString FmtMoveSpd  = UColdSteelCookingSystem::FormatBuffEffectText(TEXT("moveSpeedPercent"), 6.f);
        const FString FmtMagicDmg = UColdSteelCookingSystem::FormatBuffEffectText(TEXT("magicDamagePercent"), 8.f);
        const FString FmtFutureHp = UColdSteelCookingSystem::FormatBuffEffectText(TEXT("maxHpPercent"), 15.f);
        const FString FmtFutureCrit = UColdSteelCookingSystem::FormatBuffEffectText(TEXT("critPercent"), 5.5f);
        const FString FmtCrystalCrit = UColdSteelCookingSystem::FormatBuffEffectText(TEXT("critPercent"), 8.f);
        const FString FmtFutureRegen = UColdSteelCookingSystem::FormatBuffEffectText(TEXT("hpRegenPerSec"), 3.f);
        const FString FmtFutureDR = UColdSteelCookingSystem::FormatBuffEffectText(TEXT("damageTakenPercent"), -8.f);
        Check(FmtStamMax == TEXT("体力上限 +12%")
            && FmtStamRec == TEXT("体力恢复 +14%")
            && FmtPhysAtk == TEXT("物理攻击 +8%")
            && FmtPhysDmg == TEXT("物理伤害 +10%")
            && FmtMoveSpd == TEXT("移动速度 +6%")
            && FmtMagicDmg == TEXT("法术伤害 +8%")
            && FmtFutureHp == TEXT("生命上限 +15%")
            && FmtFutureCrit == TEXT("暴击率 +5.5%")
            && FmtCrystalCrit == TEXT("暴击率 +8%")
            && FmtFutureRegen == TEXT("生命恢复 +3/秒")
            && FmtFutureDR == TEXT("受到伤害 -8%"),
            FString::Printf(TEXT("dynamic buff formatting exact: [%s | %s | %s | %s | %s | %s]"),
                *FmtStamMax, *FmtPhysDmg, *FmtCrystalCrit, *FmtFutureHp, *FmtFutureCrit, *FmtFutureDR));
    }

    // 8. Chef Apprenticeship Step-1 & Full Progression + Server Patrol Freeze + Real PIE Save Read-Only Check
    {
        FActorSpawnParameters SpawnParams;
        SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        AFPSGAMECharacter* TestPawn = World->SpawnActor<AFPSGAMECharacter>(FVector(0.f, 0.f, 100.f), FRotator::ZeroRotator, SpawnParams);
        AVillageTavernChef* TestChef = World->SpawnActor<AVillageTavernChef>(FVector(120.f, 0.f, 100.f), FRotator(0.f, 180.f, 0.f), SpawnParams);
        ON_SCOPE_EXIT
        {
            if (TestChef) TestChef->Destroy();
            if (TestPawn) TestPawn->Destroy();
        };
        Check(TestPawn != nullptr && TestChef != nullptr, TEXT("spawn test player pawn and AVillageTavernChef"));
        if (TestPawn && TestChef)
        {
            Controller->Possess(TestPawn);
            Model->AttachPawn(TestPawn);

            // Verify authority conversation patrol pause on AVillageTavernChef
            TestChef->SetConversationParticipant(Controller, true);
            const bool bPausedOn = TestChef->HasActiveAuthorityTalker();
            TestChef->SetConversationParticipant(Controller, false);
            const bool bPausedOff = !TestChef->HasActiveAuthorityTalker();
            Check(bPausedOn && bPausedOff, TEXT("AVillageTavernChef tracks authority conversation talkers cleanly"));

            // Verify active HUD status effects sanitize legacy saved jargon AND eliminate raw English StatKey!
            if (auto* Survival = TestPawn->FindComponentByClass<UFPSSurvivalComponent>())
            {
                if (auto* Effects = TestPawn->FindComponentByClass<UStatusEffectsComponent>())
                {
                    FFPSSurvivalState SurvState = Survival->GetState();
                    FFPSFoodBuffSlot LegacySlot;
                    LegacySlot.BuffId = TEXT("dish_veg_meat_soup_stam_max");
                    LegacySlot.DisplayName = TEXT("蔬菜肉汤 · 强体"); // legacy saved jargon
                    LegacySlot.StatKey = TEXT("maxStaminaPercent");
                    LegacySlot.Magnitude = 13.8f;
                    LegacySlot.DurationSeconds = 600.f;
                    LegacySlot.RemainingSeconds = 540.f;
                    LegacySlot.QualityTier = 1;
                    SurvState.ActivateDishBuff(LegacySlot);
                    Survival->RestoreState(SurvState);

                    const TArray<FStatusEffectView> Views = Effects->Snapshot();
                    const FStatusEffectView* Found = Views.FindByPredicate([](const FStatusEffectView& V)
                    {
                        return V.Type == TEXT("dish_veg_meat_soup_stam_max");
                    });
                    const bool bHudClean = Found
                        && Found->Name == TEXT("蔬菜肉汤 · 体力上限（精制）")
                        && Found->Description.Contains(TEXT("体力上限 +13.8%"))
                        && !Found->Name.Contains(TEXT("强体"))
                        && !Found->Description.Contains(TEXT("maxStaminaPercent"));
                    Check(bHudClean, FString::Printf(TEXT("HUD StatusEffects sanitizes legacy dish buff: name=[%s] desc=[%s]"),
                        Found ? *Found->Name : TEXT("MISSING"), Found ? *Found->Description : TEXT("MISSING")));
                }
            }

            // A) Clean Profile Step-1 -> StirFry -> Simmer -> Claim 2x2 《主厨手记》
            {
                auto CleanP = Model->Snapshot();
                CleanP.Items.Reset();
                CleanP.LearnedSkills.Remove(TEXT("cooking"));
                ChefApprenticeship::Reset(CleanP);
                Check(Model->CommitState(MoveTemp(CleanP)), TEXT("reset clean chef apprenticeship profile"));
                Check(ChefApprenticeship::Stage(Model->ProfileView()) == ChefApprenticeship::EStage::NotStarted
                    && !ChefApprenticeship::HasLearnedCookingSkill(Model->ProfileView())
                    && ChefApprenticeship::CanInteractAction(Model),
                    TEXT("chef step-1 precondition: NotStarted, unlearned, CanInteractAction=true"));

                FString AcceptReason;
                const bool bAccepted = ChefApprenticeship::Accept(Model, FString(), AcceptReason);
                const auto StageAfterAccept = ChefApprenticeship::Stage(Model->ProfileView());
                const bool bLearnedNow = ChefApprenticeship::HasLearnedCookingSkill(Model->ProfileView());
                const int64 HaveTom = Cooking->FreshIngredientCount(Model, TEXT("tomato"), false);
                const int64 HaveEgg = Cooking->FreshIngredientCount(Model, TEXT("egg"), false);
                const int64 HaveSteak = Cooking->FreshIngredientCount(Model, TEXT("raw_large_steak"), false);
                const int64 HavePot = Cooking->FreshIngredientCount(Model, TEXT("potato"), false);
                const int64 HaveOil = Cooking->FreshIngredientCount(Model, TEXT("seasoning_oil"), false);
                const int64 HaveSalt = Cooking->FreshIngredientCount(Model, TEXT("seasoning_salt"), false);
                Check(bAccepted && StageAfterAccept == ChefApprenticeship::EStage::ActiveBoth && bLearnedNow
                    && HaveTom >= 3 && HaveEgg >= 3 && HaveSteak >= 2 && HavePot >= 1 && HaveOil >= 1 && HaveSalt >= 2
                    && !ChefApprenticeship::CanInteractAction(Model),
                    FString::Printf(TEXT("chef step-1 Accept ok=%d stage=%d learned=%d kit=[%lld,%lld,%lld,%lld,%lld,%lld] msg=[%s]"),
                        int32(bAccepted), int32(StageAfterAccept), int32(bLearnedNow),
                        HaveTom, HaveEgg, HaveSteak, HavePot, HaveOil, HaveSalt, *AcceptReason));

                // Progress StirFry -> SimmerStew -> Claim 《主厨手记》
                auto ProgP = Model->Snapshot();
                ChefApprenticeship::RecordDishCooked(ProgP, ECookingMethod::StirFry, ChefApprenticeship::StirFryRecipe);
                const auto AfterStir = ChefApprenticeship::Stage(ProgP);
                ChefApprenticeship::RecordDishCooked(ProgP, ECookingMethod::SimmerStew, ChefApprenticeship::SimmerRecipe);
                const auto AfterSimmer = ChefApprenticeship::Stage(ProgP);
                Check(Model->CommitState(MoveTemp(ProgP))
                    && AfterStir == ChefApprenticeship::EStage::StirFryDone
                    && AfterSimmer == ChefApprenticeship::EStage::ReadyToClaim
                    && ChefApprenticeship::CanInteractAction(Model),
                    TEXT("chef quest advances ActiveBoth -> StirFryDone -> ReadyToClaim"));

                FString ClaimReason;
                const bool bClaimed = ChefApprenticeship::Accept(Model, FString(), ClaimReason);
                const bool bHasManual = Model->Items().ContainsByPredicate([](const FColdSteelItem& It)
                {
                    return It.Definition == ChefApprenticeship::ManualItemId && It.Place == 0 && It.Width == 2 && It.Height == 2;
                });
                Check(bClaimed && ChefApprenticeship::Stage(Model->ProfileView()) == ChefApprenticeship::EStage::Complete && bHasManual,
                    FString::Printf(TEXT("chef quest claims 2x2 cooking_manual: ok=%d stage=%d manual=%d msg=[%s]"),
                        int32(bClaimed), int32(ChefApprenticeship::Stage(Model->ProfileView())), int32(bHasManual), *ClaimReason));
            }

            // B) Isolated Read-Only Copy of User's Real PIE Save (NEVER mutates user's PIE save slot!)
            const FString UserPieSlot = TEXT("ColdSteelPlayer_PIE_0_B");
            if (UGameplayStatics::DoesSaveGameExist(UserPieSlot, 0))
            {
                if (auto* PieSave = Cast<UColdSteelProfileSave>(UGameplayStatics::LoadGameFromSlot(UserPieSlot, 0)))
                {
                    FColdSteelProfile PieCopy = PieSave->Profile;
                    // Run in isolated audit slot (ColdSteel_AuditSession) so user's PIE save is untouched.
                    const bool bAdopted = Model->CommitState(MoveTemp(PieCopy));
                    Check(bAdopted, FString::Printf(TEXT("isolated copy of %s commits cleanly: msg=[%s]"),
                        *UserPieSlot, *Model->ResultMessage()));
                    if (bAdopted && ChefApprenticeship::Stage(Model->ProfileView()) == ChefApprenticeship::EStage::NotStarted)
                    {
                        FString PieAcceptMsg;
                        const bool bPieAccepted = ChefApprenticeship::Accept(Model, FString(), PieAcceptMsg);
                        Check(bPieAccepted && ChefApprenticeship::Stage(Model->ProfileView()) == ChefApprenticeship::EStage::ActiveBoth,
                            FString::Printf(TEXT("chef step-1 Accept on isolated %s copy: ok=%d stage=%d msg=[%s]"),
                                *UserPieSlot, int32(bPieAccepted), int32(ChefApprenticeship::Stage(Model->ProfileView())), *PieAcceptMsg));
                    }
                }
            }
        }
    }

    return Failures ? 1 : 0;
}
