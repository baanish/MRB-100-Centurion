#if CENTURION_DEV
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using HarmonyLib;
using UnityEngine;

namespace Centurion;

/// <summary>
/// The wing jamming pods in the readout: how many are fitted and emitting, the jam ticks and amount they have put on
/// targets, each pod's primary target, ticks and amount, and the mean cost of an emitter's
/// physics step (JammingPod.FixedUpdate, which runs only while the trigger is held).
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

    static void BeforePodStep(JammingPod __instance, out long __state)
    {
        stepping = BayLoadoutRule.IsWingPod(__instance) ? __instance : null;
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
        {
            var faces = hardpoint.transform.GetComponentsInChildren<JammingPod>();
            if (faces.Length == 0) continue;
            int jams = 0;
            float amount = 0f;
            bool active = false;
            foreach (JammingPod pod in faces)
            {
                active |= pod.enabled && pod.GetTarget() != null;
                if (pod.GetTarget() is Unit target) targets.Add(target);
                if (!PodTallies.TryGetValue(pod, out PodTally p)) continue;
                if (pod == faces[0]) state[$"wing_pod{pods}_target"] = p.Target;
                jams += p.Jams;
                amount += p.JamAmount;
            }
            if (active) emitting++;
            state[$"wing_pod{pods}_jams"] = jams;
            state[$"wing_pod{pods}_jam_amount"] = AircraftReadout.Round(amount);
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
