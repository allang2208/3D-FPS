#include "ColdSteelExplosiveWarnings.h"
#include "ColdSteelUIStyle.h"
#include "../Monsters/ExplosiveWarningSubsystem.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Framework/Application/SlateApplication.h"
#include "Fonts/FontMeasure.h"
#include "Rendering/DrawElements.h"
#include "Rendering/SlateRenderer.h"
#include "Styling/CoreStyle.h"
#include "Layout/Geometry.h"
#include <initializer_list>

namespace
{
constexpr int32 MaxGroups = 8;

struct FWarningGroup
{
    const FExplosiveWarning* Threat = nullptr;
    FVector2D Point = FVector2D::ZeroVector;
    FVector2D Target = FVector2D::ZeroVector;
    int32 Count = 0;
};

// Cold Steel V2 Translucent & Refined semantic tokens (aligned with ColdSteelUIStyle.h)
inline FLinearColor GlassFillNeutral()  { return FLinearColor::FromSRGBColor(FColor(18, 21, 27, 138)); }  // ~54% smoked glass
inline FLinearColor GlassFillLethal()   { return FLinearColor::FromSRGBColor(FColor(38, 15, 19, 148)); }  // ~58% subtle crimson blush
inline FLinearColor GlassFillWarning()  { return FLinearColor::FromSRGBColor(FColor(30, 24, 16, 142)); }  // ~56% warm amber blush
inline FLinearColor GlassFillCover()    { return FLinearColor::FromSRGBColor(FColor(20, 23, 28, 108)); }  // ~42% airy cover glass
inline FLinearColor PillFillBase(bool bCover)
{
    return bCover
        ? FLinearColor::FromSRGBColor(FColor(18, 21, 26, 112))
        : FLinearColor::FromSRGBColor(FColor(18, 21, 27, 148));
}
inline FLinearColor CrimsonGlow()       { return FLinearColor::FromSRGBColor(FColor(255, 46, 36, 255)); }
inline FLinearColor CrimsonHotCore()    { return FLinearColor::FromSRGBColor(FColor(255, 168, 148, 255)); }
inline FLinearColor HairlineSilver()    { return FLinearColor::FromSRGBColor(FColor(228, 232, 238, 112)); }
inline FLinearColor EtchedWhite()       { return FLinearColor::FromSRGBColor(FColor(238, 241, 246, 236)); }
inline FLinearColor CoverSteel()        { return FLinearColor::FromSRGBColor(FColor(148, 160, 173, 255)); }
inline FLinearColor HotSparkCore()      { return FLinearColor::FromSRGBColor(FColor(255, 242, 224, 255)); }

inline bool IsLethalState(const FExplosiveWarning& Threat)
{
    return Threat.bExposed && ((Threat.bArmed && Threat.Distance <= Threat.BlastRadius) || Threat.bHighUrgency);
}

inline FLinearColor ThreatAccent(const FExplosiveWarning& Threat)
{
    if (!Threat.bExposed) return CoverSteel();
    return IsLethalState(Threat) ? ColdSteelUI::DamageCritical : ColdSteelUI::Warning;
}

inline FLinearColor CornerBracketColor(const FExplosiveWarning& Threat)
{
    if (!Threat.bExposed) return CoverSteel().CopyWithNewOpacity(0.42f);
    return IsLethalState(Threat) ? ColdSteelUI::DamageCritical : ColdSteelUI::HUDGold;
}

inline float FusePulse(const FExplosiveWarning& Threat, float WorldTime)
{
    if (!Threat.bArmed) return 0.5f + 0.5f * FMath::Sin(WorldTime * 4.5f);
    const float P = Threat.FuseProgress;
    const float Freq = FMath::Lerp(2.4f, 8.5f, P * P);
    return 0.5f + 0.5f * FMath::Sin(WorldTime * Freq * 2.f * PI);
}

// One bounded anti-aliased custom-geometry batch; zero widget allocations or texture loads in Paint().
class FWarningCanvas
{
public:
    FWarningCanvas(const FGeometry& InGeometry, FSlateWindowElementList& InElements,
        int32 InLayer, const FLinearColor& InTint, float InScale, int32 Groups)
        : Geometry(InGeometry), Elements(InElements), Layer(InLayer), Tint(InTint), S(InScale)
    {
        Vertices.Reserve(Groups * 960);
        Indices.Reserve(Groups * 3200);
    }

    void Polygon(std::initializer_list<FVector2D> Points, const FLinearColor& Color)
    {
        const int32 Start = Vertices.Num();
        for (const FVector2D& Point : Points) Vertex(Point, Color);
        for (int32 I = 1; I + 1 < static_cast<int32>(Points.size()); ++I)
            Triangle(Start, Start + I, Start + I + 1);
    }

    void PolygonArray(const TArray<FVector2D>& Points, const FLinearColor& Color)
    {
        if (Points.Num() < 3) return;
        const int32 Start = Vertices.Num();
        for (const FVector2D& Point : Points) Vertex(Point, Color);
        for (int32 I = 1; I + 1 < Points.Num(); ++I)
            Triangle(Start, Start + I, Start + I + 1);
    }

    /** Anti-aliased feathered hairline segment for crisp etched icons and thin brackets. */
    void FineLine(const FVector2D& A, const FVector2D& B, float Width, const FLinearColor& Color)
    {
        const FVector2D Delta = B - A;
        const float Len = float(Delta.Size());
        if (Len < 0.01f || Color.A <= 0.001f) return;
        const FVector2D Dir = Delta / Len;
        const FVector2D Side(-Dir.Y, Dir.X);
        const float Half = FMath::Max(0.25f, Width * 0.5f) * S;
        const float Feather = 0.65f * S;
        const FLinearColor Clear = Color.CopyWithNewOpacity(0.f);
        const int32 Start = Vertices.Num();

        // 4-strip AA ribbon: [outer-left clear, left solid, right solid, outer-right clear]
        Vertex(A - Side * (Half + Feather), Clear);
        Vertex(A - Side * Half, Color);
        Vertex(A + Side * Half, Color);
        Vertex(A + Side * (Half + Feather), Clear);

        Vertex(B - Side * (Half + Feather), Clear);
        Vertex(B - Side * Half, Color);
        Vertex(B + Side * Half, Color);
        Vertex(B + Side * (Half + Feather), Clear);

        for (int32 Band = 0; Band < 3; ++Band)
            Quad(Start + Band, Start + Band + 1, Start + 4 + Band, Start + 5 + Band);
    }

    void PolylineLoop(const TArray<FVector2D>& Pts, float Width, const FLinearColor& Color)
    {
        const int32 N = Pts.Num();
        if (N < 2) return;
        for (int32 I = 0; I < N; ++I)
            FineLine(Pts[I], Pts[(I + 1) % N], Width, Color);
    }

