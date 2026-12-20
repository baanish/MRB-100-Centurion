using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection.Emit;
using HarmonyLib;
using UnityEngine;

namespace Centurion;

static class WingPodSight
{
    internal static readonly PatchTarget[] PatchTargets =
    {
        new("wing-pod-sight", typeof(WeaponStation), nameof(WeaponStation.SetStationTargets),
            postfix: AccessTools.Method(typeof(WingPodSight), nameof(ClearRepeats))),
        new("wing-pod-sight", typeof(JammingPod), "FixedUpdate",
            transpiler: AccessTools.Method(typeof(WingPodSight), nameof(CheckFirstHit))),
    };

    static void ClearRepeats(WeaponStation __instance)
    {
        var faces = __instance.Weapons;
        if (faces.Count == 0 || faces[0] is not JammingPod pod || !BayLoadoutRule.IsWingPod(pod)) return;
        for (int i = 1; i < faces.Count; i++)
            for (int j = 0; j < i; j++)
                if (faces[i].GetTarget() == faces[j].GetTarget())
                {
                    faces[i].SetTarget(null);
                    break;
                }
    }

    static IEnumerable<CodeInstruction> CheckFirstHit(IEnumerable<CodeInstruction> instructions)
    {
        var code = instructions.ToList();
        var linecast = AccessTools.Method(typeof(Physics), nameof(Physics.Linecast),
            new[] { typeof(Vector3), typeof(Vector3), typeof(RaycastHit).MakeByRefType(), typeof(int) });
        var draw = AccessTools.Method(typeof(PowerSupply), nameof(PowerSupply.DrawPower));
        var power = AccessTools.Field(typeof(JammingPod), "power");
        int index = code.FindIndex(i => i.Calls(draw));
        if (index < 0 || index + 4 >= code.Count || !code[index + 2].LoadsField(power)
            || code[index + 3].opcode != OpCodes.Div || code[index + 4].opcode != OpCodes.Stloc_1
            || code.Count(i => i.Calls(linecast)) != 1)
            throw new InvalidOperationException("JammingPod.FixedUpdate power or linecast changed");
        foreach (var instruction in code)
        {
            if (instruction.Calls(draw))
            {
                yield return new CodeInstruction(OpCodes.Ldarg_0);
                instruction.opcode = OpCodes.Call;
                instruction.operand = AccessTools.Method(typeof(WingPodSight), nameof(DrawBeforeSight));
            }
            else if (instruction.Calls(linecast))
            {
                yield return new CodeInstruction(OpCodes.Ldarg_0);
                yield return new CodeInstruction(OpCodes.Ldarg_0);
                yield return new CodeInstruction(OpCodes.Ldfld, power);
                yield return new CodeInstruction(OpCodes.Ldloca_S, (byte)1);
                instruction.operand = AccessTools.Method(typeof(WingPodSight), nameof(Blocked));
            }
            yield return instruction;
        }
    }

    static float DrawBeforeSight(PowerSupply supply, float power, JammingPod pod) =>
        BayLoadoutRule.IsWingPod(pod) ? 0f : supply.DrawPower(power);

    static bool Blocked(Vector3 start, Vector3 end, out RaycastHit hit, int mask, JammingPod pod, float power, ref float share)
    {
        bool blocked = Physics.Linecast(start, end, out hit, mask);
        if (!BayLoadoutRule.IsWingPod(pod)) return blocked;
        if (blocked && (pod.GetTarget() is not Building building || building.radar == null
            || hit.collider.GetComponentInParent<Unit>() != building)) return true;
        share = pod.attachedUnit.GetPowerSupply().DrawPower(power) / power;
        return false;
    }
}
