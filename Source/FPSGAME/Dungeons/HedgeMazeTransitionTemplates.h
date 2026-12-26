#pragma once

#include "CoreMinimal.h"

namespace HedgeMazeTransitionTemplates
{
	enum class ECellKind : uint8
	{
		Empty  = 0, // '.' carved exterior notch (outside room footprint)
		Floor  = 1, // '#' walkable flagstone cell
		Island = 2, // 'I' interior solid 9.6m hedge wall/island (blocked inside room)
		Mud    = 3  // 'M' explicit garden mud bed cell (walkable edge soil)
	};

	/** Named fixed combat/ambush anchor inside a transition room template (mirrors MineCavern E_SpawnA..C / E_FlankA..B). */
	struct FNamedAnchor
	{
		FString Name;
		FVector2D LocalCell = FVector2D::ZeroVector; // local grid coords [0..W, 0..H]
	};

	/** Schema-ready optional future prop slot inside a transition room template (unused in shape-only V1). */
	struct FPropSlot
	{
		FString MeshKey;
		FVector2D LocalCell = FVector2D::ZeroVector; // local grid coords [0..W, 0..H]
		double YawDeg = 0.0;
		FVector Scale = FVector::OneVector;
		double ClearPortalCm = 360.0;
	};

	/** Single compiled orientation (original / mirrored / 90-deg rotated) of a transition room shape template. */
	struct FVariant
	{
		FString TemplateId;
		FString VariantKey;
		FString DisplayName;
		int32 Width = 0;
		int32 Height = 0;
		float Weight = 1.0f;
		bool bAllowEvent = true;
		bool bAllowHiddenPassage = true;
		bool bHasInteriorIsland = false;
		bool bIsIrregular = false;
		int32 WalkableCount = 0;
		/** Local cell-space safe core center [0..Width, 0..Height] for fallback & teleporting. */
		FVector2D CoreLocal = FVector2D::ZeroVector;
		/** Minimum Euclidean distance (cm) from CoreLocal to any non-walkable cell or outer room wall. */
		double CoreClearRadiusCm = 0.0;
		/** Fixed authored random-event anchor & look-at target (mirrors MineCavern E_EventProp / E_EventPropLookAt). */
		bool bHasEventAnchor = false;
		FVector2D EventAnchorLocal = FVector2D::ZeroVector;
		FVector2D EventLookAtLocal = FVector2D::ZeroVector;
		double EventClearRadiusCm = 0.0;
		/** Fixed authored monster combat/ambush spawn anchors (E_SpawnA/B/C, E_FlankA/B). */
		TArray<FNamedAnchor> MonsterSpawns;
		TArray<FString> Tags;
		/** Row-major in local grid coords: index = LocalY * Width + LocalX (LocalY=0 is South/-Y, Width-1 is East/+X). */
		TArray<ECellKind> Cells;
		TArray<FPropSlot> Props;

		ECellKind GetCell(int32 LX, int32 LY) const
		{
			if (LX < 0 || LX >= Width || LY < 0 || LY >= Height)
			{
				return ECellKind::Empty;
			}
			return Cells[LY * Width + LX];
		}

		bool IsWalkable(int32 LX, int32 LY) const
		{
			const ECellKind K = GetCell(LX, LY);
			return K == ECellKind::Floor || K == ECellKind::Mud;
		}
	};

	/** Portal or Hidden Passage doorway requirement along one of a room's 4 outer bounding-box faces. */
	struct FFaceDoorConstraint
	{
		/** 0 = +X East, 1 = -X West, 2 = +Y North, 3 = -Y South */
		int32 FaceDir = 0;
		/** First cell index along the tangent axis (Y for East/West, X for North/South) of the 2-cell doorway. */
		int32 SpanStart = 0;
		/** If true, both 1-cell shoulder flanks (SpanStart-1 and SpanStart+2) MUST also be walkable so portals/returns seat cleanly. */
		bool bRequireFlankShoulders = true;
	};

	/** Seeded per-run draw state ensuring zero-repeat priority and zero consecutive same-template repeats along a lane. */
	struct FDrawState
	{
		TMap<FString, int32> TemplateUseCounts;
		FString LastLaneTemplateId[3];
	};

