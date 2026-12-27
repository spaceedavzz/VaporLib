# VaporLib

Realistic vapour for propellant vents: clouds on the pad, streaks in flight, haze and ice in space. A small library for other mods.

![Vapour from the vents of a StarCraft on the pad](images/vapour_pad.jpg)

VaporLib adds no parts and does nothing on its own: install it together with a mod that uses it. [Project StarCraft](https://github.com/spaceedavzz/Project-StarCraft) will use it from version 2.0.0.1 for the vents on its ships and boosters.

## What it looks like

- **On the ground:** a thin jet that billows into a white cloud, drifts with a light breeze, sinks and spreads over the pad
- **In flight:** the wind carries the cloud away, and it thins into streaks as you speed up
- **In space:** a wide, soft haze with tiny flakes of ice
- The vapour takes its light from the sun, so it does not glow at night

![The whole ship with its vents open](images/vapour_ship.jpg)

## Requirements

KSP 1.12.x. No other mods: VaporLib uses KSP's own particles.

## Installation

1. Download the zip from the [Releases](../../releases) page.
2. Copy its `GameData` folder into your KSP folder.

## For modders

The module follows an engine module on the same part. While that engine runs, the vapour flows. An engine with almost no thrust makes a good vent. You need ModuleManager for the `NEEDS` part.

```
MODULE:NEEDS[VaporLib]
{
	name = ModuleVaporVent
	engineID = Vents	// the ModuleEngines / ModuleEnginesFX to follow
}
```

| Setting | Default | What it does |
|---|---|---|
| `engineID` | `Vents` | the engine module that acts as the valve |
| `transformName` | empty | the outlets, blowing along +Z; empty = that engine's thrust transforms |
| `size` | 1 | longer and thicker clouds |
| `strength` | 1 | how thick the vapour looks |
| `hullRadius` | 0 | radius of the hull in metres; the vapour slides round it instead of through it. 0 = off |

Put the module after your other modules, so that saved ships keep their settings.

## Building

- **Plugin:** run `build.bat` in `GameData/VaporLib/Source/Plugin`, with the `VaporLib` folder inside your KSP's `GameData`. It uses the C# compiler that comes with Windows.
- **Textures:** `streaks.py` and `vapour_puffs.py` in `GameData/VaporLib/Source/tools` draw them (Python with numpy and Pillow).
- **Release zip:** `python release/make_release_zip.py`

## Problems?

Open an [issue](../../issues) with a screenshot and your `KSP.log`.

## License

You may use VaporLib in your mods, under any license, and include an unmodified copy with credit to "VaporLib by KAESA". You may not publish modified versions or repost it on its own. Full terms in [LICENSE.txt](LICENSE.txt).

Made by KAESA with AI assistance (Claude).