    void PolylineOpen(const TArray<FVector2D>& Pts, float Width, const FLinearColor& Color)
    {
        for (int32 I = 0; I + 1 < Pts.Num(); ++I)
            FineLine(Pts[I], Pts[I + 1], Width, Color);
    }

    void Disk(const FVector2D& C, float Radius, const FLinearColor& Color, int32 Segments = 24)
    {
        if (Radius <= 0.01f || Color.A <= 0.001f) return;
        const int32 Start = Vertices.Num();
        const float R = Radius * S;
        const float Feather = 0.75f * S;
        Vertex(C, Color);
        for (int32 I = 0; I <= Segments; ++I)
        {
            const float A = 2.f * PI * I / Segments;
            const FVector2D Unit(FMath::Cos(A), FMath::Sin(A));
            Vertex(C + Unit * R, Color);
            Vertex(C + Unit * (R + Feather), Color.CopyWithNewOpacity(0.f));
            if (I == 0) continue;
            const int32 Prev = Start + 1 + (I - 1) * 2;
            const int32 Curr = Prev + 2;
            Triangle(Start, Prev, Curr);
            Quad(Prev, Prev + 1, Curr, Curr + 1);
        }
    }

    /** Soft radial halo disk fading smoothly to zero at outer radius. */
    void SoftGlow(const FVector2D& C, float Radius, const FLinearColor& CenterColor, int32 Segments = 24)
    {
        if (Radius <= 0.01f || CenterColor.A <= 0.001f) return;
        const int32 Start = Vertices.Num();
        const float R = Radius * S;
        const FLinearColor Edge = CenterColor.CopyWithNewOpacity(0.f);
        Vertex(C, CenterColor);
        for (int32 I = 0; I <= Segments; ++I)
        {
            const float A = 2.f * PI * I / Segments;
            Vertex(C + FVector2D(FMath::Cos(A), FMath::Sin(A)) * R, Edge);
            if (I > 0) Triangle(Start, Start + I, Start + I + 1);
        }
    }

    /** Translucent frosted chamfered octagon with subtle radial glass depth + AA outer edge. */
    void OctagonGlass(const FVector2D& C, float Radius, const FLinearColor& CenterCol, const FLinearColor& EdgeCol)
    {
        constexpr int32 Sides = 8;
        const int32 Start = Vertices.Num();
        const float R = Radius * S;
        const float Feather = 0.75f * S;
        Vertex(C, CenterCol);
        for (int32 I = 0; I <= Sides; ++I)
        {
            const float A = (float(I % Sides) + 0.5f) * (2.f * PI / Sides);
            const FVector2D U(FMath::Cos(A), FMath::Sin(A));
            Vertex(C + U * R, EdgeCol);
            Vertex(C + U * (R + Feather), EdgeCol.CopyWithNewOpacity(0.f));
            if (I == 0) continue;
            const int32 Prev = Start + 1 + (I - 1) * 2;
            const int32 Curr = Prev + 2;
            Triangle(Start, Prev, Curr);
            Quad(Prev, Prev + 1, Curr, Curr + 1);
        }
    }

    /** Razor-sharp 1px chamfered octagonal rim stroke. */
    void OctagonOutline(const FVector2D& C, float Radius, float Width, const FLinearColor& Color)
    {
        TArray<FVector2D> Pts;
        Pts.Reserve(8);
        for (int32 I = 0; I < 8; ++I)
        {
            const float A = (float(I) + 0.5f) * (2.f * PI / 8.f);
            Pts.Add(C + FVector2D(FMath::Cos(A), FMath::Sin(A)) * (Radius * S));
        }
        PolylineLoop(Pts, Width, Color);
    }

    /** 4 jewel-like Cold Steel corner L-brackets framing the chamfered octagon. */
    void CornerBrackets(const FVector2D& C, float HalfExtent, float ArmLen, float Width, const FLinearColor& Color)
    {
        const float E = HalfExtent * S;
        const float L = ArmLen * S;
        const float Signs[4][2] = { {-1.f, -1.f}, {1.f, -1.f}, {1.f, 1.f}, {-1.f, 1.f} };
        for (int32 I = 0; I < 4; ++I)
        {
            const float Sx = Signs[I][0], Sy = Signs[I][1];
            const FVector2D Corner = C + FVector2D(Sx * E, Sy * E);
            FineLine(Corner, Corner + FVector2D(-Sx * L, 0.f), Width, Color);
            FineLine(Corner, Corner + FVector2D(0.f, -Sy * L), Width, Color);
        }
    }

    void Arc(const FVector2D& C, float Radius, float StartAngle, float Sweep,
        float Width, const FLinearColor& Color)
    {
        if (Sweep <= 0.001f || Color.A <= 0.001f) return;
        const int32 Segments = FMath::Max(4, FMath::CeilToInt(Sweep / (2.f * PI) * 56.f));
        const int32 Start = Vertices.Num();
        const float Half = Width * 0.5f;
        const float Feather = 0.65f;
        const FLinearColor Clear = Color.CopyWithNewOpacity(0.f);
        for (int32 I = 0; I <= Segments; ++I)
        {
            const float A = StartAngle + Sweep * I / Segments;
            const FVector2D Unit(FMath::Cos(A), FMath::Sin(A));
            Vertex(C + Unit * (Radius - Half - Feather) * S, Clear);
            Vertex(C + Unit * (Radius - Half) * S, Color);
            Vertex(C + Unit * (Radius + Half) * S, Color);
            Vertex(C + Unit * (Radius + Half + Feather) * S, Clear);
            if (I == 0) continue;
            const int32 Prev = Start + (I - 1) * 4;
            for (int32 Band = 0; Band < 3; ++Band)
                Quad(Prev + Band, Prev + Band + 1, Prev + Band + 4, Prev + Band + 5);
        }
    }

    /** Tapered razor-fine peripheral reticle arc (thickest at bearing center, feathering cleanly at both ends). */
    void TaperedArc(const FVector2D& C, float Radius, float CenterAngle, float HalfSpan,
        float MaxWidth, const FLinearColor& Color)
    {
        constexpr int32 Segments = 28;
        const int32 Start = Vertices.Num();
        const float Feather = 0.75f;
        for (int32 I = 0; I <= Segments; ++I)
        {
            const float U = float(I) / Segments; // 0..1
            const float Profile = FMath::Sin(U * PI); // 0 at tips, 1 at center
            const float Taper = FMath::Pow(Profile, 1.35f);
            const float A = CenterAngle + FMath::Lerp(-HalfSpan, HalfSpan, U);
            const FVector2D Unit(FMath::Cos(A), FMath::Sin(A));
            const float Half = FMath::Max(0.2f, MaxWidth * 0.5f * Taper);
            const FLinearColor Solid = Color.CopyWithNewOpacity(Color.A * Taper);
            const FLinearColor Clear = Color.CopyWithNewOpacity(0.f);
            Vertex(C + Unit * (Radius - Half - Feather) * S, Clear);
            Vertex(C + Unit * (Radius - Half) * S, Solid);
            Vertex(C + Unit * (Radius + Half) * S, Solid);
            Vertex(C + Unit * (Radius + Half + Feather) * S, Clear);
            if (I == 0) continue;
            const int32 Prev = Start + (I - 1) * 4;
            for (int32 Band = 0; Band < 3; ++Band)
                Quad(Prev + Band, Prev + Band + 1, Prev + Band + 4, Prev + Band + 5);
        }
    }

