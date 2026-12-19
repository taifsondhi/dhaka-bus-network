"""Render the one-minute demo video (others/demo_video.mp4).

The video shows the C program being built and run from the user's point of
view: each command is typed into a terminal and its REAL output (captured by
running ./busnet) appears, interleaved with the figures the program exports.

    python support/docs/make_video.py

Requires ffmpeg on PATH. Temporary frames go to /tmp, never into the repo.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import textwrap

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import results  # noqa: E402

ROOT = results.ROOT
OUT = os.path.join(ROOT, "others", "demo_video.mp4")
FIG = results.FIG_DIR
BUILD_CMD = "gcc -std=c99 -Wall -Wextra -O2 -o busnet main.c support/*.c -lm"
FRAME = 1.0 / 15          # two video frames at 30 fps, so durations never get rounded up

W, H = 1920, 1080
CAPTION_H = 64
BG = (24, 26, 33)
FG = (220, 223, 228)
PROMPT_C = (102, 204, 153)
CMD_C = (255, 255, 255)
HEAD_C = (110, 170, 255)
ACCENT = (11, 92, 173)

MONO = "/System/Library/Fonts/Menlo.ttc"
SANS = "/System/Library/Fonts/Helvetica.ttc"
FONT_SIZE = 25
LINE_H = 33
PAD_X, PAD_Y = 48, 36
COLS = 118
PROMPT = "~/dhaka-bus-network $ "
CAPTION = u"CSE 173 · Group 10 · Dhaka Bus Network demo"

STEPS = [
    ("build", None, 2.0),
    ("cmd", ["--test"], 4.5),
    ("cmd", ["path", "Mirpur 10", "Bashundhara"], 6.5),
    ("fig", "path_MR10_BSD.png", 3.5),
    ("cmd", ["connectivity"], 7.0),
    ("fig", "critical.png", 3.5),
    ("cmd", ["mst"], 6.0),
    ("fig", "mst.png", 3.5),
    ("cmd", ["close", "Airport"], 5.0),
]


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


F_MONO = font(MONO, FONT_SIZE)
F_CAP = font(SANS, 26)
F_TITLE = font(SANS, 64)
F_SUB = font(SANS, 34)


def shell_quote(a):
    return '"%s"' % a if " " in a else a


def wrap(out):
    lines = []
    for ln in out.rstrip("\n").split("\n"):
        wrapped = textwrap.wrap(ln, COLS, subsequent_indent="    ") or [""]
        lines.extend(wrapped)
    return lines


def run(args):
    return wrap(results.run(*args))


def build():
    """Really compile the program and show what gcc printed (nothing = no warnings)."""
    srcs = ["main.c"] + sorted("support/" + f for f in os.listdir(os.path.join(ROOT, "support")) if f.endswith(".c"))
    out = subprocess.run(["gcc", "-std=c99", "-Wall", "-Wextra", "-O2", "-o", "busnet"] + srcs + ["-lm"], cwd=ROOT,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True).stdout
    return wrap(out) if out.strip() else ["(compiled with no warnings)"]


def caption(draw):
    draw.rectangle([0, H - CAPTION_H, W, H], fill=ACCENT)
    tw = draw.textlength(CAPTION, font=F_CAP)
    draw.text(((W - tw) / 2, H - CAPTION_H + (CAPTION_H - 30) / 2), CAPTION, font=F_CAP, fill=(255, 255, 255))


def terminal_frame(history):
    """history: list of (kind, text) with kind in {'prompt', 'out'}; last lines that fit are drawn."""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # window chrome dots
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([PAD_X + i * 28, 14, PAD_X + i * 28 + 16, 30], fill=c)
    max_lines = (H - CAPTION_H - PAD_Y - 20) // LINE_H
    vis = history[-max_lines:]
    y = PAD_Y + 8
    for kind, text in vis:
        if kind == "prompt":
            d.text((PAD_X, y), PROMPT, font=F_MONO, fill=PROMPT_C)
            x = PAD_X + d.textlength(PROMPT, font=F_MONO)
            d.text((x, y), text, font=F_MONO, fill=CMD_C)
        else:
            colour = HEAD_C if (text.startswith("=" * 10) or (text.startswith(" ") and text.isupper())) else FG
            if text.startswith(" ") and text.strip() and text.strip() == text.strip().upper() and len(text) > 3:
                colour = HEAD_C
            d.text((PAD_X, y), text, font=F_MONO, fill=colour)
        y += LINE_H
    caption(d)
    return img


def figure_frame(path):
    img = Image.new("RGB", (W, H), (255, 255, 255))
    with Image.open(path) as fig:
        fig = fig.convert("RGB")
        box_w, box_h = W - 80, H - CAPTION_H - 40
        s = min(float(box_w) / fig.width, float(box_h) / fig.height)
        fig = fig.resize((int(fig.width * s), int(fig.height * s)), Image.LANCZOS)
        img.paste(fig, ((W - fig.width) // 2, (H - CAPTION_H - fig.height) // 2))
    caption(ImageDraw.Draw(img))
    return img


def card(title, sub, sub2=""):
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 18], fill=ACCENT)
    for txt, f, y, c in ((title, F_TITLE, 390, (31, 31, 31)), (sub, F_SUB, 500, (90, 90, 90)),
                         (sub2, F_SUB, 560, (90, 90, 90))):
        if txt:
            tw = d.textlength(txt, font=f)
            d.text(((W - tw) / 2, y), txt, font=f, fill=c)
    caption(d)
    return img


class Timeline(object):
    def __init__(self, tmp):
        self.tmp = tmp
        self.items = []  # (path, duration)
        self.total = 0.0

    def add(self, img, dur):
        p = os.path.join(self.tmp, "f%05d.png" % len(self.items))
        img.save(p, compress_level=1)
        self.items.append((p, dur))
        self.total += dur

    def render(self, out):
        lst = os.path.join(self.tmp, "list.txt")
        with open(lst, "w") as f:
            for p, dur in self.items:
                f.write("file '%s'\nduration %.4f\n" % (p, dur))
            f.write("file '%s'\n" % self.items[-1][0])  # concat demuxer needs the last file twice
        os.makedirs(os.path.dirname(out), exist_ok=True)
        subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                               "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "medium",
                               "-crf", "20", "-movflags", "+faststart", out])


def main():
    results.load()                       # compiles ./busnet
    if not os.path.exists(os.path.join(FIG, "critical.png")):
        results.figures()
    tmp = tempfile.mkdtemp(prefix="cse173_video_", dir="/tmp")
    try:
        tl = Timeline(tmp)
        tl.add(card("Dhaka Bus Network as a Graph", "Connectivity  ·  Shortest paths  ·  Minimum spanning tree",
                    "CSE 173 Discrete Mathematics  —  Group 10  —  written in C"), 3.0)
        for kind, arg, hold in STEPS:
            if kind == "fig":
                tl.add(figure_frame(os.path.join(FIG, arg)), hold)
                continue
            if kind == "build":
                cmd = BUILD_CMD
            else:
                cmd = "./busnet " + " ".join(shell_quote(a) for a in arg)
            history = []
            # typing animation, 3 characters per step
            for i in range(0, len(cmd) + 3, 3):
                tl.add(terminal_frame(history + [("prompt", cmd[:i] + u"▌")]), FRAME)
            history.append(("prompt", cmd))
            tl.add(terminal_frame(history), 5 * FRAME)
            out = build() if kind == "build" else run(arg)
            # reveal output in a few chunks, like a real program printing
            chunks = max(1, min(6, len(out) // 4))
            step = max(1, -(-len(out) // chunks))
            for i in range(step, len(out) + step, step):
                tl.add(terminal_frame(history + [("out", t) for t in out[:i]]), 2 * FRAME)
            history += [("out", t) for t in out]
            tl.add(terminal_frame(history + [("prompt", u"▌")]), hold)
        tl.add(card("Code, data, report & slides on GitHub", "./busnet   — interactive menu      ./busnet --test   — self-tests",
                    "github.com/taifsondhi/dhaka-bus-network"), 3.5)
        tl.render(OUT)
        print("wrote %s (%.1f s planned)" % (os.path.relpath(OUT, ROOT), tl.total))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
