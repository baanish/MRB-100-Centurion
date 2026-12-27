using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.CompilerServices;
using HarmonyLib;
using NuclearOption.Networking;
using UnityEngine;
using static System.FormattableString;

namespace Centurion;

/// <summary>
/// The bays release together when they hold the same bomb, each bay keeping the bomb's own fireInterval as its cooldown.
/// The Centurion has two; a variant can have more, and can take a second row in the same step (<see cref="StepSize"/>).
/// Stock pools the two racks into one WeaponStation (one per WeaponInfo, WeaponManager.cs:404-439) and releases one store
/// per WeaponManager.Fire, gated by that station's single interval (WeaponStation.Ready, WeaponStation.cs:114-121; Fire,
/// WeaponManager.cs:560-588): a held trigger ripples PAB-250s at 0.15 s, the next frame after it (0.17 s at 60 fps).
/// Here a release step takes the next store and, when it sits in the other bay, the one after it too, but only for a held
/// trigger (Fire called on consecutive frames, PilotPlayerState.cs:182-185, for at least one interval) or a salvo on two or
/// more targets (stock SalvoFire's one store per target, WeaponManager.cs:578-610, taken two targets a step). A press shorter
/// than one interval on one target still releases one store, and the AI's single-target drop (one Fire every 4 s,
/// AIPilotCombatModes.cs:647-652) stays stock.
/// Every release is still the stock LaunchMount, which each peer replays as "the station's next store" (RpcLaunchMissile,
/// Aircraft.cs:2593-2615), so the station's stores are reordered to alternate bays on every peer as the loadout spawns
/// (SortWeapons runs there on each, WeaponManager.cs:454-463), each bay keeping its stock lower-layers-first order.
/// A client sends one CmdLaunchMissile per store, rate-limited to 15 a second with a 45 burst and an error penalty
/// (Aircraft.cs:2835). Two PAB-250s per 0.17 s step is 12 a second, so each bay keeps the bomb's own interval: a shorter
/// one with both bays releasing would outrun the limit and lose releases on the server. A client's step of more than two
/// waits for that many calls to refill before the next.
/// </summary>
static class BombRelease
{
    // Stock spaces a salvo's releases this many fireIntervals apart (WeaponManager.cs:581).
    const float SalvoSpacing = 1.1f;

    static readonly AccessTools.FieldRef<WeaponStation, int>? WeaponIndex =
        AccessTools.Field(typeof(WeaponStation), "weaponIndex") == null ? null : AccessTools.FieldRefAccess<WeaponStation, int>("weaponIndex");
    static readonly AccessTools.FieldRef<Weapon, Hardpoint>? HardpointOf =
        AccessTools.Field(typeof(Weapon), "hardpoint") == null ? null : AccessTools.FieldRefAccess<Weapon, Hardpoint>("hardpoint");

    internal static readonly PatchTarget[] PatchTargets =
    {
        new("bomb-release", typeof(WeaponStation), nameof(WeaponStation.SortWeapons),
            postfix: AccessTools.Method(typeof(BombRelease), nameof(AfterSortWeapons))),
        new("bomb-release", typeof(WeaponManager), nameof(WeaponManager.Fire),
            prefix: AccessTools.Method(typeof(BombRelease), nameof(BeforeFire))),
    };

    /// <summary>A Centurion's trigger press (<see cref="CenturionSystems.Trigger"/>).</summary>
    internal sealed class Trigger
    {
        public int LastFrame = int.MinValue;
        public float PressedAt;
        public WeaponStation? Station;
        /// <summary>Unscaled time before which a client's larger step may not be followed by another.</summary>
        public float NextClientStep;
    }

#if CENTURION_DEV
    /// <summary>The stores left in the aircraft's bomb stations as this peer has them, for comparing an owner with its copies.</summary>
    internal static int BayBombAmmo(Aircraft aircraft) => aircraft.weaponStations.Where(s => IsBayBomb(s)).Sum(s => s.Ammo);
#endif

    static bool IsBayBomb(WeaponStation station) => station.WeaponInfo != null && (station.WeaponInfo.bomb || station.WeaponInfo.glideBomb);

    /// <summary>The bays' stores, each bay in its stock order, taken one from each bay in turn.</summary>
    static void AfterSortWeapons(WeaponStation __instance, Aircraft aircraft)
    {
        if (HardpointOf == null || CenturionSystems.Of(aircraft) == null || !IsBayBomb(__instance))
        {
            return;
        }

        List<List<Weapon>> bays = __instance.Weapons.GroupBy(w => HardpointOf(w)).Select(g => g.ToList()).ToList();
        if (bays.Count < 2)
        {
            return;
        }

        int total = __instance.Weapons.Count;
        __instance.Weapons.Clear();
        for (int i = 0; __instance.Weapons.Count < total; i++)
        {
            foreach (List<Weapon> bay in bays.Where(b => i < b.Count))
            {
                __instance.Weapons.Add(bay[i]);
            }
        }

        CenturionPlugin.Log.Info(Invariant($"bomb release on {aircraft.name}: {__instance.WeaponInfo.weaponName} from {bays.Count} bays ({string.Join(" + ", bays.Select(b => b.Count))}), alternating"));
    }