    /** Restrained thin edge glow strip (no muddy wide full-edge red fog). */
    void EdgeGlow(const FVector2D& C, const FVector2D& Tangent, const FVector2D& Inward,
        float HalfLength, float Depth, const FLinearColor& Color)
    {
        const int32 Start = Vertices.Num();
        for (int32 Row = 0; Row < 3; ++Row)
        {
            const float Fade = Row == 0 ? 1.f : (Row == 1 ? 0.28f : 0.f);
            for (int32 Column = 0; Column < 3; ++Column)
                Vertex(C + Tangent * (Column - 1) * HalfLength * S + Inward * Row * 0.5f * Depth * S,
                    Color.CopyWithNewOpacity(Column == 1 ? Color.A * Fade : 0.f));
        }
        for (int32 Row = 0; Row < 2; ++Row)
            for (int32 Column = 0; Column < 2; ++Column)
            {
                const int32 A = Start + Row * 3 + Column;
                Quad(A, A + 3, A + 1, A + 4);
            }
    }

    // ------------------------------------------------------------------------
    // Precision-Etched Fine-Line Vector Threat Glyphs (V2 Refined Line-Art)
    // ------------------------------------------------------------------------

    /** 3-stick slender dynamite bundle + double binding straps + curved fuse + dainty 4-point spark. */
    void DrawBombGlyph(const FVector2D& C, float G, const FLinearColor& LineCol, const FLinearColor& SparkCol, float Pulse)
    {
        const float Angle = FMath::DegreesToRadians(-42.f);
        const FVector2D Axis(FMath::Cos(Angle), FMath::Sin(Angle));
        const FVector2D Perp(-Axis.Y, Axis.X);
        const auto Pt = [&](float Along, float Across) { return C + (Axis * Along + Perp * Across) * (G * S); };

        const float LineW = FMath::Max(0.85f, 1.05f * G);
        const FLinearColor SubtleFill = LineCol.CopyWithNewOpacity(LineCol.A * 0.12f);

        // 3 slender parallel sticks (left, right, center slightly taller)
        const float StickOffsets[3] = { -3.5f, 3.5f, 0.f };
        const float StickHalfLen[3] = { 6.5f, 6.5f, 7.6f };
        const float StickHalfW = 1.65f;
        for (int32 K = 0; K < 3; ++K)
        {
            const float Off = StickOffsets[K];
            const float HL = StickHalfLen[K];
            const FVector2D P0 = Pt(-HL, Off - StickHalfW);
            const FVector2D P1 = Pt( HL, Off - StickHalfW);
            const FVector2D P2 = Pt( HL, Off + StickHalfW);
            const FVector2D P3 = Pt(-HL, Off + StickHalfW);
            Polygon({P0, P1, P2, P3}, SubtleFill);
            FineLine(P0, P1, LineW, LineCol);
            FineLine(P1, P2, LineW, LineCol);
            FineLine(P2, P3, LineW, LineCol);
            FineLine(P3, P0, LineW, LineCol);
        }

        // Two crisp tie-band straps spanning all 3 sticks
        const float StrapW = FMath::Max(0.95f, 1.15f * G);
        FineLine(Pt(-2.8f, -5.5f), Pt(-2.8f, 5.5f), StrapW, LineCol);
        FineLine(Pt( 2.8f, -5.5f), Pt( 2.8f, 5.5f), StrapW, LineCol);

        // Delicate curved fuse emerging from center stick top
        TArray<FVector2D> Fuse;
        Fuse.Add(Pt(7.6f, 0.f));
        Fuse.Add(Pt(9.8f, -0.5f));
        Fuse.Add(Pt(11.3f, -2.0f));
        Fuse.Add(Pt(11.8f, -3.6f));
        PolylineOpen(Fuse, FMath::Max(0.8f, 0.95f * G), LineCol);

        // Dainty 4-point star-glint spark at fuse tip
        const FVector2D Tip = Fuse.Last();
        const float StarR = (2.2f + 0.8f * Pulse) * G * S;
        const float DiagR = StarR * 0.56f;
        const FLinearColor BrightSpark = FMath::Lerp(SparkCol, HotSparkCore(), 0.55f);
        SoftGlow(Tip, 3.6f * G, SparkCol.CopyWithNewOpacity(0.32f + 0.25f * Pulse), 16);
        FineLine(Tip - FVector2D(StarR, 0.f), Tip + FVector2D(StarR, 0.f), 0.85f * G, BrightSpark);
        FineLine(Tip - FVector2D(0.f, StarR), Tip + FVector2D(0.f, StarR), 0.85f * G, BrightSpark);
        FineLine(Tip - FVector2D(DiagR, DiagR), Tip + FVector2D(DiagR, DiagR), 0.65f * G, SparkCol.CopyWithNewOpacity(0.75f));
        FineLine(Tip - FVector2D(DiagR, -DiagR), Tip + FVector2D(DiagR, -DiagR), 0.65f * G, SparkCol.CopyWithNewOpacity(0.75f));
        Disk(Tip, 1.15f * G, HotSparkCore(), 12);
    }

    /** Surgical 8-ray radiating shock-star + glowing crimson core exclamation needle (Self-Destruct). */
    void DrawSelfDestructGlyph(const FVector2D& C, float G, const FLinearColor& LineCol, const FLinearColor& CoreCol, float Pulse)
    {
        constexpr int32 Spikes = 8;
        TArray<FVector2D> Star;
        Star.Reserve(Spikes * 2);
        const float OuterR = (10.6f + 0.7f * Pulse) * G * S;
        const float InnerR = 4.3f * G * S;
        for (int32 I = 0; I < Spikes * 2; ++I)
        {
            const float A = -PI * 0.5f + PI * I / Spikes;
            const float R = (I % 2 == 0) ? ((I % 4 == 0) ? OuterR : OuterR * 0.82f) : InnerR;
            Star.Add(C + FVector2D(FMath::Cos(A), FMath::Sin(A)) * R);
        }
        SoftGlow(C, 7.5f * G, CoreCol.CopyWithNewOpacity(0.28f + 0.20f * Pulse), 18);
        PolygonArray(Star, CoreCol.CopyWithNewOpacity(0.18f));
        PolylineLoop(Star, FMath::Max(0.85f, 1.0f * G), LineCol);

        // Crisp vertical exclamation needle + dot at core
        const FLinearColor NeedleCol = FMath::Lerp(LineCol, HotSparkCore(), 0.45f);
        FineLine(C + FVector2D(0.f, -3.8f) * (G * S), C + FVector2D(0.f, 0.9f) * (G * S), FMath::Max(1.1f, 1.45f * G), NeedleCol);
        Disk(C + FVector2D(0.f, 3.2f) * (G * S), 1.05f * G, NeedleCol, 12);
    }

