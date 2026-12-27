// VaporLib - ModuleVaporVent (2026-12-26), a mod by KAESA
// Cold propellant leaving a vent. In air it is a white, lumpy cloud: thin at the outlet, slowed down at once, then carried off by the wind of the
// flight or by a light breeze, sinking a little, sliding round the hull and spreading on the ground until it has dissolved. In space nothing holds
// it together: a wide, soft haze in the sunlight, with flakes of ice flying out of it.
// Drawn with KSP's own particles, it needs no other mod. It follows an engine module of its part (engineID): open valve = running engine. The
// pictures are FX/vapour_puffs.dds and FX/streaks.dds (drawn by Source/tools).
using System;
using System.Collections.Generic;
using UnityEngine;

namespace VaporLib
{
    public class ModuleVaporVent : PartModule
    {
        /// <summary>the valve: the engine module of the part with this engineID</summary>
        [KSPField] public string engineID = "Vents";
        /// <summary>the outlets, blowing along their +Z (empty = the thrust transforms of that engine)</summary>
        [KSPField] public string transformName = "";
        /// <summary>longer and thicker clouds by this much</summary>
        [KSPField] public float size = 1f;
        /// <summary>how thick the vapour looks (1 = normal, 0 = none)</summary>
        [KSPField] public float strength = 1f;
        /// <summary>the hull is a cylinder round the part's axis with this radius (m); the vapour slides round it. 0 = no hull</summary>
        [KSPField] public float hullRadius = 0f;

        private const int CLOUD = 0, STREAK = 1, HAZE = 2, ICE = 3;   // the lumpy cloud, the thin jet at the outlet (and all of it in fast air), and in space the haze and the ice
        private static readonly float[] Birth = { .15f, .30f, .08f, 1f }, Grow = { .50f, .60f, .75f, 1f };
        private static readonly int[] Most = { 340, 200, 170, 200 };   // particles in the air at the same time, all vents of the part together
        private const float SLOWED = .33f, FASTEST = 45f;             // the air stops the jet within this many seconds; the wind of the flight counts up to this many m/s

        private class Vent { public Transform outlet; public float phase; public float[] due = new float[4]; }
        private ModuleEngines valve;
        private List<Vent> vents;
        private AttachNode below;
        private Transform frame;
        private readonly ParticleSystem[] gas = new ParticleSystem[4];
        private float flow, light = 1f, ground = 1e6f, nextLook, idle;
        private static ParticleSystem.Particle[] buffer;
        private static readonly Material[] paint = new Material[4];
        private static bool missing;

        public void LateUpdate()
        {
            if (!HighLogic.LoadedSceneIsFlight || vessel == null || missing) return;
            float dt = Time.deltaTime; if (dt <= 0f) return;                                   // the game is paused
            if (vents == null && !FindVents()) return;
            bool rails = vessel.packed || (TimeWarp.WarpMode == TimeWarp.Modes.HIGH && TimeWarp.CurrentRate > 1f), open = valve != null && !rails && valve.EngineIgnited && !valve.flameout && valve.finalThrust > 0f;
            flow = Mathf.MoveTowards(flow, open ? Mathf.Clamp01(valve.currentThrottle) : 0f, dt / (open ? .5f : 1.1f));
            if (flow <= .01f && idle > 2f) return;
            if (frame == null) { if (flow <= .01f) return; if (!MakePaint()) return; frame = new GameObject("VaporLib").transform; frame.SetParent(part.transform, false); }
            frame.rotation = Quaternion.identity;                                              // the cloud does not turn with the hull
            if (rails) { for (int k = 0; k < 4; k++) if (gas[k] != null) gas[k].Clear(); }
            Vector3 up = (part.transform.position - vessel.mainBody.position).normalized, run = vessel.srf_velocity; float v = run.magnitude, air = Mathf.Pow(Mathf.Clamp01((float)(vessel.staticPressurekPa / 101.325)), .4f);
            if (Time.time >= nextLook) Look(up);
            if (flow > .01f) for (int i = 0; i < vents.Count; i++) Blow(vents[i], air, v, dt);
            Drift(up, v > .01f ? run * (-FASTEST * (1f - Mathf.Exp(-v / FASTEST)) / v) : Vector3.zero, air, dt);
        }

