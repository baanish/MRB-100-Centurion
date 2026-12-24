using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using static System.FormattableString;

namespace Centurion;

/// <summary>
/// Draws the flexing wing as one smooth curve (docs/M2-DESIGN.md, "Wing flex"). The physics bends the wing at one place,
/// stage 1's hinge (<see cref="TelescopeController"/>), so the stages outboard of it swing as one straight plank, and drawn that
/// way the wing kinks at the hinge. Instead each stage's mesh and LOD1 hull are skinned to a row of bones along its span
/// (CenturionAuthor.SkinWingStages), and every frame each bone is set on a uniformly loaded cantilever clamped at the hinge
/// (zero offset and slope there). On the ground the drawn tip sits where the physics holds it. In flight it rises with the
/// load (<see cref="StepDrawnRise"/>), and of the physics' bend only the difference between the wings is drawn
/// (<see cref="SharedBend"/>). Only bones move: Unity skins the meshes, and the colliders, joints and lift stay the physics'
/// own. Without the hinge (merged physics, as every other player's aircraft runs) the wing is drawn straight, as it flies.
/// <para>
/// Complex physics unparents every part (AeroPart.CreateRB, AeroPart.cs:334), so the unbent wing is read from world poses:
/// stage 1 turned back about its hinge onto the outer wing, each further stage where it sits on the one inside it. The
/// stages share the outer wing's axes (CenturionAuthor's part tree), so the unbent stages carry the outer wing's rotation.
/// </para>
/// </summary>
sealed class WingBend : MonoBehaviour
{
    // Below this length outboard of the hinge the tip is nested in the outer wing: drawn straight, m.
    const float MinLengthM = 0.5f;
    // The drawn rise at full span: the cosmetic flex the wing had before it flexed on the hinge. It is DrawnRise1gM per g to
    // 1 g, stiffening past it to DrawnRiseAtTearM at the tear's load limit (WingTearRule), through a spring at DrawnHz damped
    // at DrawnDampingRatio.
    const float DrawnRise1gM = 2.5f, DrawnRiseAtTearM = 7.5f, TearNz = 4f;
    const float DrawnHz = 0.6f, DrawnDampingRatio = 0.15f, MaxStepS = 1f / 60f;
    // Below this height the drawn rise fades out and the shared bend fades in, so on the ground the drawn wing is the
    // physics' own, m.
    const float GroundFadeM = 15f;

    static readonly string[] Sides = { "L", "R" };

    sealed class Stage
    {
        public UnitPart Part = null!;
        public Transform[] Bones = null!;
        public Vector3[] Rest = null!;
    }

    sealed class Side
    {
        public Transform Outer = null!;
        /// <summary>Inboard to outboard; stage 1, the first, carries the hinge.</summary>
        public Stage[] Stages = null!;
        /// <summary>The bend frame's axes in the outer wing's frame: along the slide, up, along the chord.</summary>
        public Vector3 Span, Up, Chord;
        /// <summary>Where each stage's origin sits on the unbent wing, in the outer wing's frame, this frame.</summary>
        public Vector3[] Offsets = null!;
        public HingeJoint? Hinge;
        public bool Bent;
#if CENTURION_DEV
        public float DrawnTip;
#endif
    }

    Aircraft aircraft = null!;
    TelescopeController telescope = null!;
    readonly List<Side> sides = new();
    float drawnRise, drawnRate;

