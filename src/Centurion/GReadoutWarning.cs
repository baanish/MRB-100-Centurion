using HarmonyLib;
using NuclearOption.PhysicalHUD;
using TMPro;
using UnityEngine;

namespace Centurion;

/// <summary>
/// The tear warning on the HUD's stock G readout, flat and 3D: the live load and the bracketed peak turn amber while
/// <see cref="TelescopeController.NearTear"/>. Each aircraft's HUD extras carry their own copy of the readout, made when the
/// player takes the aircraft and destroyed with it (Aircraft.cs:1484-1503, HUDAppManager.cs:97-107), so this goes on a
/// Centurion's copy once and no other aircraft's readout is touched.
/// </summary>
sealed class GReadoutWarning : MonoBehaviour
{
    internal static readonly PatchTarget[] PatchTargets =
    {
        new("tear warning", typeof(GIndicators), nameof(GIndicators.Initialize),
            postfix: AccessTools.Method(typeof(GReadoutWarning), nameof(AfterInitialize))),
        new("3D HUD tear warning", typeof(PhysicalGIndicator), nameof(PhysicalGIndicator.Initialize),
            postfix: AccessTools.Method(typeof(GReadoutWarning), nameof(AfterInitialize))),
    };

    TelescopeController telescope = null!;
    TMP_Text load = null!, peak = null!;
    Color? loadColor, peakColor;

    static void AfterInitialize(Component __instance, Aircraft aircraft, TMP_Text ___gForceLabel, TMP_Text ___gMaxForceLabel)
    {
        if (aircraft == null || !aircraft.TryGetComponent(out TelescopeController controller))
        {
            return;
        }

        var warning = __instance.gameObject.AddComponent<GReadoutWarning>();
        warning.telescope = controller;
        warning.load = ___gForceLabel;
        warning.peak = ___gMaxForceLabel;
    }

    void Update()
    {
        bool near = telescope.NearTear;
        SpanGauge.ColorLabel(load, near, ref loadColor);
        SpanGauge.ColorLabel(peak, near, ref peakColor);
    }
}
