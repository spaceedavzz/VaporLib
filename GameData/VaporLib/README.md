# VaporLib

**VaporLib** is a small library for Kerbal Space Program 1.12.x that draws the vapour of propellant vents. It adds no parts: other mods use it.
Project StarCraft needs it for the vents on its ships and boosters.

- **On the ground:** a thin jet that billows into a white, lumpy cloud. It drifts with a light breeze, sinks, slides round the hull and spreads
  over the pad.
- **In flight:** the wind carries the cloud off, and it thins into streaks as you speed up.
- **In space:** a wide, soft haze lit by the sun, with flakes of ice.
- At night the vapour goes dark, because it does not glow.

It uses KSP's own particles. No other mod is required.

## Install

Copy the `VaporLib` folder into `GameData`.

## For modders

The module follows an engine module on the same part. While that engine runs, the vapour flows. An engine with almost no thrust makes a good vent.
You need ModuleManager for the `NEEDS` part.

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

## License

You may use VaporLib in your mods, under any license, and include an unmodified copy with credit to "VaporLib by KAESA". You may not publish
modified versions or repost it on its own. The full terms are in `LICENSE.txt`.

Made by KAESA with AI assistance (Claude).
