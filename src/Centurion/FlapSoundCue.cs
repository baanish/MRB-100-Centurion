namespace Centurion;

enum FlapCue { None, Start, Stop }

// Flap travel plays start, then loop, then stop. Travel must reach StartTravelDeg from where it began before it starts: a
// gear-up command stows the flaps for about 0.15 s (a quarter of a degree at 1.5 deg/s) and they return as the gear reads
// down again, which would otherwise play a start and a stop clunk mid-air. The travel is signed, so the return cancels. The stop
// clip plays at the travel's loudest volume, because the last moving frame is a partial step whose rate can be near 0.
// Losing the camera resets to default without a stop cue.
struct FlapSoundCue
{
    internal const float StartTravelDeg = 0.5f;
    float travelDeg;
    internal bool Playing { get; private set; }
    internal float Volume { get; private set; }

    internal FlapCue Step(float volume, float movedDeg)
    {
        if (volume <= 0f)
        {
            travelDeg = 0f;
            if (!Playing) return FlapCue.None;
            Playing = false;
            return FlapCue.Stop;
        }
        travelDeg += movedDeg;
        if (Playing)
        {
            if (volume > Volume) Volume = volume;
            return FlapCue.None;
        }
        if (System.Math.Abs(travelDeg) < StartTravelDeg) return FlapCue.None;
        Playing = true;
        Volume = volume;
        return FlapCue.Start;
    }
}
