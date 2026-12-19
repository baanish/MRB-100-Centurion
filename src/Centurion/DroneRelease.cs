using HarmonyLib;
using UnityEngine;

namespace Centurion;

/// <summary>
/// A Q-4D released from a bay runs out ahead and below the Centurion instead of climbing into it. Stock MountedUnit drops
/// the drone at the carrier's velocity plus the rail's 5 m/s down and locks its controls for 4 s (MountedUnit.cs:389-404);
/// its AI meanwhile enters No Target, which aims 1,000 m ahead and 200 m up, an 11 degree climb along its heading
/// (AIPilotCombatModes.cs:339-346). At the Centurion's cruise speed a drone barely gains on its carrier, so one from the
/// aft bay is still under the fuselage when its controls unlock and climbs into the forward bay. A No Target entry while
/// its controls are still locked from release and it is just below an airborne Centurion aims as far ahead and gently
/// down instead; the AI's next target or objective takes over from there. Only MountedUnit locks an aircraft's controls
/// (ControlsFilter.cs:180), so other aircraft near a Centurion, and drones already flying, keep their own No Target point.
/// </summary>
static class DroneRelease
{
    const float CarrierRangeM = 60f;
    const float AirborneM = 20f;
    const float ClearingSlope = 0.05f;
    const float ClearingRunM = 10000f;

    static readonly AccessTools.FieldRef<ControlsFilter.FlyByWire, float>? LockFactor =
        AccessTools.Field(typeof(ControlsFilter.FlyByWire), "lockFactor") == null ? null : AccessTools.FieldRefAccess<ControlsFilter.FlyByWire, float>("lockFactor");

    internal static readonly PatchTarget[] PatchTargets =
    {
        new("drone-release", typeof(AIPilotCombatModes), "NoTarget",
            postfix: AccessTools.Method(typeof(DroneRelease), nameof(AfterNoTarget))),
    };

    static void AfterNoTarget(bool enterMode, Aircraft ___aircraft, ref GlobalPosition ___destination)
    {
        if (!enterMode || ___aircraft == null || LockFactor == null || CenturionSystems.IsCenturion(___aircraft.definition)) return;
        ControlsFilter filter = ___aircraft.GetControlsFilter();
        ControlsFilter.FlyByWire? fbw = filter != null ? filter.GetFlyByWire() : null;
        if (fbw == null || LockFactor(fbw) > 0f) return;
        var position = ___aircraft.transform.position;
        foreach (var carrier in Object.FindObjectsByType<CenturionSystems>(FindObjectsSortMode.None))
        {
            var centurion = carrier.Aircraft;
            if (centurion == null || centurion.radarAlt < AirborneM || centurion.transform.position.y < position.y ||
                (centurion.transform.position - position).sqrMagnitude > CarrierRangeM * CarrierRangeM) continue;
            var forward = ___aircraft.transform.forward;
            forward.y = 0f;
            ___destination = ___aircraft.GlobalPosition() + (forward.normalized + Vector3.down * ClearingSlope) * ClearingRunM;
            CenturionPlugin.Log.Info(System.FormattableString.Invariant(
                $"drone release: {___aircraft.unitName} {(centurion.transform.position - position).magnitude:F0} m under a Centurion, clearing ahead and below"));
            return;
        }
    }
}