    /// <summary>From TelescopeController.Bind, local and remote. A wing without its bones logs why and stays straight.</summary>
    internal static void Attach(Aircraft aircraft, TelescopeController telescope)
    {
        var parts = aircraft.partLookup.Where(p => p != null).GroupBy(p => p.name).ToDictionary(g => g.Key, g => g.First());
        var sides = new List<Side>();
        foreach (string name in Sides)
        {
            if (!parts.TryGetValue("wing_outer_" + name, out UnitPart outer))
            {
                TelescopeController.Log.Error($"wing bend off on {aircraft.name}: no wing_outer_{name}");
                return;
            }

            var stages = new List<Stage>();
            for (int n = 1; parts.TryGetValue("wing_tele" + n + "_" + name, out UnitPart part); n++)
            {
                Transform[] bones = Enumerable.Range(0, part.transform.childCount).Select(k => part.transform.Find(part.name + "_bone" + k))
                    .TakeWhile(b => b != null).ToArray();
                if (bones.Length < 2)
                {
                    TelescopeController.Log.Error($"wing bend off on {aircraft.name}: {part.name} has {bones.Length} bones (CenturionAuthor.SkinWingStages)");
                    return;
                }

                stages.Add(new Stage { Part = part, Bones = bones, Rest = bones.Select(b => b.localPosition).ToArray() });
            }

            if (stages.Count == 0)
            {
                TelescopeController.Log.Error($"wing bend off on {aircraft.name}: no wing_tele1_{name}");
                return;
            }

            Vector3[] row = stages[0].Rest;
            Vector3 span = (row[row.Length - 1] - row[0]).normalized;
            Vector3 up = (Vector3.up - Vector3.Dot(Vector3.up, span) * span).normalized;
            sides.Add(new Side { Outer = outer.transform, Stages = stages.ToArray(), Span = span, Up = up, Chord = Vector3.Cross(span, up), Offsets = new Vector3[stages.Count] });
        }

        var bend = aircraft.gameObject.AddComponent<WingBend>();
        bend.aircraft = aircraft;
        bend.telescope = telescope;
        bend.sides.AddRange(sides);
        TelescopeController.Log.Info(Invariant($"wing bend on {aircraft.name}: {string.Join(", ", sides[0].Stages.Select(s => $"{s.Part.name} {s.Bones.Length} bones"))} a side"));
    }

    float InFlight => Mathf.Clamp01(aircraft.radarAlt / GroundFadeM);

    void LateUpdate()
    {
        StepDrawnRise(Time.deltaTime);
        float leftOut = SharedBend() * InFlight;
        foreach (Side side in sides)
        {
            Pose(side, leftOut);
        }
    }

    /// <summary>
    /// The sine of the hinges' bend that both wings share, + up: the mean of the two, or the one still carried. It is left out
    /// of the drawn wing in flight: the stiffened hinge (TelescopeController.FlexStiffening) bends with stage 1's angle of
    /// attack, not with g, so the tips would sink as level flight gets faster or lighter.
    /// </summary>
    float SharedBend()
    {
        float sum = 0f;
        int carried = 0;
        foreach (Side side in sides)
        {
            UnitPart stage1 = side.Stages[0].Part;
            if (side.Outer != null && stage1 != null && !stage1.IsDetached())
            {
                sum += Vector3.Dot(side.Outer.TransformDirection(side.Up), stage1.transform.TransformDirection(side.Span));
                carried++;
            }
        }

        return carried == 0 ? 0f : sum / carried;
    }

    void Pose(Side side, float leftOut)
    {
        Stage first = side.Stages[0];
        if (side.Hinge == null && !aircraft.simplePhysics && first.Part != null)
        {
            first.Part.TryGetComponent(out side.Hinge);
        }

        if (aircraft.simplePhysics || side.Hinge == null || side.Outer == null || first.Part == null || first.Part.IsDetached())
        {
            Straighten(side, 0);
            return;
        }

        int attached = 1;
        while (attached < side.Stages.Length && side.Stages[attached].Part != null && !side.Stages[attached].Part.IsDetached())
        {
            attached++;
        }

        Straighten(side, attached);
        Transform outer = side.Outer;
        Vector3 anchor = side.Hinge.anchor;
        Vector3 hinge = outer.InverseTransformPoint(first.Part.transform.TransformPoint(anchor));
        Vector3[] offsets = side.Offsets;
        offsets[0] = hinge - anchor;
        for (int i = 1; i < attached; i++)
        {
            offsets[i] = offsets[i - 1] + side.Stages[i - 1].Part.transform.InverseTransformPoint(side.Stages[i].Part.transform.position);
        }

        Stage last = side.Stages[attached - 1];
        Vector3 tipRest = last.Rest[last.Rest.Length - 1];
        Vector3 rigidTip = offsets[attached - 1] + tipRest;
        float length = Vector3.Dot(rigidTip - hinge, side.Span);
        if (length < MinLengthM)
        {
            Straighten(side, 0);
            return;
        }

        // The drawn rise scales with the run-out cubed, as a fixed total lift bends a cantilever of that length.
        float tip = Vector3.Dot(outer.TransformDirection(side.Up), last.Part.transform.TransformPoint(tipRest) - outer.TransformPoint(rigidTip))
            - leftOut * length + drawnRise * Mathf.Pow(telescope.Extension, 3f);
        Quaternion outerRotation = outer.rotation;
        for (int i = 0; i < attached; i++)
        {
            Stage stage = side.Stages[i];
            for (int j = 0; j < stage.Bones.Length; j++)
            {
                Vector3 q = offsets[i] + stage.Rest[j] - hinge;
                float s = Vector3.Dot(q, side.Span), d = Vector3.Dot(q, side.Up), c = Vector3.Dot(q, side.Chord);
                Shape(s, tip, length, out float w, out float sin, out float cos, out float shortening);
                Vector3 bent = hinge + side.Span * (s - shortening - d * sin) + side.Up * (w + d * cos) + side.Chord * c;
                Quaternion turn = Quaternion.FromToRotation(side.Span, side.Span * cos + side.Up * sin);
                stage.Bones[j].SetPositionAndRotation(outer.TransformPoint(bent), outerRotation * turn);
            }
        }

        side.Bent = true;
#if CENTURION_DEV
        side.DrawnTip = Vector3.Dot(outer.TransformDirection(side.Up), last.Bones[last.Bones.Length - 1].position - outer.TransformPoint(rigidTip));
#endif
    }

#if CENTURION_DEV
    /// <summary>How far a wingtip is drawn above where the unbent wing would hold it, m, + up; 0 while it is drawn straight. Side 0 is the left.</summary>
    internal float DrawnTipRise(int side) => sides[side].Bent ? sides[side].DrawnTip : 0f;
#endif

