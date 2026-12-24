using HarmonyLib;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using static System.FormattableString;

namespace Centurion;

/// <summary>
/// The span gauge: the Alkyon's stock wing-sweep gauge (WingAngleGauge, a HUD app in its HUD extras), which the Centurion's
/// HUD extras redraw as its right half in plan (CenturionAuthor.AuthorSpanGaugeHud, art/blender/status_silhouette.py): under
/// the gauge's wing icon the body and root wing are one fixed image ("root") and each telescoping stage a Filled image
/// ("stage1", "stage2"), every pivot on its part's outboard end, with empties at a stage's end retracted and extended
/// ("stage1_retracted", "stage1_extended", ...). The gauge finds the TelescopeController through IWingAngleGauge
/// (WingAngleGauge.cs:52) and turns its wing icon and input marker by the angles it reads (WingAngleGauge.cs:105-131); this
/// postfix undoes the turn, slides each stage between its ends with the extension, shows only what is outboard of the part it
/// nests in (the root's end for the first stage, the first stage's end for the second: the ends are streamwise, so a
/// horizontal fill cuts them true), puts the command marker at the tip's commanded place and writes the extension in percent.
/// </summary>
static class SpanGauge
{
    internal static readonly PatchTarget[] PatchTargets =
    {
        new("span gauge", typeof(WingAngleGauge), nameof(WingAngleGauge.Refresh),
            postfix: AccessTools.Method(typeof(SpanGauge), nameof(AfterRefresh))),
        new("3D HUD span gauge", typeof(NuclearOption.PhysicalHUD.PhysicalWingAngleGauge), nameof(NuclearOption.PhysicalHUD.PhysicalWingAngleGauge.Refresh),
            postfix: AccessTools.Method(typeof(SpanGauge), nameof(AfterPhysicalRefresh))),
    };

    /// <summary>A plan draws as many of these as its wing has.</summary>
    static readonly string[] Stages = { "stage1", "stage2", "stage3" };

    static void AfterRefresh(IWingAngleGauge ___wingAngleInterface, Transform ___wingIcon, Transform ___inputPivot, TextMeshProUGUI ___label)
    {
        if (___wingAngleInterface is not TelescopeController telescope)
        {
            return;
        }

        var plan = ___wingIcon;
        plan.localRotation = Quaternion.identity;
        var (retracted, extended) = SlidePlan(plan, telescope.Extension);
        ___inputPivot.localRotation = Quaternion.identity;
        ___inputPivot.localPosition = Vector3.Lerp(retracted, extended, telescope.Command);
        ___label.text = Invariant($"SPAN {telescope.Extension * 100f:0}%");
        ColorLabel(___label, telescope.NearTear, ref labelColor);
    }

    // The HUD theme sets the span label's own colour, the same on both HUDs.
    static Color? labelColor;

    /// <summary>Amber near the tear, else the label's own colour, which <paramref name="labelColor"/> holds while it is amber.</summary>
    internal static void ColorLabel(TMP_Text label, bool nearTear, ref Color? labelColor)
    {
        bool amber = label.color == WingDisplay.Amber;
        if (nearTear && !amber)
        {
            labelColor = label.color;
            label.color = WingDisplay.Amber;
        }
        else if (!nearTear && amber && labelColor is { } own)
        {
            label.color = own;
        }
    }

    /// <summary>
    /// The 3D HUD's gauge (CenturionAuthor.AuthorPhysicalSpanPlan): the same plan on the gauge's quads, held level against the
    /// stock turn (PhysicalWingAngleGauge.cs:185-188), each stage slid and cut as <see cref="SlidePlan"/> slides and fills it.
    /// </summary>
    static void AfterPhysicalRefresh(IWingAngleGauge ___wingAngleInterface, Transform ___wingIcon, TextMeshPro ___label)
    {
        if (___wingAngleInterface is not TelescopeController telescope)
        {
            return;
        }

        var plan = ___wingIcon;
        plan.localRotation = Quaternion.identity;
        var cover = plan.Find("root").localPosition.x;
        foreach (var name in Stages)
        {
            var stage = plan.Find(name);
            if (stage == null) break;
            stage.localPosition = Vector3.Lerp(plan.Find(name + "_retracted").localPosition, plan.Find(name + "_extended").localPosition, telescope.Extension);
            var quad = stage.GetChild(0);
            var width = quad.localScale.x;
            ShowOutboard(quad.GetComponent<MeshFilter>(), Mathf.Clamp01((stage.localPosition.x + quad.localPosition.x + width / 2f - cover) / width));
            cover = Mathf.Max(cover, stage.localPosition.x);
        }

        ___label.text = Invariant($"SPAN {telescope.Extension * 100f:0}%");
        ColorLabel(___label, telescope.NearTear, ref labelColor);
    }

    static readonly Vector3[] QuadCorners = new Vector3[4];
    static readonly Vector2[] QuadUvs = new Vector2[4];
    static readonly int[] QuadTriangles = { 0, 3, 1, 3, 0, 2 };

    /// <summary>
    /// The 3D HUD's horizontal fill: a unit quad cut to its outboard (+x) fraction, its texture cut with it rather than
    /// squeezed. The stock HUD quad material has no fill, so the cut is in the quad's own mesh.
    /// </summary>
    static void ShowOutboard(MeshFilter quad, float shown)
    {
        var inboard = 0.5f - shown;
        QuadCorners[0] = new Vector3(inboard, -0.5f, 0f);
        QuadCorners[1] = new Vector3(0.5f, -0.5f, 0f);
        QuadCorners[2] = new Vector3(inboard, 0.5f, 0f);
        QuadCorners[3] = new Vector3(0.5f, 0.5f, 0f);
        QuadUvs[0] = new Vector2(1f - shown, 0f);
        QuadUvs[1] = new Vector2(1f, 0f);
        QuadUvs[2] = new Vector2(1f - shown, 1f);
        QuadUvs[3] = new Vector2(1f, 1f);
        var mesh = quad.mesh;
        mesh.SetVertices(QuadCorners);
        mesh.SetUVs(0, QuadUvs);
        mesh.SetTriangles(QuadTriangles, 0);
    }

    /// <summary>
    /// Slides each stage of a span plan (the gauge's, or the wing display's copy, <see cref="WingDisplay"/>) to the
    /// extension, showing only what is outboard of the part it nests in; returns the tip's retracted and extended places.
    /// </summary>
    internal static (Vector3 Retracted, Vector3 Extended) SlidePlan(Transform plan, float extension)
    {
        var cover = plan.Find("root").localPosition.x;
        Vector3 retracted = default, extended = default;
        foreach (var name in Stages)
        {
            var stage = (RectTransform)plan.Find(name);
            if (stage == null) break;
            retracted = plan.Find(name + "_retracted").localPosition;
            extended = plan.Find(name + "_extended").localPosition;
            stage.localPosition = Vector3.Lerp(retracted, extended, extension);
            stage.GetComponent<Image>().fillAmount = Mathf.Clamp01((stage.localPosition.x + stage.rect.xMax - cover) / stage.rect.width);
            cover = Mathf.Max(cover, stage.localPosition.x);
        }

        return (retracted, extended);
    }
}