    /** Delicate hollow teardrop-capsule + inner pressure curve + 3 micro-spores (BellowSac). */
    void DrawSacGlyph(const FVector2D& C, float G, const FLinearColor& LineCol, const FLinearColor& AccentCol)
    {
        constexpr int32 Steps = 20;
        TArray<FVector2D> Drop;
        Drop.Reserve(Steps);
        for (int32 I = 0; I < Steps; ++I)
        {
            const float T = 2.f * PI * I / Steps;
            // Parametric smooth teardrop: pointed at top (-Y), rounded at bottom (+Y)
            const float SinT = FMath::Sin(T);
            const float CosT = FMath::Cos(T);
            const float X = 5.4f * SinT * (0.55f + 0.45f * (1.f - CosT) * 0.5f);
            const float Y = -7.8f * CosT + 1.2f;
            Drop.Add(C + FVector2D(X, Y) * (G * S));
        }
        PolygonArray(Drop, AccentCol.CopyWithNewOpacity(0.12f));
        PolylineLoop(Drop, FMath::Max(0.85f, 1.05f * G), LineCol);

        // Delicate inner contour arc
        TArray<FVector2D> InnerArc;
        for (int32 I = 0; I <= 6; ++I)
        {
            const float A = FMath::DegreesToRadians(115.f + I * 18.f);
            InnerArc.Add(C + FVector2D(FMath::Cos(A) * 3.1f, 3.2f + FMath::Sin(A) * 3.1f) * (G * S));
        }
        PolylineOpen(InnerArc, FMath::Max(0.75f, 0.85f * G), LineCol.CopyWithNewOpacity(LineCol.A * 0.58f));

        // 3 dainty micro-spores above tip
        Disk(C + FVector2D(0.f, -10.2f) * (G * S), 0.95f * G, AccentCol.CopyWithNewOpacity(0.85f), 10);
        Disk(C + FVector2D(-2.6f, -8.8f) * (G * S), 0.65f * G, LineCol.CopyWithNewOpacity(0.65f), 10);
        Disk(C + FVector2D( 2.6f, -8.8f) * (G * S), 0.65f * G, LineCol.CopyWithNewOpacity(0.65f), 10);
    }

    /** Crisp fine-line shield micro-emblem indicating cover occlusion safety. */
    void DrawCoverShieldGlyph(const FVector2D& C, float G, const FLinearColor& Color)
    {
        TArray<FVector2D> Pts = {
            C + FVector2D( 0.0f, -5.2f) * (G * S),
            C + FVector2D( 4.2f, -3.4f) * (G * S),
            C + FVector2D( 3.6f,  1.6f) * (G * S),
            C + FVector2D( 0.0f,  5.4f) * (G * S),
            C + FVector2D(-3.6f,  1.6f) * (G * S),
            C + FVector2D(-4.2f, -3.4f) * (G * S)
        };
        PolygonArray(Pts, Color.CopyWithNewOpacity(0.18f));
        PolylineLoop(Pts, FMath::Max(0.8f, 0.95f * G), Color);
    }

    void DrawThreatGlyph(EExplosiveThreatKind Kind, const FVector2D& C, float G,
        const FLinearColor& LineCol, const FLinearColor& AccentCol, float Pulse)
    {
        switch (Kind)
        {
        case EExplosiveThreatKind::Bomb:
            DrawBombGlyph(C, G, LineCol, AccentCol, Pulse);
            break;
        case EExplosiveThreatKind::SelfDestruct:
            DrawSelfDestructGlyph(C, G, LineCol, AccentCol, Pulse);
            break;
        default:
            DrawSacGlyph(C, G, LineCol, AccentCol);
            break;
        }
    }

    /** Slender translucent Cold Steel pill ("1.4s · 2.1m"), optional cover shield & superscript stack count. */
    void Pill(const FVector2D& DesiredCenter, const FExplosiveWarning& Threat, int32 StackCount)
    {
        const FString Text = Threat.bArmed
            ? FString::Printf(TEXT("%.1fs · %.1fm"), FMath::Max(0.f, Threat.FuseRemaining), Threat.Distance * 0.01f)
            : FString::Printf(TEXT("%.1fm"), Threat.Distance * 0.01f);

        const auto Font = ColdSteelUI::NumberFont(13.0f * 0.75f * S, true);
        const auto Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
        const FVector2D TextSize = Measure->Measure(Text, Font);
        const bool bCover = !Threat.bExposed;
        const bool bLethal = IsLethalState(Threat);
        const float ShieldExtra = bCover ? 14.f * S : 0.f;
        const FVector2D Size(TextSize.X + 16.f * S + ShieldExtra, TextSize.Y + 7.f * S);

        const FVector2D Margin = Size * 0.5 + FVector2D(6.f * S, 6.f * S);
        const FVector2D View = Geometry.GetLocalSize();
        const FVector2D SafeCenter(
            FMath::Clamp(DesiredCenter.X, Margin.X, FMath::Max(Margin.X, View.X - Margin.X)),
            FMath::Clamp(DesiredCenter.Y, Margin.Y, FMath::Max(Margin.Y, View.Y - Margin.Y)));

        const FLinearColor BorderCol = bCover
            ? CoverSteel().CopyWithNewOpacity(0.42f)
            : (bLethal ? CrimsonGlow().CopyWithNewOpacity(0.85f) : CrimsonGlow().CopyWithNewOpacity(0.55f));
        const auto Brush = ColdSteelUI::RoundedBrush(FLinearColor::White, 4.f * S, BorderCol * Tint, 1.25f * S);
        FSlateDrawElement::MakeBox(Elements, Layer + 1,
            Geometry.ToPaintGeometry(Size, FSlateLayoutTransform(SafeCenter - Size * 0.5)),
            &Brush, ESlateDrawEffect::None, PillFillBase(bCover) * Tint);

        const FVector2D TextPos(
            SafeCenter.X - Size.X * 0.5 + 8.f * S,
            SafeCenter.Y - TextSize.Y * 0.5);
        const FLinearColor TextCol = bCover
            ? CoverSteel()
            : (bLethal ? CrimsonHotCore() : ColdSteelUI::TextPrimary);

        // 1px dark drop shadow keeps 100% crisp legibility over airy 55% translucent glass
        FSlateDrawElement::MakeText(Elements, Layer + 2,
            Geometry.ToPaintGeometry(TextSize, FSlateLayoutTransform(TextPos + FVector2D(0.f, 1.f * S))),
            Text, Font, ESlateDrawEffect::None, FLinearColor(0.f, 0.f, 0.f, 0.85f) * Tint);
        FSlateDrawElement::MakeText(Elements, Layer + 3,
            Geometry.ToPaintGeometry(TextSize, FSlateLayoutTransform(TextPos)),
            Text, Font, ESlateDrawEffect::None, TextCol * Tint);

        if (bCover)
        {
            const FVector2D ShieldCenter(SafeCenter.X + Size.X * 0.5 - 8.5f * S, SafeCenter.Y);
            PendingCoverShields.Add(ShieldCenter);
        }

        // Dainty superscript stack chip ("×2") tucked at upper-right corner of the pill
        if (StackCount > 1)
        {
            const FString CountStr = FString::Printf(TEXT("×%d"), StackCount);
            const auto SmallFont = ColdSteelUI::NumberFont(9.5f * 0.75f * S, true);
            const FVector2D CountSize = Measure->Measure(CountStr, SmallFont);
            const FVector2D ChipSize = CountSize + FVector2D(7.f, 3.f) * S;
            const FVector2D ChipCenter(SafeCenter.X + Size.X * 0.5 + 1.f * S, SafeCenter.Y - Size.Y * 0.5 - 1.f * S);
            const auto ChipBrush = ColdSteelUI::RoundedBrush(FLinearColor::White, ChipSize.Y * 0.5f, BorderCol * Tint, 1.f * S);
            FSlateDrawElement::MakeBox(Elements, Layer + 2,
                Geometry.ToPaintGeometry(ChipSize, FSlateLayoutTransform(ChipCenter - ChipSize * 0.5)),
                &ChipBrush, ESlateDrawEffect::None, PillFillBase(bCover) * Tint);
            FSlateDrawElement::MakeText(Elements, Layer + 3,
                Geometry.ToPaintGeometry(CountSize, FSlateLayoutTransform(ChipCenter - CountSize * 0.5)),
                CountStr, SmallFont, ESlateDrawEffect::None, ColdSteelUI::HUDGoldLight * Tint);
        }
    }

