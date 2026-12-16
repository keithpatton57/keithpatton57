#!/usr/bin/env python3
"""
Repeatable 16s Product-Only Sneaker Commercial Builder (locked reference style).

Do not revamp the locked style.

Usage:
  python3 build.py --photos /path/to/photos --model "Nike Air Force 1 Vamps" \
    [--clips /path/to/ai_clips] [--out out.mp4] [--slot-photos hero=...,macro=...] \
    [--cushion "Plush Air cushion comfort in every stride."]

Locked style, based on the approved reference video, plus only these 4 changes:
- Bright warm studio / color-matched backgrounds (NO flat black void).
- Shoe fills ~80-90% of frame width, centered slightly lower; title at y=265.
- Smooth, slow, continuous camera drift in every shot (gentle push-in, slow orbit,
  or subtle parallax). Never a hold or a dead-still frame.
- The freeze QC gate must pass.

No whip pans, no bounce, no shake, no rotation wobble, no speed ramps, no cheesy effects.
Drop stays on the 4.13s beat but is natural, like v4. Voice is en-US-ChristopherNeural.
8 v4 slots, 16.00s, 720x1280, 30 fps, all clips 1.0x. No frozen holds, no reversed-still loops.
"""
import argparse, asyncio, glob, math, os, re, subprocess, tempfile
import cv2
import edge_tts
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BED = os.path.join(HERE, "assets", "bed16.wav")
FONT = "/usr/share/fonts/truetype/sand-box/google/Poppins/Poppins-Medium.ttf"
FALLBACK_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# Locked 8-slot structure, synced to bed16.wav (drop @ 4.13s; accents @ 5.11s, 6.55s, 9.70s).
# Actual v4 cut points: 0.00, 2.40, 4.10, 5.10, 6.60, 8.10, 9.70, 12.60, 16.00.
SLOTS = [
    ("hero",  2.40, 0.00, "zoom_in"),      # 0.00 - 2.40s (72f)  slow hero push-in
    ("macro", 1.70, 0.00, "detail_zoom"),  # 2.40 - 4.10s (51f)  slow macro slider
    ("drop",  1.00, 0.00, "zoom_in"),      # 4.10 - 5.10s (30f)  natural drop on 4.13s beat
    ("spin",  1.50, 0.20, "pan_right"),    # 5.10 - 6.60s (45f)  smooth slow turntable (5.11s)
    ("air",   1.50, 0.20, "zoom_in"),      # 6.60 - 8.10s (45f)  smooth detail push-in (6.55s)
    ("heel",  1.60, 0.20, "zoom_in"),      # 8.10 - 9.70s (48f)  slow heel push-in
    ("pair",  2.90, 0.00, "parallax_in"),  # 9.70 - 12.60s (87f) slow pair drift (9.70s)
    ("loop",  3.40, 0.00, "zoom_out"),     # 12.60 - 16.00s (102f) slow hero pull-back to hero[0]
]


def run(cmd):
    subprocess.run(cmd, check=True)


def ffprobe_info(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate:format=duration",
        "-of", "csv=p=0", path
    ]).decode().strip().splitlines()
    parts = [p for line in out for p in line.split(",") if p]
    w, h = int(parts[0]), int(parts[1])
    num, den = parts[2].split("/")
    fps = float(num) / float(den)
    dur = float(parts[-1])
    return w, h, fps, dur


def ffprobe_dur(path):
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]
    ).decode().strip()
    return float(out)


def pick_photos(photo_dir):
    exts = ("*.jpg", "*.jpeg", "*.png", "*.webp")
    files = []
    for e in exts:
        files.extend(glob.glob(os.path.join(photo_dir, e)))
    files = sorted(
        f for f in files
        if os.path.getsize(f) > 15000 and not os.path.basename(f).startswith("sheet")
    )
    if not files:
        raise SystemExit(f"No usable photos found in {photo_dir}")
    return files


