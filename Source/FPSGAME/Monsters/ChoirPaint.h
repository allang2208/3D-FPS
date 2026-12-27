#pragma once
#include "CoreMinimal.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"

// One transient light layer and one extinction layer. Textures have guard texels,
// no tiled alpha at the UV seams and no effect actors allocated per spark.
namespace ChoirPaint
{
using namespace UE::Geometry;
using V=FVector;
using C=FLinearColor;
static const V Z(0,0,1);
static const C Blood(.67f,.068f,.024f), Coal(.009f,.004f,.007f), Amber(.98f,.34f,.078f),
    Bone(1.f,.81f,.58f), Rust(.19f,.034f,.012f), Violet(.47f,.21f,.19f),
    Smoke(.071f,.056f,.059f), Gold(.78f,.352f,.12f), Gloom(.014f,.015f,.024f),
    Ash(.39f,.34f,.3f), Bronze(.24f,.095f,.022f), Moon(.40f,.55f,.57f);
inline float Sat(double X){return float(FMath::Clamp(X,0.,1.));}
inline float Rise(float A,float B,float T){return FMath::SmoothStep(A,B,T);}
inline float Life(float T,float Start,float End,float Edge=.13f){return Rise(Start,Start+Edge,T)*(1.f-Rise(End-Edge,End,T));}
inline V Unit(double A){return V(FMath::Cos(A),FMath::Sin(A),0);}
inline double Seed(int32 I)
{
    uint32 H=uint32(I)*0x9E3779B9u+0x7f4a7c15u;
    H=(H^(H>>16))*0x85ebca6bu;H=(H^(H>>13))*0xc2b2ae35u;
    return ((H^(H>>16))&65535u)/65535.;
}
// Soft onset, short hot phase, slow extinction. Arguments are always local age.
inline double Envelope(double A,double LifeSec,double Ignite=.12,double Hold=.24)
{
    const double F=A/LifeSec;
    return Rise(0.f,float(Ignite),float(F))*(1.-Rise(float(Hold),1.f,float(F)));
}
// Every sprite is four independent vertices with identical overlay indices.
// Reuse the compact prefix, appending triangles only past the previous high water mark.
struct FQuadLayer
{
    FDynamicMesh3& Mesh;
    int32 Used=0;
    const int32 Before;
    explicit FQuadLayer(FDynamicMesh3& Data):Mesh(Data),Before(Data.VertexCount())
    {
        if(!Mesh.HasAttributes())Mesh.EnableAttributes();
        if(!Mesh.Attributes()->HasPrimaryColors())Mesh.Attributes()->EnablePrimaryColors();
    }
    void CollapseTail()
    {
        if(Used==0||Used>=Before)return;
        // The unused tail has zero area AND zero alpha. Keep bounds at an active vertex.
        const V Anchor=Mesh.GetVertex(0);
        auto* Colors=Mesh.Attributes()->PrimaryColors();
        for(int32 I=Used;I<Before;++I)
        {
            Mesh.SetVertex(I,Anchor,false);
            Colors->SetElement(I,FVector4f(0,0,0,0));
        }
    }
};
struct FBrush
{
    FQuadLayer Light,Shade;
    const V Eye;
    const bool Near;
    FBrush(V Cam,V Root,FDynamicMesh3& Bright,FDynamicMesh3& DarkLayer)
        :Light(Bright),Shade(DarkLayer),Eye(Cam),Near(V::DistSquared(Cam,Root)<FMath::Square(2100.)){}
    void Quad(V A,V B,V D,V E,C Tint,double Alpha,int32 Tile=15,bool Dark=false,double Tip=-1,double Y0=0,double Y1=1)
    {
        if(FMath::Max(Alpha,Tip)<.003)return;
        auto& Layer=Dark?Shade:Light;
        auto& G=Layer.Mesh;
        auto* Colors=G.Attributes()->PrimaryColors();
        auto* Normals=G.Attributes()->PrimaryNormals();
        auto* UV=G.Attributes()->PrimaryUV();
        const int32 I=Layer.Used;
        const bool Existing=I<Layer.Before;
        auto Point=[&](V P,double Weight,float U,float W)
        {
            const int32 Index=Layer.Used++;
            const FVector4f RGBA(Tint.R,Tint.G,Tint.B,Sat(Weight));
            const FVector2f Tex=Tile<16
                ?FVector2f((float(Tile%4)+.007f+U*.986f)*.125f,(float(Tile/4)+.007f+W*.986f)*.25f)
                :FVector2f(.5f+(float((Tile-16)%8)+.01f+U*.98f)/16,(float((Tile-16)/8)+.01f+W*.98f)/8);
            if(Existing)
            {
                G.SetVertex(Index,P,Index==0);
                Colors->SetElement(Index,RGBA);
                UV->SetElement(Index,Tex);
            }
            else
            {
                G.AppendVertex(P);
                Colors->AppendElement(RGBA);
                Normals->AppendElement(FVector3f(0,0,1));
                UV->AppendElement(Tex);
            }
        };
        if(Tip<0.)Tip=Alpha;
        Point(A,Alpha,0,float(Y0));Point(B,Alpha,1,float(Y0));Point(D,Tip,1,float(Y1));Point(E,Tip,0,float(Y1));
        if(Existing)return;
        for(FIndex3i Tri:{FIndex3i(I,I+1,I+2),FIndex3i(I,I+2,I+3)})
        {
            int32 Id=G.AppendTriangle(Tri);
            if(Id>=0){Colors->SetTriangle(Id,Tri);Normals->SetTriangle(Id,Tri);UV->SetTriangle(Id,Tri);}
        }
    }
    void Plane(V P,V U,V W,int32 Tile,C Color,double Alpha,bool Dark=false)
    {
        Quad(P-U-W,P+U-W,P+U+W,P-U+W,Color,Alpha,Tile,Dark);
    }
    void Card(V P,double Width,double Height,double Angle,int32 Tile,C Color,double Alpha,bool Dark=false)
    {
        if(Alpha<.003||Width<.05||Height<.05)return;
        const V N=(Eye-P).GetSafeNormal();
        V U=(N^Z).GetSafeNormal(UE_SMALL_NUMBER,V::RightVector),W=(U^N).GetSafeNormal();
        const double A=FMath::Cos(Angle),B=FMath::Sin(Angle);
        Plane(P,(U*A+W*B)*Width,(W*A-U*B)*Height,Tile,Color,Alpha,Dark);
    }
    void Line(V A,V B,double W,C Tint,double Opacity,double Taper=.9,int32 Tile=4,bool Dark=false)
    {
        if(Opacity<.003||W<=.01||(A-B).SizeSquared()<.05)return;
        V D=(B-A).GetSafeNormal();
        V N=(D^(Eye-A)).GetSafeNormal(UE_SMALL_NUMBER,V::RightVector)*W;
        Quad(A-N,A+N,B+N*Taper,B-N*Taper,Tint,Opacity,Tile,Dark);
    }
    void Wisp(V P,double Size,double Age,int32 Key,C Color,double Opacity)
    {
        const double Angle=Key*2.399963+Age*(.42+Seed(Key+3));
        Card(P,Size*(1.+.42*Seed(Key)),Size,Angle,Key%4,Color,Opacity,true);
    }
    // Two adjacent density samples on the original two drawing layers, no system-time
    // material node. Pausing, redraws for another camera and time dilation stay in step.
    void Vapor(V P,double R,double Angle,double F,C Hue,double Alpha,double Warmth,V Drift=V::ZeroVector)
    {
        if(Alpha<.008||R<1.)return;
        // Pull the density in the projected direction of travel, with a short
        // crosswind as it cools. The faint broad underlayer bridges the billows.
        double Width=R*1.11,Height=R*.94;
        if(!Drift.IsNearlyZero())
        {
            const V View=(Eye-P).GetSafeNormal();
            const V Side=(View^Z).GetSafeNormal(UE_SMALL_NUMBER,V::RightVector);
            const V Up=Side^View;
            const double X=Drift.Dot(Side),Y=Drift.Dot(Up);
            const double Speed=FMath::Sqrt(X*X+Y*Y);
            const double Stretch=Sat(Speed/135.);
            Angle=FMath::Atan2(Y,X)+.49*sin(Angle+F)*(.43+F);
            Width=R*(1.26+1.24*Stretch*(1.-.52*F));
            Height=R*(.84-.24*Stretch+.12*sin(Angle*5+F));
            Card(P,Width*1.16,Height*1.17,Angle,2,Gloom,Alpha*.53,true);
        }
        const double Frame=63.*Sat(F);
        const int32 Id=FMath::FloorToInt(Frame);
        const double Frac=Frame-Id;
        for(int32 J=0;J<2;++J)
        {
            const double Weight=J?Frac:1.-Frac;
            if(Weight<.002)continue;
            const int32 Tile=16+FMath::Min(63,Id+J);
            Card(P,Width,Height,Angle,Tile,Smoke,Alpha*Weight,true);
            if(Warmth>.01)Card(P,Width,Height,Angle,Tile,Hue,Alpha*Warmth*Weight*.69);
        }
    }
    void Ember(V P,V Delta,double Width,C Tint,double Energy)
    {
        Line(P,P+Delta,Width*2.3,Tint,Energy*.58,.05);
        if(Near)Card(P,Width*3.6,Width*3.6,0,14,Tint,Energy*.59);
    }
    void Cinders(V Center,double Radius,double Phase,double Strength,C Hue,int32 Count,int32 Key=0)
    {
        if(Strength<.01)return;
        for(int32 K=0;K<(Near?Count:Count/2);++K)
        {
            const int32 I=K+Key;
            const double Clock=Phase*(.57+.74*Seed(I+59))+Seed(I+145)+16.;
            const double F=Clock-floor(Clock);
            const double A=I*2.39996+(.63+Seed(I+51))*(1.-exp(-3.*F))+.16*sin(8*F+I);
            const double Rad=(.2+.79*Seed(I+109))*(.8+F*.31);
            V P=Center+Radius*(Unit(A)*Rad+Z*(F-.33)*(1.17+Seed(I+87)));
            Ember(P,(-Z-Unit(A+PI*.5)*(.76-F))*(1.7+7*Seed(I+72)),.46+.88*Seed(I+91),K%5?Hue:Bone,Strength*Envelope(F,1.,.24,.33));
        }
    }
    // Irregular, softly feathered bed of ash and subsurface embers. No vector outline.
    void Scar(V P,double Radius,C Hue,double Power,double Heat,int32 Key)
    {
        const V D=Unit(Key*2.39),W=Z^D;
        Plane(P,D*(1.18*Radius),W*(1.18*Radius),8,Coal,Power*.96,true);
        Plane(P+Z*.32,D*(1.18*Radius),W*(1.18*Radius),8,Hue,Power*(.32+.52*Heat));
        for(int32 I=0;I<22;++I)
        {
            V N=Unit((I+Seed(I+Key)*.77)*2*PI/22.);
            V At=P+N*(Radius*(.92+.085*Seed(I+19)))+Z*(1.4+12*Heat*Seed(I));
            Card(At,Radius*.27,Radius*.15,I*.3,12,Hue,Power*(.23+Heat*.31));
            if(I%3==0)Wisp(At,Radius*.23,Heat,I,Smoke,Power*.56);
        }
    }
    void Fault(V A,V End,double HalfWidth,C Hue,double Power,double Heat,int32 Key)
    {
        if(Power<.003||V::DistSquared(A,End)<64.)return;
        V D=(End-A).GetSafeNormal();const V N=(D^Z).GetSafeNormal();
        const int32 Chunks=1;
        for(int32 I=0;I<Chunks;++I)
        {
            V P=FMath::Lerp(A,End,double(I)/Chunks);
            V Q=FMath::Lerp(A,End,double(I+1)/Chunks);
            if(Key%3==1)Swap(P,Q);
            const V T=N*HalfWidth*((I+Key)%2?-1.21:1.21);
            const V Lift=Z*.41;
            Quad(P-T,P+T,Q+T,Q-T,Coal,.93*Power,6,true);
            Quad(P-T+Lift,P+T+Lift,Q+T+Lift,Q-T+Lift,Hue,Power*(.28+.5*Heat),6);
        }
        const int32 Count=Near?16:9;
        for(int J=0;J<Count;++J)
        {
            int I=J+Key*21;
            V P=FMath::Lerp(A,End,(J+Seed(I)) /Count)+N*((J%2?1.:-1.)*HalfWidth*(.75+.2*Seed(I+18)));
            P.Z+=3.+Heat*17*Seed(I+7);
            if(J%3==0)Wisp(P,22.+Heat*26,Heat,I,Gloom,Power*.77);
            Card(P,37,19,Seed(I)*5,12,Hue,Power*(.21+.39*Heat));
        }
    }
    // Fractured four-sided shaft. Each facet has its own occlusion and a broken ember inclusion.
    void Shard(V Root,V Tip,double Radius,double Alpha,C Hue,int K)
    {
        if(Alpha<.005||(Tip-Root).SizeSquared()<.05)return;
        V U,W;(Tip-Root).GetSafeNormal().FindBestAxisVectors(U,W);
        const double Phase=Seed(K)*PI;
        const V P=Root+(Tip-Root)*(.66+Seed(K+5)*.16);
        for(int J=0;J<5;++J)
        {
            auto Axis=[&](int I)
            {
                const double A=Phase+I*(2*PI/5);
                return Radius*(.81+.27*Seed(K+I%5))*(U*FMath::Cos(A)+W*FMath::Sin(A));
            };
            V L=Axis(J),R=Axis(J+1);
            const double Vary=.42+.43*Seed(9*K+J);
            const C Stone=(J%2?C(.055f,.04f,.036f):C(.096f,.081f,.075f))*float(Vary);
            Quad(Root+L,Root+R,P+R*.73,P+L*.73,Stone,Alpha,15,true);
            Quad(P+L*.73,P+R*.73,Tip+R*.003,Tip+L*.003,Stone*1.38f,Alpha,15,true);
            if(J%2)Line(P+L*.73,Tip,Radius*.126,Hue,Alpha*.54,.04);
            Quad(Root+L,Root+R,P+R*.74,P+L*.74,Hue,Alpha*(.090+.12*Vary),11);
            Line(Root+L,P+L*.73,Radius*.07,Bone,Alpha*.32,.24);
        }
    }
    void Burst(V Center,double T,double Radius,C Hue,int32 Key)
    {
        if(T<0||T>.84)return;
        const double Bloom=Envelope(T,.235,.085,.105);
        Card(Center+Z*14,Radius*(.42+.54*Rise(0,.22f,T)),Radius*(.51+T*1.4),Key*.74,9,Hue,Bloom);
        for(int J=0;J<(Near?31:17);++J)
        {
            const int I=J+Key*39;
            const double Lag=.102*Seed(I+67)*Seed(I+12);
            const double A=T-Lag, F=A/(.33+.39*Seed(I+74));
            const double Op=Envelope(F,1.,.065,.27);
            if(Op<.003)continue;
            const V D=Unit(2.399963*I),N=Z^D;
            const double Span=Radius*(.27+.93*Seed(I+1)),Height=Radius*(.10+.85*Seed(I+40));
            const double Drag=exp(-2.1*F);
            V P=Center+D*Span*(1.-Drag)+Z*(4.*Height*F*(1.-F))+N*F*F*(Seed(I)-.5)*Radius*.59;
            const V Vel=D*(Span*2.1*Drag)+Z*(4.*Height*(1.-2.*F));
            if(J%4)Ember(P,-Vel*(.033+.045*Seed(I+2)),.66+1.12*Seed(I+7),J%3?Hue:Bone,Op);
            else
            {
                const double Roll=I+F*(4.+6.*Seed(I+9));
                V Spin=D*cos(Roll)+Z*sin(Roll);
                Shard(P,P+Spin*(8.+14.*Seed(I+21)),1.4+4.*Seed(I),Op,Hue,I);
            }
            if(J%4==1)
            {
                V At=Center+D*Span*.72*(1.-Drag)+Z*(8.+F*(46.+Height*.36))+N*(F*F*37);
                Vapor(At,Radius*(.28+.67*F),I-.37*F,F,Hue,Op*.61,.62*(1.-F));
                Card(At,Radius*(.26+.39*F),Radius*.37,I+F*.39,12,Hue,Op*.39);
            }
        }
    }
};
}
