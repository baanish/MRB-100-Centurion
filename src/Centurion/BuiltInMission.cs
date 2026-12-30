using System.Collections.Generic;
using System.IO;
using System.Linq;
using BepInEx.Configuration;
using HarmonyLib;
using NuclearOption.SavedMission;

namespace Centurion;

/// <summary>
/// Lists the mission in <c>src/Centurion/Missions</c> on the game's Missions tab, beside its own. The build embeds the file.
/// A player's own mission folder of the same name wins: the game then lists only theirs, so their edits stay in use and the
/// name never appears twice.
/// </summary>
static class BuiltInMission
{
    /// <summary>The embedded resource, the name in the list and the name of its setting.</summary>
    internal const string Name = "MRB-100 Centurion - Overwhelming Force";

    internal static PatchTarget[] PatchTargets => new PatchTarget[]
    {
        new("built-in-mission", typeof(MissionGroup.ResourceGroup), nameof(MissionGroup.TryGetJson),
            prefix: AccessTools.Method(typeof(BuiltInMission), nameof(BeforeTryGetJson))),
        new("built-in-mission", typeof(MissionGroup.ResourceGroup), nameof(MissionGroup.GetMissions),
            postfix: AccessTools.Method(typeof(BuiltInMission), nameof(AddToMissions))),
        new("built-in-mission", typeof(RecentGroup), nameof(MissionGroup.GetMissions),
            postfix: AccessTools.Method(typeof(BuiltInMission), nameof(HideFromRecent))),
    };

    static ConfigEntry<bool> enabled = null!;

    static bool Listed => enabled.Value && !File.Exists(MissionGroup.UserGroup.GetJsonPath(Name));

    internal static void Install(ConfigFile config) => enabled = config.Bind("Missions", Name, true,
        "Show this mission under Missions in the game's mission list. Takes effect the next time the list opens");

    static bool IsOurs(MissionKey key) => key.Key == Name && key.Group == MissionGroup.BuiltIn;

    // Answers while the mission is hidden too: restarting a mission reads its file again (MissionManager.cs:434).
    static bool BeforeTryGetJson(MissionKey key, ref string json, ref bool __result)
    {
        if (!IsOurs(key)) return true;
        using var reader = new StreamReader(typeof(BuiltInMission).Assembly.GetManifestResourceStream(Name)!);
        json = reader.ReadToEnd();
        __result = true;
        return false;
    }

    static void AddToMissions(MissionGroup.ResourceGroup __instance, ref IEnumerable<MissionKey> __result)
    {
        if (__instance == MissionGroup.BuiltIn && Listed) __result = __result.Append(new MissionKey(Name, __instance));
    }

    static void HideFromRecent(ref IEnumerable<MissionKey> __result)
    {
        if (!Listed) __result = __result.Where(key => !IsOurs(key));
    }
}