def _warm_studio_bg(w=1080, h=1920):
    y = np.linspace(0.0, 1.0, h)[:, None]
    x = np.linspace(-1.0, 1.0, w)[None, :]
    top_c = np.array([245.0, 239.0, 232.0])
    mid_c = np.array([234.0, 226.0, 218.0])
    bot_c = np.array([218.0, 206.0, 196.0])
    bg = np.where(
        y[..., None] < 0.65,
        top_c * (1.0 - y[..., None] / 0.65) + mid_c * (y[..., None] / 0.65),
        mid_c * (1.0 - (y[..., None] - 0.65) / 0.35) + bot_c * ((y[..., None] - 0.65) / 0.35),
    )
    vignette = 1.0 - 0.05 * (x**2)
    return np.clip(bg * vignette[..., None], 0, 255).astype(np.uint8)


def _is_white_bg(bgr):
    h, w = bgr.shape[:2]
    corners = np.array([bgr[5, 5], bgr[5, w-6], bgr[h-6, 5], bgr[h-6, w-6]])
    return float(corners.mean()) >= 238.0


def prep_studio_frame(src_path, out_png, target_w_frac=0.86, y_center_frac=0.61):
    """Ensure every still photo becomes a bright 1080x1920 studio frame (80-90% shoe width, zero black void)."""
    bgr = cv2.imread(src_path, cv2.IMREAD_COLOR)
    if bgr is None:
        raise SystemExit(f"Could not read image: {src_path}")
    ih, iw = bgr.shape[:2]
    if abs((ih / iw) - (16.0 / 9.0)) < 0.08 and not _is_white_bg(bgr):
        # Already 9:16 bright/studio frame; resize cleanly to 1080x1920 if needed
        if (iw, ih) != (1080, 1920):
            bgr = cv2.resize(bgr, (1080, 1920), interpolation=cv2.INTER_LANCZOS4)
        cv2.imwrite(out_png, bgr)
        return out_png

    W, H = 1080, 1920
    if _is_white_bg(bgr):
        mask = np.zeros((ih + 2, iw + 2), np.uint8)
        work = bgr.copy()
        for seed in [(2, 2), (iw - 3, 2), (2, ih - 3), (iw - 3, ih - 3)]:
            cv2.floodFill(work, mask, seed, (0, 0, 0), loDiff=(14, 14, 14), upDiff=(14, 14, 14),
                          flags=cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8))
        bg_mask = mask[1:-1, 1:-1] > 0
        fg_mask = (~bg_mask).astype(np.uint8) * 255
        ys, xs = np.where(fg_mask > 0)
        x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
        crop_bgr = bgr[y0:y1, x0:x1]
        crop_alpha = cv2.GaussianBlur(fg_mask[y0:y1, x0:x1].astype(np.float32) / 255.0, (3, 3), 0.7)
        cw, ch = x1 - x0, y1 - y0
        nw = int(W * target_w_frac)
        nh = max(1, int(ch * nw / cw))
        if nh > int(H * 0.62):
            nh = int(H * 0.62)
            nw = int(cw * nh / ch)
        shoe_rs = cv2.resize(crop_bgr, (nw, nh), interpolation=cv2.INTER_LANCZOS4)
        alpha_rs = cv2.resize(crop_alpha, (nw, nh), interpolation=cv2.INTER_LINEAR)[..., None]
        bg = _warm_studio_bg(W, H).astype(np.float32)
        px = (W - nw) // 2
        py = max(380, min(H - nh - 80, int(H * y_center_frac - nh / 2)))
        # Soft ground shadow unless tall top-down pair
        if nh < nw * 0.85:
            X, Y = np.meshgrid(np.arange(W), np.arange(H))
            sy = min(H - 50, py + nh - 12)
            shadow = np.exp(-((X - W * 0.5) ** 2 / (2 * (nw * 0.44) ** 2) + (Y - sy) ** 2 / (2 * 26.0 ** 2)))
            bg *= (1.0 - 0.22 * shadow[..., None])
        rgb_bg = cv2.cvtColor(bg.astype(np.uint8), cv2.COLOR_BGR2RGB).astype(np.float32)
        rgb_shoe = cv2.cvtColor(shoe_rs, cv2.COLOR_BGR2RGB).astype(np.float32)
        rgb_bg[py:py+nh, px:px+nw] = rgb_shoe * alpha_rs + rgb_bg[py:py+nh, px:px+nw] * (1.0 - alpha_rs)
        out_bgr = cv2.cvtColor(np.clip(rgb_bg, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
        cv2.imwrite(out_png, out_bgr)
        return out_png

    # Non-white real background photo: color-matched blurred edge extension + 86% width framing
    top_strip = bgr[:max(20, int(ih * 0.14)), :]
    bot_strip = bgr[min(ih - 20, int(ih * 0.86)):, :]
    top_ext = cv2.GaussianBlur(cv2.resize(top_strip, (W, int(H * 0.48))), (151, 151), 0)
    bot_ext = cv2.GaussianBlur(cv2.resize(bot_strip, (W, H - int(H * 0.48))), (151, 151), 0)
    canvas = np.vstack([top_ext, bot_ext]).astype(np.float32)
    nw = int(W * max(0.88, target_w_frac))
    nh = int(ih * nw / iw)
    mid = cv2.resize(bgr, (nw, nh), interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
    px = (W - nw) // 2
    py = max(360, min(H - nh - 60, int(H * y_center_frac - nh / 2)))
    feath = np.ones((nh, nw, 1), np.float32)
    f = min(72, nh // 6)
    ramp = np.linspace(0.0, 1.0, f)[:, None, None]
    feath[:f] *= ramp
    feath[-f:] *= ramp[::-1]
    if px > 0:
        fx = min(40, px)
        xr = np.linspace(0.0, 1.0, fx)[None, :, None]
        feath[:, :fx] *= xr
        feath[:, -fx:] *= xr[:, ::-1]
    canvas[py:py+nh, px:px+nw] = mid * feath + canvas[py:py+nh, px:px+nw] * (1.0 - feath)
    cv2.imwrite(out_png, np.clip(canvas, 0, 255).astype(np.uint8))
    return out_png


def make_photo_clip(photo, out_mp4, dur, mode, light_sweep=False):
    """
    Gentle, linear, continuous 1.0x camera drift on 2x supersampled 1440x2560 frames -> 720x1280.
    Locked reference feel: slow push-in, slow slider, or subtle parallax. No rotation, no handheld
    shake, no whip pans, no speed ramps, no cheesy effects. Motion is just strong enough that
    no >=0.5s window is ever near-static.
    """
    frames = max(1, round(dur * 30))
    # ~8-10% linear zoom over the shot, starting slightly overscanned so edges stay clean.
    if mode == "zoom_in":
        zp = f"zoompan=z='1.06+0.08*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1440x2560:fps=30"
    elif mode == "zoom_out":
        zp = f"zoompan=z='1.14-0.08*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1440x2560:fps=30"
    elif mode == "detail_zoom":
        zp = f"zoompan=z='1.10+0.10*on/{frames}':x='(iw-iw/zoom)*(0.35+0.30*on/{frames})':y='ih*0.56-(ih/zoom/2)':d={frames}:s=1440x2560:fps=30"
    elif mode in ("pan_right", "orbit_right"):
        zp = f"zoompan=z='1.10+0.06*on/{frames}':x='(iw-iw/zoom)*(0.25+0.50*on/{frames})':y='ih/2-(ih/zoom/2)':d={frames}:s=1440x2560:fps=30"
    elif mode in ("pan_left", "orbit_left"):
        zp = f"zoompan=z='1.10+0.06*on/{frames}':x='(iw-iw/zoom)*(0.75-0.50*on/{frames})':y='ih/2-(ih/zoom/2)':d={frames}:s=1440x2560:fps=30"
    elif mode == "parallax_in":
        zp = f"zoompan=z='1.06+0.12*on/{frames}':x='(iw-iw/zoom)*(0.30+0.40*on/{frames})':y='ih/2-(ih/zoom/2)':d={frames}:s=1440x2560:fps=30"
    elif mode == "tilt_push":
        zp = f"zoompan=z='1.06+0.10*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih*0.54-(ih/zoom/2)-(ih*0.04*on/{frames})':d={frames}:s=1440x2560:fps=30"
    else:
        zp = f"zoompan=z='1.06+0.08*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1440x2560:fps=30"

    vf_parts = [
        "scale=1440:2560:force_original_aspect_ratio=decrease",
        "pad=1440:2560:(ow-iw)/2:(oh-ih)/2:color=#eae2da",
        zp,
        "scale=720:1280:flags=lanczos",
        "setsar=1",
        "format=yuv420p",
    ]
    # light_sweep is off in the locked formula; kept only as an explicit opt-in.
    if light_sweep:
        sweep_expr = (
            "1.0 + 0.08*exp(-pow((X - (W*(0.20 + 0.60*T/{d})))/(W*0.30), 2))"
            "*exp(-pow((Y - H*0.62)/(H*0.28), 2))"
        ).format(d=max(0.5, dur))
        vf_parts.insert(-2,
            f"geq=r='clip(r(X,Y)*({sweep_expr}),0,255)':"
            f"g='clip(g(X,Y)*({sweep_expr}),0,255)':"
            f"b='clip(b(X,Y)*({sweep_expr}),0,255)'"
        )
    vf = ",".join(vf_parts)

    run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-loop", "1", "-i", photo,
        "-vf", vf, "-t", f"{dur:.3f}",
        "-c:v", "libx264", "-crf", "16", "-preset", "fast", out_mp4
    ])


def trim_clip(src, out_mp4, start, dur, extra_motion=True, light_sweep=False, y_shift=0):
    """
    Trim src at exact 1.0x speed to exact target 30fps frame count, and apply continuous
    per-frame micro-push-in + traveling light sheen so 24fps->30fps conversion NEVER
    leaves duplicate frames or flat windows.
    """
    src_dur = ffprobe_dur(src)
    if start + dur > src_dur - 0.02:
        start = max(0.0, src_dur - dur)
    nframes = max(1, round(dur * 30))
    vf_parts = [
        "framerate=fps=30",
        "scale=720:1280:force_original_aspect_ratio=decrease",
        "pad=720:1280:(ow-iw)/2:(oh-ih)/2:color=#eae2da",
    ]
    if y_shift > 0:
        vf_parts.append(
            f"split[ys_a][ys_b];"
            f"[ys_a]crop=720:8:0:0,scale=720:{y_shift}[ys_top];"
            f"[ys_b]crop=720:{1280-y_shift}:0:0[ys_bot];"
            f"[ys_top][ys_bot]vstack"
        )
    if extra_motion:
        # Gentle linear ~10% camera push-in (zoompan; crop w/h is frozen at frame 0 in this ffmpeg).
        # Footage stays 1.0x. Keeps 24->30 conversion and drop tails from flattening.
        zf = f"1.04+0.10*on/{max(1, nframes-1)}"
        vf_parts.append(
            f"scale=1440:2560:flags=lanczos,"
            f"zoompan=z='{zf}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=720x1280:fps=30"
        )
    if light_sweep:
        sweep_expr = (
            "1.0 + 0.16*exp(-pow((X - (W*(0.08 + 0.84*T/{d})))/(W*0.24), 2))"
            "*exp(-pow((Y - H*0.60)/(H*0.24), 2))"
        ).format(d=max(0.5, dur))
        vf_parts.append(
            f"geq=r='clip(r(X,Y)*({sweep_expr}),0,255)':"
            f"g='clip(g(X,Y)*({sweep_expr}),0,255)':"
            f"b='clip(b(X,Y)*({sweep_expr}),0,255)'"
        )
    vf_parts.extend(["setsar=1", "format=yuv420p"])
    run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-ss", f"{start:.3f}", "-i", src,
        "-vf", ",".join(vf_parts), "-frames:v", str(nframes), "-an",
        "-c:v", "libx264", "-crf", "16", "-preset", "fast", out_mp4
    ])


