#include "DesignFolioOrnaments.h"
#include "DesignFolioDirectory.h"
#include "Rendering/DrawElements.h"

namespace DesignFolio
{
void DrawSeal(FSlateWindowElementList& Out, int32 Layer, const FGeometry& G,
    int32 Chapter, float X, float Y, float Radius, bool bWatermark)
{
    const float Opacity = bWatermark ? .12f : .98f;
    const auto Ink = FLinearColor::FromSRGBColor(ChapterAt(Chapter).Color).CopyWithNewOpacity(Opacity);
    const auto Gilt = FLinearColor::FromSRGBColor(FColor(151,99,43)).CopyWithNewOpacity(Opacity);
    const auto Pale = FLinearColor::FromSRGBColor(FColor(181,135,74)).CopyWithNewOpacity(Opacity*.68f);
    const auto Local = G.ToPaintGeometry();
    const FVector2D Center(X,Y);
    const float Scale = Radius / 100.f;
    auto Line = [&](TArray<FVector2D> Path, const FLinearColor& Color, float Thickness)
    {
        for (auto& P : Path) P = Center + P * Scale;
        FSlateDrawElement::MakeLines(Out,Layer,Local,Path,ESlateDrawEffect::None,Color,true,
            FMath::Max(1.25f,Thickness*Scale));
    };
    auto Polar = [](float Degrees, float R)
    {
        const float A = FMath::DegreesToRadians(Degrees);
        return FVector2D(FMath::Sin(A)*R, -FMath::Cos(A)*R);
    };
    auto Circle = [&](float R, const FLinearColor& Color, float Stroke)
    {
        TArray<FVector2D> Points;
        for (int32 I = 0; I <= 80; ++I) Points.Add(Polar(I*4.5f,R));
        Line(MoveTemp(Points),Color,Stroke);
    };
    auto Star = [&](float CX, float CY, float R, const FLinearColor& Color)
    {
        TArray<FVector2D> Points;
        for (int32 I=0; I<=16; ++I)
            Points.Add(FVector2D(CX,CY)+Polar(I*22.5f,R*(I%2?.22f:(I%4?.59f:1.f))));
        Line(MoveTemp(Points),Color,3.f);
    };

    Circle(97,Gilt,1.6f);
    Circle(82,Ink,2.7f);
    Circle(77,Pale,1.2f);
    const int32 Ticks = Radius > 80.f ? 48 : 24;
    for (int32 I=0; I<Ticks; ++I)
    {
        const float A=360.f*I/Ticks;
        Line({Polar(A,85),Polar(A,I%3?89:95)}, I%3?Pale:Gilt, I%3?1.5f:3.f);
    }
    for (int32 I=0; I<4; ++I)
    {
        const float A=I*90.f;
        Line({Polar(A,88),Polar(A-3,97),Polar(A,104),Polar(A+3,97),Polar(A,88)},Gilt,2.5f);
    }

    switch (Chapter)
    {
    case 0: // paired heraldic blades
        for (int32 S : {-1,1})
        {
            auto Reflect = [&](TArray<FVector2D> Shape, float Stroke, FLinearColor Color)
            {
                for (auto& P : Shape) P.X*=S;
                Line(MoveTemp(Shape),Color,Stroke);
            };
            Reflect({{-21,32},{41,-27},{48,-50},{26,-42},{-33,20}},5,Ink);
            Reflect({{-23,24},{36,-35}},2.3f,Gilt);
            Reflect({{-51,13},{-42,12},{-12,42},{-13,51}},5,Gilt);
            Reflect({{-27,27},{-45,45}},7,Ink);
            Reflect({{-51,45},{-45,51}},6,Gilt);
        }
        Star(0,-47,13,Gilt);
        break;
    case 1: // concentric sighting dial and compass points
        Circle(54,Ink,4);
        Circle(39,Gilt,2.8f);
        Circle(15,Ink,4);
        for (int32 I=0; I<4; ++I)
        {
            const float A=90.f*I;
            Line({Polar(A,68),Polar(A,22)},Ink,4);
            Line({Polar(A-10,35),Polar(A,25),Polar(A+10,35)},Gilt,2.6f);
        }
        Star(0,0,8,Gilt);
        break;
    case 2: // celestial jewel
        Star(0,0,66,Ink);
        Line({{0,-38},{20,0},{0,38},{-20,0},{0,-38}},Gilt,3);
        Line({{0,-29},{0,29}},Gilt,2);
        for (int32 I=0; I<4; ++I)
        {
            const auto P = Polar(45+90*I,57);
            Star(P.X,P.Y,9,Gilt);
        }
        break;
    case 3: // gilded escutcheon
        Line({{0,-60},{22,-48},{53,-43},{50,5},{42,26},{25,46},{0,64},{-25,46},{-42,26},{-50,5},{-53,-43},{-22,-48},{0,-60}},Ink,5);
        Line({{0,-48},{20,-39},{41,-35},{38,5},{28,25},{0,50},{-28,25},{-38,5},{-41,-35},{-20,-39},{0,-48}},Gilt,2.6f);
        Star(0,-3,30,Ink);
        break;
    case 4: // pack with a raised handle, twin straps and a compass clasp
        Line({{-17,-41},{-14,-55},{14,-55},{17,-41}},Gilt,5);
        Line({{-44,-10},{-39,-33},{-28,-41},{28,-41},{39,-33},{44,-10},{44,40},{35,49},{-35,49},{-44,40},{-44,-10}},Ink,5);
        Line({{-43,-15},{-27,-5},{0,0},{27,-5},{43,-15}},Ink,4);
        Line({{-19,39},{-19,19},{19,19},{19,39}},Gilt,3);
        for (int32 S : {-1,1})
            Line({{S*28.,-39},{S*28.,47}},Gilt,4);
        Star(0,0,12,Gilt);
        break;
    default:
        Line({{-28,-52},{44,-52},{44,32},{-28,32},{-28,-52}},Ink,4);
        Line({{-38,-42},{-38,42},{34,42}},Gilt,3);
        Line({{-48,-32},{-48,52},{24,52}},Gilt,3);
        Star(8,-11,24,Ink);
        break;
    }
}
}
