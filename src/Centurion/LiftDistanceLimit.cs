using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
using UnityEngine;

namespace Centurion;

/// <summary>
/// In simple physics (an AI aircraft over 22 km from the camera) the game logs an error every physics step a part's lift
/// acts more than 1.4 times Unit.maxRadius from the aircraft's body (AeroPart.cs:702-711). maxRadius comes from the
/// retracted size, so the limit is 31.5 m and the extended stage 2 panels, 36.2 m out, logged about 120 errors a second.
/// A Centurion part past that limit is measured against 1.4 times the extended half span instead. Only the test for the
/// error changes: maxRadius also feeds the AI and the radars, and the game adds the force either way.
/// </summary>
static class LiftDistanceLimit
{
    const float ExtendedHalfSpanM = 43.6f;

    internal static readonly PatchTarget[] PatchTargets =
    {
        new("lift-distance", typeof(AeroPart), nameof(AeroPart.ApplyJobFields),
            transpiler: AccessTools.Method(typeof(LiftDistanceLimit), nameof(AllowExtendedSpan))),
    };

    static IEnumerable<CodeInstruction> AllowExtendedSpan(IEnumerable<CodeInstruction> instructions)
    {
        var code = instructions.ToList();
        MethodInfo outOfRange = AccessTools.Method(typeof(FastMath), nameof(FastMath.OutOfRange), new[] { typeof(Vector3), typeof(Vector3), typeof(float) });
        if (code.Count(i => i.Calls(outOfRange)) != 1) throw new InvalidOperationException("AeroPart.ApplyJobFields distance check changed");
        foreach (CodeInstruction instruction in code)
        {
            if (instruction.Calls(outOfRange))
            {
                yield return new CodeInstruction(OpCodes.Ldarg_0);
                instruction.operand = AccessTools.Method(typeof(LiftDistanceLimit), nameof(TooFar));
            }
            yield return instruction;
        }
    }

    static bool TooFar(Vector3 lift, Vector3 body, float limit, AeroPart part) =>
        FastMath.OutOfRange(lift, body, limit)
        && (CenturionSystems.Of(part.parentUnit as Aircraft) is not { } systems
            || FastMath.OutOfRange(lift, body, 1.4f * ExtendedHalfSpanM * systems.Variant.WingReachScale));
}