def blend_loop_tail(loop_mp4, hero_mp4, out_mp4, blend_frames=3):
    """Smoothly blend the final 3 frames (0.10s) of forward-motion loop clip toward hero[0] in pure YUV420p."""
    out_n = subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
        "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", loop_mp4
    ]).decode().strip()
    n = int(out_n)
    k = min(blend_frames, n)
    start_idx = n - k
    with tempfile.TemporaryDirectory() as pdir:
        h0 = os.path.join(pdir, "h0.mp4")
        run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", hero_mp4, "-frames:v", "1", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", h0
        ])
        expr = f"if(lt(N,{start_idx}),A,A*(1-(N-{start_idx-1})/{k})+B*((N-{start_idx-1})/{k}))"
        run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", loop_mp4, "-stream_loop", "-1", "-i", h0,
            "-filter_complex", f"[0:v][1:v]blend=all_expr='{expr}':shortest=1,format=yuv420p[v]",
            "-map", "[v]", "-frames:v", str(n), "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", out_mp4
        ])


def pick_text_style(hero_frame_path, text_y, requested_color="auto"):
    if requested_color != "auto":
        if requested_color.lower() in ("black", "dark", "#141416"):
            return "#141416", "white@0.35"
        return "white", "black@0.45"
    img = cv2.imread(hero_frame_path)
    if img is None:
        return "#141416", "white@0.35"
    h, w = img.shape[:2]
    y0 = max(0, int((text_y - 30) * h / 1280))
    y1 = min(h, int((text_y + 60) * h / 1280))
    band = img[y0:y1, int(w * 0.15):int(w * 0.85)]
    lum = float(band.mean())
    if lum >= 135.0:
        return "#141416", "white@0.35"
    return "white", "black@0.45"


