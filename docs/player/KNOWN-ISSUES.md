# Known issues

Version 0.5.0 is an early pre-release for Nuclear Option 0.35.4 (requires BepInEx 5 and Blueprinter 2.2.1 or later). Its [release notes](https://github.com/baanish/MRB-100-Centurion/releases) list what was tested. AI attack and AWACS sorties, mission resupply and bay cook-off are not yet tested on this game version. On game 0.34.6, stay on version 0.2.1. For controls and normal flight, see the [pilot's guide](FLYING.md). For recent changes, see the [changelog](../../CHANGELOG.md).

## Damage and combat

- **Battle damage art is not final.** Damage openings, internal structure and broken-up sections are still work in progress.
- **Missile and cannon durability is still being tuned.** A single Scythe or Scimitar hit does not yet reliably destroy the Centurion, and cannon fire takes a sustained burst.
- **Bay cook-offs do not always award a kill.** A cook-off breaks the aircraft apart, but the game does not consistently credit it as a kill.

## Multiplayer

- **Everyone needs the same setup.** Every player in a lobby needs the same Centurion version, Blueprinter enabled, and the same weapon packs (Aryx Weaponry Pack, Meridian Works or the Baanish Armory) as the host.
- **Match `Cram.CoverEscorts` across the lobby.** Keep this setting the same on every player so escort missile defence stays in sync.
- **Dedicated server manual laser aim.** Select a target before firing the laser manually on a dedicated server. Free aim with no target selected may not match where the server applies damage.

## Flight and AI

- **Avoid 4x time acceleration while manoeuvring.** High time compression can cause load spikes that tear off the outer wing stages. Use normal speed for takeoff, turns and landing.
- **Pausing during a large glide bomb drop.** Pausing the game while a large load of glide bombs is falling did next to no damage in three test runs, but it's safer not to.
- **Glide bombs beside you after a drop.** If glide bombs are still beside you after a drop, roll or pull up to clear them, as in the stock jets.
- **Glide bombs released after the target is destroyed.** Let go of the trigger once your target is destroyed. Glide bombs released just after that can fly along under the aircraft and explode beside it.
- **AI bombers in heavy SAM environments.** In end-game Escalation, AI bombers can still be shot down by long-range SAM sites before reaching release. An AI bomber climbing out from Vigil Cay can also head toward its target before reaching strike altitude, exposing it to threats near the base.
- **AI landings at North Boscali Airbase.** An AI Centurion turning onto final approach there can fly into the ridge east of the field.

## Report a problem

Open a [GitHub issue](https://github.com/baanish/MRB-100-Centurion/issues/new?template=bug_report.md) and include:

- Your Nuclear Option version, Centurion version, Blueprinter version and any other enabled mods.
- Whether you were in single-player, hosting, joining as a client or on a dedicated server.
- Map, base, loadout and the steps that caused the problem.
- What happened versus what you expected, with screenshots or video if helpful.
- `BepInEx/LogOutput.log` from that session (check it for personal details before attaching).
