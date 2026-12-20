using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace Centurion.Editor
{
    public static partial class CenturionAuthor
    {
        private const string EngineAudioFolder = ModFolder + "/Audio";

        // The engine's own spool source takes its clip from exteriorSpoolSound or interiorSpoolSound as the camera enters or leaves
        // the cockpit (Turbofan.cs:427-458), so both carry the fan loop, as does its intake source. The spool layer fades out
        // toward full RPM (Turbofan.Animate), so the steady high-bypass sound is the aircraft's directional layers
        // (Aircraft.UpdateAudio): outside, the turbine air layer swells with RPM and pitches 0.4 to 1.08 over the thrust range,
        // and the intake layers fill the forward arc, all on the fan air loop (fan whine and buzz-saw); the exhaust layers fill
        // the aft arc with the soft core roar. In the cockpit only the turbine air layer plays (Aircraft.SetCockpitSounds),
        // on the cockpit loop (the cabin bed with the fan filtered under it), so the flight deck hears one engine bed swell with RPM.
        private static readonly string[] ExhaustAudioFields = { "exhaustAirMaxAudio", "exhaustAirMinAudio", "exhaustAirDistantAudio" };
        private static readonly string[] IntakeAudioFields = { "intakeAirAudio", "intakeAirDistantAudio" };
        private const float TurbineAirBasePitch = 0.4f;
        private const float TurbineAirPitchRange = 0.68f;
        // The spool layer peaks near idle (Turbofan.Animate); at the template's 0.7 two fan loops drowned the idle-to-full swell.
        private const float SpoolVolume = 0.25f;

        private static void SwapEngineAudio(Build b)
        {
            var fanLoop = Load<AudioClip>(EngineAudioFolder + "/centurion_fan_loop.wav");
            foreach (var engine in b.Root.GetComponentsInChildren(GameType("Turbofan"), true))
            {
                EngineAudioSource(engine, "turbineSpoolAudio").clip = fanLoop;
                EngineAudioSource(engine, "turbineIntakeAudio").clip = fanLoop;
                Set(engine, "exteriorSpoolSound", fanLoop);
                Set(engine, "interiorSpoolSound", fanLoop);
                Set(engine, "turbineAudioVolume", SpoolVolume);
            }
            var fanAir = Load<AudioClip>(EngineAudioFolder + "/centurion_fan_air_loop.wav");
            EngineAudioSource(b.Aircraft, "turbineAirAudio").clip = fanAir;
            Set(b.Aircraft, "turbineAirExteriorSound", fanAir);
            Set(b.Aircraft, "turbineAirInteriorSound", Load<AudioClip>(EngineAudioFolder + "/centurion_cockpit_loop.wav"));
            Set(b.Aircraft, "turbineAirBasePitch", TurbineAirBasePitch);
            Set(b.Aircraft, "turbineAirPitchRange", TurbineAirPitchRange);
            foreach (var field in IntakeAudioFields)
                EngineAudioSource(b.Aircraft, field).clip = fanAir;
            foreach (var field in ExhaustAudioFields)
                EngineAudioSource(b.Aircraft, field).clip = Load<AudioClip>(EngineAudioFolder + "/centurion_thrust_loop.wav");
        }

        private static AudioSource EngineAudioSource(Component driver, string field)
        {
            var source = Prop(new SerializedObject(driver), field).objectReferenceValue as AudioSource;
            if (source == null) throw new InvalidDataException(driver.name + "." + field + " has no AudioSource");
            return source;
        }

        private static void CheckEngineAudio(Build b)
        {
            var engines = b.Root.GetComponentsInChildren(GameType("Turbofan"), true);
            if (engines.Length != 2) throw new InvalidDataException("Engine audio requires two Turbofan drivers");
            var fanLoop = Load<AudioClip>(EngineAudioFolder + "/centurion_fan_loop.wav");
            foreach (var engine in engines)
            {
                CheckEngineClip(EngineAudioSource(engine, "turbineSpoolAudio"), "centurion_fan_loop");
                CheckEngineClip(EngineAudioSource(engine, "turbineIntakeAudio"), "centurion_fan_loop");
                var so = new SerializedObject(engine);
                if (Prop(so, "exteriorSpoolSound").objectReferenceValue != fanLoop || Prop(so, "interiorSpoolSound").objectReferenceValue != fanLoop
                    || Prop(so, "turbineAudioVolume").floatValue != SpoolVolume)
                    throw new InvalidDataException(engine.name + " must spool on the mod-owned fan loop inside and outside at the spool volume");
            }
            CheckEngineClip(EngineAudioSource(b.Aircraft, "turbineAirAudio"), "centurion_fan_air_loop");
            var air = new SerializedObject(b.Aircraft);
            if (Prop(air, "turbineAirExteriorSound").objectReferenceValue != Load<AudioClip>(EngineAudioFolder + "/centurion_fan_air_loop.wav")
                || Prop(air, "turbineAirInteriorSound").objectReferenceValue != Load<AudioClip>(EngineAudioFolder + "/centurion_cockpit_loop.wav")
                || Prop(air, "turbineAirBasePitch").floatValue != TurbineAirBasePitch || Prop(air, "turbineAirPitchRange").floatValue != TurbineAirPitchRange)
                throw new InvalidDataException("The turbine air layer must play the mod-owned fan air loop outside and the cockpit loop inside at its pitch range");
            foreach (var field in IntakeAudioFields)
                CheckEngineClip(EngineAudioSource(b.Aircraft, field), "centurion_fan_air_loop");
            foreach (var field in ExhaustAudioFields)
                CheckEngineClip(EngineAudioSource(b.Aircraft, field), "centurion_thrust_loop");
            b.Report.Add("Engine audio: 4 centurion_fan_loop, 3 centurion_fan_air_loop, 3 centurion_thrust_loop, cockpit turbine air on centurion_cockpit_loop");
        }

        private static void CheckEngineClip(AudioSource source, string name)
        {
            var expected = Load<AudioClip>(EngineAudioFolder + "/" + name + ".wav");
            if (source == null || source.clip != expected || !source.loop || expected.channels != 1)
                throw new InvalidDataException("Engine audio must use the mono mod-owned loop " + name + ", never the stock clip");
            if (source.outputAudioMixerGroup == null)
                throw new InvalidDataException(source.name + " must stay routed to the game's effects mixer group");
        }

        // The detailed fan turns at run time: FanSpin (src/Centurion) turns fan_K_mesh about its local Z at engine K's
        // RPM, since the stock Turbofan turns nothing (the Alkyon's engine1 is the Turbofan, a capsule and an audio
        // source, no rotor) and the bundle binds no DLL type (docs/M3-DESIGN.md). The fan keeps the blockout's pivot
        // and rotation, so the build fails if the art moves either: a pivot off the nacelle's axis or a spin axis off
        // local Z would make the turning fan wobble in its case.
        private static void AddFan(Build b, int k, Transform nacelle)
        {
            var name = "fan_" + k;
            AddVisual(b, name, nacelle);
            var fan = b.Visuals[name];
            var axis = (List<object>)b.Blockout.Parts[name].Props["spin_axis_unity"];
            var spin = new Vector3(Convert.ToSingle(axis[0]), Convert.ToSingle(axis[1]), Convert.ToSingle(axis[2]));
            // On the engine's axis, which runs through the nacelle shape's centre (BuildEngines), not the part's origin.
            var offAxis = Vector3.Cross(fan.position - FindDeep(b.Root.transform, "engine" + k).position, fan.forward).magnitude;
            if (Mathf.Abs(Mathf.Abs(spin.z) - 1f) > 1e-4f || offAxis > 1e-3f)
                throw new InvalidDataException($"{name} must spin about its local Z on the nacelle's axis (FanSpin): spin axis {spin}, pivot {offAxis:F4} m off the axis.");
        }
    }
}