def seal_loop_to_first(path, blend_frames=4):
    """Force the last frame to match frame 0 after the final encode (encoder drift can reopen the seam)."""
    cap = cv2.VideoCapture(path)
    frames = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        frames.append(fr)
    cap.release()
    if len(frames) < blend_frames + 1:
        return
    k = min(blend_frames, len(frames) - 1)
    first = frames[0]
    for i in range(k):
        alpha = (i + 1) / float(k)
        idx = len(frames) - k + i
        if i == k - 1:
            frames[idx] = first.copy()
        else:
            frames[idx] = cv2.addWeighted(frames[idx], 1.0 - alpha, first, alpha, 0)
    tmp_dir = path + ".sealtmp"
    os.makedirs(tmp_dir, exist_ok=True)
    try:
        for i, fr in enumerate(frames):
            cv2.imwrite(os.path.join(tmp_dir, f"f_{i:04d}.png"), fr)
        sealed = path + ".sealed.mp4"
        run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-framerate", "30", "-i", os.path.join(tmp_dir, "f_%04d.png"),
            "-i", path,
            "-map", "0:v", "-map", "1:a?",
            "-c:v", "libx264", "-crf", "18", "-preset", "slow", "-pix_fmt", "yuv420p",
            "-c:a", "copy", "-movflags", "+faststart", "-t", "16",
            sealed
        ])
        os.replace(sealed, path)
    finally:
        for fnm in glob.glob(os.path.join(tmp_dir, "*")):
            os.remove(fnm)
        if os.path.isdir(tmp_dir):
            os.rmdir(tmp_dir)


