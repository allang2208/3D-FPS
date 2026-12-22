#pragma once
#include "ShadowSundialGeometry.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"

// An isolated quad has two triangles, four vertices, and no edges shared with
// another quad. Preserve that topology when it already exists. Never assume
// geometry indices and overlay element indices coincide after a tail shrink.
namespace ShadowDialStream
{
using namespace ShadowDial;
using namespace UE::Geometry;
struct FLayer
{
    FDynamicMesh3& M;
    int32 Prior;
    int32 Used=0;
    bool bSacredTeal=false;
    bool bIsInkLayer=false;
    explicit FLayer(FDynamicMesh3& Mesh,bool bInSacredTeal=false,bool bInInk=false)
        :M(Mesh),Prior(Mesh.TriangleCount()),bSacredTeal(bInSacredTeal),bIsInkLayer(bInInk)
    {
        if(!M.HasAttributes())M.EnableAttributes();
        if(!M.Attributes()->HasPrimaryColors())M.Attributes()->EnablePrimaryColors();
    }
    void Write(V A,V B,V D,V E,C CA,C CB,C CD,C CE,int Tile)
    {
        auto* Colors=M.Attributes()->PrimaryColors();
        auto* UV=M.Attributes()->PrimaryUV();
        const FVector2f Lo(Atlas(Tile%4,false),Atlas(Tile/4,false));
        const FVector2f Hi(Atlas(Tile%4,true),Atlas(Tile/4,true));
        const V Points[4]={A,B,D,E};
        const C Tints[4]={CA,CB,CD,CE};
        const FVector2f Tex[4]={Lo,{Hi.X,Lo.Y},Hi,{Lo.X,Hi.Y}};
        auto Pos=[&](int I){const V& Q=Points[I];return FVector3d(100.*Q.x,-100.*Q.y,100.*Q.z);};
        auto Pigment=[&](int I)
        {
            const C& K=Tints[I];
            if(!bSacredTeal)return FVector4f(float(K.r),float(K.g),float(K.b),float(K.a));
            const float Lum=FMath::Clamp(float(.34*K.r+.52*K.g+.14*K.b),0.f,1.4f);
            if(bIsInkLayer)
            {
                // Soft translucent moonlit jade mist instead of oppressive dark ink
                return FVector4f(.05f,.24f,.26f,float(K.a)*.42f);
            }
            // Transform warm brass/amber filaments into crisp Sacred Jade-Teal & Moon-Ivory light!
            const float High=FMath::Clamp((Lum-.55f)/.45f,0.f,1.f);
            const float R=FMath::Lerp(.08f,.84f,High)*FMath::Max(.35f,Lum);
            const float G=FMath::Lerp(.92f,1.00f,High)*FMath::Max(.42f,Lum);
            const float B=FMath::Lerp(.82f,.95f,High)*FMath::Max(.40f,Lum);
            return FVector4f(R,G,B,float(K.a));
        };
        if(Used<Prior)
        {
            // Every triangle pair is emitted in ABC, ACD order by both sinks.
            const auto V0=M.GetTriangle(Used),V1=M.GetTriangle(Used+1);
            const auto C0=Colors->GetTriangle(Used),C1=Colors->GetTriangle(Used+1);
            const auto U0=UV->GetTriangle(Used),U1=UV->GetTriangle(Used+1);
            for(int I=0;I<4;++I)
            {
                M.SetVertex(I<3?V0[I]:V1.C,Pos(I));
                Colors->SetElement(I<3?C0[I]:C1.C,Pigment(I));
                UV->SetElement(I<3?U0[I]:U1.C,Tex[I]);
            }
        }
        else
        {
            auto* Normals=M.Attributes()->PrimaryNormals();
            int32 Vi[4],Ci[4],Ni[4],Ui[4];
            for(int I=0;I<4;++I)
            {
                Vi[I]=M.AppendVertex(Pos(I));
                Ci[I]=Colors->AppendElement(Pigment(I));
                Ni[I]=Normals->AppendElement(FVector3f(0,0,1));
                Ui[I]=UV->AppendElement(Tex[I]);
            }
            for(int J=1;J<=2;++J)
            {
                const auto Tri=[J](const int32* X){return FIndex3i(X[0],X[J],X[J+1]);};
                const int32 Id=M.AppendTriangle(Tri(Vi));
                if(Id>=0)
                {
                    Colors->SetTriangle(Id,Tri(Ci));Normals->SetTriangle(Id,Tri(Ni));UV->SetTriangle(Id,Tri(Ui));
                }
            }
        }
        Used+=2;
    }
    void Finish()
    {
        // Remove in reverse order. Re-appending will consume low IDs first.
        for(int32 I=Prior-1;I>=Used;--I)M.RemoveTriangle(I,true,false);
    }
};
struct FStream
{
    FLayer Glow,InkLayer;
    FStream(FDynamicMesh3& Gold,FDynamicMesh3& Shadow,bool bSacredTeal=false)
        :Glow(Gold,bSacredTeal,false),InkLayer(Shadow,bSacredTeal,true){}
    void Quad(bool bInk,V A,V B,V D,V E,C CA,C CB,C CD,C CE,int Tile)
    {
        (bInk?InkLayer:Glow).Write(A,B,D,E,CA,CB,CD,CE,Tile);
    }
    void Finish(){Glow.Finish();InkLayer.Finish();}
};
}
