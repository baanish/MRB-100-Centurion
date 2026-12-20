using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace Centurion.Editor
{
    public static partial class CenturionAuthor
    {
        // The drawn flex (src/Centurion/WingBend.cs): the physics bends the wing only at stage 1's hinge, so each telescope
        // stage's mesh and LOD1 hull become skinned meshes on a row of bones, "<stage>_bone0" at its inboard end to
        // "_boneN" past its outboard one, every WingBoneStepM along its slide axis on the mesh's mid-chord line. WingBend sets
        // each bone on one smooth curve every frame. A vertex follows the two bones either side of it, weighted by distance,
        // which at the hinge's 10 deg stop keeps the drawn wing within about 1.5 cm of the curve. The bones carry no rotation
        // at rest, so each bind pose is a translation, and whatever else the stage shows (the nav light and its glow) rides
        // its nearest bone, so it stays on the drawn tip.
        private const float WingBoneStepM = 2f;
        // The skinned bounds reach this far above and below the mesh: past the most the bend moves it (4.2 m at the tip at the stop).
        private const float WingBendBoundsM = 5f;

        private static void SkinWingStages(Build b)
        {
            var unitPart = GameType("UnitPart");
            foreach (var spec in Parts.Where(p => b.Blockout.Slide(p.Name).HasValue))
            {
                var stage = b.Parts[spec.Name].transform;
                var axis = stage.InverseTransformDirection(b.Blockout.Slide(spec.Name).Value.Axis).normalized;
                var drawn = new[] { stage, stage.Find(spec.Name + "_lod1") }.Where(t => t != null).ToArray();
                if (drawn.Any(t => !t.TryGetComponent<MeshFilter>(out var f) || f.sharedMesh == null || !t.TryGetComponent<MeshRenderer>(out _)))
                    throw new InvalidDataException($"{spec.Name}: its mesh or LOD1 hull has no MeshFilter mesh and MeshRenderer to skin");
                var along = drawn.SelectMany(t => t.GetComponent<MeshFilter>().sharedMesh.vertices).Select(v => Vector3.Dot(v, axis)).ToArray();
                float min = along.Min(), max = along.Max();
                var centre = stage.GetComponent<MeshFilter>().sharedMesh.bounds.center;
                var line = centre - axis * Vector3.Dot(centre, axis);
                var count = Mathf.CeilToInt((max - min) / WingBoneStepM) + 1;
                var bones = new Transform[count];
                var bindposes = new Matrix4x4[count];
                for (var k = 0; k < count; k++)
                {
                    bones[k] = new GameObject(spec.Name + "_bone" + k) { layer = stage.gameObject.layer }.transform;
                    bones[k].SetParent(stage, false);
                    bones[k].localPosition = line + axis * (min + k * WingBoneStepM);
                    bindposes[k] = Matrix4x4.Translate(-bones[k].localPosition);
                }

                var riders = stage.Cast<Transform>().Where(c => !bones.Contains(c) && !drawn.Contains(c) && c.GetComponent(unitPart) == null
                    && (c.GetComponentInChildren<Renderer>(true) != null || c.GetComponentInChildren<Light>(true) != null)).ToArray();
                foreach (var rider in riders)
                {
                    var shown = rider.GetComponentsInChildren<Renderer>(true).Select(r => r.bounds.center).DefaultIfEmpty(rider.position).First();
                    var k = Mathf.Clamp(Mathf.RoundToInt((Vector3.Dot(stage.InverseTransformPoint(shown), axis) - min) / WingBoneStepM), 0, count - 1);
                    rider.SetParent(bones[k], true);
                }

                foreach (var t in drawn)
                {
                    var filter = t.GetComponent<MeshFilter>();
                    var flat = t.GetComponent<MeshRenderer>();
                    var mesh = Object.Instantiate(filter.sharedMesh);
                    mesh.name = filter.sharedMesh.name + "_skinned";
                    mesh.boneWeights = mesh.vertices.Select(v =>
                    {
                        var x = Mathf.Clamp((Vector3.Dot(v, axis) - min) / WingBoneStepM, 0f, count - 1.0001f);
                        var k = (int)x;
                        return new BoneWeight { boneIndex0 = k, weight0 = 1f - (x - k), boneIndex1 = k + 1, weight1 = x - k };
                    }).ToArray();
                    mesh.bindposes = bindposes;
                    var materials = flat.sharedMaterials;
                    var shadows = flat.shadowCastingMode;
                    var receive = flat.receiveShadows;
                    var hull = b.Lod1.Remove(flat);
                    // The part's damageMaterial.renderers lists the flat renderer; UnitPart.SetLivery throws on the slot it
                    // leaves empty, so the skinned renderer takes its place there.
                    var owner = new SerializedObject(t.GetComponentInParent(unitPart, true));
                    var listed = owner.FindProperty("damageMaterial").FindPropertyRelative("renderers");
                    var slots = Enumerable.Range(0, listed.arraySize).Where(i => listed.GetArrayElementAtIndex(i).objectReferenceValue == flat).ToArray();
                    Object.DestroyImmediate(flat);
                    Object.DestroyImmediate(filter);
                    var skin = t.gameObject.AddComponent<SkinnedMeshRenderer>();
                    skin.sharedMesh = SaveMesh(mesh);
                    skin.bones = bones;
                    skin.rootBone = stage;
                    skin.quality = SkinQuality.Bone2;
                    skin.updateWhenOffscreen = false;
                    var bounds = skin.sharedMesh.bounds;
                    bounds.Expand(new Vector3(0f, 2f * WingBendBoundsM, 0f));
                    skin.localBounds = bounds;
                    skin.sharedMaterials = materials;
                    skin.shadowCastingMode = shadows;
                    skin.receiveShadows = receive;
                    foreach (var i in slots)
                        listed.GetArrayElementAtIndex(i).objectReferenceValue = skin;
                    owner.ApplyModifiedPropertiesWithoutUndo();
                    if (hull)
                        b.Lod1.Add(skin);
                }

                b.Report.Add($"wing bend: {spec.Name} skinned ({drawn.Length} meshes) on {count} bones every {WingBoneStepM} m from {min:F2} to {max:F2} m along its slide; riders {string.Join(", ", riders.Select(r => r.name))}");
            }
        }
    }
}
