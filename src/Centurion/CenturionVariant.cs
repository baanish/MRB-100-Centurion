using System;
using System.Collections.Generic;
using NuclearOption.SavedMission;

namespace Centurion;

/// <summary>
/// What an aircraft flown by the Centurion's systems does differently from the Centurion. Another mod's plugin depends on
/// this one, registers its aircraft in Awake, and the wing, bays, radars and AI then treat it as a Centurion with these
/// numbers. With none registered every rule reads <see cref="Centurion"/>.
/// </summary>
public sealed class CenturionVariant
{
    internal static readonly CenturionVariant Centurion = new(CenturionPlugin.JsonKey) { ExtendedWingRaiseDeg = 2f };
    static readonly Dictionary<string, CenturionVariant> ByKey = new(StringComparer.Ordinal) { [Centurion.JsonKey] = Centurion };

    public CenturionVariant(string jsonKey) => JsonKey = jsonKey;

    /// <summary>AircraftDefinition.jsonKey; the aircraft's own racks start with it and an underscore.</summary>
    public string JsonKey { get; }

    /// <summary>Lifting and drag areas over the Centurion's.</summary>
    public float AreaScale { get; set; } = 1f;

    /// <summary>The extended wing tips' distance from the aircraft over the Centurion's.</summary>
    public float WingReachScale { get; set; } = 1f;

    /// <summary>
    /// How far the wing's lift turns nose-up on the body at full extension, in proportion to the extension, so the body flies
    /// flatter with the wing out. 0 unless an aircraft sets it: its own wing may already sit at the angle it needs.
    /// </summary>
    public float ExtendedWingRaiseDeg { get; set; }

    /// <summary>The extension an AI pilot lands with.</summary>
    public float LandingExtension { get; set; } = 1f;

    /// <summary>Weapon bays, on hardpoint sets 0 up. The front half can take what the Centurion's forward bay takes, the rest its aft bay's.</summary>
    public int BayCount { get; set; } = 2;

    /// <summary>A held trigger takes a second store from every bay in the same step while both lie on one rack layer.</summary>
    public bool ReleasesDoubleRows { get; set; }

    /// <summary>UnitDefinition.jsonKey of the hangars whose doors the extended span must keep out of.</summary>
    public string[] HangarKeys { get; set; } = { "hangar_med" };

    /// <summary>Corrects a loadout on every peer before its weapons spawn, in place of the Centurion's radome and pod rules.</summary>
    public Action<Aircraft, List<Loadout.Mount>>? FitLoadout { get; set; }

    /// <summary>Makes the aircraft's own lasers, in place of the tail C-RAM.</summary>
    public Func<Aircraft, ILaserDefence>? CreateLasers { get; set; }

    internal static IEnumerable<CenturionVariant> All => ByKey.Values;

    /// <summary>The aircraft other mods registered.</summary>
    internal static readonly List<CenturionVariant> Registered = new();

    /// <summary>Call from Awake: aircraft spawned before this are not covered.</summary>
    public static void Register(CenturionVariant variant)
    {
        ByKey.Add(variant.JsonKey, variant);
        Registered.Add(variant);
        CenturionPlugin.Log.Info($"variant: {variant.JsonKey} flies on the Centurion's systems");
    }

    internal static CenturionVariant? Of(AircraftDefinition? definition) =>
        definition != null && definition.jsonKey != null && ByKey.TryGetValue(definition.jsonKey, out CenturionVariant variant) ? variant : null;
}

/// <summary>
/// A variant's lasers. The Centurion holds their fire to <see cref="Allows"/>, keeps them out of the AI pilot's weapon
/// choice and gives them the C-RAM's missile cover and capacitor rules.
/// </summary>
public interface ILaserDefence
{
    /// <summary>Finds the fitted lasers, after every loadout spawn. Empty when none is fitted.</summary>
    IReadOnlyCollection<Laser> Bind();

    /// <summary>The station the lasers share; null when none is fitted.</summary>
    WeaponStation? Station { get; }

    /// <summary>Whether a laser can reach the missile. The Centurion has already checked the capacitor and the track.</summary>
    bool CanEngage(Missile missile);

    /// <summary>Whether this laser may emit now; asked at the trigger, at emission and as the beam draws.</summary>
    bool Allows(Laser laser);

    /// <summary>The pilot's trigger is down this frame, on any station.</summary>
    void Aim();

    /// <summary>One physics step, before the turrets and lasers run.</summary>
    /// <param name="triggerFrame">The last frame the pilot's trigger was down.</param>
    void Step(int triggerFrame);
}
