#include "SColdSteelWorldMap.h"
#include "ColdSteelTextToolTip.h"
#include "ColdSteelWorldMapData.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelUIAudio.h"
#include "SColdSteelMapMarkerEditor.h"
#include "../Dungeons/DungeonRoomSubsystem.h"
#include "../Dungeons/DungeonRunSubsystem.h"
#include "Engine/Level.h"
#include "Engine/World.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SComboButton.h"
#include "Widgets/Layout/SBackgroundBlur.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace ColdSteelCartography
{
    static FLinearColor WithAlpha(const FLinearColor& Base, float Alpha)
    {
        return FLinearColor(Base.R, Base.G, Base.B, FMath::Clamp(Alpha, 0.f, 1.f));
    }

    static void BuildRing(FVector2D Center, double Radius, int32 Segments, TArray<FVector2D>& Out)
    {
        Out.Reset(Segments + 1);
        for (int32 I = 0; I <= Segments; ++I)
        {
            const double A = (2.0 * PI * I) / Segments;
            Out.Emplace(Center.X + FMath::Cos(A) * Radius, Center.Y + FMath::Sin(A) * Radius);
        }
    }

    static FVector2D CatmullRom2D(FVector2D P0, FVector2D P1, FVector2D P2, FVector2D P3, double T)
    {
        const double T2 = T * T;
        const double T3 = T2 * T;
        return 0.5 * ((2.0 * P1)
            + (-P0 + P2) * T
            + (2.0 * P0 - 5.0 * P1 + 4.0 * P2 - P3) * T2
            + (-P0 + 3.0 * P1 - 3.0 * P2 + P3) * T3);
    }

    static void BuildSmoothCurve(const TArray<FVector2D>& Raw, int32 SubSteps, TArray<FVector2D>& Out)
    {
        Out.Reset();
        const int32 N = Raw.Num();
        if (N < 2) return;
        if (N == 2 || SubSteps <= 1)
        {
            Out = Raw;
            return;
        }
        Out.Reserve((N - 1) * SubSteps + 1);
        for (int32 I = 0; I < N - 1; ++I)
        {
            const FVector2D P0 = Raw[FMath::Max(0, I - 1)];
            const FVector2D P1 = Raw[I];
            const FVector2D P2 = Raw[I + 1];
            const FVector2D P3 = Raw[FMath::Min(N - 1, I + 2)];
            for (int32 S = 0; S < SubSteps; ++S)
            {
                Out.Add(CatmullRom2D(P0, P1, P2, P3, double(S) / double(SubSteps)));
            }
        }
        Out.Add(Raw.Last());
    }


    struct FRouteSilkCanvas
    {
        const FSlateRenderTransform& RenderTransform;
        TArray<FSlateVertex> Vertices;
        TArray<SlateIndex> Indices;

        explicit FRouteSilkCanvas(const FSlateRenderTransform& InTransform, int32 ReserveVerts = 4096)
            : RenderTransform(InTransform)
        {
            Vertices.Reserve(ReserveVerts);
            Indices.Reserve(ReserveVerts * 4);
        }

        int32 Emit(FVector2D P, const FLinearColor& C)
        {
            const int32 Idx = Vertices.Num();
            Vertices.Add(FSlateVertex::Make<ESlateVertexRounding::Disabled>(
                RenderTransform, FVector2f(float(P.X), float(P.Y)), FVector2f(0.5f, 0.5f), C.ToFColor(true)));
            return Idx;
        }

        void Quad(int32 A, int32 B, int32 C, int32 D)
        {
            Indices.Append({SlateIndex(A), SlateIndex(B), SlateIndex(C), SlateIndex(C), SlateIndex(B), SlateIndex(D)});
        }

        void AddConvexPoly(TArrayView<const FVector2D> Pts, const FLinearColor& Color)
        {
            const int32 N = Pts.Num();
            if (N < 3 || Color.A <= 0.002f) return;
            const int32 Base = Vertices.Num();
            for (const FVector2D& P : Pts) Emit(P, Color);
            for (int32 I = 1; I < N - 1; ++I)
            {
                Indices.Append({SlateIndex(Base), SlateIndex(Base + I), SlateIndex(Base + I + 1)});
            }
        }

        void AddFeatheredStroke(FVector2D A, FVector2D B, double Width, const FLinearColor& Color, double Feather = 0.65)
        {
            if (Color.A <= 0.002f) return;
            const FVector2D Diff = B - A;
            if (Diff.SizeSquared() <= 1e-6) return;
            const FVector2D N = FVector2D(-Diff.Y, Diff.X).GetSafeNormal();
            const double Half = FMath::Max(0.25, Width * 0.5);
            const FLinearColor Clear = WithAlpha(Color, 0.f);
            const int32 Base = Vertices.Num();
            Emit(A - N * (Half + Feather), Clear); Emit(B - N * (Half + Feather), Clear);
            Emit(A - N * Half, Color);             Emit(B - N * Half, Color);
            Emit(A + N * Half, Color);             Emit(B + N * Half, Color);
            Emit(A + N * (Half + Feather), Clear); Emit(B + N * (Half + Feather), Clear);
            for (int32 Band = 0; Band < 3; ++Band)
                Quad(Base + Band * 2, Base + Band * 2 + 1, Base + Band * 2 + 2, Base + Band * 2 + 3);
        }

        void AddDisc(FVector2D Center, double Radius, int32 Segs, const FLinearColor& Fill, double Feather = 0.85)
        {
            if (Radius <= 0.1 || Segs < 6 || Fill.A <= 0.002f) return;
            const int32 CenterIdx = Emit(Center, Fill);
            const int32 InnerBase = Vertices.Num();
            const FLinearColor Clear = WithAlpha(Fill, 0.f);
            for (int32 I = 0; I <= Segs; ++I)
            {
                const double Ang = (2.0 * PI * I) / Segs;
                const FVector2D Dir(FMath::Cos(Ang), FMath::Sin(Ang));
                Emit(Center + Dir * Radius, Fill);
                Emit(Center + Dir * (Radius + Feather), Clear);
            }
            for (int32 I = 0; I < Segs; ++I)
            {
                const int32 In0 = InnerBase + I * 2;
                const int32 Out0 = In0 + 1;
                const int32 In1 = In0 + 2;
                const int32 Out1 = In0 + 3;
                Indices.Append({SlateIndex(CenterIdx), SlateIndex(In0), SlateIndex(In1)});
                Quad(In0, Out0, In1, Out1);
            }
        }

        void AddRing(FVector2D Center, double Radius, double Thickness, int32 Segs, const FLinearColor& Color, double Feather = 0.65)
        {
            if (Radius <= 0.2 || Segs < 8 || Color.A <= 0.002f) return;
            const double Half = FMath::Max(0.25, Thickness * 0.5);
            const double R0 = FMath::Max(0.0, Radius - Half - Feather);
            const double R1 = FMath::Max(0.0, Radius - Half);
            const double R2 = Radius + Half;
            const double R3 = Radius + Half + Feather;
            const FLinearColor Clear = WithAlpha(Color, 0.f);
            const int32 Base = Vertices.Num();
            for (int32 I = 0; I <= Segs; ++I)
            {
                const double Ang = (2.0 * PI * I) / Segs;
                const FVector2D Dir(FMath::Cos(Ang), FMath::Sin(Ang));
                Emit(Center + Dir * R0, Clear);
                Emit(Center + Dir * R1, Color);
                Emit(Center + Dir * R2, Color);
                Emit(Center + Dir * R3, Clear);
            }
            for (int32 I = 0; I < Segs; ++I)
            {
                const int32 A = Base + I * 4;
                const int32 B = A + 4;
                for (int32 Band = 0; Band < 3; ++Band)
                    Quad(A + Band, B + Band, A + Band + 1, B + Band + 1);
            }
        }

        /** Multi-ring true Gaussian radial optical glow (bokeh motes, medallion halos, reveal tip). */
        void AddRadialSoftGlow(FVector2D Center, double Radius, int32 Segs, const FLinearColor& CoreCol, const FLinearColor& HaloCol)
        {
            if (Radius <= 0.2 || Segs < 8 || (CoreCol.A <= 0.002f && HaloCol.A <= 0.002f)) return;
            static constexpr double RingFrac[3] = {0.24, 0.56, 1.0};
            const FLinearColor R1Col = FMath::Lerp(CoreCol, HaloCol, 0.45f);
            const FLinearColor R2Col = WithAlpha(HaloCol, HaloCol.A * 0.34f);
            const FLinearColor R3Col = WithAlpha(HaloCol, 0.f);
            const FLinearColor RingCols[3] = {R1Col, R2Col, R3Col};

            const int32 CenterIdx = Emit(Center, CoreCol);
            const int32 Base = Vertices.Num();
            for (int32 I = 0; I <= Segs; ++I)
            {
                const double Ang = (2.0 * PI * I) / Segs;
                const FVector2D Dir(FMath::Cos(Ang), FMath::Sin(Ang));
                for (int32 R = 0; R < 3; ++R)
                    Emit(Center + Dir * (Radius * RingFrac[R]), RingCols[R]);
            }
            for (int32 I = 0; I < Segs; ++I)
            {
                const int32 A = Base + I * 3;
                const int32 B = A + 3;
                Indices.Append({SlateIndex(CenterIdx), SlateIndex(A), SlateIndex(B)});
                Quad(A, B, A + 1, B + 1);
                Quad(A + 1, B + 1, A + 2, B + 2);
            }
        }

        void Flush(FSlateWindowElementList& Out, int32 Layer, const FSlateResourceHandle& WhiteResource)
        {
            if (Vertices.IsEmpty() || Indices.IsEmpty()) return;
            FSlateDrawElement::MakeCustomVerts(Out, Layer, WhiteResource, Vertices, Indices, nullptr, 0, 0);
            Vertices.Reset();
            Indices.Reset();
        }
    };

    class SMapCanvas final : public SLeafWidget
    {
    public:
        SLATE_BEGIN_ARGS(SMapCanvas) {}
            SLATE_EVENT(FColdSteelMapMarkerPicked,OnPickMarker)
        SLATE_END_ARGS()

        void Construct(const FArguments& Args, APlayerController* InPlayer, TSharedRef<FColdSteelWorldMapSession> InSession, FSimpleDelegate InClose)
        {
            Player=InPlayer;
            Session=InSession;
            Close=InClose;
            OnPickMarker=Args._OnPickMarker;
            SetCanTick(true);
            SetClipping(EWidgetClipping::ClipToBounds);
            Font=ColdSteelUI::TextFont(14*.75f,true);
            Number=ColdSteelUI::NumberFont(12*.75f);
            TitleFont=ColdSteelUI::TextFont(15*.75f,true);
            SmallFont=ColdSteelUI::TextFont(11.5*.75f,false);
            Reload();
            ObservedWorld=InPlayer->GetWorld();
            SpawnHandle=ObservedWorld->AddOnActorSpawnedHandler(FOnActorSpawned::FDelegate::CreateSP(this,&SMapCanvas::OnActorSpawned));
            FWorldDelegates::LevelAddedToWorld.AddSP(this,&SMapCanvas::OnLevelAdded);
            FWorldDelegates::LevelRemovedFromWorld.AddSP(this,&SMapCanvas::OnLevelRemoved);
        }

        virtual ~SMapCanvas() override
        {
            if (UWorld* World=ObservedWorld.Get()) World->RemoveOnActorSpawnedHandler(SpawnHandle);
            FWorldDelegates::LevelAddedToWorld.RemoveAll(this);
            FWorldDelegates::LevelRemovedFromWorld.RemoveAll(this);
        }

        void Locate()
        {
            if (Data.IsLoadingHubPhoto()) return;
            Center=PlayerXY;
            Floor=PlayerFloor;
            bFollowPlayerFloor=true;
            bFollowPosition=true;
            Invalidate(EInvalidateWidgetReason::Paint);
        }
        void SelectFloor(int32 SelectedFloor)
        {
            const auto& Map=Session->DungeonMap;
            const auto Floors=KnownFloors();
            if (!Data.bDungeon || Data.bWaitingForDungeon || !Floors.Contains(SelectedFloor)) return;
            Floor=SelectedFloor;
            bFollowPlayerFloor=false;
            bFollowPosition=false;
            if(Floor==PlayerFloor)Center=PlayerXY;
            else if(Map.DiscoveredFloors.Contains(Floor))FitView();
            else for(const auto& Marker:Session->Markers.All())
                if(Marker.Region==Data.RegionKey&&Marker.Floor==Floor){Center=FVector2D(Marker.Position);break;}
            Invalidate(EInvalidateWidgetReason::Paint);
        }
        FText Title() const
        {
            const auto& Map=Session->DungeonMap;
            if (Data.bDungeon && !Data.bWaitingForDungeon && Floor==PlayerFloor && !Map.PlayerArea.IsEmpty())
                return FText::FromString(Data.Title+TEXT(" · ")+Map.PlayerArea);
            if (Data.bDungeon && !Data.bWaitingForDungeon && Floor!=PlayerFloor)
                return FText::FromString(Data.Title+TEXT(" · 你在")+FColdSteelDungeonMap::FloorName(PlayerFloor));
            return FText::FromString(Data.Title);
        }
        FText FloorLabel() const
        {
            return FText::FromString(TEXT("查看：")+FColdSteelDungeonMap::FloorName(Floor));
        }
        TArray<int32> KnownFloors() const
        {
            auto Floors=Session->DungeonMap.DiscoveredFloors;
            // A shared pin may locate an unexplored floor; it does not discover its geometry.
            for(const auto& Marker:Session->Markers.All())
                if(Marker.bDungeon&&Marker.Region==Data.RegionKey)Floors.AddUnique(Marker.Floor);
            Floors.Sort();return Floors;
        }
        int32 ViewedFloor() const { return Floor; }
        int32 CurrentFloor() const { return PlayerFloor; }
        bool IsFloorExplored(int32 Value) const { return Session->DungeonMap.DiscoveredFloors.Contains(Value); }
        FText ViewStatus() const
        {
            FString State=bFollowPosition?TEXT("跟随玩家"):TEXT("自由浏览");
            if(Data.bDungeon)
                State=TEXT("所在：")+FColdSteelDungeonMap::FloorName(PlayerFloor)+TEXT(" · ")+State+TEXT(" · 未探索区域隐藏");
            else State+=TEXT(" · 角色可继续移动");
            return FText::FromString(State);
        }
        FText ZoomLabel() const { return FText::FromString(FString::Printf(TEXT("%.0f%%"),Zoom*100.)); }
        void ZoomStep(double Step)
        {
            const FVector2D Size=GetCachedGeometry().GetLocalSize();
            if(!Data.IsLoadingHubPhoto() && Size.GetMin()>1.) ZoomAt(Size*.5,Size,Step);
        }
        void FitView()
        {
            if(Data.IsLoadingHubPhoto() || Data.bWaitingForDungeon) return;
            const FBox2D Bounds=ViewBounds();
            Center=Bounds.GetCenter();
            const FVector2D Size=GetCachedGeometry().GetLocalSize(),Extent=Bounds.GetSize();
            const double BaseScale=Scale(Size)/Zoom;
            Zoom=FMath::Clamp(FMath::Min(FMath::Max(1.,Size.X-52)/FMath::Max(100.,Extent.Y),
                FMath::Max(1.,Size.Y-52)/FMath::Max(100.,Extent.X))/BaseScale,.01,24.);
            bFollowPosition=false;
            Invalidate(EInvalidateWidgetReason::Paint);
        }
        EVisibility FloorVisibility() const
        {
            return Data.bDungeon && !Data.bMineCavern && !Data.bWaitingForDungeon && !KnownFloors().IsEmpty()
                ? EVisibility::Visible : EVisibility::Collapsed;
        }
        void FocusMarker(const FColdSteelMapMarker& Marker)
        {
            if (!Marker.Id.IsValid() || Marker.Region!=Data.RegionKey) return;
            Center=FVector2D(Marker.Position); Floor=Marker.Floor;
            bFollowPosition=false; bFollowPlayerFloor=false;
            Invalidate(EInvalidateWidgetReason::Paint);
        }
        FText Status() const { return FText::FromString(PickError); }

    private:
        static constexpr double DungeonViewSize=4800.;
        TWeakObjectPtr<APlayerController> Player;
        TWeakObjectPtr<APawn> MapPawn;
        TSharedPtr<FColdSteelWorldMapSession> Session;
        TWeakObjectPtr<UWorld> ObservedWorld;
        FDelegateHandle SpawnHandle;
        FSimpleDelegate Close;
        FColdSteelMapMarkerPicked OnPickMarker;
        FColdSteelWorldMapData Data;
        FSlateBrush MapBrush, ReliefBrush, MineSilhouetteBrush;
        FSlateBrush MineBasePrePulseSilhouetteBrush, MineScoutPulseContourBrush, MineScoutPulseFillBrush;
        FSlateFontInfo Font, Number, TitleFont, SmallFont;
        double AnimTime = 0.0;
        uint32 ActiveScoutPulseSerial = 0;
        double ScoutPulseStartAnimTime = -100.0;
        bool bPendingScoutAutoFrame = false;
        FVector2D Center=FVector2D::ZeroVector, PlayerXY=FVector2D::ZeroVector, LastMouse=FVector2D::ZeroVector;
        double Zoom=1., Heading=0., NextUpdate=0.,PickErrorUntil=0.;
        int32 Floor=0, PlayerFloor=0;
        uint32 MapRevision=0, MapLayout=0;
        bool bFollowPosition=false;
        uint32 MarkerRevision=MAX_uint32,MarkerUIRevision=MAX_uint32;
        FVector2D DownMouse=FVector2D::ZeroVector;
        bool bDragging=false;
        FString PickError;
        bool bFollowPlayerFloor=true;

        void OnActorSpawned(AActor* Actor)
        {
            if (Data.TrackLandmark(Actor)) Invalidate(EInvalidateWidgetReason::Paint);
        }

        void OnLevelAdded(ULevel* Level,UWorld* World)
        {
            if (!Level || World!=ObservedWorld.Get()) return;
            Data.NotifyStreamChanged();
            bool bChanged=false;
            for (AActor* Actor:Level->Actors)
                bChanged|=Data.TrackLandmark(Actor);
            if (bChanged) Invalidate(EInvalidateWidgetReason::Paint);
        }

        void OnLevelRemoved(ULevel* Level,UWorld* World)
        {
            if(!Level || World!=ObservedWorld.Get()) return;
            Data.NotifyStreamChanged();
            if (Data.RemoveLevelLandmarks(Level))
                Invalidate(EInvalidateWidgetReason::Paint);
        }

        void BindMapTextures()
        {
            MapBrush.DrawAs=ReliefBrush.DrawAs=MineSilhouetteBrush.DrawAs=MineBasePrePulseSilhouetteBrush.DrawAs=ESlateBrushDrawType::Image;
            MineScoutPulseContourBrush.DrawAs=MineScoutPulseFillBrush.DrawAs=ESlateBrushDrawType::Image;
            MapBrush.SetResourceObject(Data.Surface.Get());
            ReliefBrush.SetResourceObject(Data.ReliefOverlay.Get());
            MineSilhouetteBrush.SetResourceObject(Data.MineSilhouetteTexture.Get());
            MineBasePrePulseSilhouetteBrush.SetResourceObject(Data.MineBasePrePulseSilhouetteTexture.Get());
            MineScoutPulseContourBrush.SetResourceObject(Data.MineScoutPulseContourTexture.Get());
            MineScoutPulseFillBrush.SetResourceObject(Data.MineScoutPulseFillTexture.Get());
        }

        bool IsScoutPulseActive() const
        {
            return ActiveScoutPulseSerial != 0 && (AnimTime - ScoutPulseStartAnimTime) >= 0.0 && (AnimTime - ScoutPulseStartAnimTime) < 11.5;
        }

        /** Single source of truth for near-to-far expanding golden wavefront kinematics across silhouette, contours, tunnels, pings & labels. */
        struct FScoutWavefrontState
        {
            bool bActive = false;
            bool bRevealing = false;
            double Elapsed = 0.0;
            double WaveStartDelay = 0.28;
            double Wave1Duration = 2.65;
            double MaxRadiusCm = 2800.0;
            double Wave1Progress = 0.0;
            double Wave1RadiusCm = 0.0;
            bool bWave2Active = false;
            double Wave2Progress = 0.0;
            double Wave2RadiusCm = 0.0;
            bool bWave3Active = false;
            double Wave3Progress = 0.0;
            double Wave3RadiusCm = 0.0;
            float FadeOut = 1.0f;
        };

        FScoutWavefrontState ComputeScoutWavefront() const
        {
            FScoutWavefrontState W;
            if (!IsScoutPulseActive() || !Data.bDungeon || Data.bWaitingForDungeon) return W;
            const auto& Pulse = Session->DungeonMap.ActiveScoutPulse;
            if (Pulse.Serial == 0 || Pulse.NodeHops.IsEmpty()) return W;

            const double Elapsed = AnimTime - ScoutPulseStartAnimTime;
            if (Elapsed < 0.0 || Elapsed >= 11.5) return W;

            W.FadeOut = 1.f - FMath::SmoothStep(8.6f, 11.5f, float(Elapsed));
            if (W.FadeOut <= 0.004f) return W;

            W.bActive = true;
            W.Elapsed = Elapsed;
            W.WaveStartDelay = 0.28;
            W.MaxRadiusCm = FMath::Max(1600.0, Pulse.MaxWaveRadiusCm);
            // Deliberate, readable cartographic sweep speed: ~2.1s for 1-hop, ~2.7s for 2-hop, ~3.05s for 3-hop
            W.Wave1Duration = FMath::Clamp(1.65 + (W.MaxRadiusCm / 3000.0) * 0.45, 2.00, 3.05);

            const double Raw1 = (Elapsed - W.WaveStartDelay) / W.Wave1Duration;
            if (Raw1 <= 0.0)
            {
                W.Wave1Progress = 0.0;
                W.Wave1RadiusCm = 0.0;
            }
            else if (Raw1 < 1.0)
            {
                W.Wave1Progress = Raw1;
                // Nearly constant cartographic scan velocity with soft start/finish so near, mid & far rooms each get clear air-time!
                const double Ease1 = 0.84 * Raw1 + 0.16 * double(FMath::SmoothStep(0.f, 1.f, float(Raw1)));
                W.Wave1RadiusCm = Ease1 * W.MaxRadiusCm;
            }
            else
            {
                W.Wave1Progress = 1.0;
                W.Wave1RadiusCm = W.MaxRadiusCm + (Elapsed - W.WaveStartDelay - W.Wave1Duration) * 2400.0;
            }
            W.bRevealing = (W.Wave1RadiusCm < W.MaxRadiusCm + 420.0);

            // Refined secondary & tertiary confirmation echo ripples
            const double T2Start = W.WaveStartDelay + W.Wave1Duration * 0.64;
            const double T2Dur   = W.Wave1Duration * 0.85;
            const double Raw2    = (Elapsed - T2Start) / T2Dur;
            if (Raw2 > 0.0 && Raw2 < 1.0)
            {
                W.bWave2Active = true;
                W.Wave2Progress = Raw2;
                const double Ease2 = 0.80 * Raw2 + 0.20 * double(FMath::SmoothStep(0.f, 1.f, float(Raw2)));
                W.Wave2RadiusCm = Ease2 * (W.MaxRadiusCm * 1.06);
            }

            const double T3Start = W.WaveStartDelay + W.Wave1Duration * 1.28;
            const double T3Dur   = W.Wave1Duration * 0.90;
            const double Raw3    = (Elapsed - T3Start) / T3Dur;
            if (Raw3 > 0.0 && Raw3 < 1.0)
            {
                W.bWave3Active = true;
                W.Wave3Progress = Raw3;
                const double Ease3 = 0.80 * Raw3 + 0.20 * double(FMath::SmoothStep(0.f, 1.f, float(Raw3)));
                W.Wave3RadiusCm = Ease3 * (W.MaxRadiusCm * 1.08);
            }

            return W;
        }

        double GetScoutRoomCenterDistCm(int32 NodeId) const
        {
            const auto& DM = Session->DungeonMap;
            const auto& Pulse = DM.ActiveScoutPulse;
            if (const double* Found = Pulse.NodeCenterDistCm.Find(NodeId))
            {
                return *Found;
            }
            FBox2D WB(ForceInit);
            FVector2D WC = FVector2D::ZeroVector;
            if (DM.GetRoomWalkableBounds(NodeId, WB, WC))
            {
                return FVector2D::Distance(Pulse.OriginXY, WC);
            }
            if (const auto* RN = DM.GetRoomNodes().Find(NodeId))
            {
                return FVector2D::Distance(Pulse.OriginXY, FVector2D(RN->InteriorCenter));
            }
            return 0.0;
        }

        /** Progressive reveal opacity [0..1] for newly scouted room badges & landmarks as the golden ripple reaches each room. */
        float GetScoutRoomRevealAlpha(int32 NodeId, const FScoutWavefrontState& WF) const
        {
            if (!WF.bActive || !WF.bRevealing) return 1.0f;
            const auto& Pulse = Session->DungeonMap.ActiveScoutPulse;
            if (!Pulse.NewlyRevealedNodes.Contains(NodeId)) return 1.0f;
            const double CenterDist = GetScoutRoomCenterDistCm(NodeId);
            return FMath::SmoothStep(float(CenterDist - 220.0), float(CenterDist + 240.0), float(WF.Wave1RadiusCm));
        }

        /** Draws a UTexture2D brush over WorldBounds using a 48x48 subdivided quad mesh with per-vertex radial wavefront masking (zero shaders, zero GPU uploads). */
        template<typename TColorFn>
        void PaintRadialMaskedTexture(
            const FGeometry& G,
            FSlateWindowElementList& Out,
            int32 Layer,
            FVector2D Size,
            const FSlateBrush& Brush,
            const FBox2D& WorldBounds,
            const FVector2D& OriginXY,
            double ExpandPx,
            TColorFn&& EvalVertexColor) const
        {
            if (!WorldBounds.bIsValid) return;
            auto* Renderer = FSlateApplication::Get().GetRenderer();
            if (!Renderer) return;
            const FSlateResourceHandle TexRes = Renderer->GetResourceHandle(Brush);
            if (!TexRes.IsValid()) return;

            FVector2f StartUV(0.f, 0.f), SizeUV(1.f, 1.f);
            if (const FSlateShaderResourceProxy* Proxy = TexRes.GetResourceProxy())
            {
                StartUV = Proxy->StartUV;
                SizeUV  = Proxy->SizeUV;
            }

            const FVector2D NW = Project({WorldBounds.Max.X, WorldBounds.Min.Y}, Size) - FVector2D(ExpandPx, ExpandPx);
            const FVector2D SE = Project({WorldBounds.Min.X, WorldBounds.Max.Y}, Size) + FVector2D(ExpandPx, ExpandPx);
            constexpr int32 GridN = 48;
            constexpr int32 Stride = GridN + 1;

            TArray<FSlateVertex> Verts;
            Verts.Reserve(Stride * Stride);
            const FSlateRenderTransform& Xf = G.GetAccumulatedRenderTransform();

            for (int32 r = 0; r <= GridN; ++r)
            {
                const double V = double(r) / double(GridN);
                const double Py = FMath::Lerp(NW.Y, SE.Y, V);
                const double WorldX = FMath::Lerp(WorldBounds.Max.X, WorldBounds.Min.X, V);
                const float Tv = StartUV.Y + float(V) * SizeUV.Y;
                for (int32 c = 0; c <= GridN; ++c)
                {
                    const double U = double(c) / double(GridN);
                    const double Px = FMath::Lerp(NW.X, SE.X, U);
                    const double WorldY = FMath::Lerp(WorldBounds.Min.Y, WorldBounds.Max.Y, U);
                    const float Tu = StartUV.X + float(U) * SizeUV.X;
                    const FVector2D WorldPt(WorldX, WorldY);
                    const double DistCm = FVector2D::Distance(OriginXY, WorldPt);
                    const FLinearColor Col = EvalVertexColor(WorldPt, DistCm);
                    Verts.Add(FSlateVertex::Make<ESlateVertexRounding::Disabled>(
                        Xf, FVector2f(float(Px), float(Py)), FVector2f(Tu, Tv), Col.ToFColor(true)));
                }
            }

            TArray<SlateIndex> Indices;
            Indices.Reserve(GridN * GridN * 6);
            for (int32 r = 0; r < GridN; ++r)
            {
                const int32 RowA = r * Stride;
                const int32 RowB = RowA + Stride;
                for (int32 c = 0; c < GridN; ++c)
                {
                    const int32 I0 = RowA + c;
                    const int32 I1 = I0 + 1;
                    const int32 I2 = RowB + c;
                    const int32 I3 = I2 + 1;
                    if (Verts[I0].Color.A == 0 && Verts[I1].Color.A == 0 && Verts[I2].Color.A == 0 && Verts[I3].Color.A == 0)
                    {
                        continue; // Cull completely unrevealed fog quads
                    }
                    Indices.Append({SlateIndex(I0), SlateIndex(I1), SlateIndex(I2), SlateIndex(I2), SlateIndex(I1), SlateIndex(I3)});
                }
            }
            if (!Indices.IsEmpty())
            {
                FSlateDrawElement::MakeCustomVerts(Out, Layer, TexRes, Verts, Indices, nullptr, 0, 0);
            }
        }

        void SyncScoutPulseAnimation()
        {
            const auto& DM = Session->DungeonMap;
            const auto& Pulse = DM.ActiveScoutPulse;
            if (Pulse.Serial == 0 || Pulse.NodeHops.IsEmpty()) return;
            if (Pulse.Serial != Session->PlayedScoutPulseSerial || DM.LayoutSerial != Session->PlayedScoutPulseLayout)
            {
                Session->PlayedScoutPulseLayout = DM.LayoutSerial;
                Session->PlayedScoutPulseSerial = Pulse.Serial;
                ActiveScoutPulseSerial = Pulse.Serial;
                ScoutPulseStartAnimTime = AnimTime;
                bPendingScoutAutoFrame = true;
                Invalidate(EInvalidateWidgetReason::Paint);
            }
        }


        void TryAutoFrameScoutPulse(FVector2D Size)
        {
            if (!bPendingScoutAutoFrame || Size.GetMin() <= 4.0) return;
            const auto& Pulse = Session->DungeonMap.ActiveScoutPulse;
            if (Pulse.Serial == 0 || !Pulse.HighlightBounds.bIsValid)
            {
                bPendingScoutAutoFrame = false;
                return;
            }
            const FBox2D FitBox = Pulse.HighlightBounds.ExpandBy(1650.0);
            const FVector2D Extent = FitBox.GetSize();
            const double BaseScale = Scale(Size) / FMath::Max(1e-6, Zoom);
            if (BaseScale <= 1e-9) return;
            const double Fit = FMath::Min(
                FMath::Max(1.0, Size.X - 140.0) / FMath::Max(120.0, Extent.Y),
                FMath::Max(1.0, Size.Y - 190.0) / FMath::Max(120.0, Extent.X)) / BaseScale;
            bFollowPosition = false;
            Center = FitBox.GetCenter() + FVector2D(Extent.X * 0.10, 0.0);
            Zoom = FMath::Clamp(Fit, 0.50, 5.5);
            bPendingScoutAutoFrame = false;
            Invalidate(EInvalidateWidgetReason::Paint);
        }

        void Reload()
        {
            APawn* Pawn=Player->GetPawn();
            MapPawn=Pawn;
            Data.Open(Pawn,Session->SurfaceCache,Session->DungeonMap);
            BindMapTextures();
            PlayerXY=FVector2D(Pawn->GetActorLocation());
            Heading=Player->GetControlRotation().Yaw;
            PlayerFloor=Data.bDungeon && !Data.bWaitingForDungeon?Session->DungeonMap.PlayerFloor:0;
            MapRevision=Session->DungeonMap.Revision;
            MapLayout=Session->DungeonMap.LayoutSerial;
            Floor=PlayerFloor;
            bFollowPlayerFloor=true;
            bFollowPosition=Data.bDungeon;
            Center=Data.bDungeon?PlayerXY:Data.Bounds.GetCenter();
            Zoom=1.;
            if (Data.bMineCavern && Pawn && Data.RefreshMineSilhouette(Pawn->GetWorld(), Session->DungeonMap))
            {
                BindMapTextures();
            }
            SyncScoutPulseAnimation();
            Invalidate(EInvalidateWidgetReason::Paint);
        }

        virtual void Tick(const FGeometry& G, double Now, float Dt) override
        {
            AnimTime += FMath::Clamp(double(Dt), 0.0, 0.1);
            auto* PC=Player.Get();
            APawn* Pawn=PC?PC->GetPawn():nullptr;
            if (!Pawn || Pawn!=MapPawn.Get()) { Close.ExecuteIfBound(); return; }
            const FVector At=Pawn->GetActorLocation();
            if(!PickError.IsEmpty() && Now>PickErrorUntil) { PickError.Reset(); Invalidate(EInvalidateWidgetReason::Paint); }
            if (Now>=NextUpdate || (Data.bDungeon && MapLayout!=Session->DungeonMap.LayoutSerial))
            {
                NextUpdate=Now+.2;
                const FString CurLogicalMap=UDungeonRoomSubsystem::LogicalMap(Pawn);
                const bool bIsDungeonNow=UDungeonRoomSubsystem::IsDungeonPawn(Pawn) || (CurLogicalMap==TEXT("L_QuarryCavern_Subject"));
                const auto* Run=(Data.bDungeon && !Data.bMineCavern)?UDungeonRunSubsystem::Get(PC->GetWorld()):nullptr;
                const bool bRunReady=Data.bMineCavern ? Session->DungeonMap.Update(PC) : (Run && Session->DungeonMap.Update(PC));
                const bool bHasLayout=Data.bDungeon && !Data.bWaitingForDungeon;
                const FString ActiveRunId=Data.bMineCavern ? Session->DungeonMap.ActiveRunId() : (Run ? Run->RunId() : FString());
                if (Data.ForestIdentityChanged(Pawn) || Data.bDungeon!=bIsDungeonNow || bRunReady!=bHasLayout ||
                    (bRunReady && !ActiveRunId.IsEmpty() && !Data.RegionKey.EndsWith(TEXT("/")+ActiveRunId)) ||
                    (Data.bDungeon && MapLayout!=Session->DungeonMap.LayoutSerial))
                    Reload();
                if (Data.bMineCavern && Data.RefreshMineSilhouette(Pawn->GetWorld(), Session->DungeonMap))
                {
                    BindMapTextures();
                    Invalidate(EInvalidateWidgetReason::Paint);
                }
                if (Data.RefreshLandmarks()) Invalidate(EInvalidateWidgetReason::Paint);
                if (!Data.IsSampling() && Data.RefreshTerrainIfChanged(Pawn,Session->SurfaceCache) && !Data.IsSampling())
                {
                    BindMapTextures();
                    Invalidate(EInvalidateWidgetReason::Paint);
                }
            }
            if (MarkerRevision!=Session->Markers.Revision() || MarkerUIRevision!=Session->MarkerUIRevision)
            {
                MarkerRevision=Session->Markers.Revision(); MarkerUIRevision=Session->MarkerUIRevision;
                Invalidate(EInvalidateWidgetReason::Paint);
            }
            const auto& Map=Session->DungeonMap;
            if (Data.bDungeon && !Data.bWaitingForDungeon && (MapRevision!=Map.Revision || PlayerFloor!=Map.PlayerFloor))
            {
                PlayerFloor=Map.PlayerFloor;
                if (bFollowPlayerFloor) Floor=PlayerFloor;
                MapRevision=Map.Revision;
                Invalidate(EInvalidateWidgetReason::Paint);
            }
            const FVector2D CurrentXY(At);
            const double Facing=PC->GetControlRotation().Yaw;
            if (PlayerXY!=CurrentXY || Heading!=Facing)
            {
                PlayerXY=CurrentXY;
                if (bFollowPosition) Center=PlayerXY;
                Heading=Facing;
                Invalidate(EInvalidateWidgetReason::Paint);
            }
            if (Data.IsLoadingHubPhoto() && Data.FinishLoadingHubPhoto(Pawn,Session->SurfaceCache))
            {
                Center=Data.Bounds.GetCenter();
                BindMapTextures();
                Invalidate(EInvalidateWidgetReason::Paint);
            }
            if (Data.IsSampling())
            {
                Data.SampleSurface(Pawn,Session->SurfaceCache);
                if (!Data.IsSampling())
                {
                    BindMapTextures();
                    Invalidate(EInvalidateWidgetReason::Paint);
                }
            }
            SyncScoutPulseAnimation();
            if (bPendingScoutAutoFrame)
            {
                TryAutoFrameScoutPulse(G.GetLocalSize());
            }
            if (IsScoutPulseActive())
            {
                Invalidate(EInvalidateWidgetReason::Paint);
            }
        }

        virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(100,100); }
        double Scale(FVector2D Size) const
        {
            const double ViewCm=Data.bMineCavern?8800.:DungeonViewSize;
            const FVector2D Extent=Data.bDungeon?FVector2D(ViewCm):Data.Bounds.GetSize();
            return Zoom*FMath::Min(FMath::Max(1.,Size.X-52)/FMath::Max(100.,Extent.Y),
                                   FMath::Max(1.,Size.Y-52)/FMath::Max(100.,Extent.X));
        }
        FVector2D Project(FVector2D XY,FVector2D Size) const
        {
            const FVector2D Delta=XY-Center;
            return Size*.5+FVector2D(Delta.Y,-Delta.X)*Scale(Size);
        }
        FVector2D AtScreen(FVector2D Local,FVector2D Size) const
        {
            const FVector2D Delta=(Local-Size*.5)/Scale(Size);
            return Center+FVector2D(-Delta.Y,Delta.X);
        }
        FBox2D ViewBounds() const
        {
            if(!Data.bDungeon||Data.bWaitingForDungeon)return Data.Bounds;
            FBox2D Bounds(ForceInit);
            if(const auto* Layer=Session->DungeonMap.Layers.Find(Floor);Layer&&Layer->Bounds.bIsValid)Bounds=Layer->Bounds;
            for(const auto& Marker:Session->Markers.All())if(Marker.Region==Data.RegionKey&&Marker.Floor==Floor)
            {
                Bounds+=FVector2D(Marker.Position)-FVector2D(200.);
                Bounds+=FVector2D(Marker.Position)+FVector2D(200.);
            }
            return Bounds.bIsValid?Bounds:Data.Bounds;
        }
        void ClampCenter()
        {
            const FBox2D Bounds=ViewBounds();
            Center.X=FMath::Clamp(Center.X,Bounds.Min.X,Bounds.Max.X);
            Center.Y=FMath::Clamp(Center.Y,Bounds.Min.Y,Bounds.Max.Y);
        }

        void ZoomAt(FVector2D Local,FVector2D Size,double Step)
        {
            const FVector2D Anchor=AtScreen(Local,Size);
            const auto* Layer=Data.bDungeon && !Data.bWaitingForDungeon?Session->DungeonMap.Layers.Find(Floor):nullptr;
            const double ViewCm=Data.bMineCavern?8800.:DungeonViewSize;
            const double MinZoom=Layer?FMath::Min(.75,ViewCm/FMath::Max(1.,Layer->Bounds.GetSize().GetMax())):.75;
            Zoom=FMath::Clamp(Zoom*FMath::Pow(1.35,Step),FMath::Min(MinZoom,Zoom),24.);
            bFollowPosition=false;
            Center+=Anchor-AtScreen(Local,Size);
            ClampCenter();
            Invalidate(EInvalidateWidgetReason::Paint);
        }
        virtual FReply OnMouseWheel(const FGeometry& G,const FPointerEvent& E) override
        {
            if (Data.IsLoadingHubPhoto()) return FReply::Handled();
            ZoomAt(G.AbsoluteToLocal(E.GetScreenSpacePosition()),G.GetLocalSize(),double(E.GetWheelDelta()));
            return FReply::Handled();
        }
        virtual FReply OnMouseButtonDown(const FGeometry& G,const FPointerEvent& E) override
        {
            if (Data.IsLoadingHubPhoto()) return FReply::Handled();
            const FVector2D Local=G.AbsoluteToLocal(E.GetScreenSpacePosition());
            if (E.GetEffectingButton()==EKeys::LeftMouseButton)
            {
                LastMouse=DownMouse=Local; bDragging=false;
                return FReply::Handled().CaptureMouse(AsShared());
            }
            if (E.GetEffectingButton()==EKeys::RightMouseButton && !Data.bWaitingForDungeon)
            {
                ColdSteelUIAudio::PlayFromSlate(ColdSteelUIAudio::ECue::Slot);
                PickMarker(Local,G.GetLocalSize());
            }
            return FReply::Handled();
        }
        virtual FReply OnMouseMove(const FGeometry& G,const FPointerEvent& E) override
        {
            if (!HasMouseCapture()) return FReply::Unhandled();
            const FVector2D Local=G.AbsoluteToLocal(E.GetScreenSpacePosition());
            if (!bDragging && FVector2D::Distance(Local,DownMouse)<5.) return FReply::Handled();
            bDragging=true;
            bFollowPosition=false;
            Center+=AtScreen(LastMouse,G.GetLocalSize())-AtScreen(Local,G.GetLocalSize());
            LastMouse=Local;
            ClampCenter();
            Invalidate(EInvalidateWidgetReason::Paint);
            return FReply::Handled();
        }
        virtual FReply OnMouseButtonUp(const FGeometry& G,const FPointerEvent& E) override
        {
            if (HasMouseCapture() && E.GetEffectingButton()==EKeys::LeftMouseButton)
            {
                if (!bDragging) { ColdSteelUIAudio::PlayFromSlate(ColdSteelUIAudio::ECue::Slot); PickMarker(G.AbsoluteToLocal(E.GetScreenSpacePosition()),G.GetLocalSize()); }
                return FReply::Handled().ReleaseMouseCapture();
            }
            return FReply::Handled();
        }

        void PickMarker(FVector2D Local,FVector2D Size)
        {
            if (Data.bWaitingForDungeon || Data.IsLoadingHubPhoto()) return;
            PickError.Reset();
            const FColdSteelMapMarker* Nearest=nullptr;
            double Distance=14.;
            for (const auto& Marker:Session->Markers.All())
                if (Marker.Region==Data.RegionKey && Marker.Floor==Floor)
                {
                    const double D=FVector2D::Distance(Local,Project(FVector2D(Marker.Position),Size));
                    if (D<Distance) { Distance=D; Nearest=&Marker; }
                }
            if (Nearest) { OnPickMarker.ExecuteIfBound(*Nearest); return; }
            FColdSteelMapMarker Marker;
            Marker.Region=Data.RegionKey; Marker.Area=Data.Title; Marker.Floor=Floor; Marker.bDungeon=Data.bDungeon;
            Marker.LayoutSerial=Session->DungeonMap.LayoutSerial;
            if (Data.MarkerGround(MapPawn.Get(),AtScreen(Local,Size),Floor,Marker.Position))
                OnPickMarker.ExecuteIfBound(Marker);
            else
            {
                PickError=Data.bDungeon?TEXT("请在本层已探索的地面上选点"):TEXT("此处没有可标记的地面");
                PickErrorUntil=FSlateApplication::Get().GetCurrentTime()+4.;
            }
            Invalidate(EInvalidateWidgetReason::Paint);
        }

        void PaintMineScoutGoldenPulse(const FGeometry& G, FSlateWindowElementList& Out, int32 BaseLayer, FVector2D Size, const FScoutWavefrontState& WF) const
        {
            if (!WF.bActive) return;
            const auto& DM = Session->DungeonMap;
            const auto& Pulse = DM.ActiveScoutPulse;
            if (Pulse.Serial == 0 || Pulse.NodeHops.IsEmpty()) return;

            const double CurScale = Scale(Size);
            if (CurScale <= 1e-9) return;

            const FLinearColor DeepAmber  = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FF9E18")));
            const FLinearColor BrightGold = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FFD952")));
            const FLinearColor WhiteGold  = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FFF9DC")));
            const auto* White = FCoreStyle::Get().GetBrush("WhiteBrush");
            auto* Renderer = FSlateApplication::Get().GetRenderer();
            if (!Renderer || !White) return;
            const FSlateResourceHandle WhiteRes = Renderer->GetResourceHandle(*White);

            auto EvalRadialResonance = [&](double DistCm, float& OutReveal, float& OutEtch, float& OutEcho, float& OutBreath)
            {
                OutReveal = FMath::SmoothStep(float(DistCm - 240.0), float(DistCm + 140.0), float(WF.Wave1RadiusCm));
                if (OutReveal <= 0.002f)
                {
                    OutEtch = OutEcho = OutBreath = 0.f;
                    return;
                }
                const double D1 = (DistCm - WF.Wave1RadiusCm) / 360.0;
                OutEtch = float(FMath::Exp(-(D1 * D1))) * FMath::SmoothStep(0.0f, 0.08f, float(WF.Wave1Progress));

                float E2 = 0.f;
                if (WF.bWave2Active)
                {
                    const double D2 = (DistCm - WF.Wave2RadiusCm) / 540.0;
                    E2 = float(FMath::Exp(-(D2 * D2))) * float(FMath::Sin(WF.Wave2Progress * PI)) * 0.72f;
                }
                float E3 = 0.f;
                if (WF.bWave3Active)
                {
                    const double D3 = (DistCm - WF.Wave3RadiusCm) / 640.0;
                    E3 = float(FMath::Exp(-(D3 * D3))) * float(FMath::Sin(WF.Wave3Progress * PI)) * 0.48f;
                }
                OutEcho = FMath::Max(E2, E3);
                // Even gentle resting breath travels outward radially near -> far!
                const float Sine = 0.5f + 0.5f * FMath::Sin(float(WF.Elapsed * 3.8 - DistCm * 0.0019));
                OutBreath = FMath::Pow(Sine, 1.55f);
            };

            const float GlobalBreath = 0.5f + 0.5f * FMath::Sin(float(WF.Elapsed * 4.2));

            // 1) Wavefront-masked concave golden interior wash (only illuminates behind the expanding ripple!)
            if (Data.bMineCavern && Data.MineScoutPulseFillTexture.IsValid() && Data.MineScoutPulseBounds.bIsValid)
            {
                PaintRadialMaskedTexture(G, Out, BaseLayer, Size, MineScoutPulseFillBrush, Data.MineScoutPulseBounds, Pulse.OriginXY, 0.0,
                    [&](const FVector2D&, double DistCm) -> FLinearColor
                    {
                        float Reveal, Etch, Echo, Breath;
                        EvalRadialResonance(DistCm, Reveal, Etch, Echo, Breath);
                        if (Reveal <= 0.004f) return FLinearColor(0.f, 0.f, 0.f, 0.f);
                        const float A = Reveal * FMath::Clamp(0.14f + 0.20f * Breath + 0.54f * Etch + 0.28f * Echo, 0.f, 0.80f) * WF.FadeOut;
                        const float Hot = FMath::Clamp(Etch * 0.85f + Echo * 0.35f, 0.f, 1.f);
                        return FLinearColor(1.0f, FMath::Lerp(0.84f, 0.97f, Hot), FMath::Lerp(0.42f, 0.78f, Hot), A);
                    });
            }

            // 2) Double-pass wavefront-masked BOLD golden room contour bloom + white-gold leading-edge wall etch!
            if (Data.bMineCavern && Data.MineScoutPulseContourTexture.IsValid() && Data.MineScoutPulseBounds.bIsValid)
            {
                // Pass 2A: Outward-breathing amber-gold contour echo bloom
                const double ExpandPx = 2.0 + 3.6 * double(GlobalBreath);
                PaintRadialMaskedTexture(G, Out, BaseLayer, Size, MineScoutPulseContourBrush, Data.MineScoutPulseBounds, Pulse.OriginXY, ExpandPx,
                    [&](const FVector2D&, double DistCm) -> FLinearColor
                    {
                        float Reveal, Etch, Echo, Breath;
                        EvalRadialResonance(DistCm, Reveal, Etch, Echo, Breath);
                        if (Reveal <= 0.004f) return FLinearColor(0.f, 0.f, 0.f, 0.f);
                        const float A = Reveal * FMath::Clamp(0.24f + 0.28f * Breath + 0.52f * Etch + 0.32f * Echo, 0.f, 0.76f) * WF.FadeOut;
                        return FLinearColor(1.0f, 0.76f, 0.22f, A);
                    });

                // Pass 2B: Pixel-exact luminous golden room wall contour (flares white-gold right where ripple hits!)
                PaintRadialMaskedTexture(G, Out, BaseLayer + 1, Size, MineScoutPulseContourBrush, Data.MineScoutPulseBounds, Pulse.OriginXY, 0.0,
                    [&](const FVector2D&, double DistCm) -> FLinearColor
                    {
                        float Reveal, Etch, Echo, Breath;
                        EvalRadialResonance(DistCm, Reveal, Etch, Echo, Breath);
                        if (Reveal <= 0.004f) return FLinearColor(0.f, 0.f, 0.f, 0.f);
                        const float A = Reveal * FMath::Clamp(0.46f + 0.30f * Breath + 0.65f * Etch + 0.36f * Echo, 0.f, 1.0f) * WF.FadeOut;
                        const float Hot = FMath::Clamp(Etch * 0.95f + Echo * 0.45f, 0.f, 1.f);
                        return FLinearColor(1.0f, FMath::Lerp(0.88f, 0.99f, Hot), FMath::Lerp(0.48f, 0.88f, Hot), A);
                    });
            }

            FRouteSilkCanvas Canvas(G.GetAccumulatedRenderTransform(), 6144);

            // 3) Precision Cold Steel Cartographic Golden Discovery Wavefront (1:1 locked to world-cm reveal radius!)
            const FVector2D OriginPx = Project(Pulse.OriginXY, Size);

            // Origin charge-up flare at player chevron (builds over 0.00..0.28s, releases cleanly as Wave1 launches)
            if (WF.Elapsed < 1.35)
            {
                const float Charge = FMath::SmoothStep(0.0f, 0.24f, float(WF.Elapsed));
                const float Decay  = 1.f - FMath::SmoothStep(0.32f, 1.35f, float(WF.Elapsed));
                const float OrgA   = Charge * Decay * WF.FadeOut;
                if (OrgA > 0.01f)
                {
                    const double CoreR = FMath::Lerp(14.0, 44.0, double(Charge)) * (0.85 + 0.15 * Decay);
                    Canvas.AddRadialSoftGlow(OriginPx, CoreR, 28, WithAlpha(WhiteGold, OrgA * 0.92f), WithAlpha(DeepAmber, OrgA * 0.45f));
                    Canvas.AddRing(OriginPx, FMath::Lerp(6.0, 26.0, double(Charge)), 2.2, 32, WithAlpha(WhiteGold, OrgA * 0.85f), 1.0);
                }
            }

            // Primary Discovery Wavefront (Wave1): trailing phosphor wake + razor imperial gold rim + incandescent white-gold edge + fine compass ticks
            const double Wave1FadeTail = 1.0 - double(FMath::SmoothStep(0.92f, 1.08f, float(WF.Wave1RadiusCm / WF.MaxRadiusCm)));
            if (WF.Wave1RadiusCm > 20.0 && Wave1FadeTail > 0.005)
            {
                const double RadPx = WF.Wave1RadiusCm * CurScale;
                const float LaunchIn = FMath::SmoothStep(0.0f, 0.07f, float(WF.Wave1Progress));
                const float WaveA = float(LaunchIn * Wave1FadeTail) * WF.FadeOut;

                // Soft trailing amber phosphor wake just inside the expanding leading arc (creates unmistakable outward motion!)
                if (RadPx > 18.0)
                {
                    const double WakeW = FMath::Min(24.0, RadPx * 0.45);
                    const double WakeR = RadPx - WakeW * 0.55;
                    Canvas.AddRing(OriginPx, WakeR, WakeW, 72, WithAlpha(DeepAmber, WaveA * 0.22f), WakeW * 0.45);
                }
                // Crisp luminous imperial gold main arc + blazing white-gold razor leading edge
                Canvas.AddRing(OriginPx, RadPx, 3.6, 72, WithAlpha(BrightGold, WaveA * 0.90f), 1.8);
                Canvas.AddRing(OriginPx, RadPx + 0.7, 1.5, 72, WithAlpha(WhiteGold, WaveA * 0.98f), 0.7);

                // Subtle rotating cartographic compass ticks hugging the inner leading edge
                if (RadPx > 32.0)
                {
                    constexpr int32 TickCount = 36;
                    const double RotPhase = WF.Elapsed * 0.08;
                    for (int32 T = 0; T < TickCount; ++T)
                    {
                        const double Ang = RotPhase + (2.0 * PI * double(T)) / double(TickCount);
                        const FVector2D Dir(FMath::Cos(Ang), FMath::Sin(Ang));
                        const double TickLen = (T % 3 == 0) ? 7.5 : 4.0;
                        const FVector2D P0 = OriginPx + Dir * FMath::Max(2.0, RadPx - TickLen);
                        const FVector2D P1 = OriginPx + Dir * (RadPx - 0.5);
                        Canvas.AddFeatheredStroke(P0, P1, (T % 3 == 0) ? 1.5 : 1.0, WithAlpha(WhiteGold, WaveA * ((T % 3 == 0) ? 0.58f : 0.34f)), 0.5);
                    }
                }
            }

            // Secondary & Tertiary Confirmation Echo Ripples (sleek, refined rings reinforcing near->far order)
            auto PaintEchoRipple = [&](bool bActive, double Progress, double RadiusCm, float Strength)
            {
                if (!bActive || RadiusCm <= 20.0) return;
                const double RadPx = RadiusCm * CurScale;
                const float Alpha = float(FMath::Sin(Progress * PI)) * Strength * WF.FadeOut;
                if (Alpha <= 0.01f) return;
                if (RadPx > 14.0)
                {
                    Canvas.AddRing(OriginPx, RadPx - 5.0, 10.0, 64, WithAlpha(DeepAmber, Alpha * 0.24f), 5.0);
                }
                Canvas.AddRing(OriginPx, RadPx, 2.2, 64, WithAlpha(BrightGold, Alpha * 0.82f), 1.2);
                Canvas.AddRing(OriginPx, RadPx + 0.4, 1.0, 64, WithAlpha(WhiteGold, Alpha * 0.90f), 0.5);
            };
            PaintEchoRipple(WF.bWave2Active, WF.Wave2Progress, WF.Wave2RadiusCm, 0.58f);
            PaintEchoRipple(WF.bWave3Active, WF.Wave3Progress, WF.Wave3RadiusCm, 0.36f);

            // 4) Progressive Tunnel Golden Energy Veins (light up segment-by-segment as wavefront races down each tunnel!)
            const auto& Tunnels = DM.GetTunnelPaths();
            for (int32 Tid : Pulse.HighlightTunnels)
            {
                if (!Tunnels.IsValidIndex(Tid) || Tunnels[Tid].CenterlineXY.Num() < 2) continue;
                TArray<FVector2D> SmoothWorld;
                BuildSmoothCurve(Tunnels[Tid].CenterlineXY, 3, SmoothWorld);
                if (SmoothWorld.Num() < 2) continue;

                TArray<FVector2D> ScreenPts;
                ScreenPts.SetNumUninitialized(SmoothWorld.Num());
                for (int32 i = 0; i < SmoothWorld.Num(); ++i) ScreenPts[i] = Project(SmoothWorld[i], Size);

                FVector2D BestTipPx = FVector2D::ZeroVector;
                float BestTipEtch = 0.f;
                for (int32 i = 0; i + 1 < SmoothWorld.Num(); ++i)
                {
                    const FVector2D MidWorld = 0.5 * (SmoothWorld[i] + SmoothWorld[i + 1]);
                    const double SegDistCm = FVector2D::Distance(Pulse.OriginXY, MidWorld);
                    float Reveal, Etch, Echo, Breath;
                    EvalRadialResonance(SegDistCm, Reveal, Etch, Echo, Breath);
                    if (Reveal <= 0.01f) continue;

                    const float TunA = Reveal * FMath::Clamp(0.24f + 0.24f * Breath + 0.68f * Etch + 0.30f * Echo, 0.f, 0.96f) * WF.FadeOut;
                    Canvas.AddFeatheredStroke(ScreenPts[i], ScreenPts[i + 1], 8.5 + 3.5 * Etch, WithAlpha(DeepAmber, TunA * 0.36f), 3.6);
                    Canvas.AddFeatheredStroke(ScreenPts[i], ScreenPts[i + 1], 2.8 + 1.4 * Etch, WithAlpha(BrightGold, TunA * 0.88f), 1.0);
                    if (Etch > 0.18f)
                    {
                        Canvas.AddFeatheredStroke(ScreenPts[i], ScreenPts[i + 1], 2.2 + 1.6 * Etch, WithAlpha(WhiteGold, Etch * Reveal * WF.FadeOut * 0.95f), 0.9);
                        if (Etch > BestTipEtch)
                        {
                            BestTipEtch = Etch;
                            BestTipPx = 0.5 * (ScreenPts[i] + ScreenPts[i + 1]);
                        }
                    }
                }
                if (BestTipEtch > 0.38f)
                {
                    Canvas.AddRadialSoftGlow(BestTipPx, 13.0 + 6.0 * BestTipEtch, 16,
                        WithAlpha(WhiteGold, BestTipEtch * WF.FadeOut * 0.92f),
                        WithAlpha(DeepAmber, BestTipEtch * WF.FadeOut * 0.42f));
                }
            }

            // 5) Per-Segment Wavefront-Masked Marching-Squares Wall Contours + Live Wall-Etching Sparks + 4 Revealed Comets!
            auto PaintContourLoop = [&](const TArray<FVector2D>& WorldPts, int32 LoopIdx)
            {
                const int32 N = WorldPts.Num();
                if (N < 3) return;

                TArray<FVector2D> ScreenPts;
                ScreenPts.SetNumUninitialized(N);
                TArray<double> CumLen;
                CumLen.SetNumUninitialized(N);
                CumLen[0] = 0.0;
                for (int32 i = 0; i < N; ++i)
                {
                    ScreenPts[i] = Project(WorldPts[i], Size);
                    if (i > 0) CumLen[i] = CumLen[i - 1] + FVector2D::Distance(ScreenPts[i - 1], ScreenPts[i]);
                }
                const double TotalLen = CumLen.Last();
                if (TotalLen < 16.0) return;

                // Four counter-propagating sleek white-gold comets (strictly gated by local Reveal so they NEVER float in fog!)
                const double Heads[4] = {
                    FMath::Fmod(WF.Elapsed * 0.24 + double(LoopIdx) * 0.27, 1.0),
                    FMath::Fmod(WF.Elapsed * 0.24 + 0.50 + double(LoopIdx) * 0.27, 1.0),
                    FMath::Fmod(1.0 - FMath::Fmod(WF.Elapsed * 0.19 + double(LoopIdx) * 0.41, 1.0), 1.0),
                    FMath::Fmod(1.0 - FMath::Fmod(WF.Elapsed * 0.19 + 0.50 + double(LoopIdx) * 0.41, 1.0), 1.0),
                };
                auto WrapDist = [](double U, double H) -> double
                {
                    const double D = FMath::Abs(U - H);
                    return FMath::Min(D, 1.0 - D);
                };

                TArray<FVector2D, TInlineAllocator<16>> EtchSparks;
                for (int32 i = 0; i + 1 < N; ++i)
                {
                    const FVector2D MidWorld = 0.5 * (WorldPts[i] + WorldPts[i + 1]);
                    const double SegDistCm = FVector2D::Distance(Pulse.OriginXY, MidWorld);
                    float Reveal, Etch, Echo, Breath;
                    EvalRadialResonance(SegDistCm, Reveal, Etch, Echo, Breath);
                    if (Reveal <= 0.01f) continue;

                    const FVector2D& PA = ScreenPts[i];
                    const FVector2D& PB = ScreenPts[i + 1];
                    const float SegA = Reveal * WF.FadeOut;

                    const double OuterW = 4.8 + 1.8 * double(Breath) + 2.4 * double(Etch);
                    const double CoreW  = 2.0 + 0.9 * double(Breath) + 1.4 * double(Etch);
                    const float OuterA  = FMath::Clamp((0.22f + 0.22f * Breath + 0.36f * Etch + 0.22f * Echo) * SegA, 0.f, 0.76f);
                    const float CoreA   = FMath::Clamp((0.68f + 0.24f * Breath + 0.32f * Etch + 0.20f * Echo) * SegA, 0.f, 1.0f);

                    Canvas.AddFeatheredStroke(PA, PB, OuterW, WithAlpha(DeepAmber, OuterA), 2.0);
                    Canvas.AddFeatheredStroke(PA, PB, CoreW,  WithAlpha(BrightGold, CoreA), 0.85);

                    // Incandescent white-gold etching line right where the expanding circular ripple slices the cavern wall!
                    if (Etch > 0.14f)
                    {
                        Canvas.AddFeatheredStroke(PA, PB, 2.8 + 2.2 * double(Etch), WithAlpha(WhiteGold, Etch * SegA * 0.98f), 1.3);
                        if (Etch > 0.58f && EtchSparks.Num() < 16)
                        {
                            const FVector2D MidPx = 0.5 * (PA + PB);
                            bool bTooClose = false;
                            for (const FVector2D& S : EtchSparks)
                            {
                                if (FVector2D::DistSquared(S, MidPx) < 484.0) { bTooClose = true; break; } // >= 22 px spacing
                            }
                            if (!bTooClose) EtchSparks.Add(MidPx);
                        }
                    }

                    // Sleek racing white-gold comet crests on already-unveiled wall segments
                    if (Reveal > 0.72f)
                    {
                        const double MidU = 0.5 * (CumLen[i] + CumLen[i + 1]) / TotalLen;
                        float Spark = 0.f;
                        for (int32 c = 0; c < 4; ++c)
                        {
                            const double DC = WrapDist(MidU, Heads[c]);
                            Spark = FMath::Max(Spark, float(FMath::Exp(-(DC * DC) / (2.0 * 0.024 * 0.024))));
                        }
                        if (Spark > 0.10f)
                        {
                            const float CometFade = FMath::SmoothStep(0.72f, 0.98f, Reveal);
                            Canvas.AddFeatheredStroke(PA, PB, 3.0 + 1.8 * Spark, WithAlpha(WhiteGold, Spark * CometFade * SegA * 0.94f), 1.2);
                        }
                    }
                }

                // Crisp radial sparks right at active wavefront × cavern-wall intersection points
                for (const FVector2D& SP : EtchSparks)
                {
                    Canvas.AddRadialSoftGlow(SP, 12.5, 16, WithAlpha(WhiteGold, WF.FadeOut * 0.95f), WithAlpha(DeepAmber, WF.FadeOut * 0.45f));
                }

                // Optical bokeh comet heads (strictly gated by local Reveal at comet's world position!)
                auto SampleLoop = [&](double TargetU, FVector2D& OutPx, FVector2D& OutWorld)
                {
                    const double TargetPx = TargetU * TotalLen;
                    for (int32 i = 0; i + 1 < N; ++i)
                    {
                        if (CumLen[i + 1] >= TargetPx)
                        {
                            const double Span = FMath::Max(1e-4, CumLen[i + 1] - CumLen[i]);
                            const double F = FMath::Clamp((TargetPx - CumLen[i]) / Span, 0.0, 1.0);
                            OutPx = FMath::Lerp(ScreenPts[i], ScreenPts[i + 1], F);
                            OutWorld = FMath::Lerp(WorldPts[i], WorldPts[i + 1], F);
                            return;
                        }
                    }
                    OutPx = ScreenPts.Last();
                    OutWorld = WorldPts.Last();
                };
                for (int32 c = 0; c < 4; ++c)
                {
                    FVector2D CometPx, CometWorld;
                    SampleLoop(Heads[c], CometPx, CometWorld);
                    const double CometDistCm = FVector2D::Distance(Pulse.OriginXY, CometWorld);
                    const float CometReveal = FMath::SmoothStep(float(CometDistCm - 120.0), float(CometDistCm + 180.0), float(WF.Wave1RadiusCm));
                    if (CometReveal > 0.25f)
                    {
                        const float CA = CometReveal * WF.FadeOut;
                        Canvas.AddRadialSoftGlow(CometPx, (c < 2 ? 14.0 : 11.5), 16,
                            WithAlpha(WhiteGold, CA * 0.92f), WithAlpha(DeepAmber, CA * 0.44f));
                    }
                }
            };

            if (!Data.MineScoutContourLoops.IsEmpty())
            {
                for (int32 li = 0; li < Data.MineScoutContourLoops.Num(); ++li)
                {
                    PaintContourLoop(Data.MineScoutContourLoops[li].WorldPoints, li);
                }
            }
            else
            {
                // Fallback for non-MineCavern dungeons: exact room WorldBounds perimeter loops
                int32 FallbackIdx = 0;
                for (const auto& Pair : Pulse.NodeHops)
                {
                    const auto* RN = DM.GetRoomNodes().Find(Pair.Key);
                    if (!RN || !RN->WorldBounds.IsValid) continue;
                    const FVector2D BMin(RN->WorldBounds.Min);
                    const FVector2D BMax(RN->WorldBounds.Max);
                    TArray<FVector2D> RectLoop = {
                        FVector2D(BMin.X, BMin.Y), FVector2D(BMax.X, BMin.Y),
                        FVector2D(BMax.X, BMax.Y), FVector2D(BMin.X, BMax.Y),
                        FVector2D(BMin.X, BMin.Y)
                    };
                    PaintContourLoop(RectLoop, FallbackIdx++);
                }
            }

            // 6) Exact Wavefront-Arrival Per-Room Discovery Ping Bursts (strictly near -> far as the ripple hits each room!)
            const double SweepSpeedCm = FMath::Max(1200.0, WF.MaxRadiusCm / FMath::Max(0.5, WF.Wave1Duration));
            for (const auto& Pair : Pulse.NodeHops)
            {
                const auto* RN = DM.GetRoomNodes().Find(Pair.Key);
                if (!RN || RN->Floor != Floor) continue;
                FBox2D WB(ForceInit);
                FVector2D Centroid = FVector2D(RN->InteriorCenter);
                DM.GetRoomWalkableBounds(Pair.Key, WB, Centroid);
                const FVector2D CenterPx = Project(Centroid, Size);
                const double RoomDistCm = GetScoutRoomCenterDistCm(Pair.Key);

                const double HitDeltaCm = WF.Wave1RadiusCm - RoomDistCm;
                if (HitDeltaCm < -60.0) continue; // Wavefront has NOT reached this chamber yet!

                const double RoomAge = FMath::Max(0.0, (HitDeltaCm + 60.0) / SweepSpeedCm);

                // Crisp initial lock-on discovery burst right as the wavefront unveils this room (0.0 .. 1.05s)
                if (RoomAge < 1.05)
                {
                    const double T = RoomAge / 1.05;
                    const double Ease = 1.0 - FMath::Pow(1.0 - T, 2.2);
                    const double RingR = FMath::Lerp(6.0, 52.0, Ease);
                    const float RingA = float(FMath::Pow(1.0 - T, 1.35)) * WF.FadeOut;
                    Canvas.AddRing(CenterPx, RingR, 3.6, 36, WithAlpha(BrightGold, RingA * 0.95f), 1.8);
                    Canvas.AddRing(CenterPx, RingR * 0.64, 1.8, 32, WithAlpha(WhiteGold, RingA * 0.92f), 0.9);

                    // Incandescent centroid discovery diamond flash
                    const float FlashA = float(FMath::Exp(-RoomAge * 3.8)) * WF.FadeOut;
                    if (FlashA > 0.02f)
                    {
                        Canvas.AddRadialSoftGlow(CenterPx, 28.0 + 10.0 * FlashA, 22,
                            WithAlpha(WhiteGold, FlashA * 0.95f), WithAlpha(DeepAmber, FlashA * 0.48f));
                    }
                }
                else
                {
                    // Gentle echo lock-on ring when Wave2 or Wave3 sweeps across this room!
                    auto TryEchoPing = [&](bool bWaveActive, double WaveRadCm, float Strength)
                    {
                        if (!bWaveActive) return;
                        const double D = WaveRadCm - RoomDistCm;
                        if (D < 0.0 || D > SweepSpeedCm * 0.85) return;
                        const double T = D / (SweepSpeedCm * 0.85);
                        const double RingR = FMath::Lerp(8.0, 38.0, 1.0 - FMath::Pow(1.0 - T, 2.0));
                        const float RingA = float(FMath::Pow(1.0 - T, 1.5)) * Strength * WF.FadeOut;
                        Canvas.AddRing(CenterPx, RingR, 2.4, 32, WithAlpha(BrightGold, RingA), 1.2);
                    };
                    TryEchoPing(WF.bWave2Active, WF.Wave2RadiusCm, 0.65f);
                    TryEchoPing(WF.bWave3Active, WF.Wave3RadiusCm, 0.42f);
                }

                // Soft warm golden room anchor glow once revealed
                const float RevealLock = FMath::SmoothStep(0.0f, 0.25f, float(RoomAge));
                const float SubtleB = 0.5f + 0.5f * FMath::Sin(float(WF.Elapsed * 3.6 - RoomDistCm * 0.002));
                const float CoreA = RevealLock * (0.20f + 0.22f * SubtleB) * WF.FadeOut;
                Canvas.AddRadialSoftGlow(CenterPx, 20.0 + 6.0 * SubtleB, 20,
                    WithAlpha(WhiteGold, CoreA * 0.72f), WithAlpha(DeepAmber, CoreA * 0.30f));
            }

            Canvas.Flush(Out, BaseLayer + 2, WhiteRes);

            // 7) Top-center sleek Cold Steel Golden Exploration Banner Pill + live wavefront scan progress hairline!
            if (WF.Elapsed < 8.2)
            {
                const float BannerA = FMath::SmoothStep(0.0f, 0.25f, float(WF.Elapsed)) * (1.f - FMath::SmoothStep(7.0f, 8.2f, float(WF.Elapsed)));
                if (BannerA > 0.02f)
                {
                    const FString MainLine = !Session->ScoutBannerTitle.IsEmpty()
                        ? Session->ScoutBannerTitle
                        : FString::Printf(TEXT("✦ 路线探索脉冲 · 已标出前方 %d 处未知矿室轮廓"), FMath::Max(1, Pulse.NewlyScoutedCount));
                    const FString SubLine = Session->ScoutBannerDetail;
                    const auto Measure = Renderer->GetFontMeasureService();
                    const FVector2D MainSz = FVector2D(Measure->Measure(MainLine, TitleFont));
                    const FVector2D SubSz  = SubLine.IsEmpty() ? FVector2D::ZeroVector : FVector2D(Measure->Measure(SubLine, SmallFont));
                    const double PillW = FMath::Max(MainSz.X, SubSz.X) + 36.0;
                    const double PillH = SubLine.IsEmpty() ? (MainSz.Y + 20.0) : (MainSz.Y + SubSz.Y + 24.0);
                    const FVector2D PillPos((Size.X - PillW) * 0.5, 16.0);

                    FSlateDrawElement::MakeBox(Out, BaseLayer + 11,
                        G.ToPaintGeometry(FVector2D(PillW, PillH), FSlateLayoutTransform(PillPos)),
                        White, ESlateDrawEffect::None, FLinearColor(0.04f, 0.05f, 0.07f, 0.90f * BannerA));

                    const TArray<FVector2D> Frame = {
                        PillPos, PillPos + FVector2D(PillW, 0.0), PillPos + FVector2D(PillW, PillH),
                        PillPos + FVector2D(0.0, PillH), PillPos
                    };
                    FSlateDrawElement::MakeLines(Out, BaseLayer + 11, G.ToPaintGeometry(), Frame, ESlateDrawEffect::None,
                        WithAlpha(DeepAmber, (0.40f + 0.30f * GlobalBreath) * BannerA), true, 3.5f);
                    FSlateDrawElement::MakeLines(Out, BaseLayer + 12, G.ToPaintGeometry(), Frame, ESlateDrawEffect::None,
                        WithAlpha(BrightGold, 0.92f * BannerA), true, 1.35f);

                    // Live golden scan progress hairline synced 1:1 to Wave1Progress along bottom edge of banner!
                    const double BarFillW = FMath::Clamp(WF.Wave1Progress, 0.0, 1.0) * (PillW - 4.0);
                    if (BarFillW > 2.0)
                    {
                        FSlateDrawElement::MakeBox(Out, BaseLayer + 12,
                            G.ToPaintGeometry(FVector2D(BarFillW, 2.2), FSlateLayoutTransform(PillPos + FVector2D(2.0, PillH - 3.2))),
                            White, ESlateDrawEffect::None, WithAlpha(BrightGold, 0.92f * BannerA));
                        if (WF.Wave1Progress > 0.01 && WF.Wave1Progress < 0.99)
                        {
                            FSlateDrawElement::MakeBox(Out, BaseLayer + 13,
                                G.ToPaintGeometry(FVector2D(10.0, 2.8), FSlateLayoutTransform(PillPos + FVector2D(FMath::Max(2.0, 2.0 + BarFillW - 8.0), PillH - 3.5))),
                                White, ESlateDrawEffect::None, WithAlpha(WhiteGold, BannerA));
                        }
                    }

                    FSlateDrawElement::MakeText(Out, BaseLayer + 12,
                        G.ToPaintGeometry(FSlateLayoutTransform(PillPos + FVector2D((PillW - MainSz.X) * 0.5, 8.0))),
                        MainLine, TitleFont, ESlateDrawEffect::None, WithAlpha(WhiteGold, BannerA));
                    if (!SubLine.IsEmpty())
                    {
                        FSlateDrawElement::MakeText(Out, BaseLayer + 12,
                            G.ToPaintGeometry(FSlateLayoutTransform(PillPos + FVector2D((PillW - SubSz.X) * 0.5, 12.0 + MainSz.Y))),
                            SubLine, SmallFont, ESlateDrawEffect::None, WithAlpha(BrightGold, 0.92f * BannerA));
                    }
                }
            }
        }

        virtual int32 OnPaint(const FPaintArgs&,const FGeometry& G,const FSlateRect&,FSlateWindowElementList& Out,
            int32 L,const FWidgetStyle&,bool) const override
        {
            const FVector2D Size=G.GetLocalSize();
            const FBox2D View(FVector2D::ZeroVector,Size);
            const auto* White=FCoreStyle::Get().GetBrush("WhiteBrush");
            auto Box=[&](int32 Layer,FVector2D At,FVector2D Span,const FLinearColor& Tint,const FSlateBrush* Brush)
            {
                FSlateDrawElement::MakeBox(Out,L+Layer,G.ToPaintGeometry(Span,FSlateLayoutTransform(At)),Brush,ESlateDrawEffect::None,Tint);
            };
            auto Line=[&](int32 Layer,const TArray<FVector2D>& P,const FLinearColor& Tint,float Width=1.f)
            {
                FSlateDrawElement::MakeLines(Out,L+Layer,G.ToPaintGeometry(),P,ESlateDrawEffect::None,Tint,true,Width);
            };
            auto Text=[&](FVector2D At,const FString& Value,const FSlateFontInfo& Face,const FLinearColor& Tint)
            {
                const auto Paint=G.ToPaintGeometry(FSlateLayoutTransform(At));
                FSlateDrawElement::MakeText(Out,L+8,Paint,Value,Face,ESlateDrawEffect::None,Tint);
            };
            Box(0,{0,0},Size,ColdSteelUI::Content,White);
            if (Data.IsLoadingHubPhoto())
            {
                Text({12,8},TEXT("正在载入主神空间地图"),Font,ColdSteelUI::TextSecondary);
                return L+8;
            }
            if (Data.Surface.IsValid())
            {
                const auto NW=Project({Data.Bounds.Max.X,Data.Bounds.Min.Y},Size);
                const auto SE=Project({Data.Bounds.Min.X,Data.Bounds.Max.Y},Size);
                const auto Rect=G.ToPaintGeometry(SE-NW,FSlateLayoutTransform(NW));
                // UE writes zero alpha for SCS_BaseColor. Only the overlay uses transparency.
                FSlateDrawElement::MakeBox(Out,L+1,Rect,&MapBrush,ESlateDrawEffect::IgnoreTextureAlpha,FLinearColor::White);
                if (Data.ReliefOverlay.IsValid())
                    FSlateDrawElement::MakeBox(Out,L+2,Rect,&ReliefBrush,ESlateDrawEffect::None,FLinearColor::White);
            }
            const auto& DungeonMap=Session->DungeonMap;
            const auto* Layer=Data.bDungeon && !Data.bWaitingForDungeon?DungeonMap.Layers.Find(Floor):nullptr;
            const FScoutWavefrontState ScoutWF = ComputeScoutWavefront();
            if (Data.bMineCavern && !Data.bWaitingForDungeon)
            {
                if (ScoutWF.bActive && ScoutWF.bRevealing
                    && Data.MineBasePrePulseSilhouetteTexture.IsValid() && Data.MineBasePrePulseSilhouetteBounds.bIsValid
                    && Data.MineSilhouetteTexture.IsValid() && Data.MineSilhouetteBounds.bIsValid)
                {
                    const FVector2D OriginXY = DungeonMap.ActiveScoutPulse.OriginXY;
                    PaintRadialMaskedTexture(G, Out, L + 1, Size, MineBasePrePulseSilhouetteBrush, Data.MineBasePrePulseSilhouetteBounds, OriginXY, 0.0,
                        [&](const FVector2D&, double DistCm) -> FLinearColor
                        {
                            const float Reveal = FMath::SmoothStep(float(DistCm - 240.0), float(DistCm + 140.0), float(ScoutWF.Wave1RadiusCm));
                            const float BaseA  = 1.0f - FMath::SmoothStep(0.52f, 1.0f, Reveal);
                            return FLinearColor(1.f, 1.f, 1.f, BaseA);
                        });
                    PaintRadialMaskedTexture(G, Out, L + 1, Size, MineSilhouetteBrush, Data.MineSilhouetteBounds, OriginXY, 0.0,
                        [&](const FVector2D&, double DistCm) -> FLinearColor
                        {
                            const float Reveal = FMath::SmoothStep(float(DistCm - 240.0), float(DistCm + 140.0), float(ScoutWF.Wave1RadiusCm));
                            return FLinearColor(1.f, 1.f, 1.f, Reveal);
                        });
                }
                else if (Data.MineSilhouetteTexture.IsValid() && Data.MineSilhouetteBounds.bIsValid)
                {
                    const auto NW=Project({Data.MineSilhouetteBounds.Max.X,Data.MineSilhouetteBounds.Min.Y},Size);
                    const auto SE=Project({Data.MineSilhouetteBounds.Min.X,Data.MineSilhouetteBounds.Max.Y},Size);
                    const auto Rect=G.ToPaintGeometry(SE-NW,FSlateLayoutTransform(NW));
                    FSlateDrawElement::MakeBox(Out,L+1,Rect,&MineSilhouetteBrush,ESlateDrawEffect::None,FLinearColor::White);
                }
            }
            else if (Layer)
            {
                FBox2D WorldView(ForceInit);
                WorldView+=AtScreen(FVector2D::ZeroVector,Size);
                WorldView+=AtScreen(Size,Size);
                Layer->ForEachVisiblePatch(WorldView,[&](const FColdSteelDungeonPatch& Area)
                {
                    const auto NW=Project({Area.Bounds.Max.X,Area.Bounds.Min.Y},Size);
                    const auto SE=Project({Area.Bounds.Min.X,Area.Bounds.Max.Y},Size);
                    Box(1,NW,SE-NW,Area.bPassage?ColdSteelUI::Gray(68):ColdSteelUI::Gray(87),White);
                });
            }

            if (ScoutWF.bActive)
            {
                PaintMineScoutGoldenPulse(G, Out, L + 2, Size, ScoutWF);
            }

            // Choose a 1/2/5 metric interval, with origin-anchored grid lines at all zooms.
            const double CmPerBar=96./Scale(Size);
            const double Decade=FMath::Pow(10.,FMath::FloorToDouble(FMath::LogX(10.,CmPerBar)));
            const double Unit=CmPerBar/Decade;
            const double Interval=Decade*(Unit>=5.?5.:Unit>=2.?2.:1.);
            const double Spacing=Interval*Scale(Size);
            const auto Origin=Project(FVector2D::ZeroVector,Size);
            for (double X=FMath::Fmod(Origin.X,Spacing);X<Size.X;X+=Spacing)
                Line(2,{{X,0},{X,Size.Y}},ColdSteelUI::AttributeRow);
            for (double Y=FMath::Fmod(Origin.Y,Spacing);Y<Size.Y;Y+=Spacing)
                Line(2,{{0,Y},{Size.X,Y}},ColdSteelUI::AttributeRow);

            TArray<FBox2D,TInlineAllocator<32>> Labels;
            const auto Measure=FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
            auto Mark=[&](FVector2D At,const FString& Label,const FLinearColor& Color)
            {
                if (!View.IsInsideOrOn(At)) return;
                const TArray<FVector2D> Diamond={At+FVector2D(0,-5),At+FVector2D(5,0),At+FVector2D(0,5),At+FVector2D(-5,0),At+FVector2D(0,-5)};
                Line(5,Diamond,ColdSteelUI::GlassFallback,5.f);
                Line(5,Diamond,Color,2.f);
                const FVector2D Span=FVector2D(Measure->Measure(Label,Font))+FVector2D(10,4);
                FVector2D Pos=At+FVector2D(8,-Span.Y*.5);
                if (Pos.X+Span.X>Size.X) Pos.X=At.X-Span.X-8;
                const FBox2D Rect(Pos,Pos+Span);
                if (!View.IsInsideOrOn(Rect.Min) || !View.IsInsideOrOn(Rect.Max) ||
                    Labels.ContainsByPredicate([&](const FBox2D& Used){return Used.Intersect(Rect);})) return;
                Labels.Add(Rect.ExpandBy(2.));
                Box(6,Pos,Span,ColdSteelUI::GlassTint,White);
                Text(Pos+FVector2D(5,2),Label,Font,Color);
            };
            auto UserMark=[&](const FColdSteelMapMarker& M,bool bDraft)
            {
                if (M.Region!=Data.RegionKey || M.Floor!=Floor) return;
                const auto At=Project(FVector2D(M.Position),Size);
                const auto Color=FColdSteelMapMarkers::Color(M.ColorIndex);
                if ((bDraft || M.Id==Session->SelectedMarker) && View.IsInsideOrOn(At))
                    Line(5,{At+FVector2D(-8,-8),At+FVector2D(8,-8),At+FVector2D(8,8),At+FVector2D(-8,8),At+FVector2D(-8,-8)},Color,1.f);
                const FString Caption=M.Label+(M.bReadOnly?TEXT(" · ")+M.OwnerName:FString());
                Mark(At,bDraft?(M.Label.IsEmpty()?TEXT("新标记"):FColdSteelMapMarkers::CleanLabel(M.Label)):Caption,Color);
            };
            if (Session->MarkerDraft.IsSet()) UserMark(Session->MarkerDraft.GetValue(),true);
            for (const auto& M:Session->Markers.All())
                if (!Session->MarkerDraft.IsSet() || !M.Id.IsValid() || M.Id!=Session->MarkerDraft.GetValue().Id) UserMark(M,false);
            for (const auto& Poi : Data.Landmarks)
                if (Poi.Floor==Floor && !Poi.Label.IsEmpty() &&
                    (!Data.bDungeon || (Layer && DungeonMap.IsLandmarkKnown(FVector(Poi.Point,Poi.ActorZ),Floor,Poi.bVisibleWhenScouted))))
                {
                    float PoiRevealAlpha = 1.f;
                    if (ScoutWF.bActive && ScoutWF.bRevealing && Data.bMineCavern)
                    {
                        const int32 PoiRoom = DungeonMap.FindRoomNodeAt(FVector(Poi.Point, Poi.ActorZ));
                        if (PoiRoom != INDEX_NONE) PoiRevealAlpha = GetScoutRoomRevealAlpha(PoiRoom, ScoutWF);
                    }
                    if (PoiRevealAlpha <= 0.04f) continue;
                    const FLinearColor PoiCol = Poi.bMineEventDanger
                        ? FLinearColor(0.96f,0.44f,0.40f,PoiRevealAlpha)
                        : WithAlpha((Poi.bSmithLesson||Poi.bMineEvent)?ColdSteelUI::HUDGoldLight:ColdSteelUI::TextPrimary, PoiRevealAlpha);
                    Mark(Project(Poi.Point,Size),Poi.Label,PoiCol);
                }
            if (Data.bMineCavern && !Data.bWaitingForDungeon)
            {
                TArray<const FColdSteelDungeonRoomNode*> OrderedRooms;
                for (const auto& Pair : DungeonMap.GetRoomNodes()) OrderedRooms.Add(&Pair.Value);
                if (ScoutWF.bActive)
                {
                    OrderedRooms.Sort([&](const FColdSteelDungeonRoomNode& A, const FColdSteelDungeonRoomNode& B)
                    {
                        return GetScoutRoomCenterDistCm(A.NodeId) < GetScoutRoomCenterDistCm(B.NodeId);
                    });
                }
                for (const FColdSteelDungeonRoomNode* RNPtr : OrderedRooms)
                {
                    const FColdSteelDungeonRoomNode& RN = *RNPtr;
                    if (RN.Floor != Floor || RN.Visibility == EDungeonMapNodeVisibility::Hidden) continue;
                    if (RN.Visibility == EDungeonMapNodeVisibility::Visited && RN.Role == TEXT("entry_camp")) continue;
                    const float RoomRevealAlpha = GetScoutRoomRevealAlpha(RN.NodeId, ScoutWF);
                    if (RoomRevealAlpha <= 0.04f) continue;
                    FBox2D WalkBounds(ForceInit);
                    FVector2D WalkCentroid = FVector2D(RN.InteriorCenter);
                    DungeonMap.GetRoomWalkableBounds(RN.NodeId, WalkBounds, WalkCentroid);
                    if (RN.Visibility == EDungeonMapNodeVisibility::Visited)
                    {
                        const FVector2D Anchor = WalkBounds.bIsValid ? FVector2D(WalkBounds.Max.X, WalkCentroid.Y) : WalkCentroid;
                        Mark(Project(Anchor, Size), RN.DisplayName, WithAlpha(ColdSteelUI::TextPrimary, RoomRevealAlpha));
                    }
                    else
                    {
                        const FString Tag = (RN.Role == TEXT("stage_boss")) ? TEXT("领主圣堂（已侦察）") : (RN.Role == TEXT("small_transition") ? TEXT("未知事件室（侦察）") : (RN.DisplayName + TEXT("（侦察）")));
                        const FLinearColor BaseCol = (RN.Role == TEXT("stage_boss")) ? FLinearColor(0.96f,0.44f,0.40f,1.f) : (RN.bScoutedByEvent ? ColdSteelUI::HUDGoldLight : FLinearColor(0.72f,0.84f,0.96f,1.f));
                        Mark(Project(WalkCentroid, Size), Tag, WithAlpha(BaseCol, RoomRevealAlpha));
                    }
                }
            }
            else if (Layer) for (const auto& Label : Layer->Labels)
            {
                FString Caption=Label.Text;
                if (Label.Destination.IsSet())
                {
                    const auto* Other=DungeonMap.Layers.Find(Label.Destination.GetValue());
                    if (Other && Other->Labels.ContainsByPredicate([&](const auto& L){return L.RampNode==Label.RampNode;}))
                        Caption+=TEXT("至")+FColdSteelDungeonMap::FloorName(Label.Destination.GetValue());
                }
                Mark(Project(Label.Point,Size),Caption,ColdSteelUI::TextPrimary);
            }

            if (PlayerFloor==Floor)
            {
                const auto At=Project(PlayerXY,Size);
                const double Rad=FMath::DegreesToRadians(Heading);
                const FVector2D Forward(FMath::Sin(Rad),-FMath::Cos(Rad)),Side(-Forward.Y,Forward.X);
                TArray<FVector2D> Arrow={At+Forward*11,At-Forward*7+Side*7,At-Forward*3,At-Forward*7-Side*7,At+Forward*11};
                Line(9,Arrow,ColdSteelUI::GlassTint,5.f);
                Line(10,Arrow,ColdSteelUI::HUDGoldLight,2.5f);
            }
            Box(7,{8,8},{58,28},ColdSteelUI::GlassTint,White);
            Text({16,12},TEXT("北 N"),Number,ColdSteelUI::TextPrimary);
            const double Y=Size.Y-16;
            Box(7,{8,Y-26},{Spacing+20,36},ColdSteelUI::GlassTint,White);
            Line(7,{{16,Y-4},{16,Y},{16+Spacing,Y},{16+Spacing,Y-4}},ColdSteelUI::TextPrimary);
            Text({16,Y-22},FString::Printf(TEXT("%g m"),Interval*.01),Number,ColdSteelUI::TextPrimary);
            if (Data.bWaitingForForest || Data.bWaitingForDungeon || Data.IsSampling())
                Text({78,12},Data.bWaitingForDungeon?TEXT("正在获取地牢布局"):TEXT("正在绘制地表"),Font,ColdSteelUI::TextSecondary);
            else if (Data.bSurfaceUnavailable)
                Text({78,12},TEXT("丘陵底图暂不可用"),Font,ColdSteelUI::TextSecondary);
            return L+16;
        }
    };

    class SMapPanel final : public SCompoundWidget
    {
    public:
        SLATE_BEGIN_ARGS(SMapPanel) {}
        SLATE_END_ARGS()
        void Construct(const FArguments&,APlayerController* Player,TSharedRef<FColdSteelWorldMapSession> Session,FSimpleDelegate Close)
        {
            Panel=ColdSteelUI::RoundedBrush(ColdSteelUI::GlassTint,ColdSteelUI::PanelRadius);
            Notice=ColdSteelUI::RoundedBrush(ColdSteelUI::GlassFallback,ColdSteelUI::CardRadius);
            Style=ColdSteelUI::ButtonStyle();
            auto Editor=SNew(SColdSteelMapMarkerEditor,Player,Session)
                .OnSelected_Lambda([this](const FColdSteelMapMarker& Marker){if(Canvas) Canvas->FocusMarker(Marker);});
            SAssignNew(Canvas,SMapCanvas,Player,Session,Close)
                .OnPickMarker(Editor,&SColdSteelMapMarkerEditor::Begin);
            Editor->SetMapContent(SNew(SOverlay)
                + SOverlay::Slot()[Canvas.ToSharedRef()]
                + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(FMargin(12,46,12,0))
                    [SNew(SBorder).BorderImage(&Notice).Padding(FMargin(10,8))
                        .Visibility_Lambda([this](){return Canvas->Status().IsEmpty()?EVisibility::Collapsed:EVisibility::HitTestInvisible;})
                        [SNew(STextBlock).Text(Canvas.ToSharedRef(),&SMapCanvas::Status).Font(ColdSteelUI::TextFont(14*.75f))
                            .ColorAndOpacity(ColdSteelUI::Warning)]]);
            auto Action=[&](TAttribute<FText> Caption,FSimpleDelegate Click)
            {
                return SNew(SBox).MinDesiredWidth(88).HeightOverride(ColdSteelUI::ActionHeight)
                    [SNew(SButton).ButtonStyle(&Style).IsFocusable(false).HAlign(HAlign_Center).VAlign(VAlign_Center)
                        .OnClicked_Lambda([Click](){Click.ExecuteIfBound();return FReply::Handled();})
                        [SNew(STextBlock).Font(ColdSteelUI::TextFont(14*.75f)).ColorAndOpacity(ColdSteelUI::TextPrimary).Text(Caption)]];
            };
            auto Help=SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(18,4));
            for (const TCHAR* Hint : {TEXT("WASD 移动角色"),TEXT("单击选点"),TEXT("拖动浏览"),TEXT("滚轮缩放"),TEXT("Delete 删除所选"),TEXT("M / Esc 关闭")})
                Help->AddSlot()[SNew(STextBlock).Text(FText::FromString(Hint)).Font(ColdSteelUI::TextFont(12*.75f)).ColorAndOpacity(ColdSteelUI::TextSecondary)];
            auto Toolbar=SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(8,6))
                .IsEnabled_Lambda([Session](){return !Session->bEditingMarker;});
            Toolbar->AddSlot()
                [SNew(SBox).HeightOverride(ColdSteelUI::ActionHeight)
                    .Visibility(TAttribute<EVisibility>::CreateSP(Canvas.Get(),&SMapCanvas::FloorVisibility))
                    [SAssignNew(FloorMenu,SComboButton).ButtonStyle(&Style).IsFocusable(false)
                        .ContentPadding(FMargin(12,0)).VAlign(VAlign_Center)
                        .IsEnabled_Lambda([this](){return Canvas->KnownFloors().Num()>1;})
                        .ToolTip(ColdSteelToolTip::Make(FText::FromString(TEXT("已探索楼层及共享标记所在层；共享标记不会揭开迷雾"))))
                        .OnGetMenuContent_Lambda([this]() -> TSharedRef<SWidget>
                        {
                            auto Choices=SNew(SVerticalBox);
                            for(int32 Floor:Canvas->KnownFloors())
                            {
                                const FString Caption=FColdSteelDungeonMap::FloorName(Floor)+(Floor==Canvas->CurrentFloor()?TEXT(" · 当前所在"):
                                    Canvas->IsFloorExplored(Floor)?TEXT(" · 已探索"):TEXT(" · 共享标记"));
                                Choices->AddSlot().AutoHeight().Padding(0,2)
                                    [SNew(SBox).MinDesiredWidth(188).HeightOverride(ColdSteelUI::ActionHeight)
                                        [SNew(SButton).ButtonStyle(&Style).IsFocusable(false)
                                            .OnClicked_Lambda([this,Floor](){Canvas->SelectFloor(Floor);FloorMenu->SetIsOpen(false);return FReply::Handled();})
                                            [SNew(STextBlock).Text(FText::FromString(Caption))
                                                .Font(ColdSteelUI::TextFont(14*.75f,Floor==Canvas->ViewedFloor()))
                                                .ColorAndOpacity(Floor==Canvas->ViewedFloor()?ColdSteelUI::TextPrimary:ColdSteelUI::TextSecondary)]]];
                            }
                            return SNew(SBorder).BorderImage(&Notice).Padding(6)
                                [SNew(SBox).MaxDesiredHeight(240)
                                    [SNew(SScrollBox)+SScrollBox::Slot()[Choices]]];
                        })
                        .ButtonContent()[SNew(STextBlock).Text(Canvas.ToSharedRef(),&SMapCanvas::FloorLabel)
                            .Font(ColdSteelUI::TextFont(14*.75f)).ColorAndOpacity(ColdSteelUI::TextPrimary)]]];
            Toolbar->AddSlot()[SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth()[Action(FText::FromString(TEXT("缩小")),FSimpleDelegate::CreateLambda([this](){Canvas->ZoomStep(-1.);}))]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                    [SNew(SBox).WidthOverride(64).HAlign(HAlign_Center)
                        [SNew(STextBlock).Text(Canvas.ToSharedRef(),&SMapCanvas::ZoomLabel).Font(ColdSteelUI::NumberFont(14*.75f)).ColorAndOpacity(ColdSteelUI::TextPrimary)]]
                + SHorizontalBox::Slot().AutoWidth()[Action(FText::FromString(TEXT("放大")),FSimpleDelegate::CreateLambda([this](){Canvas->ZoomStep(1.);}))]];
            Toolbar->AddSlot()[Action(FText::FromString(TEXT("查看全图")),FSimpleDelegate::CreateSP(Canvas.ToSharedRef(),&SMapCanvas::FitView))];
            Toolbar->AddSlot()[Action(FText::FromString(TEXT("定位自己")),FSimpleDelegate::CreateSP(Canvas.ToSharedRef(),&SMapCanvas::Locate))];
            ChildSlot
            [SNew(SBackgroundBlur).BlurStrength(ColdSteelUI::GlassBlurStrength).BlurRadius(ColdSteelUI::GlassBlurRadius)
                .CornerRadius(FVector4(ColdSteelUI::PanelRadius)).Padding(0)
                [SNew(SBorder).BorderImage(&Panel).Padding(12)
                    [SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight().Padding(0,0,0,8)
                        [SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
                            [SNew(SVerticalBox)
                                + SVerticalBox::Slot().AutoHeight()
                                    [SNew(STextBlock).Text(Canvas.ToSharedRef(),&SMapCanvas::Title).ToolTip(ColdSteelToolTip::Make(TAttribute<FText>(Canvas.ToSharedRef(),&SMapCanvas::Title)))
                                        .Font(ColdSteelUI::TextFont(20*.75f,true)).OverflowPolicy(ETextOverflowPolicy::Ellipsis).ColorAndOpacity(ColdSteelUI::TextPrimary)]
                                + SVerticalBox::Slot().AutoHeight().Padding(0,4,0,0)
                                    [SNew(STextBlock).Text_Lambda([this,Session](){return Session->bEditingMarker?FText::FromString(TEXT("编辑标记 · 暂停角色移动")):Canvas->ViewStatus();})
                                        .Font(ColdSteelUI::TextFont(12*.75f)).OverflowPolicy(ETextOverflowPolicy::Ellipsis).ColorAndOpacity(ColdSteelUI::TextSecondary)]]
                            + SHorizontalBox::Slot().AutoWidth()[Action(FText::FromString(TEXT("关闭  M")),Close)]]
                        + SVerticalBox::Slot().AutoHeight().Padding(0,0,0,10)[Toolbar]
                        + SVerticalBox::Slot().FillHeight(1)[Editor]
                        + SVerticalBox::Slot().AutoHeight().Padding(0,8,0,0)[Help]
                    ]
                ]
            ];
        }
    private:
        FSlateBrush Panel,Notice;
        FButtonStyle Style;
        TSharedPtr<SMapCanvas> Canvas;
        TSharedPtr<SComboButton> FloorMenu;
    };
}

TSharedRef<SWidget> MakeColdSteelWorldMap(APlayerController* Player,TSharedRef<FColdSteelWorldMapSession> Session,FSimpleDelegate Close)
{
    return SNew(ColdSteelCartography::SMapPanel,Player,Session,Close);
}
