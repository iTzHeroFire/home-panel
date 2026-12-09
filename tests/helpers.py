"""Playwright helpers for testing the panel in demo mode (file:// => DEMO is true)."""
import pathlib
INDEX = (pathlib.Path(__file__).resolve().parent.parent / "index.html").as_uri()
RESULTS = []

def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -> {detail}"))

def open_panel(pw, width=1080, height=810, query="", reduced_motion="no-preference", errors=None):
    b = pw.chromium.launch()
    ctx = b.new_context(viewport={"width": width, "height": height}, device_scale_factor=1,
                        is_mobile=width < 600, has_touch=True, reduced_motion=reduced_motion)
    pg = ctx.new_page()
    if errors is not None:
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: m.type == "error" and errors.append(m.text))
    pg.goto(INDEX + query)
    pg.wait_for_function("window.__panelReady === true", timeout=8000)
    # let the opening animation (cards sliding in, ~1.6 s) finish before measuring anything
    pg.wait_for_function("!document.body.classList.contains('intro') && document.getAnimations().every(a => a.playState !== 'running' || a.effect.getTiming().iterations === Infinity)", timeout=8000)
    pg.wait_for_timeout(150)
    return b, pg
