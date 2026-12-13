// Source/FPSGAME/UI/ColdSteelNpcDialogueFrame.cpp | UTF-8 LF SHA-256: 2780749942a03e418257f3b9ac8b50655d87d2e44a535027a7410c2cf5ae456a

// L72-L91
    const TWeakObjectPtr<const UUserWidget> WeakOwner(this);
    const float Reserved = RightReservedWidth;
    auto Grid = MakeAdaptiveChoiceGrid(
        Buttons,
        FMath::Max(164.f, MinSlotWidth),
        /*MaxColumns=*/4,
        TAttribute<float>::CreateLambda([WeakOwner, Reserved]
        {
            return FMath::Max(220.f, ComputeShellMetricsFor(WeakOwner.Get(), EDialogueLayout::Npc).InnerContentWidth - Reserved);
        }),
        ChoiceHeight,
        FVector2D(8.f, 8.f),
        /*bStretchShortRow=*/Buttons.Num() > 2);

    if (Buttons.Num() > 3)
    {
        return MakeBoundedChoiceDeck(Grid, this, EDialogueLayout::TallNpc, /*bShowTopRule=*/false);
    }
    return Grid;
}

// L93-L112
TSharedRef<SWidget> UColdSteelNpcDialogue::BuildTwoColumnChoiceGrid(const TArray<TSharedRef<SButton>>& Buttons, float MinSlotWidth, float RightReservedWidth)
{
    if (Buttons.IsEmpty()) return SNew(SSpacer);

    const TWeakObjectPtr<const UUserWidget> WeakOwner(this);
    const float Reserved = RightReservedWidth;
    auto Grid = MakeAdaptiveChoiceGrid(
        Buttons,
        FMath::Max(210.f, MinSlotWidth),
        /*MaxColumns=*/2,
        TAttribute<float>::CreateLambda([WeakOwner, Reserved]
        {
            return FMath::Max(220.f, ComputeShellMetricsFor(WeakOwner.Get(), EDialogueLayout::TallNpc).InnerContentWidth - Reserved);
        }),
        ChoiceHeight,
        FVector2D(8.f, 8.f),
        /*bStretchShortRow=*/true);

    return MakeBoundedChoiceDeck(Grid, this, EDialogueLayout::TallNpc, /*bShowTopRule=*/false);
}

// L245-L255
    const bool bTallPage = Page == ArtisanLessonPage || Page == HolyLightPage || Page == LumberMillPage
        || Page == QuarryPage || Page == IronMinePage || Page == MageRescuePage || Page == ScientistRescuePage || Page == IntelPage
        || (Page == MainPage && ActiveMainActions.Num() > 4);

    FDialogueShellSpec ShellSpec;
    ShellSpec.DisplayName = Profile->DisplayName ? Profile->DisplayName : TEXT("");
    ShellSpec.RoleTag = Profile->RoleTag ? Profile->RoleTag : TEXT("");
    ShellSpec.Breadcrumb = CurrentBreadcrumb(*Profile);
    ShellSpec.Accent = EDialogueAccent::Gold;
    ShellSpec.Layout = bTallPage ? EDialogueLayout::TallNpc : EDialogueLayout::Npc;
    ShellSpec.bShowHeaderExit = (Page == MainPage);
