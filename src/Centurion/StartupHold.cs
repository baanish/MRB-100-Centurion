using System.Threading;
using BepInEx.Bootstrap;
using Cysharp.Threading.Tasks;
using HarmonyLib;
using NuclearOption.SceneLoading;
using UnityEngine;
using static System.FormattableString;

namespace Centurion;

/// <summary>
/// Every automatic start waits on MainMenuResourceLoader.WaitForLoaded, State == Loaded: -autoHost, -autoConnect, a dedicated server's
/// mission and a Steam lobby join (CommandLineArgParser.cs:178-350, DedicatedServerManager.cs:106, SteamLobby.cs:494). The game
/// sets Loaded when its own loads finish (MainMenu.cs:198), and Blueprinter adds the Centurion to the encyclopedia from a frame
/// to several seconds later. So a host started that way spawned none of the mission's Centurions ("Unit Type
/// 'baanish_centurion' not found in Encyclopedia", runs 20261015-021324 and -022014) and a client started that way registered
/// no Centurion prefab with Mirage (NetworkManagerNuclearOption.RegisterPrefabs), so every Centurion spawn failed there ("No
/// prefab for 1E4D7863", runs 20261012-134304 and -134631). WaitForLoaded also waits until the Centurion is in
/// Encyclopedia.Lookup and Blueprinter's ops after it have had <see cref="SettleS"/>, and the pack racks are published
/// (<see cref="PackBayMounts.Done"/>) so a mission's saved pack rack resolves, for at most <see cref="MaxHoldS"/>, and
/// only while Blueprinter is loaded. A start from the menu does not wait on it.
/// The State property itself is left alone: MainMenu.Awake reads State != Loaded as the game's first load
/// (MainMenu.cs:93), and Blueprinter's additional-assets pass reloads the menu scene after its load, so a held State
/// re-ran FinishLoad there, threw "This SteamManager instance was already initialized" and left the menu on Loading.
/// </summary>
static class StartupHold
{

    const string BlueprinterGuid = "com.nikkorap.blueprinter";
    const float SettleS = 1f, MaxHoldS = 30f;

    internal static readonly PatchTarget[] PatchTargets =
    {
        new("startup-hold", typeof(MainMenuResourceLoader), nameof(MainMenuResourceLoader.WaitForLoaded), postfix: AccessTools.Method(typeof(StartupHold), nameof(AfterWaitForLoaded))),
    };

    static float heldSince = float.NaN, registeredAt = float.NaN;
    static bool released;

    static void AfterWaitForLoaded(ref UniTask __result, CancellationToken cancellation) => __result = HoldAfter(__result, cancellation);

    static async UniTask HoldAfter(UniTask loaded, CancellationToken cancellation)
    {
        await loaded;
        await UniTask.WaitUntil(() => released || !Holding(), PlayerLoopTiming.Update, cancellation);
    }

    static bool Holding()
    {
        if (!Chainloader.PluginInfos.ContainsKey(BlueprinterGuid))
        {
            released = true;
            return false;
        }

        float now = Time.realtimeSinceStartup;
        if (float.IsNaN(heldSince))
        {
            heldSince = now;
        }

        if (float.IsNaN(registeredAt) && Encyclopedia.Lookup != null && Encyclopedia.Lookup.ContainsKey(CenturionPlugin.JsonKey))
        {
            registeredAt = now;
        }

        bool settled = !float.IsNaN(registeredAt) && now - registeredAt >= SettleS && PackBayMounts.Done;
        if (!settled && now - heldSince < MaxHoldS)
        {
            return true;
        }

        released = true;
        CenturionPlugin.Log.Info(Invariant($"startup hold: released {now - heldSince:0.0} s after the game's menu loaded, {(settled ? "the Centurion registered" : $"no Centurion in the encyclopedia after {MaxHoldS} s")}"));
        return false;
    }
}
