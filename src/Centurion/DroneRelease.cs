using HarmonyLib;
using UnityEngine;

namespace Centurion;

/// <summary>
/// A Q-4D released from a bay drops away from the Centurion, stays below it and turns aside. Stock MountedUnit gives the
/// drone the mount's attitude and locks its controls there for 4 s (MountedUnit.cs:389-404), and the Centurion cruises
/// about 2 degrees nose up, so the drone would fly up its own nose. Its AI then holds the height above ground it entered
/// combat at (AIPilotCombatModes.cs:141), so rising ground would lift it into the Centurion, and with no target it flies
/// straight ahead (AIPilotCombatModes.cs:339-346), keeping pace underneath.
/// Only the Centurion itself counts as the carrier: an aircraft built on it handles its own releases.
/// </summary>
static class DroneRelease
{
    const float CarrierRangeM = 60f;
    const float AirborneM = 20f;
    const float NoseDownDeg = 5f;
    const float ClearanceM = 500f;
    const float TurnAwayDeg = 45f;
    const float ClearingRunM = 10000f;

    static readonly AccessTools.FieldRef<ControlsFilter.FlyByWire, float>? LockFactor =
        AccessTools.Field(typeof(ControlsFilter.FlyByWire), "lockFactor") == null ? null : AccessTools.FieldRefAccess<ControlsFilter.FlyByWire, float>("lockFactor");

    internal static readonly PatchTarget[] PatchTargets =
    {
        new("drone-release", typeof(MountedUnit), "RemoveFromHardpoint",
            postfix: AccessTools.Method(typeof(DroneRelease), nameof(AfterRemoveFromHardpoint))),
        new("drone-release", typeof(MountedUnit), nameof(MountedUnit.Rearm),
            postfix: AccessTools.Method(typeof(DroneRelease), nameof(AfterRearm))),
        new("drone-release", typeof(AIPilotCombatModes), nameof(AIPilotCombatModes.EnterState),
            postfix: AccessTools.Method(typeof(DroneRelease), nameof(AfterEnterState))),
        new("drone-release", typeof(AIPilotCombatModes), "NoTarget",
            postfix: AccessTools.Method(typeof(DroneRelease), nameof(AfterNoTarget))),
    };

    /// <summary>
    /// Points the drone below the flight path: the game reads the mount's rotation for it right after this call. At 5 degrees
    /// a drone falls about 100 m before its controls unlock, so a low release points it down less.
    /// </summary>
    static void AfterRemoveFromHardpoint(MountedUnit __instance, Unit ___attachedUnit)
    {
        if (___attachedUnit is not Aircraft aircraft || !IsCarrier(aircraft) || aircraft.rb == null) return;
        Vector3 path = aircraft.rb.linearVelocity;
        if (path.sqrMagnitude < 1f) return;
        float down = NoseDownDeg * Mathf.InverseLerp(100f, 300f, aircraft.radarAlt);
        Transform mount = __instance.transform;
        mount.rotation = Quaternion.LookRotation(Quaternion.AngleAxis(down, mount.right) * path, mount.up);
    }

    /// <summary>The next drone in the bay sits as the first one did; stock Rearm restores only the position.</summary>
    static void AfterRearm(MountedUnit __instance, Unit ___attachedUnit, Vector3 ___angle)
    {
        if (___attachedUnit is Aircraft aircraft && IsCarrier(aircraft)) __instance.transform.localEulerAngles = ___angle;
    }

    /// <summary>The height a drone's AI starts from: 500 m under the Centurion, or half its height when it is low.</summary>
    static void AfterEnterState(Aircraft ___aircraft, ref float ___targetHeight)
    {
        if (CarrierAbove(___aircraft) is Aircraft carrier)
            ___targetHeight = carrier.radarAlt - Mathf.Min(ClearanceM, carrier.radarAlt / 2f);
    }

    /// <summary>
    /// A drone that finds no target while its controls are still locked from release turns 45 degrees aside, consecutive
    /// drones to opposite sides; the AI's next target or objective takes over from there. Only MountedUnit locks an
    /// aircraft's controls (ControlsFilter.cs:180), so drones already flying keep their own No Target point.
    /// </summary>
    static void AfterNoTarget(bool enterMode, Aircraft ___aircraft, ref GlobalPosition ___destination)
    {
        if (!enterMode || ___aircraft == null || LockFactor == null) return;
        ControlsFilter filter = ___aircraft.GetControlsFilter();
        ControlsFilter.FlyByWire? fbw = filter != null ? filter.GetFlyByWire() : null;
        if (fbw == null || LockFactor(fbw) > 0f || CarrierAbove(___aircraft) is not Aircraft carrier) return;
        Vector3 ahead = carrier.transform.forward;
        ahead.y = 0f;
        float side = ___aircraft.persistentID.Id % 2 == 0 ? TurnAwayDeg : -TurnAwayDeg;
        ___destination = ___aircraft.GlobalPosition() + Quaternion.AngleAxis(side, Vector3.up) * ahead.normalized * ClearingRunM;
        CenturionPlugin.Log.Info(System.FormattableString.Invariant(
            $"drone release: {___aircraft.unitName} {(carrier.transform.position - ___aircraft.transform.position).magnitude:F0} m under a Centurion, turning aside"));
    }

    static Aircraft? CarrierAbove(Aircraft drone)
    {
        if (drone == null || IsCarrier(drone)) return null;
        Vector3 position = drone.transform.position;
        foreach (CenturionSystems systems in Object.FindObjectsByType<CenturionSystems>(FindObjectsSortMode.None))
        {
            Aircraft carrier = systems.Aircraft;
            if (carrier != null && IsCarrier(carrier) && carrier.radarAlt >= AirborneM && carrier.transform.position.y > position.y &&
                (carrier.transform.position - position).sqrMagnitude <= CarrierRangeM * CarrierRangeM) return carrier;
        }
        return null;
    }

    static bool IsCarrier(Aircraft aircraft) => aircraft.definition != null && aircraft.definition.jsonKey == CenturionPlugin.JsonKey;
}