	/** Data-driven modular pool of transition room shape templates. */
	class FPSGAME_API FTemplatePool
	{
	public:
		bool LoadFromJsonFile(const FString& AbsJsonPath, double GridUnitCm, FString& OutError);
		void LoadBuiltInFallback(double GridUnitCm);

		bool IsLoaded() const { return !Variants.IsEmpty(); }
		int32 GetTemplateCount() const { return RegisteredTemplateIds.Num(); }
		int32 GetVariantCount() const { return Variants.Num(); }
		const TArray<FString>& GetRegisteredTemplateIds() const { return RegisteredTemplateIds; }
		const TArray<FVariant>& GetAllVariants() const { return Variants; }

		/** Returns true when Variant satisfies exact WxH, event/hidden-passage flags, and every doorway + shoulder constraint. */
		static bool DoesVariantFit(
			const FVariant& Variant,
			int32 ReqW,
			int32 ReqH,
			bool bNeedsEvent,
			bool bNeedsHiddenPassage,
			const TArray<FFaceDoorConstraint>& Constraints);

		/**
		 * Selects a matching shape variant from the modular pool with:
		 *  - Exact WxH & hard doorway/flank/event compatibility;
		 *  - Zero-repeat priority across the run (draws unused templates before repeating);
		 *  - Lane anti-consecutive-repeat protection;
		 *  - Island/non-event template preference on empty rooms and irregular preference over plain rectangles.
		 * Returns nullptr only if pool is completely empty (caller falls back to solid rectangle).
		 */
		const FVariant* PickVariantForRoom(
			int32 ReqW,
			int32 ReqH,
			int32 LaneIndex,
			bool bNeedsEvent,
			bool bNeedsHiddenPassage,
			const TArray<FFaceDoorConstraint>& Constraints,
			FRandomStream& Rng,
			FDrawState& DrawState) const;

		/** Finds an exact un-mirrored/un-rotated variant by VariantKey (e.g. HM_TR_BroadRect_5x4 / HM_TR_CloisterBay_6x4) if compatible. */
		const FVariant* FindExactVariant(
			const FString& ExactVariantKey,
			int32 ReqW,
			int32 ReqH,
			bool bNeedsEvent,
			bool bNeedsHiddenPassage,
			const TArray<FFaceDoorConstraint>& Constraints) const;

		/** Builds an exact solid-rectangle fallback variant for any WxH so generation can never stall. */
		static FVariant MakeSolidRectFallback(int32 W, int32 H, double GridUnitCm);

	private:
		TArray<FVariant> Variants;
		TArray<FString> RegisteredTemplateIds;

		bool CompileAndAddTemplate(
			const FString& Id,
			const FString& DisplayName,
			float Weight,
			bool bAllowMirrorX,
			bool bAllowMirrorY,
			bool bAllowRotate90,
			bool bAllowEvent,
			bool bAllowHiddenPassage,
			const TArray<FString>& Tags,
			const TArray<FString>& GridRowsNorthToSouth,
			const FVector2D& CoreCellNorthToSouthOrGrid,
			bool bHasEventAnchor,
			const FVector2D& EventAnchorGrid,
			const FVector2D& EventLookAtGrid,
			const TArray<FNamedAnchor>& MonsterSpawns,
			const TArray<FPropSlot>& Props,
			double GridUnitCm,
			TSet<FString>& SeenSignatures,
			FString& OutWarn);

		static bool ValidateVariant(FVariant& InOutVariant, double GridUnitCm, FString& OutReason);
		static FString ComputeGridSignature(const FVariant& V);
	};

	/**
	 * Traces the exact outer orthogonal boundary polygon (CCW world XY vertices, collinear points merged)
	 * of an arbitrary 4-connected set of grid cells for 2D Tactical Map & War Fog outlines.
	 */
	FPSGAME_API TArray<FVector2D> TraceOrthogonalOuterPolygon(
		const TSet<FIntPoint>& OccupiedCells,
		const FVector& DockWorldOrigin,
		double GridUnitCm);
}
