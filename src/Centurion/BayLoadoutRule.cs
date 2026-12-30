using System.Collections.Generic;
using HarmonyLib;
using NuclearOption.SavedMission;
using UnityEngine;

namespace Centurion;

static class BayLoadoutRule
{
    internal static readonly PatchTarget[] PatchTargets =
    {
        new("bay-loadout", typeof(WeaponManager), nameof(WeaponManager.SpawnWeapons),
            prefix: AccessTools.Method(typeof(BayLoadoutRule), nameof(BeforeSpawnWeapons)),
            postfix: AccessTools.Method(typeof(AwacsBeam), nameof(AwacsBeam.UpdatePreviewCover))),
        new("awacs-loadout", typeof(WeaponManager), nameof(WeaponManager.WeaponManager_OnLoadoutChanged),
            prefix: AccessTools.Method(typeof(BayLoadoutRule), nameof(SkipDuplicateRadomeLoadout))),
        new("bay-loadout", typeof(WeaponManager), nameof(WeaponManager.SelectAIAircraftWeapons),
            postfix: AccessTools.Method(typeof(BayLoadoutRule), nameof(AfterSelectAIAircraftWeapons))),
        new("wing-pod-loadout", typeof(HardpointSet), nameof(HardpointSet.BlockedByOtherHardpoint),
            postfix: AccessTools.Method(typeof(BayLoadoutRule), nameof(AfterBlockedByOtherHardpoint))),
        new("saved-loadout", typeof(SavedLoadout), nameof(SavedLoadout.CreateLoadout), new[] { typeof(GameObject) },
            postfix: AccessTools.Method(typeof(BayLoadoutRule), nameof(AfterCreateLoadout))),
    };

    /// <summary>The wing jamming pods' WeaponMount.jsonKey (CenturionAuthor.WingPodKey); never changes after release.</summary>
    internal const string WingPodKey = "baanish_centurion_wing_pods";
    internal const int WingPodSet = 4;

    internal static bool IsWingPod(JammingPod pod) => pod.info != null && pod.attachedUnit is Aircraft aircraft
        && CenturionSystems.IsCenturion(aircraft.definition) && aircraft.loadout != null && aircraft.loadout.mounts.Count > WingPodSet
        && aircraft.loadout.mounts[WingPodSet].WeaponMount?.info == pod.info;

    // The wing pods come only with the AWACS radome (owner, 2026-12-18). The loadout screen greys out a set this
    // answers true for and empties it (WeaponSelector.SetInteractable), and the server's loadout check refuses it
    // (WeaponChecker.MountAllowedConflict): the same call the game makes for a bay the beam's mast blocks.
    static void AfterBlockedByOtherHardpoint(HardpointSet __instance, Loadout loadout, ref bool __result)
    {
        if (!__result && OffersWingPods(__instance)) __result = !HasRadome(loadout.mounts);
    }

    // The wing pods added a fifth set in 0.4.0. A mission saved before that names four mounts, and the game replaces a
    // loadout whose count differs from the aircraft's with the default one (WeaponManager.InitializeWeaponManager).
    static void AfterCreateLoadout(GameObject prefab, Loadout __result)
    {
        if (__result.mounts.Count == WingPodSet && prefab.GetComponent<Aircraft>().definition.jsonKey == CenturionPlugin.JsonKey)
            __result.mounts.Add(Loadout.Mount.Empty);
    }

    static bool OffersWingPods(HardpointSet set)
    {
        foreach (WeaponMount mount in set.weaponOptions)
            if (mount != null && mount.jsonKey == WingPodKey) return true;
        return false;
    }

    static bool HasRadome(List<Loadout.Mount> mounts) => mounts.Count > 2 && mounts[2].WeaponMount?.jsonKey == AwacsBeam.AwacsKey;

    static bool SkipDuplicateRadomeLoadout(Aircraft ___aircraft, WeaponManager __instance)
    {
        if (!___aircraft.networked || ___aircraft.IsServer || !___aircraft.playerRef.Valid()) return true;
        var mounts = ___aircraft.loadout?.mounts;
        var sets = __instance.hardpointSets;
        if (mounts == null || mounts.Count != sets.Length || !HasRadome(mounts)) return true;
        for (int i = 0; i < mounts.Count; i++)
            if (mounts[i].MountType == MountType.Cargo || mounts[i].WeaponMount != sets[i].mount.WeaponMount) return true;
        return false;
    }

    static void DropPodsWithoutRadome(List<Loadout.Mount> mounts)
    {
        if (mounts.Count > WingPodSet && mounts[WingPodSet].WeaponMount?.jsonKey == WingPodKey && !HasRadome(mounts)) mounts[WingPodSet] = Loadout.Mount.Empty;
    }

    // Saved and network loadouts bypass the selector's preclusion checks; the beam owns the rear bay, and the wing pods
    // need the beam. A pack rack loads only
    // on the bay that offers it: a saved mission can name it on another, which SavedLoadout.GetWeaponMount then finds in
    // the encyclopedia (SavedLoadout.cs:37-41). Every peer runs this on the same loadout and options, so all agree.
    static void BeforeSpawnWeapons(Aircraft ___aircraft)
    {
        if (CenturionVariant.Of(___aircraft.definition) is not { } variant) return;
        var mounts = ___aircraft.loadout?.mounts;
        if (mounts == null) return;
        if (variant.FitLoadout != null) variant.FitLoadout(___aircraft, mounts);
        else
        {
            ___aircraft.weaponManager.HardpointsIndexes.Clear();
            if (HasRadome(mounts)) mounts[1] = Loadout.Mount.Empty;
            DropPodsWithoutRadome(mounts);
        }
        HardpointSet[] sets = ___aircraft.weaponManager.hardpointSets;
        for (int i = 0; i < mounts.Count && i < sets.Length; i++)
        {
            if (FitsOnlyWhereOffered(mounts[i].WeaponMount, variant) && !sets[i].weaponOptions.Contains(mounts[i].WeaponMount)) mounts[i] = Loadout.Mount.Empty;
        }
    }

    // A variant's bays take only what they offer, and its racks fit no other aircraft.
    static bool FitsOnlyWhereOffered(WeaponMount? mount, CenturionVariant variant)
    {
        if (mount == null) return false;
        if (variant != CenturionVariant.Centurion || PackBayMounts.IsPackRack(mount)) return true;
        foreach (CenturionVariant other in CenturionVariant.Registered)
            if (mount.jsonKey.StartsWith(other.JsonKey + "_", System.StringComparison.Ordinal)) return true;
        return false;
    }

    // The AI never carries a pack rack or a Q-4D. HQ deployment takes StandardLoadouts (FactionHQ.cs:950), which hold
    // none; a hangar spawn with no loadout picks each bay at random from every legal option (Hangar.cs:652,
    // WeaponManager.cs:86-110), so a pack rack or drone it drew leaves that bay empty. A drone would turn the bomber into a
    // stock drone carrier until both were gone (AIPilotCombatModes.cs:410). The server picks before the loadout is sent,
    // so clients get it so.
    static void AfterSelectAIAircraftWeapons(Aircraft ___aircraft, Loadout __result)
    {
        if (!CenturionSystems.IsCenturion(___aircraft.definition)) return;
        for (int i = 0; i < __result.mounts.Count; i++)
        {
            WeaponMount? mount = __result.mounts[i].WeaponMount;
            if (PackBayMounts.IsPackRack(mount) || (mount != null && mount.info != null && mount.info.mountedUnit)) __result.mounts[i] = Loadout.Mount.Empty;
        }
        DropPodsWithoutRadome(__result.mounts);
    }
}
