#!/usr/bin/env python3
"""Cut the long pauses out of a talking clip, so a nervous first take sounds confident.

    python tighten_clip.py take1.mp4 --out take1-tight.mp4 [--pause 0.45] [--keep 0.12] [--level -32]

--pause  silences longer than this many seconds get cut
--keep   breathing room left on each side of a cut
--level  what counts as silence, in dB. Noisy room: try -26. Very quiet voice: try -38.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_reel import info, run, tool  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clip")
    ap.add_argument("--out", required=True)
    ap.add_argument("--pause", type=float, default=0.45)
    ap.add_argument("--keep", type=float, default=0.12)
    ap.add_argument("--level", type=float, default=-32)
    a = ap.parse_args()
    if not Path(a.clip).exists():
        sys.exit(f"File not found: {a.clip}")
    if Path(a.clip).resolve() == Path(a.out).resolve():
        sys.exit("Choose a different --out name, so the original take is never overwritten.")
    total, sound = info(a.clip)
    if not sound:
        sys.exit("This clip has no sound, so there are no pauses to find.")
    log = subprocess.run([tool("ffmpeg"), "-hide_banner", "-i", a.clip, "-af",
                          f"silencedetect=n={a.level}dB:d={a.pause}", "-vn", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    starts = [max(0.0, float(x)) for x in re.findall(r"silence_start: (-?[\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    ends += [total] * (len(starts) - len(ends))
    keep, pos = [], 0.0
    for s, e in zip(starts, ends):
        cut_from = s + a.keep if s > 0.01 else 0.0
        cut_to = e - a.keep if e < total - 0.01 else total
        if cut_to > cut_from:
            if cut_from - pos > 0.05:
                keep.append((pos, cut_from))
            pos = cut_to
    if total - pos > 0.05:
        keep.append((pos, total))
    if not keep:
        sys.exit("The whole clip counts as silence at this level. Try a lower --level, for example -45.")
    parts = "".join(
        f"[0:v]trim={s:.3f}:{e:.3f},setpts=PTS-STARTPTS[v{i}];"
        f"[0:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.01,"
        f"afade=t=out:st={max(0, e - s - .01):.3f}:d=0.01[a{i}];"
        for i, (s, e) in enumerate(keep))
    joins = "".join(f"[v{i}][a{i}]" for i in range(len(keep)))
    run(["-i", a.clip, "-filter_complex", f"{parts}{joins}concat=n={len(keep)}:v=1:a=1[v][a]", "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
         "-movflags", "+faststart", a.out])
    now = info(a.out)[0]
    print(f"{a.out}  ({total:.1f}s became {now:.1f}s, {len(keep) - 1} cuts between parts)")


if __name__ == "__main__":
    main()
