using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Video;

namespace Centurion.Editor
{
    // Nuclear Option 0.35 boots the tac screen (BootHandler) when the jet starts on the ground in cockpit view: the title
    // and the text below type out over bootSequenceTime, durations being weights, while the clip plays once stretched to
    // bootVideoTime, then the displays pulse on. The Centurion boots with its own text and its own wireframe clip
    // (art/textures/boot_video.py), both in the bundle, and keeps the stock boot sounds. The game tints the clip green and
    // rewrites every "OK" in the text as its green OK. The text starts with blank lines so it types under the clip's
    // drawing, which keeps the screen's upper half. The bays read a plain OK: the game's {hardpoint_status} read NOK on
    // an armed Centurion in game (0.35), its bays loaded.
    public static partial class CenturionAuthor
    {
        private const string BootSequencePath = ModFolder + "/Centurion_BootSequence.asset";
        private const string BootVideoPath = ModFolder + "/Boot/Centurion_BootVideo.webm";
        private const float BootSequenceSeconds = 7f, BootVideoSeconds = 5f;
        private const string BootTitle = "CENTURION/OS 1.0 // <b>{platform_name}</b>";
        private static readonly (bool LineByLine, float Weight, string Text)[] BootSteps =
        {
            (false, 1f, "\n\n\n\n\n\n\n\n\n\n\n> Flight deck power up, crew of 2\n{new_line}"),
            (true, 3f, "SPAN DRIVE  OK     BAYS F/A   OK\nENG 1/2     OK     NOSE RADAR {radar_status}\nLASER       OK     ECM        {jammer_status}"),
            (false, 1f, "{new_line}\n{hud_start}> {faction} // {map_name} // HUD up"),
        };

        private static void BuildBoot(Build b, GameObject screen)
        {
            var sequence = ScriptableObject.CreateInstance(GameType("BootSequence"));
            sequence.name = Path.GetFileNameWithoutExtension(BootSequencePath);
            var so = new SerializedObject(sequence);
            Prop(so, "bootTitleText").stringValue = BootTitle;
            var steps = Prop(so, "sequence");
            steps.arraySize = BootSteps.Length;
            for (var i = 0; i < BootSteps.Length; i++)
            {
                var step = steps.GetArrayElementAtIndex(i);
                step.FindPropertyRelative("type").intValue = BootSteps[i].LineByLine ? 1 : 0;
                step.FindPropertyRelative("duration").floatValue = BootSteps[i].Weight;
                step.FindPropertyRelative("text").stringValue = BootSteps[i].Text;
            }
            Prop(so, "bootSequenceAudio").objectReferenceValue = Load<AudioClip>(Stock + "AudioClip/boot_start_PLACEHOLDER.ogg");
            Prop(so, "bootEndAudio").objectReferenceValue = Load<AudioClip>(Stock + "AudioClip/beep_positive_echo_PLACEHOLDER.ogg");
            so.ApplyModifiedPropertiesWithoutUndo();

            var handler = screen.GetComponentsInChildren(GameType("BootHandler"), true).Single();
            var saved = SaveAsset(sequence, BootSequencePath);
            Set(handler, "bootSequence", saved);
            Set(handler, "bootSequenceTime", BootSequenceSeconds);
            Set(handler, "bootVideoTime", BootVideoSeconds);
            Set(screen.GetComponentsInChildren<VideoPlayer>(true).Single(), "m_VideoClip", ImportBootVideo());
            b.Report.Add($"boot: {saved.name}, {BootSteps.Length} steps over {BootSequenceSeconds} s, {Path.GetFileName(BootVideoPath)} over {BootVideoSeconds} s");
        }

        // Kept as the VP8 WebM boot_video.py writes: transcoding would make it H.264, which the Linux player can't decode.
        private static VideoClip ImportBootVideo()
        {
            if (!(AssetImporter.GetAtPath(BootVideoPath) is VideoClipImporter importer))
            {
                AssetDatabase.ImportAsset(BootVideoPath, ImportAssetOptions.ForceSynchronousImport);
                importer = AssetImporter.GetAtPath(BootVideoPath) as VideoClipImporter
                    ?? throw new FileNotFoundException("Run art/textures/boot_video.py --clip first.", BootVideoPath);
            }
            var settings = importer.defaultTargetSettings;
            if (settings.enableTranscoding)
            {
                settings.enableTranscoding = false;
                importer.defaultTargetSettings = settings;
                importer.SaveAndReimport();
            }
            return Load<VideoClip>(BootVideoPath);
        }
    }
}
