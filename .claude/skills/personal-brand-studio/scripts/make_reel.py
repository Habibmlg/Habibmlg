#!/usr/bin/env python3
"""Build a finished vertical video (1080x1920 MP4) from a JSON list of scenes. Never adds music.

    python make_reel.py reel.json --out reel.mp4 [--urdu-font FONT.ttf]

Scene types: text (animated words), image (photo with slow zoom), clip (the creator's own footage).
A voiceover file can be laid over everything. The spec format is described in references/video.md.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_design as rd  # noqa: E402

W, H, FPS = 1080, 1920, 30
GAP, DUR = 230, 330  # ms between lines, ms each line takes to land


def tool(name):
    found = shutil.which(name)
    if found:
        return found
    if name == "ffmpeg":
        try:
            import imageio_ffmpeg
            return imageio_ffmpeg.get_ffmpeg_exe()
        except ImportError:
            pass
        sys.exit("ffmpeg is missing. Run: pip install imageio-ffmpeg")
    return None


def run(args):
    r = subprocess.run([tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", *map(str, args)],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit("ffmpeg failed:\n" + r.stderr[-1500:])


def info(path):
    """Duration in seconds and whether the file has sound. Uses ffmpeg itself, so ffprobe is optional."""
    err = subprocess.run([tool("ffmpeg"), "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    dur = 0.0
    for line in err.splitlines():
        if "Duration:" in line:
            hh, mm, ss = line.split("Duration:")[1].split(",")[0].strip().split(":")
            dur = int(hh) * 3600 + int(mm) * 60 + float(ss)
    return dur, "Audio:" in err


def resolve(src, base):
    p = Path(src).expanduser()
    p = p if p.is_absolute() else base / p
    if not p.exists():
        sys.exit(f"File not found: {p}")
    return p


V_OUT = ["-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", FPS]
A_OUT = ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
SILENCE = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--out", required=True)
    ap.add_argument("--urdu-font")
    a = ap.parse_args()
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    base = Path(a.spec).resolve().parent
    scenes = spec["scenes"]
    urdu = rd.find_urdu_font(a.urdu_font or spec.get("urdu_font"))
    spec = {**spec, "format": "vertical"}
    work = Path(tempfile.mkdtemp())

    # 1. how long is each scene
    secs = []
    for s in scenes:
        if s.get("type", "text") == "clip":
            src = resolve(s["src"], base)
            total, _ = info(src)
            end = min(float(s.get("end", total)), total)
            length = end - float(s.get("start", 0))
            if length <= 0:
                sys.exit(f"Clip {s['src']} is {total:.1f}s long, so start {s.get('start', 0)} to end {s.get('end')} is empty.")
            secs.append(length)
        else:
            secs.append(float(s.get("seconds", 2.6)))
    vo = resolve(spec["voiceover"], base) if spec.get("voiceover") else None
    if vo:
        vlen, _ = info(vo)
        clip_t = sum(t for t, s in zip(secs, scenes) if s.get("type", "text") == "clip")
        flex = sum(secs) - clip_t
        if flex and spec.get("fit_to_voice", True):
            k = max(0.35, (vlen + 0.4 - clip_t) / flex)
            secs = [t if s.get("type", "text") == "clip" else t * k for t, s in zip(secs, scenes)]
        if sum(secs) + 0.05 < vlen:
            print(f"WARNING: the voice is {vlen:.1f}s but the pictures are only {sum(secs):.1f}s. The end of the voice is cut.")
    secs = [max(1, round(t * FPS)) / FPS for t in secs]

    # 2. draw everything the browser has to draw
    jobs, owner = [], []

    def add(slide, i, frames=None, clear_png=None):
        doc, w, h, clear = rd.slide_html(spec, slide, i, len(scenes), base, urdu)
        hp = work / f"{len(jobs):03d}.html"
        hp.write_text(doc, encoding="utf-8")
        j = {"html": str(hp), "w": w, "h": h, "clear": clear, "gap": GAP, "dur": DUR}
        if frames:
            j["frames"] = frames
        else:
            j["png"] = str(clear_png)
        jobs.append(j)
        owner.append(i)

    plan = []
    for i, s in enumerate(scenes):
        kind = s.get("type", "text")
        if kind == "text":
            s = {"layout": "cover" if i == 0 else "point", **s}
            est = 1 + sum(str(s.get(k, "")).count("\n") + 1 for k in ("title", "sub", "text", "number") if s.get(k))
            est += len(s.get("items", []))
            # the first scene starts nearly complete, so the opening frame is never blank
            lead = 420 if i == 0 else 0
            move = min(secs[i] * 1000 * .7, est * GAP + DUR)
            n = max(1, round(move / 1000 * FPS))
            fr = [{"t": lead + f * 1000 / FPS, "png": str(work / f"s{i:03d}_{f:04d}.png")} for f in range(n)]
            fr.append({"t": 99999, "png": str(work / f"s{i:03d}_{n:04d}.png")})
            add(s, i, frames=fr)
            plan.append(("text", n + 1))
        elif kind in ("clip", "image"):
            caps = s.get("captions") or ([{"at": 0, "text": s["caption"]}] if s.get("caption") else [])
            out = []
            for c, cap in enumerate(caps):
                png = work / f"c{i:03d}_{c:03d}.png"
                add({"layout": "caption", "title": cap["text"], "lang": cap.get("lang", s.get("lang", spec.get("lang", "en")))},
                    i, clear_png=png)
                stop = cap.get("until", caps[c + 1]["at"] if c + 1 < len(caps) else secs[i] + 1)
                out.append((png, float(cap["at"]), float(stop)))
            plan.append((kind, out))
        else:
            sys.exit(f"Unknown scene type: {kind}. Use text, image or clip.")
    trouble = False
    try:
        for i, f in zip(owner, rd.shoot(jobs) if jobs else []):
            if f["bad"] or f["k"] < rd.MIN_COMFORT:
                trouble = True
                print(f"Scene {i + 1}: {'text is cut off' if f['bad'] else 'text got too small'}. Use fewer words or split the scene.")
    except RuntimeError:
        sys.exit("No browser found. Run: pip install playwright && playwright install chromium")

    # 3. each scene becomes a segment with identical settings
    segs = []
    for i, (s, (kind, data)) in enumerate(zip(scenes, plan)):
        seg, t = work / f"seg{i:03d}.mp4", secs[i]
        if kind == "text":
            run(["-framerate", FPS, "-i", work / f"s{i:03d}_%04d.png", *SILENCE,
                 "-vf", f"tpad=stop_mode=clone:stop_duration={t + 1},format=yuv420p", "-t", f"{t:.4f}", *V_OUT, *A_OUT, seg])
        else:
            src = resolve(s["src"], base)
            cover = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
            ins, sound = [], "1:a"
            if kind == "image":
                n = round(t * FPS)
                ins = ["-i", src, *SILENCE]
                # drawn at double size first, otherwise the slow zoom shakes
                chain = (f"[0:v]scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
                         f"zoompan=z='1+0.07*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={FPS},setsar=1[v0]")
            else:
                ins = ["-ss", s.get("start", 0), "-t", f"{t:.4f}", "-i", src, *SILENCE]
                chain = f"[0:v]{cover},fps={FPS}[v0]"
                if info(src)[1] and not s.get("mute"):
                    sound = "0:a"
            last = "v0"
            for c, (png, on, off) in enumerate(data):
                ins += ["-i", png]
                chain += f";[{last}][{c + 2}:v]overlay=0:0:enable='gte(t,{on})*lt(t,{off})'[v{c + 1}]"
                last = f"v{c + 1}"
            run([*ins, "-filter_complex", chain + f";[{last}]format=yuv420p[v];[{sound}]apad[a]", "-map", "[v]", "-map", "[a]",
                 "-t", f"{t:.4f}", *V_OUT, *A_OUT, seg])
        segs.append(seg)

    # 4. join, then add the voice
    lst = work / "list.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in segs))
    joined = work / "joined.mp4"
    run(["-f", "concat", "-safe", "0", "-i", lst, "-c:v", "copy", *A_OUT, joined])
    out = Path(a.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    level = "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000"
    real = vo or any(s.get("type") == "clip" and not s.get("mute") and info(resolve(s["src"], base))[1] for s in scenes)
    end = ["-movflags", "+faststart", out]
    if vo:
        run(["-i", joined, "-i", vo, "-filter_complex",
             f"[0:a]volume=0.2[b];[1:a]{level},apad[v];[b][v]amix=inputs=2:duration=first:normalize=0[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", *A_OUT, *end])
    elif real:
        run(["-i", joined, "-af", level, "-c:v", "copy", *A_OUT, *end])
    else:
        run(["-i", joined, "-c", "copy", *end])
    cover_png = out.with_name(out.stem + "-cover.png")
    run(["-ss", max(0, secs[0] - .15), "-i", out, "-frames:v", "1", cover_png])
    shutil.rmtree(work, ignore_errors=True)
    print(f"{out}  ({info(out)[0]:.1f}s, 1080x1920, {'with sound' if real else 'silent'})")
    print(f"{cover_png}  (use as the cover)")
    sys.exit(2 if trouble else 0)


if __name__ == "__main__":
    main()