    static bool BeforeFire(WeaponManager __instance, Aircraft ___aircraft, List<Unit> ___targetList)
    {
        WeaponStation station = __instance.currentWeaponStation;
        if (station == null || WeaponIndex == null || HardpointOf == null || CenturionSystems.Of(___aircraft) is not { } systems || !IsBayBomb(station))
        {
            return true;
        }

        bool held = Held(systems.Trigger, station);
        // Stock's own gates (WeaponManager.cs:562, 572); anything they stop, stock stops too.
        if (station.SafetyIsOn(___aircraft) || ___aircraft.remoteSim || !station.Ready() || station.SalvoInProgress)
        {
            return true;
        }

        if (Time.unscaledTime < systems.Trigger.NextClientStep)
        {
            return false;
        }

        if (___targetList.Count > 1)
        {
            station.SalvoInProgress = true;
            __instance.StartCoroutine(SteppedSalvo(systems, station, ___targetList.ToList()));
            return false;
        }

        if (!held)
        {
            return true;
        }

        Unit? target = ___targetList.Count == 0 ? null : ___targetList[0];
        GlobalPosition aimpoint = ___aircraft.GlobalPosition() + ___aircraft.transform.forward * 50000f;
        int count = StepSize(systems.Variant, station);
        for (int i = 0; i < count; i++)
        {
            station.LaunchMount(___aircraft, target, aimpoint);
        }

        HoldClient(systems.Trigger, count);
        return false;
    }

    /// <summary>
    /// Counts this Fire call into the current press and says whether the trigger has been held for one interval. The player's
    /// trigger calls Fire every frame it is down; a gap of a frame, or another station, starts a new press.
    /// </summary>
    static bool Held(Trigger trigger, WeaponStation station)
    {
        float now = Time.timeSinceLevelLoad;
        if (Time.frameCount - trigger.LastFrame > 1 || trigger.Station != station)
        {
            trigger.PressedAt = now;
            trigger.Station = station;
        }

        trigger.LastFrame = Time.frameCount;
        return now - trigger.PressedAt >= station.WeaponInfo.fireInterval;
    }

    /// <summary>
    /// How many of the station's next stores leave in one step: one from each bay until a bay comes up twice, or two from
    /// every bay where the variant allows it and each bay's pair lies on one rack layer.
    /// </summary>
    static int StepSize(CenturionVariant variant, WeaponStation station)
    {
        int start = WeaponIndex!(station);
        List<Weapon> stores = station.Weapons;
        int bays = variant.BayCount;
        int row = 1;
        while (row < bays && start + row < stores.Count && !BayRepeats(stores, start, row)) row++;
        if (!variant.ReleasesDoubleRows || row < bays || start + 2 * bays > stores.Count) return row;

        for (int i = start; i < start + bays; i++)
        {
            Weapon first = stores[i], second = stores[i + bays];
            if (HardpointOf!(first) != HardpointOf(second) || first.priority != second.priority
                || first.transform.parent != second.transform.parent
                || !Mathf.Approximately(first.transform.localPosition.y, second.transform.localPosition.y)) return row;
        }

        return 2 * bays;
    }

    static bool BayRepeats(List<Weapon> stores, int start, int row)
    {
        Hardpoint bay = HardpointOf!(stores[start + row]);
        for (int i = 0; i < row; i++)
            if (HardpointOf(stores[start + i]) == bay) return true;
        return false;
    }

    static void HoldClient(Trigger trigger, int released)
    {
        if (released > 2 && !NetworkManagerNuclearOption.i.Server.Active) trigger.NextClientStep = Time.unscaledTime + released / 15f;
    }

    /// <summary>
    /// Stock SalvoFire (WeaponManager.cs:590-610) with a target for each store of a step (<see cref="StepSize"/>): a target
    /// gone or disabled is skipped as stock skips it.
    /// </summary>
    static IEnumerator SteppedSalvo(CenturionSystems systems, WeaponStation station, List<Unit> targets)
    {
        Aircraft aircraft = systems.Aircraft;
        var interval = new WaitForSeconds(station.WeaponInfo.fireInterval * SalvoSpacing);
        int i = 0;
        while (i < targets.Count && !aircraft.HasEjected() && !aircraft.disabled && aircraft.LocalSim)
        {
            int count = StepSize(systems.Variant, station);
            int released = 0;
            while (i < targets.Count && released < count)
            {
                Unit unit = targets[i++];
                if (unit != null && !unit.disabled)
                {
                    station.LaunchMount(aircraft, unit, default);
                    released++;
                }
            }

            HoldClient(systems.Trigger, released);
            yield return interval;
            while (Time.unscaledTime < systems.Trigger.NextClientStep)
            {
                yield return null;
            }
        }

        station.SalvoInProgress = false;
    }
}