def qc_video(mp4_path, min_window_diff=0.50, max_loop_diff=2.0):
    """Fail if any >=0.45s freeze is detected by ffmpeg freezedetect OR any 0.5s frame-diff window is near zero."""
    w, h, fps, dur = ffprobe_info(mp4_path)
    if abs(dur - 16.0) > 0.10 or (w, h) != (720, 1280) or abs(fps - 30.0) > 0.2:
        raise SystemExit(f"QC FAIL format: {w}x{h} @ {fps:.2f}fps, dur={dur:.3f}s")

    # 1. ffmpeg freezedetect (-50dB noise floor, >=0.45s duration)
    p = subprocess.run([
        "ffmpeg", "-hide_banner", "-i", mp4_path,
        "-vf", "freezedetect=n=-50dB:d=0.45", "-f", "null", "-"
    ], capture_output=True, text=True)
    freezes = re.findall(r"freeze_start:\s*([0-9.]+).*?freeze_duration:\s*([0-9.]+)", p.stderr, re.S)
    if freezes:
        raise SystemExit(f"QC FAIL ffmpeg freezedetect triggered (>=0.45s static segment): {freezes}")

    # 2. Per-frame & 0.5s sliding window pixel diff check
    cap = cv2.VideoCapture(mp4_path)
    grays = []
    while True:
        r, f = cap.read()
        if not r:
            break
        grays.append(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32))
    cap.release()
    diffs = [float(np.mean(np.abs(grays[i] - grays[i - 1]))) for i in range(1, len(grays))]
    win = max(1, round(fps * 0.5))
    min_win_med = 999.0
    worst_t = 0.0
    for i in range(0, len(diffs) - win + 1):
        med = float(np.median(diffs[i:i + win]))
        if med < min_win_med:
            min_win_med = med
            worst_t = i / fps
    if min_win_med < min_window_diff:
        raise SystemExit(
            f"QC FAIL near-zero motion in 0.5s window at t={worst_t:.2f}s (median diff={min_win_med:.3f} < {min_window_diff})"
        )

    loop_diff = float(np.mean(np.abs(grays[-1] - grays[0])))
    if loop_diff > max_loop_diff:
        raise SystemExit(f"QC FAIL loop mismatch: last vs first diff={loop_diff:.3f} > {max_loop_diff}")

    print(
        f"QC PASS: {w}x{h} @ {fps:.1f}fps, dur={dur:.2f}s | "
        f"freezedetect=0 | min 0.5s window med diff={min_win_med:.3f} (t={worst_t:.2f}s) | "
        f"loop diff={loop_diff:.3f}/255"
    )


