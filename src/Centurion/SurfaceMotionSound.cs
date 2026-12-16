using System.Linq;
using UnityEngine;

namespace Centurion;

sealed class SurfaceMotionSound : MonoBehaviour
{
    // Keep idle landing near its selected level while the louder clip competes with full thrust.
    const float FlapIdleVolume = 0.45f;
    // PlayScheduled needs a start time still ahead of the mixer, or the loop lands early under the start clip's tail.
    const double FlapScheduleLeadS = 0.05;
    Aircraft aircraft = null!;
    AudioSource wingA = null!, wingB = null!, flap = null!, flapStart = null!, flapStop = null!;
    FlapSoundCue flapCue;
    Turbofan[] engines = null!;
    (ControlSurface surface, float angle)[] flaps = null!;
    float wingVolume;
    bool sampledFlaps, silent;

    internal static SurfaceMotionSound For(Aircraft aircraft) =>
        aircraft.TryGetComponent(out SurfaceMotionSound sound) ? sound : aircraft.gameObject.AddComponent<SurfaceMotionSound>();

    void Start()
    {
        aircraft = GetComponent<Aircraft>();
        engines = aircraft.engineStates.OfType<Turbofan>().ToArray();
        var sources = aircraft.partLookup.Where(p => p != null).SelectMany(p => p.GetComponentsInChildren<AudioSource>(true)).ToArray();
        wingA = sources.FirstOrDefault(s => s.name == "telescope_audio_a")!;
        wingB = sources.FirstOrDefault(s => s.name == "telescope_audio_b")!;
        flap = sources.FirstOrDefault(s => s.name == "flap_audio")!;
        flapStart = sources.FirstOrDefault(s => s.name == "flap_start_audio")!;
        flapStop = sources.FirstOrDefault(s => s.name == "flap_stop_audio")!;
        if (wingA == null || wingB == null || flap == null || flapStart == null || flapStop == null
            || wingA.clip == null || wingB.clip == null || flap.clip == null || flapStart.clip == null || flapStop.clip == null)
        {
            CenturionPlugin.Log.Error("Surface motion audio needs the authored telescope and flap sources with clips");
            enabled = false;
            return;
        }
        flaps = aircraft.partLookup.Where(p => p != null).Select(p => p.GetComponent<ControlSurface>())
            .Where(s => s != null && SurfaceRules.ReadFlapMotion(s, out _, out _)).Select(s => (s, 0f)).ToArray();
        foreach (var source in new[] { wingA, wingB, flap, flapStart, flapStop }) aircraft.RegisterDopplerSound(source);
    }

    bool Followed => aircraft != null && !aircraft.disabled && aircraft.isActiveAndEnabled && SceneSingleton<CameraStateManager>.i != null
        && SceneSingleton<CameraStateManager>.i.followingUnit == aircraft;

    // Only the followed aircraft is heard; every other Centurion's sources were stopped once, when it stopped being
    // followed (LateUpdate), and are left alone after that.
    internal void WingMotion(float rate, bool stop)
    {
        if (!enabled || wingA == null || wingB == null || !Followed) return;
        // Preserve the Alkyon's Clamp law, including its alternating full-motion gain and pitch.
        wingVolume = stop ? 0f : Mathf.Clamp(rate - wingVolume,
            wingVolume - 4f * Time.fixedDeltaTime, wingVolume + 4f * Time.fixedDeltaTime);
        float n = Mathf.InverseLerp(0.1f, 1f, wingVolume);
        Play(wingA, n * 0.85f, Mathf.Lerp(0.2f, 1f, n) * 0.75f);
        Play(wingB, n * 0.30f, Mathf.Lerp(0.2f, 1f, n) * 0.55f, 1.7f);
    }

    void FixedUpdate()
    {
        if (flap == null || flaps == null || !Followed) return;
        float rate = 0f, moved = 0f;
        for (int i = 0; i < flaps.Length; i++)
        {
            if (flaps[i].surface == null || !SurfaceRules.ReadFlapMotion(flaps[i].surface, out float angle, out float speed)) continue;
            float signed = angle - flaps[i].angle, delta = Mathf.Abs(signed), step = speed * Time.fixedDeltaTime;
            // Initialization and correction snaps are not servo travel. Each direction reaches full gain at its own rate.
            if (sampledFlaps && step > 0f && delta <= step * 1.1f)
            {
                rate = Mathf.Max(rate, Mathf.Clamp01(delta / step));
                if (delta > Mathf.Abs(moved)) moved = signed;
            }
            flaps[i].angle = angle;
        }
        sampledFlaps = true;
        float rpmRatio = 0f, idleRatio = 0f;
        foreach (Turbofan engine in engines)
            if (engine != null)
            {
                rpmRatio += engine.GetRPMRatio();
                idleRatio += engine.GetMinRPM() / engine.GetMaxRPM();
            }
        if (engines.Length > 0) { rpmRatio /= engines.Length; idleRatio /= engines.Length; }
        float volume = Mathf.Lerp(FlapIdleVolume, 1f, Mathf.InverseLerp(idleRatio, 1f, rpmRatio));
        PlayFlap(rate * volume, moved);
    }

    // The start clip's last sample runs into the loop's first, so the loop is scheduled to the sample after it.
    void PlayFlap(float volume, float movedDeg)
    {
        switch (flapCue.Step(volume, movedDeg))
        {
            case FlapCue.Start:
                flapStop.Stop();
                double at = AudioSettings.dspTime + FlapScheduleLeadS;
                flapStart.PlayScheduled(at);
                flap.PlayScheduled(at + (double)flapStart.clip.samples / flapStart.clip.frequency);
                CenturionPlugin.Log.StageLine("flap_sound", "start " + volume.ToString("0.00"));
                break;
            case FlapCue.Stop:
                flapStart.Stop();
                flap.Stop();
                flapStop.volume = flapCue.Volume;
                flapStop.Play();
                CenturionPlugin.Log.StageLine("flap_sound", "stop " + flapCue.Volume.ToString("0.00"));
                break;
        }
        if (flapCue.Playing) flapStart.volume = flap.volume = volume;
    }

    static void Play(AudioSource source, float volume, float pitch, float offset = 0f)
    {
        if (source == null) return;
        source.volume = volume;
        source.pitch = pitch;
        if (volume > 0f)
        {
            if (!source.isPlaying) { source.time = offset; source.Play(); }
        }
        else if (source.isPlaying) source.Stop();
    }

    void LateUpdate()
    {
        bool followed = Followed;
        if (!followed && !silent) OnDisable();
        silent = !followed;
    }

    void OnDisable()
    {
        silent = true;
        wingVolume = 0f;
        sampledFlaps = false;
        Play(wingA, 0f, 1f);
        Play(wingB, 0f, 1f);
        flapCue = default;
        foreach (var source in new[] { flap, flapStart, flapStop })
            if (source != null) source.Stop();
    }

    void OnDestroy()
    {
        if (aircraft == null) return;
        foreach (var source in new[] { wingA, wingB, flap, flapStart, flapStop })
            if (source != null) aircraft.DeregisterDopplerSound(source);
    }
}
