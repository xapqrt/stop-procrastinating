"""Regenerate docs/demo.gif from the live code: webdemo form page, a panic
run (one 2-minute step), a session paused mid-plan, the resume that finishes
it, then the form page again. Stdlib+Pillow.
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


def frame_form(result_line=None):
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
    y += 54
    d.rectangle([x, y, x + 12, y + 12], outline=BORDER, width=2)
    d.text((x + 22, y - 3), "panic mode (one 2-minute step)", font=font(14), fill=FG)
    y += 28
    d.rectangle([x, y, x + 656, y + 34], fill=PRE)
    d.text((x + 10, y + 9), "session id (optional, keeps state between runs)", font=font(14), fill=MUT)
    y += 44
    d.rectangle([x, y, x + 12, y + 12], outline=BORDER, width=2)
    d.text((x + 22, y - 3), "resume that session", font=font(14), fill=FG)
    y += 44
    d.rectangle([x, y, x + 656, y + 56], fill=PRE)
    # step-37: the preview line mirrors the live panic run's result line
    # (frame_result / webdemo.render_result format) instead of a hardcoded copy.
    line = result_line or "steps done: 1/1 (panic mode, all steps done, streak 1)"
    d.text((x + 10, y + 8), line, font=font(14), fill=FG)
    return img


def frame_result(goal, s, panic=False, sid="", note=""):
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
    prefix = "panic mode, " if panic else ""
    complete = bool(summ.get("of")) and summ.get("steps_done") == summ["of"]
    tail = "all steps done, streak %d" % summ.get("streak", 0) if complete else "streak %d" % summ.get("streak", 0)
    # mirror webdemo.render_result (step-30): when the timer ran, the result
    # page appends ", N min focused" to the steps-done line.
    timer_line = ""
    if os.path.exists(os.path.join(s.state_dir, "timer.json")):
        timer_line = ", %d min focused" % summ.get("minutes_focused", 0)
    y = text_lines(d, x, y + 12, "steps done: %d/%d (%s%s%s)" % (summ.get("steps_done", 0), summ.get("of", 0), prefix, tail, timer_line), font(15), FG, m, 22)
    if complete:
        y = text_lines(d, x, y + 4, "nice, that's the whole plan done", font(15), FG, m, 22)
    if note:
        y = text_lines(d, x, y + 6, note, font(14), MUT, m, 20)
    if sid:
        y = text_lines(d, x, y + 4, "steps remain: resume that session (session id " + sid + ")", font(14), LINK, m, 20)
    d.text((x, y + 12), "<- another goal", font=font(14), fill=LINK)
    return img


def main():
    goal = "write my physics lab report"
    state_p = tempfile.mkdtemp(prefix="sp-capture-panic-")
    state_r = tempfile.mkdtemp(prefix="sp-capture-resume-")
    try:
        panic_s = Session(goal, state_dir=state_p, panic=True)
        panic_s.run()

        study = "revise chapter 4 optics notes"
        part = Session(study, state_dir=state_r)
        for _ in range(2):
            part.results.append(part.turn())
        partial = part.summarize()
        resumed = Session(study, state_dir=state_r, resume=True)
        resumed.run()

        # step-37: the form frames preview the real panic run's result line,
        # so the static art can never drift from what the demo actually shows.
        panic_summ = panic_s.summarize()
        form_line = "steps done: %d/%d (panic mode, all steps done, streak %d, %d min focused)" % (
            panic_summ.get("steps_done", 0), panic_summ.get("of", 0),
            panic_summ.get("streak", 0), panic_summ.get("minutes_focused", 0))
        frames = [
            frame_form(form_line),
            frame_result(goal, panic_s, panic=True, sid="demo-1",
                         note="panic mode: just the first 2-minute step, timer running"),
            frame_result(study, part, sid="demo-1",
                         note="paused after two steps - close the tab, come back later"),
            frame_result(study, resumed, sid="demo-1",
                         note="resumed the same session id and finished the rest"),
            frame_form(form_line),
        ]
    finally:
        shutil.rmtree(state_p, ignore_errors=True)
        shutil.rmtree(state_r, ignore_errors=True)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "demo.gif")
    frames[0].save(out, save_all=True, append_images=frames[1:],
                   duration=[900, 1500, 1200, 1500, 900], loop=0)
    for i, f in enumerate(frames):
        f.save("/tmp/demo_frame_%d.png" % i)
    print("wrote", out, os.path.getsize(out), "bytes,", len(frames), "frames")
    print("panic:", panic_s.summarize())
    print("partial:", partial)
    print("resumed:", resumed.summarize())


if __name__ == "__main__":
    main()