        private bool FindVents()
        {
            foreach (ModuleEngines e in part.FindModulesImplementing<ModuleEngines>()) if (e.engineID == engineID) valve = e;
            if (valve != null && (valve.thrustTransforms == null || valve.thrustTransforms.Count == 0)) return false;         // not started yet
            vents = new List<Vent>(); if (valve != null) foreach (Transform t in transformName != "" ? new List<Transform>(part.FindModelTransforms(transformName)) : valve.thrustTransforms) vents.Add(new Vent { outlet = t, phase = 17.3f * vents.Count + part.craftID % 97 });
            below = part.FindAttachNode("bottom"); return true;
        }

        /// <summary>now and then: how much daylight there is, and how far down the ground is</summary>
        private void Look(Vector3 up)
        {
            nextLook = Time.time + .4f; Vector3 here = part.transform.position; light = Sunlight(vessel.mainBody, here); ground = 1e6f; RaycastHit hit;
            if (vessel.altitude > 0.0 && vessel.altitude - Math.Max(0.0, vessel.terrainAltitude) > 300.0) return;
            if (Physics.Raycast(here, -up, out hit, 200f, 1 << 15)) ground = hit.distance;
            if (vessel.mainBody.ocean) ground = Mathf.Min(ground, Mathf.Max(0f, (float)FlightGlobals.getAltitudeAtPos(here, vessel.mainBody)));
        }