    /// <summary>The drawn rise at full span: a spring toward the rise the load factor asks for, faded out near the ground.</summary>
    void StepDrawnRise(float dt)
    {
        float nz = Mathf.Clamp(telescope.Nz, -3f, 6f);
        float flying = nz <= 1f ? DrawnRise1gM * nz : DrawnRise1gM + (nz - 1f) * (DrawnRiseAtTearM - DrawnRise1gM) / (TearNz - 1f);
        float target = flying * InFlight;
        float omega = 2f * Mathf.PI * DrawnHz;
        for (float left = Mathf.Min(dt, 0.25f); left > 0f; left -= MaxStepS)
        {
            float step = Mathf.Min(left, MaxStepS);
            drawnRate += (omega * omega * (target - drawnRise) - 2f * DrawnDampingRatio * omega * drawnRate) * step;
            drawnRise += drawnRate * step;
        }
    }

    /// <summary>Puts the bones of the stages from <paramref name="from"/> outward back on their stage, drawn as it flies.</summary>
    static void Straighten(Side side, int from)
    {
        if (!side.Bent)
        {
            return;
        }

        for (int i = from; i < side.Stages.Length; i++)
        {
            Stage stage = side.Stages[i];
            for (int j = 0; j < stage.Bones.Length; j++)
            {
                if (stage.Bones[j] != null)
                {
                    stage.Bones[j].localPosition = stage.Rest[j];
                    stage.Bones[j].localRotation = Quaternion.identity;
                }
            }
        }

        side.Bent = from > 0;
    }

    /// <summary>
    /// A cantilever under a uniform load, clamped at s = 0 with its tip at s = length: offset w = tip (6x^2 - 4x^3 + x^4) / 3
    /// with x = s / length, the sine and cosine of its slope's angle (from the slope itself: the angle is within +-90 deg, so
    /// cos = 1 / sqrt(1 + slope^2)), and how far the bent centreline falls short of s along the span axis, (1/2) the integral
    /// of w'^2 ds. Inboard of the clamp it is straight; past the tip it carries on straight at the tip's slope.
    /// </summary>
    static void Shape(float s, float tip, float length, out float w, out float sin, out float cos, out float shortening)
    {
        if (s <= 0f || tip == 0f)
        {
            w = sin = shortening = 0f;
            cos = 1f;
            return;
        }

        float x = Mathf.Min(s / length, 1f);
        float x2 = x * x, x3 = x2 * x, x4 = x3 * x;
        w = tip * (6f * x2 - 4f * x3 + x4) / 3f;
        float slope = tip / length * (4f * x - 4f * x2 + 4f / 3f * x3);
        float integral = 3f * x3 - 4.5f * x4 + 3f * x4 * x - x3 * x3 + x4 * x3 / 7f;
        shortening = 8f / 9f * tip * tip / length * integral;
        if (s > length)
        {
            float past = s - length;
            w += slope * past;
            shortening += past * (1f - 1f / Mathf.Sqrt(1f + slope * slope));
        }

        cos = 1f / Mathf.Sqrt(1f + slope * slope);
        sin = slope * cos;
    }
}
