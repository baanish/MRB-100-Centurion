#if CENTURION_DEV
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using HarmonyLib;
using UnityEngine;

namespace Centurion;

/// <summary>
/// The wing jamming pods in the readout: how many are fitted and emitting, the jam ticks and amount they have put on
/// targets, each pod's own target, ticks and amount (the stock WeaponStation.SetStationTargets hands the station's
/// pods the target list round-robin, so two designated targets get one pod each), and the mean cost of a pod's own
/// physics step (the stock JammingPod.FixedUpdate, which runs only while the trigger is held). The mod adds no
/// per-step code of its own for the pods.
/// </summary>
static class WingPodReadout
{
    const int WingPodSet = 4;
    static readonly double TickUs = 1e6 / Stopwatch.Frequency;
    static readonly ConditionalWeakTable<Aircraft, Tally> Tallies = new();
    static readonly ConditionalWeakTable<JammingPod, PodTally> PodTallies = new();
    static JammingPod? stepping;

    sealed class Tally
    {
        internal int Jams, Steps;
        internal float JamAmount;
        internal long Ticks;
    }

    sealed class PodTally
    {
        internal int Jams;
        internal float JamAmount;
        internal string Target = "";
    }

    internal static readonly PatchTarget[] PatchTargets =
    {
        new("wing-pod-readout", typeof(JammingPod), "FixedUpdate",
            prefix: AccessTools.Method(typeof(WingPodReadout), nameof(BeforePodStep)),
            postfix: AccessTools.Method(typeof(WingPodReadout), nameof(AfterPodStep)), diagnostic: true),
        new("wing-pod-readout", typeof(Unit), nameof(Unit.Jam),
            postfix: AccessTools.Method(typeof(WingPodReadout), nameof(AfterJam)), diagnostic: true),
    };

    static bool IsWingPod(JammingPod pod) => pod.info != null && pod.attachedUnit is Aircraft aircraft
        && CenturionSystems.IsCenturion(aircraft.definition) && aircraft.loadout != null && aircraft.loadout.mounts.Count > WingPodSet
        && aircraft.loadout.mounts[WingPodSet].WeaponMount?.info == pod.info;

    static void BeforePodStep(JammingPod __instance, out long __state)
    {
        stepping = IsWingPod(__instance) ? __instance : null;
        __state = Stopwatch.GetTimestamp();
    }

    static void AfterPodStep(JammingPod __instance, long __state)
    {
        if (stepping == __instance && __instance.attachedUnit is Aircraft aircraft)
        {
            Tally t = Tallies.GetOrCreateValue(aircraft);
            t.Ticks += Stopwatch.GetTimestamp() - __state;
            t.Steps++;
        }
        stepping = null;
    }

    static void AfterJam(Unit __instance, Unit.JamEventArgs args)
    {
        if (stepping != null && args.jammingUnit is Aircraft aircraft)
        {
            Tally t = Tallies.GetOrCreateValue(aircraft);
            t.Jams++;
            t.JamAmount += args.jamAmount;
            PodTally p = PodTallies.GetOrCreateValue(stepping);
            p.Jams++;
            p.JamAmount += args.jamAmount;
            p.Target = __instance.UniqueName ?? "";
        }
    }

    internal static void AddDefaults(Dictionary<string, object> state)
    {
        foreach (string key in new[] { "wing_pods", "wing_pods_emitting", "wing_pod_jams", "wing_pod_jam_amount", "wing_pod_us",
                     "wing_pod_targets", "wing_pod0_target", "wing_pod0_jams", "wing_pod0_jam_amount",
                     "wing_pod1_target", "wing_pod1_jams", "wing_pod1_jam_amount" })
            state[key] = AircraftReadout.NotRead;
    }

    internal static void Read(Dictionary<string, object> state, Aircraft aircraft)
    {
        HardpointSet[] sets = aircraft.weaponManager.hardpointSets;
        if (sets.Length <= WingPodSet) return;
        int pods = 0, emitting = 0;
        var targets = new HashSet<Unit>();
        foreach (Hardpoint hardpoint in sets[WingPodSet].hardpoints)
            foreach (JammingPod pod in hardpoint.transform.GetComponentsInChildren<JammingPod>())
            {
                if (pod.enabled) emitting++;
                if (pod.GetTarget() is Unit target) targets.Add(target);
                if (pods < 2 && PodTallies.TryGetValue(pod, out PodTally p))
                {
                    state[$"wing_pod{pods}_target"] = p.Target;
                    state[$"wing_pod{pods}_jams"] = p.Jams;
                    state[$"wing_pod{pods}_jam_amount"] = AircraftReadout.Round(p.JamAmount);
                }
                pods++;
            }
        state["wing_pods"] = pods;
        state["wing_pods_emitting"] = emitting;
        state["wing_pod_targets"] = targets.Count;
        Tally t = Tallies.GetOrCreateValue(aircraft);
        state["wing_pod_jams"] = t.Jams;
        state["wing_pod_jam_amount"] = AircraftReadout.Round(t.JamAmount);
        if (t.Steps > 0) state["wing_pod_us"] = System.Math.Round(t.Ticks * TickUs / t.Steps, 2);
    }
}
#endif
