using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace Centurion.Editor
{
    public static partial class CenturionAuthor
    {
        // The C-75 Mercator's drop-bay Q-4D Hammerheads (stock UCAV1_internal_A2A and _A2G), one per bay. The stock
        // MountedUnit carries a copy of the drone's meshes in its rest pose, wings folded, lowers it on a rail and has the
        // server spawn the drone as an AI aircraft (MountedUnit.cs:356-407). The stock mount sits the copy on the hardpoint,
        // which here would put it through the bay roof, so each bay's mount lowers it into the middle of the bay and slides
        // it along the bay to where it stands clearest of the structure: the folded drone is 9.02 m long in bays about 9 m
        // long, and the two bays end differently, so each bay has its own pair of mounts.
        private static readonly (string Stock, string Key, string Name, string MountName)[] DroneMounts =
        {
            ("UCAV1_internal_A2A", "baanish_centurion_q4d_a2a", "Centurion_Q4D_A2A", "Q-4D (A2A)"),
            ("UCAV1_internal_A2G", "baanish_centurion_q4d_a2g", "Centurion_Q4D_A2G", "Q-4D (A2G)"),
        };
        // Long enough that the folded drone spawns with its wing tips well below the open doors, which hang about 1.6 m
        // under the closed ones; the rail delay is the bay stores' own, by when the doors are open.
        private const float DroneRailLength = 6f;
        private const float DroneRailDelay = 0.4f;

        private static void AuthorDroneMounts(GameObject aircraft, Dictionary<string, Object> weapons,
            List<(string Key, int Set)> modMounts)
        {
            var stock = FindWeaponMounts(DroneMounts.Select(d => d.Stock));
            var bays = new[] { ("forward", FindDeep(aircraft.transform, "hardpoint_bay_forward")), ("aft", FindDeep(aircraft.transform, "hardpoint_bay_aft")) };
            var placements = new Dictionary<string, Vector3>();
            for (var set = 0; set < bays.Length; set++)
            {
                var (bay, point) = bays[set];
                var triangles = BayTriangles(aircraft, point);
                foreach (var (stockKey, key, name, mountName) in DroneMounts)
                {
                    var stockMount = stock[stockKey];
                    var root = Object.Instantiate((GameObject)Prop(new SerializedObject(stockMount), "prefab").objectReferenceValue);
                    try
                    {
                        var unit = root.GetComponent(GameType("MountedUnit")) ??
                            throw new InvalidDataException(stockKey + " no longer has its MountedUnit on the root");
                        var weapon = new SerializedObject(unit);
                        var definition = new SerializedObject(Prop(weapon, "definition").objectReferenceValue);
                        var drone = (GameObject)Prop(definition, "unitPrefab").objectReferenceValue;
                        if (!placements.TryGetValue(bay, out var offset))
                            placements[bay] = offset = PlaceDroneInBay(DroneCopyBounds(drone, Prop(definition, "spawnOffset").vector3Value.y), triangles, bay);
                        root.transform.localPosition = offset;
                        Num(weapon, "railLength", DroneRailLength);
                        Num(weapon, "railDelay", DroneRailDelay);
                        weapon.ApplyModifiedPropertiesWithoutUndo();

                        var bayKey = key + "_" + bay;
                        var bayName = name + "_" + char.ToUpperInvariant(bay[0]) + bay.Substring(1);
                        root.name = bayName;
                        var mount = Object.Instantiate(stockMount);
                        mount.name = bayName;
                        var so = new SerializedObject(mount);
                        Prop(so, "jsonKey").stringValue = bayKey;
                        Prop(so, "mountName").stringValue = mountName;
                        Prop(so, "prefab").objectReferenceValue = SavePrefab(root, ModFolder + "/" + bayName + ".prefab");
                        so.ApplyModifiedPropertiesWithoutUndo();
                        weapons[bayKey] = SaveAsset(mount, ModFolder + "/" + bayName + ".asset");
                        modMounts.Add((bayKey, set));
                    }
                    finally { Object.DestroyImmediate(root); }
                }
            }
        }

        // The mount root's offset that centres the folded drone across and up the bay and slides it along the bay, 0.4 m
        // either way at most, to where its closest part's box stands furthest from the bay's structure. A part's distance is
        // the first of a ladder of gaps its box clears grown by; a negative one is how deep the box reaches in, an upper
        // bound on the mesh's.
        private static Vector3 PlaceDroneInBay(List<(string Name, Bounds Box)> parts, Vector3[][] triangles, string bay)
        {
            var whole = parts[0].Box;
            foreach (var part in parts) whole.Encapsulate(part.Box);
            var centred = new Vector3(0, (1.3f + BombGridTop) / 2 - BombHardpointHeight - whole.center.y, -whole.center.z);
            var gaps = new[] { 0.20f, 0.15f, 0.10f, 0.05f, 0.02f, 0f, -0.02f, -0.05f, -0.10f, -0.20f, -0.40f };
            (string Name, float Gap) Closest(Vector3 offset) => parts.Select(part => (part.Name, Gap: gaps.Cast<float?>().FirstOrDefault(gap =>
            {
                var box = part.Box;
                box.center += offset;
                box.Expand(2 * gap.Value);
                return BoxClearOf(box, triangles);
            }) ?? -1f)).OrderBy(part => part.Gap).First();
            var best = Enumerable.Range(-8, 17).Select(step => centred + Vector3.forward * (step * 0.05f))
                .Select(offset => (Offset: offset, Closest: Closest(offset)))
                .OrderByDescending(p => p.Closest.Gap).ThenBy(p => Mathf.Abs(p.Offset.z - centred.z)).First();
            Debug.Log($"[Centurion] Drone in the {bay} bay: folded Q-4D {whole.size}, root at {best.Offset}; closest part {best.Closest.Name}'s box " +
                $"{best.Closest.Gap:F2} m from the structure (negative: reaches in; {Closest(centred).Gap:F2} m centred)");
            return best.Offset;
        }

        // Each mesh the MountedUnit copies (MountedUnit.cs:133-150: the drone prefab's enabled renderers, LOD meshes left
        // out), as a box in the mount's frame, raised by the drone's spawn offset as the copy is.
        private static List<(string Name, Bounds Box)> DroneCopyBounds(GameObject drone, float lift)
        {
            var boxes = new List<(string Name, Bounds Box)>();
            foreach (var filter in drone.GetComponentsInChildren<MeshFilter>())
            {
                var renderer = filter.GetComponent<MeshRenderer>();
                if (renderer == null || !renderer.enabled || filter.sharedMesh == null || filter.name.EndsWith("_LOD1")) continue;
                var local = filter.sharedMesh.bounds;
                var box = new Bounds(filter.transform.TransformPoint(local.center), Vector3.zero);
                foreach (var corner in new[] { -1, 1 }.SelectMany(x => new[] { -1, 1 }.SelectMany(y => new[] { -1, 1 }
                    .Select(z => Vector3.Scale(local.extents, new Vector3(x, y, z))))))
                    box.Encapsulate(filter.transform.TransformPoint(local.center + corner));
                box.center += Vector3.up * lift;
                boxes.Add((filter.name, box));
            }
            if (boxes.Count == 0)
                throw new InvalidDataException(drone.name + " has no meshes for a carried copy");
            return boxes;
        }
    }
}