        private void Blow(Vent o, float air, float v, float dt)
        {
            if (o.outlet == null || !o.outlet.gameObject.activeInHierarchy) return;
            float t = Time.time + o.phase, puff = flow * (.55f + .60f * Mathf.PerlinNoise(t * .35f, o.phase)), thin = 1f - Mathf.Clamp01(air * 2.2f), fast = Mathf.InverseLerp(35f, 160f, v) * (1f - thin);
            Vector3 from = o.outlet.position - frame.position, ahead = o.outlet.forward, side = Vector3.Cross(ahead, Mathf.Abs(ahead.y) < .9f ? Vector3.up : Vector3.right).normalized, over = Vector3.Cross(ahead, side);
            Vector2 lean = new Vector2(Mathf.PerlinNoise(t * .9f, 3.1f) - .5f, Mathf.PerlinNoise(7.7f, t * .9f) - .5f) * 26f;      // the jet wavers slowly: that bends the cloud
            float life = Mathf.Clamp(9f / (v + 3.2f), .40f, 2.8f), day = Mathf.Lerp(.35f, 1f, light);
            for (int k = 0; k < 4; k++)
            {
                float share = k == CLOUD ? (1f - thin) * (1f - .8f * fast) : k == STREAK ? 1f - thin : thin; if (share < .02f) continue;
                float lasts = k == CLOUD ? life : k == STREAK ? Mathf.Lerp(.32f, .42f, fast) : k == HAZE ? 1.7f : 3.2f;
                float count = Mathf.Min(k == CLOUD ? 34f : k == STREAK ? Mathf.Lerp(6f, 16f, fast) : k == HAZE ? 30f : 20f, Most[k] / (float)vents.Count);
                o.due[k] += count / lasts * share * (.45f + .55f * puff) * dt; if (o.due[k] < 1f) continue;
                if (gas[k] == null) gas[k] = MakeGas(k);
                float speed = (k == CLOUD ? 6.5f : k == STREAK ? Mathf.Lerp(8f, 18f, thin) : k == HAZE ? 11f : 10f) * (.6f + .4f * puff) * Mathf.Sqrt(size), spread = k == CLOUD ? 6f : k == STREAK ? Mathf.Lerp(3f, 10f, thin) : k == HAZE ? 24f : 30f;
                float end = (k == CLOUD ? 2.15f * Mathf.Pow(life / 2.8f, .22f) : k == STREAK ? Mathf.Lerp(.55f, 1.1f, Mathf.Max(fast, thin)) : k == HAZE ? 11f : .06f) * size * (.7f + .3f * puff);
                float thick = (k == CLOUD ? .84f : k == STREAK ? Mathf.Lerp(.80f, .45f, Mathf.Max(fast, thin)) : k == HAZE ? .15f : 1f) * strength * (k < HAZE ? Mathf.Lerp(.75f, 1f, puff) * Mathf.Lerp(.7f, 1f, light) : light);
                while (o.due[k] >= 1f)
                {
                    o.due[k] -= 1f; float ago = UnityEngine.Random.value * dt; Vector2 a = (lean * (k < HAZE ? 1f : .4f) + new Vector2(Bell(), Bell()) * spread) * Mathf.Deg2Rad;
                    ParticleSystem.EmitParams e = new ParticleSystem.EmitParams(); e.velocity = (ahead + side * Mathf.Tan(a.x) + over * Mathf.Tan(a.y)).normalized * (speed * UnityEngine.Random.Range(.7f, 1.25f));
                    e.startLifetime = lasts * UnityEngine.Random.Range(.65f, 1.25f); e.startSize = end * (k == ICE ? UnityEngine.Random.Range(.5f, 1.5f) : UnityEngine.Random.Range(.75f, 1.25f));
                    e.position = from + e.velocity * ago + (side * Bell() + over * Bell()) * .04f; if (k == STREAK) e.position += ahead * (e.startSize * .35f);
                    float tone = k < HAZE ? Mathf.Lerp(.25f, .97f, light) * UnityEngine.Random.Range(.95f, 1.03f) : 1f; byte grey = (byte)(255f * Mathf.Min(1f, tone));
                    e.startColor = new Color32(k == HAZE ? (byte)(grey * .82f) : grey, k == HAZE ? (byte)(grey * .92f) : grey, grey, (byte)(255f * Mathf.Clamp01(thick * (k == ICE ? UnityEngine.Random.Range(.3f, 1.1f) : UnityEngine.Random.Range(.88f, 1.1f)))));
                    if (k == CLOUD) { e.rotation = UnityEngine.Random.Range(-22f, 22f); e.angularVelocity = UnityEngine.Random.Range(-9f, 9f); }                                    // nearly upright: the pictures are lit from above
                    gas[k].Emit(e, 1);
                }
            }
        }

