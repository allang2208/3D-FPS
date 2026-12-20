// ResearchR9. Reference sections of ObservatoryScientistQuestSubsystem.h. Merge into the matching subsystem, never compile as a separate translation unit.

// Public visitor predicate
    static bool HasVisitor(const UWorld* World);

// Private scheduling fields and helpers
    bool bBetweenNodes = false;
    bool bResearchAwake = false;
    int32 RouteNode = INDEX_NONE;
    int32 LegEnd = INDEX_NONE;
    int32 Destination = INDEX_NONE;
    double RetryAt = 0.;

// Route, desk and door state
    double NextDoorAttemptAt = 0.;
    int32 ResearchPeriod = INDEX_NONE;
    int32 AssistantShift = INDEX_NONE;
    TWeakObjectPtr<UPrimitiveComponent> DeskChair;
    bool bBypassing = false;
    FVector BypassPoint = FVector::ZeroVector;
    int32 BlockedAttempts = 0;
    void MoveResearcher(float Dt);
    void SetResearchActivity(bool Active,double Now);
#if WITH_EDITOR
    friend struct FObservatoryRouteCheck;
#endif
    double NextResearchAnimSwitchAt = 0.0;
    double NextAssistantAnimSwitchAt[2] = { 0.0, 0.0 };
    double NextTickAt = 0.0;

// Research animation generator
    FRandomStream ResearchAnimRng;

// Spawn and animation helpers
    void EnsureScientistSpawned(bool bRescued);
    void EnsureAssistantsSpawned(bool bRescued);
    FVector GroundObservatoryNpcLocation(const FVector& TargetWorld, float CapsuleHalfHeight) const;
    FVector GroundScientistLocation(const FVector& TargetWorld) const;
    void TickScientistResearchAnimation(double Now);
    void TickAssistantResearchAnimations(double Now);