    void Flush()
    {
        const auto Resource = FSlateApplication::Get().GetRenderer()->GetResourceHandle(
            *FCoreStyle::Get().GetBrush(TEXT("WhiteBrush")));
        if (!Vertices.IsEmpty())
            FSlateDrawElement::MakeCustomVerts(Elements, Layer, Resource, Vertices, Indices, nullptr, 0, 0);
        if (!PendingCoverShields.IsEmpty())
        {
            Vertices.Reset();
            Indices.Reset();
            for (const FVector2D& ShieldPos : PendingCoverShields)
                DrawCoverShieldGlyph(ShieldPos, 0.85f, CoverSteel().CopyWithNewOpacity(0.88f));
            if (!Vertices.IsEmpty())
                FSlateDrawElement::MakeCustomVerts(Elements, Layer + 3, Resource, Vertices, Indices, nullptr, 0, 0);
        }
    }

private:
    void Vertex(const FVector2D& Point, const FLinearColor& Color)
    {
        Vertices.Add(FSlateVertex::Make<ESlateVertexRounding::Disabled>(Geometry.GetAccumulatedRenderTransform(),
            FVector2f(Point), FVector2f(0.5f, 0.5f), (Color * Tint).ToFColor(true)));
    }
    void Triangle(int32 A, int32 B, int32 C)
    { Indices.Append({SlateIndex(A), SlateIndex(B), SlateIndex(C)}); }
    void Quad(int32 A, int32 B, int32 C, int32 D)
    { Triangle(A, B, C); Triangle(C, B, D); }

    const FGeometry& Geometry;
    FSlateWindowElementList& Elements;
    int32 Layer;
    FLinearColor Tint;
    float S;
    TArray<FSlateVertex> Vertices;
    TArray<SlateIndex> Indices;
    TArray<FVector2D> PendingCoverShields;
};
} // namespace