        /// <summary>moves every particle: the air takes it along, in space it flies on; it goes round the hull and does not sink into the ground</summary>
        private void Drift(Vector3 up, Vector3 wind, float air, float dt)
        {
            int alive = 0; float t = Time.time, still = Mathf.Clamp01(air * 3f), take = 1f - Mathf.Exp(-dt * air / SLOWED); Vector3 axis = part.transform.up, foot = below != null && below.attachedPart == null ? axis * below.position.y : axis * -1e6f;
            Vector3 breeze = ((Vector3)vessel.east * -(1.1f + .5f * Mathf.PerlinNoise(t * .13f, 1.7f)) + (Vector3)vessel.north * (1.6f * Mathf.PerlinNoise(t * .10f, 9.2f) - .5f)) * air, sink = up * (-.75f * air), fall = (Vector3)(vessel.graviticAcceleration - vessel.acceleration) * ((1f - still) * dt); float bottom = Vector3.Dot(foot, axis);
            for (int k = 0; k < 4; k++)
            {
                if (gas[k] == null) continue; int n = gas[k].particleCount; if (n == 0) continue;
                if (buffer.Length < n) buffer = new ParticleSystem.Particle[n + 100]; n = gas[k].GetParticles(buffer); alive += n;
                for (int i = 0; i < n; i++)
                {
                    uint s = buffer[i].randomSeed; Vector3 p = buffer[i].position, v = buffer[i].velocity, own = new Vector3((s & 255) / 127.5f - 1f, (s >> 8 & 255) / 127.5f - 1f, (s >> 16 & 255) / 127.5f - 1f) * (.45f * air); float big = k < HAZE ? buffer[i].startSize * .30f : 0f;
                    v += (wind + breeze + sink + own - v) * take + fall;
                    float high = Vector3.Dot(p, axis);
                    if (hullRadius > 0f && high > bottom && k < HAZE)
                    {
                        Vector3 away = p - axis * high; float d = away.magnitude, near = hullRadius + big * Mathf.Clamp01(1.2f - buffer[i].remainingLifetime / buffer[i].startLifetime);
                        if (d < near && d > .1f) { away /= d; float into = Vector3.Dot(v, away); if (into < 0f) v -= away * into; p += away * ((near - d) * Mathf.Min(1f, 5f * dt)); buffer[i].position = p; }
                    }
                    float over = Vector3.Dot(p, up) + ground - big; if (over < 0f) { float down = Vector3.Dot(v, up); if (down < 0f) v -= up * down; p -= up * (over * Mathf.Min(1f, 6f * dt)); buffer[i].position = p; }
                    buffer[i].velocity = v;
                }
                gas[k].SetParticles(buffer, n);
            }
            idle = flow > .01f || alive > 0 ? 0f : idle + dt;
            for (int k = 0; k < 4; k++) if (gas[k] != null && gas[k].isPlaying != idle <= 2f) { if (idle > 2f) gas[k].Stop(); else gas[k].Play(); }
        }

        /// <summary>a number around 0, mostly within -1..1</summary>
        private static float Bell() { return (UnityEngine.Random.value + UnityEngine.Random.value + UnityEngine.Random.value - 1.5f) * 2f; }

        private static bool MakePaint()
        {
            if (paint[0] != null && paint[1] != null && paint[2] != null && paint[3] != null) return true;
            Shader s = Shader.Find("KSP/Particles/Alpha Blended"); Texture2D a = GameDatabase.Instance.GetTexture("VaporLib/FX/vapour_puffs", false), b = GameDatabase.Instance.GetTexture("VaporLib/FX/streaks", false);
            if (s == null || a == null || b == null) { missing = true; Debug.LogWarning("[VaporLib] the vents blow without a cloud: " + (s == null ? "no particle shader" : "VaporLib/FX/vapour_puffs or streaks is missing")); return false; }
            Texture2D dot = new Texture2D(64, 64, TextureFormat.RGBA32, true); dot.wrapMode = TextureWrapMode.Clamp; Color32[] c = new Color32[4096];
            for (int i = 0; i < 4096; i++) { float x = (i % 64 - 31.5f) / 32f, y = (i / 64 - 31.5f) / 32f, r = Mathf.Clamp01(1f - Mathf.Sqrt(x * x + y * y)); c[i] = new Color32(255, 255, 255, (byte)(255f * r * r * (3f - 2f * r))); }
            dot.SetPixels32(c); dot.Apply(true, true);
            for (int k = 0; k < 4; k++) { paint[k] = new Material(s); paint[k].mainTexture = k == CLOUD ? a : k == STREAK ? b : dot; if (paint[k].HasProperty("_InvFade")) paint[k].SetFloat("_InvFade", k == HAZE ? .5f : 2.5f); }
            buffer = new ParticleSystem.Particle[400]; return true;
        }

