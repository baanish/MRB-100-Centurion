using System.Collections.Generic;
using System.IO;
using System.Linq;
using Blueprinter;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace Centurion.Editor
{
    // The wing jamming pods: one loadout choice that hangs an original jamming pod (art/blender/wing_pod.py) at each outer
    // strut's node under the outer wing, each with two stock JammingPod emitters. Each jams like the stock Radar Jamming Pod
    // but draws WingPodPowerKw. The loadout screen offers them only with the AWACS radome fitted (BayLoadoutRule). With no
    // export in art/export_wing_pod there is no mount, and set 4 stays empty.
    public static partial class CenturionAuthor
    {
        // The WeaponMount.jsonKey the loadout SyncVar carries: never changes after release.
        public const string WingPodKey = "baanish_centurion_wing_pods";
        private const int WingPodSet = 4;
        private const string WingPodRoot = "wing_pod";
        private const string WingPodFolder = ModFolder + "/WingPod";
        private const string WingPodPrefabPath = ModFolder + "/Centurion_WingPod.prefab";
        private const string WingPodPaintPath = SkinFolder + "/Centurion_wing_pod.mat";
        private static string WingPodExportFolder => Path.Combine(RepoRoot, "art", "export_wing_pod");
        // Per target. With the three radars (51 kW), one fits under the generators' 150 kW at full RPM, two do not.
        private const float WingPodPowerKw = 70f;
        // Per pod: bigger than the stock Radar Jamming Pod's 420 kg, 0.1 drag and 0.005 RCS, as its size is.
        private const float WingPodMass = 650f, WingPodDrag = 0.12f, WingPodRcs = 0.008f;
        // The stock pod's reach stretched 1.4x (owner, 2026-12-18): targets to 70 km, and the jam falloff reaches 0 at 112 km
        // instead of 80, the same curve shape, so at any range each pod jams as hard as the stock pod does at 1/1.4 of it.
        private const float WingPodReach = 1.4f;

        private static readonly (string Property, string File, bool SRgb, bool NormalMap)[] WingPodMaps =
        {
            ("_BaseColor", "wing_pod_b.png", true, false), ("_Metallic", "wing_pod_m.png", false, false), ("_Normal", "wing_pod_n.png", false, true),
            ("_AO", "wing_pod_ao.png", false, false), ("_Paint", "wing_pod_paint.png", false, false),
        };

        // The left wing's hardpoint in the aircraft's blockout frame, as wing_pod.py measured it on the airframe's export.
        private static Vector3? WingPodHardpoint()
        {
            if (!File.Exists(Path.Combine(WingPodExportFolder, "blockout.json")))
                return null;
            var props = Blockout.Load(WingPodExportFolder, WingPodRoot).Parts[WingPodRoot].Props;
            var v = ((IEnumerable<object>)props["hardpoint_unity"]).Select(System.Convert.ToSingle).ToArray();
            return new Vector3(v[0], v[1], v[2]);
        }

        private static Object AuthorWingPodMount()
        {
            if (!File.Exists(Path.Combine(WingPodExportFolder, "blockout.json")))
            {
                Debug.Log("[Centurion] Wing pods: no export in art/export_wing_pod, so set 4 carries none");
                return null;
            }
            var pod = Blockout.Load(WingPodExportFolder, WingPodRoot);
            BlueprinterAssets.EnsureFolder(WingPodFolder);
            var paint = new Material(Load<Shader>(Stock + "Shader/Shader Graphs_ColorableAttachment_PLACEHOLDER.shader")) { name = "Centurion_wing_pod" };
            foreach (var map in WingPodMaps)
                paint.SetTexture(map.Property, ImportExportTexture(pod, map.File, map.SRgb, map.NormalMap, WingPodExportFolder));
            paint.SetColor("_Color", Liveries[0].Paint[0]);
            paint.SetFloat("_Gloss", 0f);
            paint = SaveAsset(paint, WingPodPaintPath);
            var glass = new Material(Load<Material>(Stock + "Material/glass_int_PLACEHOLDER.mat")) { name = "Centurion_pod_glass" };
            glass.SetColor("_BaseColor", new Color(0.12f, 0.18f, 0.22f, 0.16f));
            glass.SetFloat("_Metallic", 0f);
            glass = SaveAsset(glass, SkinFolder + "/Centurion_pod_glass.mat");
            var slots = new Dictionary<string, Material> { { SkinSlot, paint }, { "pod_glass", glass } };
            var meshes = ImportBlockout(pod, slots, WingPodExportFolder, WingPodFolder)[WingPodRoot];

            var info = Object.Instantiate(Load<Object>(Stock + "MonoBehaviour/JammingPod1_PLACEHOLDER.asset"));
            info.name = "Centurion_WingPod_Info";
            var iso = new SerializedObject(info);
            Prop(iso, "weaponName").stringValue = "Wing Jamming Pods";
            Prop(iso, "shortName").stringValue = "JAM PODS";
            Prop(iso, "weaponIcon").objectReferenceValue = ImportSprite(ModFolder + "/Icons/centurion_wing_pod.png", mipmapped: true);
            Prop(iso, "targetRequirements.maxRange").floatValue *= WingPodReach;
            Prop(iso, "description").stringValue = "Jam up to four designated radars within 70 km, two per pod. Each target draws 70 kW. The pair adds 1,000 kJ of capacitor capacity. Requires the AWACS radome.";
            iso.ApplyModifiedPropertiesWithoutUndo();
            info = SaveAsset(info, ModFolder + "/Centurion_WingPod_Info.asset");

            var prefab = AuthorWingPodPrefab(pod, meshes, info);
            var mount = Object.Instantiate(Load<Object>(Stock + "MonoBehaviour/__dedupe/JammingPod1_PLACEHOLDER.asset"));
            mount.name = "Centurion_WingPod";
            var so = new SerializedObject(mount);
            Prop(so, "prefab").objectReferenceValue = prefab;
            Prop(so, "jsonKey").stringValue = WingPodKey;
            Prop(so, "info").objectReferenceValue = info;
            Prop(so, "mountName").stringValue = "Wing Jamming Pods";
            Prop(so, "ammo").intValue = 1;
            Num(so, "mass", WingPodMass);
            Num(so, "drag", WingPodDrag);
            Num(so, "emptyDrag", WingPodDrag);
            Num(so, "RCS", WingPodRcs);
            Num(so, "emptyRCS", WingPodRcs);
            Num(so, "emptyCost", 1.2);
            so.ApplyModifiedPropertiesWithoutUndo();
            Debug.Log("[Centurion] Wing pods: " + WingPodPrefabPath + " from " + pod.SourceBlend + ", " + WingPodPowerKw + " kW per target");
            return SaveAsset(mount, ModFolder + "/Centurion_WingPod.asset");
        }

        // As the stock pod's prefab: a root with ColorableMount, and under it "pod" with the mesh, a convex collider and
        // two JammingPods aimed independently from the export's emitter point at the nose.
        private static GameObject AuthorWingPodPrefab(Blockout export, PartMeshes meshes, Object info)
        {
            var root = new GameObject(Path.GetFileNameWithoutExtension(WingPodPrefabPath));
            try
            {
                var body = new GameObject("pod");
                body.transform.SetParent(root.transform, false);
                body.AddComponent<MeshFilter>().sharedMesh = meshes.Render;
                var renderer = body.AddComponent<MeshRenderer>();
                renderer.sharedMaterials = meshes.Materials;
                foreach (var piece in meshes.Colliders)
                {
                    var col = body.AddComponent<MeshCollider>();
                    col.sharedMesh = piece;
                    col.convex = true;
                }
                var emitter = new GameObject("transmitter").transform;
                emitter.SetParent(body.transform, false);
                emitter.localPosition = export.Local("wing_pod_emitter");

                var podType = GameType("JammingPod");
                var stockPod = Load<GameObject>(Stock + "GameObject/JammingPod1_PLACEHOLDER.prefab").transform.Find("pod");
                var jammer = body.AddComponent(podType);
                EditorUtility.CopySerialized(stockPod.GetComponent(podType), jammer);
                var pso = new SerializedObject(jammer);
                Prop(pso, "info").objectReferenceValue = info;
                Prop(pso, "attachedUnit").objectReferenceValue = null;
                Prop(pso, "directionTransform").objectReferenceValue = emitter;
                Prop(pso, "power").floatValue = WingPodPowerKw;
                var falloff = Prop(pso, "rangeFalloff");
                var keys = falloff.animationCurveValue.keys;
                for (var i = 0; i < keys.Length; i++)
                {
                    keys[i].time *= WingPodReach;
                    keys[i].inTangent /= WingPodReach;
                    keys[i].outTangent /= WingPodReach;
                }
                falloff.animationCurveValue = new AnimationCurve(keys) { preWrapMode = falloff.animationCurveValue.preWrapMode, postWrapMode = falloff.animationCurveValue.postWrapMode };
                pso.ApplyModifiedPropertiesWithoutUndo();

                var second = body.AddComponent(podType);
                EditorUtility.CopySerialized(jammer, second);
                var secondPod = new SerializedObject(second);
                Prop(secondPod, "priority").intValue++;
                Prop(secondPod, "directionTransform").objectReferenceValue = Object.Instantiate(emitter, body.transform, false);
                secondPod.ApplyModifiedPropertiesWithoutUndo();

                var colorable = new SerializedObject(root.AddComponent(GameType("ColorableMount")));
                var list = Prop(colorable, "colorableRenderers");
                list.arraySize = 1;
                list.GetArrayElementAtIndex(0).objectReferenceValue = renderer;
                Prop(colorable, "skinnableRenderers").arraySize = 0;
                colorable.ApplyModifiedPropertiesWithoutUndo();
                return SavePrefab(root, WingPodPrefabPath);
            }
            finally
            {
                Object.DestroyImmediate(root);
            }
        }
    }
}