int32 ColdSteelExplosiveWarnings::Paint(APlayerController* PC, const FGeometry& Geometry,
    FSlateWindowElementList& Elements, int32 Layer, const FLinearColor& Tint)
{
    if (!PC || !PC->GetPawn() || !PC->PlayerCameraManager) return Layer;
    const auto* Registry = PC->GetWorld()->GetSubsystem<UExplosiveWarningSubsystem>();
    if (!Registry) return Layer;
    const auto& Warnings = Registry->ForPlayer(PC);
    if (Warnings.IsEmpty()) return Layer;

    const FVector2D View = Geometry.GetLocalSize(), Center = View * 0.5;
    if (View.X <= 0.f || View.Y <= 0.f) return Layer;
    const float DPI = FMath::Max(0.1f, UWidgetLayoutLibrary::GetViewportScale(PC));
    const float S = FMath::Min(1.f / DPI, float(FMath::Min(View.X, View.Y)) / 240.f);
    const FVector2D EdgeExtent = Center - FVector2D(46.f, 46.f) * S;
    const float ClearRadius = (FMath::Min(110.f, float(FMath::Min(View.X, View.Y)) / S * 0.16f) + 64.f) * S;
    const float WorldTime = PC->GetWorld()->GetTimeSeconds();
    const APlayerCameraManager* Camera = PC->PlayerCameraManager;
    const FVector Eye = Camera->GetCameraLocation();
    const FVector PlayerPosition = PC->GetPawn()->GetActorLocation();
    const FRotationMatrix BearingBasis(FRotator(0.f, Camera->GetCameraRotation().Yaw, 0.f));
    const FVector CameraForward = Camera->GetCameraRotation().Vector();
    const FGeometry Screen = UWidgetLayoutLibrary::GetPlayerScreenWidgetGeometry(PC);

    FWarningGroup Directions[MaxGroups], Markers[MaxGroups];
    int32 DirectionCount = 0, MarkerCount = 0;

    // ZERO-DUPLICATE SPLIT:
    // - On-screen threats render ONLY as compact translucent world-anchored octagonal badges.
    // - Off-screen / rear threats render ONLY as sleek edge directional chevrons (+ reticle peripheral arc if lethal).
    for (const auto& Threat : Warnings)
    {
        if (!Threat.ThreatActor.IsValid()) continue;
        const FVector Location = Threat.WorldLocation;

        FVector2D Pixel = FVector2D::ZeroVector;
        const bool bInFront = FVector::DotProduct(Location - Eye, CameraForward) > 1.f;
        bool bOnScreen = false;
        FVector2D Target = FVector2D::ZeroVector;
        if (bInFront && PC->ProjectWorldLocationToScreen(Location, Pixel, true))
        {
            Target = Geometry.AbsoluteToLocal(Screen.LocalToAbsolute(Pixel / DPI));
            const float Inset = 26.f * S;
            bOnScreen = (Target.X >= Inset && Target.Y >= Inset && Target.X <= View.X - Inset && Target.Y <= View.Y - Inset);
        }

        if (bOnScreen)
        {
            FVector2D Point = Target - FVector2D(0.f, 44.f * S);
            FVector2D Offset = Point - Center;
            if (Offset.SizeSquared() < FMath::Square(ClearRadius))
            {
                if (!Offset.Normalize()) Offset = FVector2D(0.f, -1.f);
                Point = Center + Offset * ClearRadius;
            }
            Point.X = FMath::Clamp(Point.X, 34.f * S, FMath::Max(34.f * S, View.X - 34.f * S));
            Point.Y = FMath::Clamp(Point.Y, 34.f * S, FMath::Max(34.f * S, View.Y - 58.f * S));

            int32 Match = INDEX_NONE;
            for (int32 I = 0; I < MarkerCount; ++I)
                if (FVector2D::DistSquared(Markers[I].Point, Point) < FMath::Square(68.f * S))
                { Match = I; break; }
            if (Match != INDEX_NONE) ++Markers[Match].Count;
            else if (MarkerCount < MaxGroups) Markers[MarkerCount++] = {&Threat, Point, Target, 1};
        }
        else
        {
            const FVector Relative = Location - PlayerPosition;
            FVector2D Direction(
                FVector::DotProduct(Relative, BearingBasis.GetUnitAxis(EAxis::Y)),
                -FVector::DotProduct(Relative, BearingBasis.GetUnitAxis(EAxis::X)));
            if (!Direction.Normalize()) Direction = FVector2D(0.f, -1.f);

            int32 Match = INDEX_NONE;
            for (int32 I = 0; I < DirectionCount; ++I)
                if (FVector2D::DotProduct(Directions[I].Point, Direction) >= 0.8660254)
                { Match = I; break; }
            if (Match != INDEX_NONE) ++Directions[Match].Count;
            else if (DirectionCount < MaxGroups) Directions[DirectionCount++] = {&Threat, Direction, FVector2D::ZeroVector, 1};
        }
    }

    if (DirectionCount == 0 && MarkerCount == 0) return Layer;

    FWarningCanvas Canvas(Geometry, Elements, Layer + 1, Tint, S, DirectionCount + MarkerCount);

    // ------------------------------------------------------------------------
    // 1) ON-SCREEN: V2 Translucent Octagonal Cold Steel World-Anchored Badges
    // ------------------------------------------------------------------------
    for (int32 I = 0; I < MarkerCount; ++I)
    {
        const auto& Group = Markers[I];
        const FExplosiveWarning& Threat = *Group.Threat;
        const bool bExposed = Threat.bExposed;
        const bool bLethal = IsLethalState(Threat);
        const FLinearColor Accent = ThreatAccent(Threat);
        const float Pulse = bExposed ? FusePulse(Threat, WorldTime) : 0.f;
        const FVector2D C = Group.Point;
        const FVector2D ToTarget = Group.Target - C;

        // Whisper-thin hairline locator stem stopping cleanly outside badge & crosshair clearance
        if (ToTarget.SizeSquared() > FMath::Square(32.f * S))
        {
            const FVector2D A = C + ToTarget.GetSafeNormal() * (27.f * S);
            FVector2D B = Group.Target;
            const FVector2D Seg = B - A;
            const double T = FMath::Clamp(FVector2D::DotProduct(Center - A, Seg) / FMath::Max(1.0, Seg.SizeSquared()), 0.0, 1.0);
            const bool CrossesAim = FVector2D::DistSquared(A + Seg * T, Center) < FMath::Square(56.f * S);
            if (CrossesAim) B = A + Seg.GetSafeNormal() * FMath::Min(24.f * S, float(Seg.Size()));
            Canvas.FineLine(A, B, 2.2f, FLinearColor(0.f, 0.f, 0.f, 0.48f));
            Canvas.FineLine(A, B, 0.95f, Accent.CopyWithNewOpacity(bExposed ? 0.62f : 0.28f));
            if (!CrossesAim) Canvas.Disk(Group.Target, 2.0f, Accent.CopyWithNewOpacity(bExposed ? 0.85f : 0.4f), 12);
        }

        // 1) Vivid pulsing crimson red-glow aura behind on-screen world badge so explosives never blend into terrain!
        if (bExposed)
        {
            const float GlowR = bLethal ? (54.f + 8.f * Pulse) : (42.f + 5.f * Pulse);
            const float GlowA = bLethal ? (0.34f + 0.22f * Pulse) : (0.18f + 0.12f * Pulse);
            Canvas.SoftGlow(C, GlowR, CrimsonGlow().CopyWithNewOpacity(GlowA), 28);
            if (bLethal)
                Canvas.SoftGlow(C, 34.f + 4.f * Pulse, CrimsonGlow().CopyWithNewOpacity(0.28f + 0.18f * Pulse), 24);
        }

        // Airy ~56% translucent dark chamfered octagon plate (slightly larger 27.5px for instant combat readability)
        const FLinearColor CenterGlass = !bExposed
            ? GlassFillCover()
            : (bLethal ? GlassFillLethal() : GlassFillWarning());
        const FLinearColor EdgeGlass = !bExposed
            ? GlassFillCover().CopyWithNewOpacity(0.36f)
            : GlassFillNeutral();
        Canvas.OctagonGlass(C, 27.5f, CenterGlass, EdgeGlass);

        // Crisp luminous red/silver beveled octagon rim
        const FLinearColor RimCol = !bExposed
            ? CoverSteel().CopyWithNewOpacity(0.35f)
            : (bLethal
                ? CrimsonGlow().CopyWithNewOpacity(0.78f + 0.22f * Pulse)
                : FMath::Lerp(HairlineSilver(), CrimsonGlow(), 0.45f));
        Canvas.OctagonOutline(C, 27.5f, bLethal ? 1.85f : 1.30f, RimCol);

        // 4 jewel-like Cold Steel corner micro-brackets
        Canvas.CornerBrackets(C, 29.0f, 5.8f, 1.35f, CornerBracketColor(Threat).CopyWithNewOpacity(bLethal ? (0.80f + 0.20f * Pulse) : 0.78f));

        // Precision inner dial track + 12/3/6/9 o'clock hairline ticks
        constexpr float DialR = 20.8f;
        Canvas.Arc(C, DialR, 0.f, 2.f * PI, 1.1f, HairlineSilver().CopyWithNewOpacity(bExposed ? 0.24f : 0.14f));
        for (int32 TickIdx = 0; TickIdx < 4; ++TickIdx)
        {
            const float A = TickIdx * PI * 0.5f;
            const FVector2D Dir(FMath::Cos(A), FMath::Sin(A));
            Canvas.FineLine(C + Dir * ((DialR - 1.8f) * S), C + Dir * ((DialR + 1.5f) * S), 1.0f, HairlineSilver().CopyWithNewOpacity(0.42f));
        }

        // Smooth 120fps luminous countdown progress arc + radiant ember spark tip
        const float Remaining = Threat.bArmed ? FMath::Clamp(1.f - Threat.FuseProgress, 0.f, 1.f) : 1.f;
        if (Remaining > 0.005f)
        {
            const float Sweep = 2.f * PI * Remaining;
            if (bExposed)
                Canvas.Arc(C, DialR, -PI * 0.5f, Sweep, 6.0f, CrimsonGlow().CopyWithNewOpacity(bLethal ? (0.24f + 0.18f * Pulse) : 0.14f));
            const FLinearColor ArcCol = Accent.CopyWithNewOpacity(bExposed ? (0.90f + 0.10f * Pulse) : 0.42f);
            Canvas.Arc(C, DialR, -PI * 0.5f, Sweep, 2.5f, ArcCol);

            if (Threat.bArmed && bExposed)
            {
                const float TipA = -PI * 0.5f + Sweep;
                const FVector2D TipPos = C + FVector2D(FMath::Cos(TipA), FMath::Sin(TipA)) * (DialR * S);
                Canvas.SoftGlow(TipPos, 6.5f, CrimsonGlow().CopyWithNewOpacity(0.55f + 0.30f * Pulse), 16);
                Canvas.Disk(TipPos, 2.1f, HotSparkCore(), 12);
            }
        }

        // Precision-etched fine-line threat glyph
        const FLinearColor GlyphLine = !bExposed
            ? CoverSteel().CopyWithNewOpacity(0.58f)
            : (bLethal ? FMath::Lerp(EtchedWhite(), CrimsonHotCore(), 0.45f) : EtchedWhite());
        Canvas.DrawThreatGlyph(Threat.Kind, C, 1.12f, GlyphLine, Accent, Pulse);

        // Slender translucent single-line readout pill ("1.4s · 2.1m") directly below octagon
        Canvas.Pill(C + FVector2D(0.f, 43.f * S), Threat, Group.Count);
    }

    // ------------------------------------------------------------------------
    // 2) OFF-SCREEN ONLY: Bold Large Glowing Red Double-Chevron + Reticle Arc
    // ------------------------------------------------------------------------
    for (int32 I = 0; I < DirectionCount; ++I)
    {
        const auto& Group = Directions[I];
        const FExplosiveWarning& Threat = *Group.Threat;
        const FVector2D D = Group.Point;
        const FVector2D Side(-D.Y, D.X);
        const bool bExposed = Threat.bExposed;
        const bool bLethal = IsLethalState(Threat);
        const FLinearColor Accent = bExposed ? CrimsonGlow() : CoverSteel();
        const float Pulse = bExposed ? FusePulse(Threat, WorldTime) : 0.f;
        const float Urgency = bExposed && Threat.bArmed ? Threat.FuseProgress : 0.f;

        // Intersect horizontal bearing with inset screen rectangle
        const double BoundaryScale = FMath::Max(FMath::Abs(D.X) / EdgeExtent.X, FMath::Abs(D.Y) / EdgeExtent.Y);
        const FVector2D C = Center + D / BoundaryScale;
        const bool bVerticalEdge = FMath::Abs(D.X) * EdgeExtent.Y > FMath::Abs(D.Y) * EdgeExtent.X;
        const FVector2D Outward = bVerticalEdge ? FVector2D(FMath::Sign(D.X), 0.f) : FVector2D(0.f, FMath::Sign(D.Y));
        const FVector2D Tangent(-Outward.Y, Outward.X);
        const FVector2D EdgePoint = bVerticalEdge
            ? FVector2D(D.X > 0.f ? View.X - 3.f * S : 3.f * S, C.Y)
            : FVector2D(C.X, D.Y > 0.f ? View.Y - 3.f * S : 3.f * S);
        const float EdgeSpace = float(bVerticalEdge ? FMath::Min(C.Y, View.Y - C.Y) : FMath::Min(C.X, View.X - C.X)) / S - 10.f;
        const float HalfLen = FMath::Min(108.f + 24.f * Pulse, FMath::Max(28.f, EdgeSpace));

        // Vivid multi-layer red light bloom along screen edge!
        Canvas.EdgeGlow(EdgePoint, Tangent, -Outward, HalfLen, 54.f + 22.f * Urgency,
            Accent.CopyWithNewOpacity(bExposed ? (0.34f + 0.24f * Pulse + (bLethal ? 0.14f : 0.f)) : 0.08f));
        const FVector2D Strip = Tangent * (HalfLen * 0.72f * S);
        Canvas.FineLine(EdgePoint - Strip, EdgePoint + Strip, 6.5f + 2.5f * Pulse,
            Accent.CopyWithNewOpacity(bExposed ? (0.42f + 0.28f * Pulse) : 0.12f));
        Canvas.FineLine(EdgePoint - Strip * 0.75f, EdgePoint + Strip * 0.75f, 3.0f + 1.0f * Pulse,
            (bExposed ? CrimsonHotCore() : CoverSteel()).CopyWithNewOpacity(bExposed ? (0.78f + 0.22f * Pulse) : 0.22f));

        // Large pulsing radial red light halo right behind the directional arrow!
        if (bExposed)
        {
            Canvas.SoftGlow(C, 66.f + 12.f * Pulse, CrimsonGlow().CopyWithNewOpacity(0.32f + 0.24f * Pulse + (bLethal ? 0.10f : 0.f)), 28);
            Canvas.SoftGlow(C + D * (6.f * S), 36.f + 6.f * Pulse, CrimsonGlow().CopyWithNewOpacity(0.40f + 0.26f * Pulse), 24);
        }

        // Trailing secondary red-glow echo chevron behind main arrow (creates bold directional readability!)
        if (bExposed)
        {
            const FVector2D EchoC = C - D * ((15.f + 3.5f * Pulse) * S);
            const FVector2D ETip = EchoC + D * (18.f * S);
            const FVector2D EWL = EchoC - D * (11.f * S) + Side * (20.f * S);
            const FVector2D ENotch = EchoC - D * (4.f * S);
            const FVector2D EWR = EchoC - D * (11.f * S) - Side * (20.f * S);
            const FLinearColor EchoCol = CrimsonGlow().CopyWithNewOpacity(0.38f + 0.36f * Pulse);
            Canvas.FineLine(EWL, ETip, 3.6f, EchoCol);
            Canvas.FineLine(ETip, EWR, 3.6f, EchoCol);
            Canvas.FineLine(EWL, ETip, 1.5f, CrimsonHotCore().CopyWithNewOpacity(0.45f + 0.35f * Pulse));
            Canvas.FineLine(ETip, EWR, 1.5f, CrimsonHotCore().CopyWithNewOpacity(0.45f + 0.35f * Pulse));
            (void)ENotch;
        }

        // Large bold chamfered Cold Steel directional arrow (~1.7x scale) with vivid glowing red rim!
        const float ArrowScale = 1.0f + 0.06f * Pulse;
        const FVector2D Tip = C + D * (30.f * ArrowScale * S);
        const FVector2D WingL = C - D * (18.f * ArrowScale * S) + Side * (26.f * ArrowScale * S);
        const FVector2D Notch = C - D * (8.5f * ArrowScale * S);
        const FVector2D WingR = C - D * (18.f * ArrowScale * S) - Side * (26.f * ArrowScale * S);

        // Outer red light glow outline around arrow
        if (bExposed)
            Canvas.PolylineLoop({Tip, WingL, Notch, WingR}, 6.0f, CrimsonGlow().CopyWithNewOpacity(0.36f + 0.24f * Pulse));

        // Translucent dark crimson smoked-glass core fill
        const FLinearColor ChevGlass = !bExposed
            ? GlassFillCover()
            : FLinearColor::FromSRGBColor(FColor(44, 12, 16, 198));
        Canvas.Polygon({Tip, WingL, Notch}, ChevGlass);
        Canvas.Polygon({Tip, Notch, WingR}, ChevGlass);

        // Bright red inner directional accent near arrowhead tip
        if (bExposed)
        {
            const FVector2D InnerTip = C + D * (25.f * ArrowScale * S);
            const FVector2D InnerL = C + D * (7.f * ArrowScale * S) + Side * (11.f * ArrowScale * S);
            const FVector2D InnerR = C + D * (7.f * ArrowScale * S) - Side * (11.f * ArrowScale * S);
            Canvas.Polygon({InnerTip, InnerL, InnerR}, CrimsonGlow().CopyWithNewOpacity(0.45f + 0.35f * Pulse));
        }

        // Sharp luminous crimson border + bright hot-red highlight rim
        const FLinearColor ChevRim = !bExposed
            ? CoverSteel().CopyWithNewOpacity(0.55f)
            : CrimsonGlow().CopyWithNewOpacity(0.88f + 0.12f * Pulse);
        Canvas.PolylineLoop({Tip, WingL, Notch, WingR}, 2.6f, ChevRim);
        if (bExposed)
            Canvas.PolylineLoop({Tip, WingL, Notch, WingR}, 1.05f, CrimsonHotCore().CopyWithNewOpacity(0.75f + 0.25f * Pulse));

        // Bold glowing countdown progress arc curving around arrow perimeter
        if (Threat.bArmed)
        {
            const float FacingAngle = FMath::Atan2(D.Y, D.X);
            const float Remaining = FMath::Clamp(1.f - Threat.FuseProgress, 0.f, 1.f);
            const float Span = FMath::DegreesToRadians(138.f);
            constexpr float ChevArcR = 33.f;
            Canvas.Arc(C, ChevArcR, FacingAngle - Span * 0.5f, Span, 1.4f, HairlineSilver().CopyWithNewOpacity(0.24f));
            if (bExposed)
                Canvas.Arc(C, ChevArcR, FacingAngle - Span * 0.5f * Remaining, Span * Remaining, 6.2f, CrimsonGlow().CopyWithNewOpacity(0.28f + 0.18f * Pulse));
            Canvas.Arc(C, ChevArcR, FacingAngle - Span * 0.5f * Remaining, Span * Remaining, 2.8f,
                (bExposed ? CrimsonHotCore() : CoverSteel()).CopyWithNewOpacity(bExposed ? 0.95f : 0.42f));
        }

        // Crisp larger embedded precision fine-line threat glyph inside arrow body
        const FVector2D GlyphPos = C - D * (0.5f * S);
        const FLinearColor MicroLine = bExposed ? EtchedWhite() : CoverSteel().CopyWithNewOpacity(0.58f);
        Canvas.DrawThreatGlyph(Threat.Kind, GlyphPos, 0.72f, MicroLine, Accent, Pulse);

        // Clear translucent pill tucked cleanly inward beside the large arrow
        const FVector2D PillPos = C - D * ((bVerticalEdge ? 72.f : 48.f) * S);
        Canvas.Pill(PillPos, Threat, Group.Count);

        // Bold center-reticle peripheral red-glow directional arc + pointer apex (ALL exposed off-screen threats!)
        if (bExposed)
        {
            const float BearingAngle = FMath::Atan2(D.Y, D.X);
            const float ArcSpan = FMath::DegreesToRadians(bLethal ? 42.f : 30.f);
            const float ReticleR = 132.f;
            // Layer 1: Wide pulsing red light glow arc
            Canvas.TaperedArc(Center, ReticleR, BearingAngle, ArcSpan, bLethal ? (18.f + 5.f * Pulse) : (12.f + 3.f * Pulse),
                CrimsonGlow().CopyWithNewOpacity(bLethal ? (0.32f + 0.24f * Pulse) : (0.18f + 0.14f * Pulse)));
            // Layer 2: Crisp glowing crimson core arc
            Canvas.TaperedArc(Center, ReticleR, BearingAngle, ArcSpan * 0.88f, bLethal ? (4.6f + 1.2f * Pulse) : (3.2f + 0.8f * Pulse),
                CrimsonGlow().CopyWithNewOpacity(bLethal ? (0.85f + 0.15f * Pulse) : (0.65f + 0.20f * Pulse)));
            // Layer 3: Bright red-white hot core filament + directional pointer apex pointing straight toward bomb!
            Canvas.TaperedArc(Center, ReticleR, BearingAngle, ArcSpan * 0.55f, 1.5f,
                CrimsonHotCore().CopyWithNewOpacity(bLethal ? (0.78f + 0.22f * Pulse) : 0.50f));
            const FVector2D ApexBase = Center + D * ((ReticleR + 3.f) * S);
            const FVector2D ApexTip = Center + D * ((ReticleR + (bLethal ? 17.f : 12.f) + 2.5f * Pulse) * S);
            const FVector2D ApexL = ApexBase + Side * ((bLethal ? 8.5f : 6.5f) * S);
            const FVector2D ApexR = ApexBase - Side * ((bLethal ? 8.5f : 6.5f) * S);
            Canvas.SoftGlow(ApexTip, bLethal ? 16.f : 11.f, CrimsonGlow().CopyWithNewOpacity(0.45f + 0.30f * Pulse), 14);
            Canvas.Polygon({ApexTip, ApexL, ApexR}, CrimsonGlow().CopyWithNewOpacity(0.92f));
            Canvas.PolylineLoop({ApexTip, ApexL, ApexR}, 1.2f, CrimsonHotCore().CopyWithNewOpacity(0.88f));
        }
    }

    Canvas.Flush();
    return Layer + 5;
}