async def _synth_one(text, voice, rate, pitch, out_mp3):
    for attempt in range(5):
        try:
            comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
            await comm.save(out_mp3)
            return
        except Exception:
            if attempt == 4:
                raise
            await asyncio.sleep(1.2 * (attempt + 1))


def synth_vo(lines, voice, rate, pitch, workdir):
    wavs, durs = [], []

    async def _all():
        for i, text in enumerate(lines, 1):
            mp3 = os.path.join(workdir, f"vo_{i}.mp3")
            wav = os.path.join(workdir, f"vo_{i}.wav")
            await _synth_one(text, voice, rate, pitch, mp3)
            run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", mp3,
                "-af", "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse",
                "-ar", "44100", "-ac", "2", wav
            ])
            wavs.append(wav)
            durs.append(ffprobe_dur(wav))
            await asyncio.sleep(0.25)

    asyncio.run(_all())
    return wavs, durs


def schedule_delays(durs, min_pause_ms=340):
    delays = [650, 4180]
    cur = 4180 + int(round(durs[1] * 1000)) + min_pause_ms
    for d in durs[2:]:
        delays.append(cur)
        cur += int(round(d * 1000)) + min_pause_ms
    end_ms = delays[-1] + int(round(durs[-1] * 1000))
    if end_ms > 15880 and len(durs) > 2:
        excess = end_ms - 15880
        gaps = len(durs) - 2
        shrink = min(min_pause_ms - 200, (excess + gaps - 1) // gaps)
        if shrink > 0:
            delays = [650, 4180]
            cur = 4180 + int(round(durs[1] * 1000)) + (min_pause_ms - shrink)
            for d in durs[2:]:
                delays.append(cur)
                cur += int(round(d * 1000)) + (min_pause_ms - shrink)
    return delays


def parse_slot_kv(spec):
    mapping = {}
    if not spec:
        return mapping
    for item in spec.split(","):
        if "=" in item:
            k, v = item.split("=", 1)
            mapping[k.strip()] = v.strip()
    return mapping


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--photos", required=True, help="Folder of clean listing photos or prepped bright studio frames")
    ap.add_argument("--model", required=True, help="Shoe model name (e.g. 'Nike Air Force 1 Vamps')")
    ap.add_argument("--clips", default="", help="Folder with <=1.5s I2V clips (hero.mp4, side.mp4, drop.mp4, spin.mp4, medial.mp4, heel.mp4, top.mp4, loop.mp4)")
    ap.add_argument("--slot-photos", default="", help="Optional comma-separated slot=path overrides")
    ap.add_argument("--clip-starts", default="", help="Optional comma-separated slot=start_sec overrides")
    ap.add_argument("--out", default="", help="Output MP4 path")
    ap.add_argument("--text", default="", help="Override on-screen text (default: '<model> 2027')")
    ap.add_argument("--text-y", type=int, default=265, help="On-screen text Y position on 1280h (260-300, locked y=265)")
    ap.add_argument("--text-color", default="auto", help="auto | dark | white")
    ap.add_argument("--bed", default=DEFAULT_BED, help="16s music bed WAV")
    ap.add_argument("--voice", default="en-US-ChristopherNeural")
    ap.add_argument("--rate", default="-8%")
    ap.add_argument("--pitch", default="+0Hz")
    ap.add_argument("--cushion", default="Plush Air cushion comfort in every stride.")
    ap.add_argument("--script", default="", help="Optional 5-line text file overriding default VO lines")
    ap.add_argument("--no-sweep", action="store_true", help="Disable traveling light sweep on photo moves")
    ap.add_argument("--skip-qc", action="store_true", help="Skip automated freezedetect/motion QC")
    args = ap.parse_args()
    if not args.bed or not os.path.exists(args.bed):
        raise SystemExit(
            f"Music bed not found: {args.bed}\n"
            "Add a 16s music bed at assets/bed16.wav (not included in this repo), "
            "or pass one with --bed /path/to/bed.wav."
        )

    if not (240 <= args.text_y <= 320):
        print(f"Warning: text-y={args.text_y} outside recommended 260-300 band.")

    photos = pick_photos(args.photos)
    slot_map = parse_slot_kv(args.slot_photos)
    start_map = {k: float(v) for k, v in parse_slot_kv(args.clip_starts).items()}
    slug = "".join(c.lower() if c.isalnum() else "-" for c in args.model).strip("-")
    out_mp4 = args.out or os.path.join(os.getcwd(), f"{slug}-16s.mp4")
    title = args.text or f"{args.model} 2027"
    if "commercial" in title.lower():
        raise SystemExit("Rule check failed: never put 'Commercial' in on-screen text.")
    font = FONT if os.path.exists(FONT) else FALLBACK_FONT

    if args.script:
        with open(args.script) as f:
            lines = [ln.strip() for ln in f if ln.strip()]
        if len(lines) != 5:
            raise SystemExit(f"Expected 5 lines in {args.script}, got {len(lines)}")
    else:
        lines = [
            "Step into something truly effortless.",
            "Sculpted to own every street, day to night.",
            args.cushion,
            "Pure poise for every look.",
            "Lock in your pair before they vanish.",
        ]

    with tempfile.TemporaryDirectory() as tmp:
        prepped_cache = {}
        def get_studio_photo(p):
            if p not in prepped_cache:
                out_p = os.path.join(tmp, f"studio_{len(prepped_cache)}.png")
                prepped_cache[p] = prep_studio_frame(p, out_p)
            return prepped_cache[p]

        slot_files = []
        hero_src = os.path.join(args.clips, "hero.mp4") if args.clips else ""
        hero_photo = get_studio_photo(slot_map.get("hero", photos[0]))

        for idx, (name, dur, default_start, mode) in enumerate(SLOTS):
            seg = os.path.join(tmp, f"seg_{idx}_{name}.mp4")
            ai_path = os.path.join(args.clips, f"{name}.mp4") if args.clips else ""
            start = start_map.get(name, default_start)

            if name == "loop":
                # Locked v4 ending: slow pull-back of the hero studio frame, last frame blends to hero[0].
                make_photo_clip(hero_photo, seg, dur, "zoom_out", light_sweep=False)
                blend_loop_tail(seg, slot_files[0], seg + ".b.mp4", blend_frames=6)
                os.replace(seg + ".b.mp4", seg)
                slot_files.append(seg)
                continue

            if ai_path and os.path.exists(ai_path):
                # Gentle 8% camera drift during 24->30 conversion so no frame is a hold
                trim_clip(ai_path, seg, start, dur, extra_motion=True, light_sweep=False)
            else:
                p = get_studio_photo(slot_map.get(name, photos[idx % len(photos)]))
                make_photo_clip(p, seg, dur, mode, light_sweep=False)
            slot_files.append(seg)

        vo_wavs, vo_durs = synth_vo(lines, args.voice, args.rate, args.pitch, tmp)
        delays_ms = schedule_delays(vo_durs)
        print("VO delays (ms):", delays_ms, "VO durs (s):", [round(d, 2) for d in vo_durs])

        mix_wav = os.path.join(tmp, "mix16.wav")
        vo_inputs, delays, mix_tags = [], [], []
        for i, (w, d) in enumerate(zip(vo_wavs, delays_ms), 1):
            vo_inputs.extend(["-i", w])
            delays.append(f"[{i}:a]adelay={d}|{d}[v{i}]")
            mix_tags.append(f"[v{i}]")
        af = (
            ";".join(delays) + ";" +
            "".join(mix_tags) + f"amix=inputs={len(vo_wavs)}:normalize=0,volume=2.5dB,acompressor=threshold=-18dB:ratio=3[vo];"
            "[0:a][vo]amix=inputs=2:normalize=0,alimiter=limit=0.95,atrim=0:16[out]"
        )
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", args.bed, *vo_inputs, "-filter_complex", af, "-map", "[out]", "-ar", "44100", "-ac", "2", mix_wav])

        # Extract hero[0] for auto text contrast detection
        h0_png = os.path.join(tmp, "hero0.png")
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", slot_files[0], "-vframes", "1", h0_png])
        fontcolor, shadowcolor = pick_text_style(h0_png, args.text_y, args.text_color)

        v_inputs, concat_in = [], []
        for i, sf in enumerate(slot_files):
            v_inputs.extend(["-i", sf])
            concat_in.append(f"[{i}:v]")
        esc_title = title.replace("'", r"\'").replace(":", r"\:")
        vf = (
            "".join(concat_in) + f"concat=n={len(slot_files)}:v=1:a=0,trim=0:16[cat];"
            f"[cat]drawtext=fontfile={font}:text='{esc_title}':fontsize=46:fontcolor={fontcolor}:x=(w-text_w)/2:y={args.text_y}:shadowcolor={shadowcolor}:shadowx=0:shadowy=2[v]"
        )
        os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
        run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            *v_inputs, "-i", mix_wav,
            "-filter_complex", vf,
            "-map", "[v]", "-map", f"{len(slot_files)}:a",
            "-t", "16", "-c:v", "libx264", "-crf", "18", "-preset", "slow",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out_mp4
        ])

    if not args.skip_qc:
        qc_video(out_mp4)
    print("WROTE", out_mp4)


if __name__ == "__main__":
    main()
