using System.Collections.Generic;
using UnityEngine;

namespace Centurion;

/// <summary>
/// The AI AWACS's wing jamming pods: from the orbit they fire without a break at the hostile surface radars its side tracks,
/// inside the pods' range and line of sight (stock's test, CombatAI.LookForJammingTargets, CombatAI.cs:240-264). It never
/// steers.
/// Stock's own choice doesn't fit: an R9 launcher shares its radar truck's radar (FireControl.RegisterRadar,
/// FireControl.cs:315-323), so stock counts both as emitters, and jamming the launcher does nothing (Radar.cs:58).
/// </summary>
sealed class AwacsJamming
{
    // Every radar draws 70 kW from the capacitor the C-RAM laser fires from, and the jamming weakens with its charge. With two
    // radars jammed, laser bursts took it to a tenth in a battle and an R9 radar truck came unjammed. Below this only the first
    // radar is jammed.
    const float SpareCharge = 0.3f;

    WeaponStation? station;
    readonly List<Unit> targets = new();
    readonly List<Aircraft> friends = new();
    // Whether the radar serves air defence, then how far inside its reach the nearest friendly aircraft is.
    readonly Dictionary<Unit, (bool AntiAir, float InsideM)> radars = new();

    /// <summary>Once a second: picks the radars again and hands them to the pods.</summary>
    internal void Tick(Aircraft aircraft, bool orbiting)
    {
        WeaponManager weapons = aircraft.weaponManager;
        // The second ARAD of a salvo still reads the shared target list (WeaponManager.SalvoFire, WeaponManager.cs:648-672).
        if (weapons.currentWeaponStation is { SalvoInProgress: true }) return;
        targets.Clear();
        station = orbiting ? aircraft.weaponStations.Find(s => s.WeaponInfo != null && s.WeaponInfo.jammer) : null;
        if (station == null || aircraft.NetworkHQ == null) return;
        FindRadars(aircraft, aircraft.NetworkHQ, station.WeaponInfo.targetRequirements.maxRange);
        targets.AddRange(radars.Keys);
        targets.Sort((a, b) => radars[b].CompareTo(radars[a]));
        int most = aircraft.GetPowerSupply().GetCharge() > SpareCharge ? station.Weapons.Count : 1;
        if (targets.Count > most) targets.RemoveRange(most, targets.Count - most);
        if (weapons.currentWeaponStation != station) weapons.SetActiveStation(station.Number);
        List<Unit> list = weapons.GetTargetList();
        list.Clear();
        list.AddRange(targets);
        weapons.TargetListChanged();
    }

    /// <summary>Every physics step: a pod stops the frame after its last Fire (JammingPod.LateUpdate). The pods' own station fires,
    /// not the active one, which is the ARAD's during a salvo.</summary>
    internal void Fire(Aircraft aircraft)
    {
        if (targets.Count > 0 && !aircraft.disabled) station!.Fire(aircraft, targets[0]);
    }

    void FindRadars(Aircraft aircraft, FactionHQ hq, float range)
    {
        radars.Clear();
        friends.Clear();
        foreach (PersistentID id in hq.factionUnits)
            if (UnitRegistry.TryGetUnit(id, out Unit unit) && unit is Aircraft friend && !friend.disabled) friends.Add(friend);
        foreach (TrackingInfo tracking in hq.trackingDatabase.Values)
        {
            if (!tracking.TryGetUnit(out Unit unit) || !AwacsArad.IsHostileSurface(unit, hq) || !unit.HasRadarEmission()
                || unit.radar.GetAttachedUnit() != unit || !hq.IsTargetBeingTracked(unit)
                || !FastMath.InRange(unit.GlobalPosition(), aircraft.GlobalPosition(), range)
                || !unit.LineOfSight(aircraft.transform.position, 1000f))
            {
                continue;
            }

            // A radar truck carries no missiles, and its launchers may not be tracked: its radar sees as far as an R9 reaches.
            float reach = unit.GetMaxRangeAntiAir();
            if (reach <= 0f) reach = unit.radar.GetRadarRange();
            float nearest = float.PositiveInfinity;
            foreach (Aircraft friend in friends)
                nearest = Mathf.Min(nearest, FastMath.Distance(friend.GlobalPosition(), unit.GlobalPosition()));
            radars[unit] = (unit.definition.roleIdentity.antiAir > 0f, reach - nearest);
        }
    }
}
