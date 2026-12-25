"""Regenerate docs/demo.gif from the live code: webdemo form page, a real
Session run on the mock provider, result page, form page again. Stdlib+Pillow.
Run: python3 capture_demo.py
"""
import os
import shutil
import tempfile
from PIL import Image, ImageDraw, ImageFont
from agent import Session

W, H = 720, 460
BG, FG, MUT = (255, 255, 255), (17, 17, 17), (110, 110, 110)
BORDER, PRE, BTN, LINK = (204, 204, 204), (244, 244, 244), (13, 110, 253), (6, 69, 173)


def font(sz, bold=False):
    path = "/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf" % ("-Bold" if bold else "")
    try:
        return ImageFont.truetype(path, sz)
    except Exception:
        return ImageFont.load_default()


def text_lines(d, x, y, text, f, fg, width, lh):
    for raw in text.split("\n"):
        line = ""
        for word in raw.split(" "):
            trial = (line + " " + word).strip()
            if d.textlength(trial, font=f) <= width or not line:
                line = trial
            else:
                d.text((x, y), line, font=f, fill=fg)
                y += lh
                line = word
        d.text((x, y), line, font=f, fill=fg)
        y += lh
    return y


def frame_form():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    x, m = 32, 640
    y = text_lines(d, x, 36, "stop-procrastinating", font(30, True), FG, m, 40)
    y = text_lines(d, x, y + 10, "Give it a goal; it shrinks it to a 2-minute first step and runs the loop.", font(15), MUT, m, 22)
    y += 16
    d.rounded_rectangle([x, y, x + 430, y + 40], radius=6, outline=BORDER, width=2)
    d.text((x + 10, y + 11), "write my physics lab report", font=font(15), fill=MUT)
    d.rounded_rectangle([x + 444, y, x + 524, y + 40], radius=6, fill=BTN)
    d.text((x + 444 + (80 - d.textlength("Run", font=font(15))) / 2, y + 11), "Run", font=font(15), fill=(255, 255, 255))
    d.rectangle([x, y + 56, x + 656, y + 98], fill=PRE)
    return img


def frame_result(goal, s):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    x, m = 32, 640
    y = text_lines(d, x, 36, "stop-procrastinating", font(30, True), FG, m, 40)
    y = text_lines(d, x, y + 10, "goal: " + goal, font(15), FG, m, 22)
    y += 12
    for i, t in enumerate([t for t in s.results if t.get("status") == "step_done"], 1):
        line = "%d. step %d of %d  %s -> %s" % (i, t["step"], t["of"], t.get("tool", ""), t.get("status", ""))
        y = text_lines(d, x + 14, y, line, font(14), FG, m, 20)
    summ = s.summarize()
    tail = "all steps done, streak %d" % summ.get("streak", 0)
    y = text_lines(d, x, y + 12, "steps done: %d/%d (%s)" % (summ.get("steps_done", 0), summ.get("of", 0), tail), font(15), FG, m, 22)
    d.text((x, y + 12), "<- another goal", font=font(14), fill=LINK)
    return img


def main():
    goal = "write my physics lab report"
    state = tempfile.mkdtemp(prefix="sp-capture-")
    try:
        s = Session(goal, state_dir=state)
        s.run()
        frames = [frame_form(), frame_result(goal, s), frame_form()]
    finally:
        shutil.rmtree(state, ignore_errors=True)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "demo.gif")
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=[900, 1400, 900], loop=0)
    frames[1].save("/tmp/demo_frame_result.png")
    print("wrote", out, os.path.getsize(out), "bytes,", len(frames), "frames,", s.summarize().get("steps_done"), "/", s.summarize().get("of"))


if __name__ == "__main__":
    main()