        private ParticleSystem MakeGas(int k)
        {
            GameObject o = new GameObject(k == CLOUD ? "cloud" : k == STREAK ? "streaks" : k == HAZE ? "haze" : "ice"); o.layer = 1; o.transform.SetParent(frame, false); ParticleSystem g = o.AddComponent<ParticleSystem>(); g.Stop();
            ParticleSystem.MainModule m = g.main; m.playOnAwake = false; m.loop = true; m.simulationSpace = ParticleSystemSimulationSpace.Local; m.scalingMode = ParticleSystemScalingMode.Local; m.maxParticles = 2 * Most[k]; m.startSpeed = 0f; m.cullingMode = ParticleSystemCullingMode.AlwaysSimulate;
            ParticleSystem.EmissionModule q = g.emission; q.enabled = false; ParticleSystem.ShapeModule h = g.shape; h.enabled = false;
            AnimationCurve c = new AnimationCurve(); for (int i = 0; i <= 7; i++) { float u = i * i / 49f; c.AddKey(u, Birth[k] + (1f - Birth[k]) * Mathf.Pow(u, Grow[k])); }
            ParticleSystem.SizeOverLifetimeModule z = g.sizeOverLifetime; z.enabled = true; z.size = new ParticleSystem.MinMaxCurve(1f, c);
            float[] at = { 0f, .04f, .20f, .40f, .60f, .76f, .90f, 1f }, see = k == CLOUD ? new float[] { 0f, 1f, 1f, .95f, .72f, .42f, .13f, 0f } : k == STREAK ? new float[] { .7f, 1f, 1f, .85f, .60f, .35f, .10f, 0f } : k == HAZE ? new float[] { .3f, 1f, .60f, .34f, .18f, .08f, .02f, 0f } : new float[] { 0f, 1f, .8f, 1f, .6f, .8f, .4f, 0f };
            GradientAlphaKey[] ak = new GradientAlphaKey[8]; for (int i = 0; i < 8; i++) ak[i] = new GradientAlphaKey(see[i], at[i]);
            Gradient f = new Gradient(); f.SetKeys(new GradientColorKey[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) }, ak); ParticleSystem.ColorOverLifetimeModule l = g.colorOverLifetime; l.enabled = true; l.color = new ParticleSystem.MinMaxGradient(f);
            ParticleSystemRenderer r = o.GetComponent<ParticleSystemRenderer>(); r.sharedMaterial = paint[k]; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; r.receiveShadows = false; r.lightProbeUsage = UnityEngine.Rendering.LightProbeUsage.Off; r.reflectionProbeUsage = UnityEngine.Rendering.ReflectionProbeUsage.Off; r.maxParticleSize = 1.5f; r.sortMode = ParticleSystemSortMode.YoungestInFront;
            if (k <= STREAK) { ParticleSystem.TextureSheetAnimationModule t = g.textureSheetAnimation; t.enabled = true; t.numTilesX = k == CLOUD ? 16 : 8; t.numTilesY = 4; t.animation = ParticleSystemAnimationType.SingleRow; t.rowMode = ParticleSystemAnimationRowMode.Random; t.frameOverTime = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0f, 0f, 1f, 1f)); t.cycleCount = 1; }
            if (k == CLOUD) r.flip = new Vector3(.5f, 0f, 0f); if (k == ICE) r.minParticleSize = .0011f;
            if (k == STREAK) { r.renderMode = ParticleSystemRenderMode.Stretch; r.lengthScale = 1.5f; r.velocityScale = .055f; r.cameraVelocityScale = 0f; } else r.renderMode = ParticleSystemRenderMode.Billboard;
            g.Play(); return g;
        }

        /// <summary>0 = the sun is 3 degrees under the edge of the body as seen from there, 1 = 3 degrees over it</summary>
        public static float Sunlight(CelestialBody body, Vector3d at)
        {
            CelestialBody sun = Planetarium.fetch != null ? Planetarium.fetch.Sun : null;
            if (body == null || sun == null || body == sun) return 1f;
            Vector3d up = at - body.position; double r = up.magnitude; if (r < 1.0) return 1f;
            double height = Math.Asin(Math.Max(-1.0, Math.Min(1.0, Vector3d.Dot(up / r, (sun.position - at).normalized))));
            double edge = Math.Acos(Math.Min(1.0, body.Radius / r));           // how far the edge lies under the level, from up there
            return Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(-3f, 3f, (float)((height + edge) * 57.29577951)));
        }
    }
}
