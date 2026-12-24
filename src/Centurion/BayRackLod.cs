using System.Linq;
using UnityEngine;
using static System.FormattableString;

namespace Centurion;

/// <summary>
/// Gives each bay rack the one LOD level stock's own racks carry: every store drawn down to a cutoff, nothing below it.
/// Set on the mount prefabs once the pack racks are published, so the bundle's racks and the ones built here share it. A
/// rack whose stores each carry their own stock LODGroup (AGM-99, Tusko-B) keeps those, since Unity takes a renderer in one
/// group only. A released store is a separate Missile spawned at the end of its rail and is never in the group.
/// </summary>
static class BayRackLod
{
    /// <summary>Share of the screen's height, stock's 18-round PAB-250LR rack's (bomb_250_glide_internalx18).</summary>
    const float StockCutoff = 0.05225444f;

    internal static void Apply(HardpointSet[] bays, string prefix)
    {
        int grouped = 0;
        foreach (WeaponMount mount in bays.SelectMany(bay => bay.weaponOptions).Distinct())
        {
            if (mount == null || mount.prefab == null || !mount.jsonKey.StartsWith(prefix)) continue;
            GameObject rack = mount.prefab;
            if (rack.GetComponentInChildren<MountedMissile>(true) == null
                || rack.GetComponentsInChildren<LODGroup>(true).Any(g => g.gameObject != rack)) continue;

            // The PAB-250, PAB-250LR and GPO-500 racks start from a stock rack whose group lists only the first store.
            if (!rack.TryGetComponent(out LODGroup group)) group = rack.AddComponent<LODGroup>();
            group.SetLODs(new[] { new LOD(StockCutoff, rack.GetComponentsInChildren<MeshRenderer>(true)) });
            group.RecalculateBounds();
            grouped++;
        }

        CenturionPlugin.Log.Info(Invariant($"bay racks: {grouped} stop drawing below {StockCutoff:P1} of the screen"));
    }
}
