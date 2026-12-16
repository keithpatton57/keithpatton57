# Repeatable 16s Product-Only Sneaker Commercial Formula (Locked Reference Style)

**Do not revamp the locked style.**

Locked from the approved reference video (slot structure, pacing, cut count, camera speed, and calm premium feel). Change **only** these four things:

1. **Bright, rich, premium backgrounds — no black void.** Never pad with `color=black`. Isolated cutouts sit on a bright warm cream/sandstone studio gradient (`#f5efe8 → #eae2da → #dacec4`) with a soft floor shadow (unless top-down). Real-background listing photos use blurred, color-matched edge extensions.
2. **Shoe fills ~80–90% of the 9:16 frame width**, centered slightly lower (`y_center ~ 0.60–0.63`).
3. **Title at `y=265`** of `1280` (band `y=260–300`), cleanly above the shoe on every frame. Text is `[Brand Model] 2027` (never `"Commercial"`), dark obsidian `#141416` on bright studio backgrounds.
4. **Smooth, slow, continuous camera drift in every shot** — a gentle linear push-in, a slow orbit/slider, or subtle parallax. Never a hold, never a dead-still frame. Motion is just strong enough to pass TikTok's still-frame check (`freezedetect` + 0.5s window median diff `≥ 0.50/255`).

## Hard "do not" list
- No whip pans, no bounce, no camera shake, no rotation wobble, no speed ramps, no cheesy effects.
- No frozen holds and no reversed-still loops.
- No feet, no person, no hands, no sole bottoms, no boxes, no tags.
- Never speed up footage (`setpts` stays `1.0x`). Speed-ramped camera moves are also banned; zoom expressions stay linear.

## Locked format
- **16.00s total, 720x1280 (9:16), 30 fps, all clips at 1.0x speed.**
- **Voice:** `en-US-ChristopherNeural --rate=-8%`, no pitch shift (the smoother male voice from the reference video).
- **Music bed:** `assets/bed16.wav` (not included in this repo; or pass `--bed`): 123 BPM, drop at **4.13s**, accents at **5.11s, 6.55s, 8.03s, 9.70s**.
- **Caption & hashtags:** 2 full sentences + CTA to the orange cart, **NO `#aicast`**, and **exactly 5** of the best hashtags.
- **AI label:** Always turn on TikTok's "AI-generated content" toggle on upload.

---

## 1. Exact 8-Slot Shot List (reference cuts, 16.00s)

Use v4's actual cut points. Eight cuts, longer and calmer than a highlight reel.

| # | Slot | Time | Dur | Beat Anchor | Motion & Source |
|---|---|---|---|---|---|
| 1 | `hero` | `0.00 – 2.40s` | `2.40s` (72f) | Intro | Slow gentle `ffmpeg` push-in on the hero studio frame (`1.06 → 1.14`, linear) |
| 2 | `macro` | `2.40 – 4.10s` | `1.70s` (51f) | Pre-drop | Slow `ffmpeg` macro slider + gentle push on a detail photo |
| 3 | `drop` | `4.10 – 5.10s` | `1.00s` (30f) | **4.13s Drop** | Natural product-only drop on the beat, like v4: upright shoe, small dust puff, **no bounce**, then a settle. Keep a gentle camera drift through the tail so it never flattens. |
| 4 | `spin` | `5.10 – 6.60s` | `1.50s` (45f) | **5.11s Beat** | Smooth, slow turntable / shallow orbit (I2V if logo-safe, else a slow `ffmpeg` slider). No 360 whip. |
| 5 | `air` | `6.60 – 8.10s` | `1.50s` (45f) | **6.55s Beat** | Smooth, slow push-in on a detail (Air unit, medial side, or equivalent). |
| 6 | `heel` | `8.10 – 9.70s` | `1.60s` (48f) | Post-8.03 | Slow product-only push-in on the heel tabs (no feet). |
| 7 | `pair` | `9.70 – 12.60s` | `2.90s` (87f) | **9.70s Beat** | Slow pair drift: gentle push-in + subtle parallax on the pair studio frame. |
| 8 | `loop` | `12.60 – 16.00s` | `3.40s` (102f) | Outro → `0.00s` | Slow pull-back of the **hero** studio frame (`1.14 → 1.06`) with a short YUV tail blend so the last frame matches `hero[0]`. |

---

## 2. Camera defaults (`build.py`)
- Photo moves: linear zoom of about **8–10%** over the slot (`1.06 → 1.14` push-in, `1.14 → 1.06` pull-back). Slow sliders travel about **30–50%** of the available pan, not a full whip.
- I2V trims (24 → 30 fps): add a linear **~8%** camera push so converted frames are never duplicates. Footage itself stays `1.0x`.
- No `rotate`, no handheld float, no default light sweep.
- `GenerateVideo` I2V, when used, must be **low and smooth** (slow orbit, gentle push, natural drop). Reject any warp, bounce, flip, or ghost, up to 3 tries, then fall back to the gentle `ffmpeg` drift.

---

## 3. Automated Motion & Format QC (`build.py`)
`build.py` runs `qc_video()` on every final MP4 and **FAILS the build** if:
1. **`ffmpeg freezedetect=n=-50dB:d=0.45`** detects any static/near-static segment `≥ 0.45s`.
2. **Sliding `0.5s` (15-frame) window pixel-diff check** finds any window with median consecutive-frame grayscale diff `< 0.50 / 255`.
3. **Loop seam check** shows `frame[-1]` vs `frame[0]` mean diff `> 2.0 / 255`.
4. **Format check** deviates from `720x1280`, `30.0 fps`, `16.00s` (`1.0x`).

Plus manual checks on every build: every `0.1s` frame for zero morphing, zero feet/hands/boxes/sole-bottoms, and title cleanly at `y=265` above the shoe; Whisper (`small.en`) on the extracted 16 kHz WAV for clean narration.
