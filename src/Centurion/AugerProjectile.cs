using HarmonyLib;
using Mirage;
using NuclearOption.Networking;

namespace Centurion;

/// <summary>
/// The Auger racks drop the bundle's own copy of the stock bomb, Centurion_Auger_Projectile (CenturionAuthor.AuthorBombMount).
/// Its definition still names the stock bomb as the unit prefab, and the game registers only those with Mirage each time a
/// client starts (NetworkManagerNuclearOption.RegisterPrefabs). So a joined player's game had no prefab for the copy and
/// every Auger spawn failed there ("No prefab for -1541138668"): the bombs and their explosions never appeared.
/// </summary>
static class AugerProjectile
{
    /// <summary>Any Auger rack's WeaponMount.jsonKey: they all carry the same copy.</summary>
    const string RackKey = "baanish_centurion_auger_16";

    internal static readonly PatchTarget[] PatchTargets =
    {
        new("auger-spawn", typeof(NetworkManagerNuclearOption), "RegisterPrefabs", postfix: AccessTools.Method(typeof(AugerProjectile), nameof(AfterRegisterPrefabs))),
    };

    static void AfterRegisterPrefabs(NetworkManagerNuclearOption __instance)
    {
        if (!Encyclopedia.WeaponLookup.TryGetValue(RackKey, out WeaponMount rack))
        {
            CenturionPlugin.Log.Warning($"auger spawn: {RackKey} is not in the encyclopedia, so Augers will not appear for a joined player");
            return;
        }

        __instance.ClientObjectManager.RegisterPrefabs(new[] { rack.info.weaponPrefab.GetNetworkIdentity() }, skipExisting: true);
    }
}
