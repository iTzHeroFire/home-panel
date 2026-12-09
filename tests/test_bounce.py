from helpers import open_panel, check

def test_rubber_math(pw):
    b, pg = open_panel(pw)
    r = pg.evaluate("""() => { const f = __panel.rubberBand; const xs = Array.from({length: 101}, (_, i) => f(i * 10, 300));
        return [f(0, 300), f(100, 300), xs.every((v, i) => i === 0 || v > xs[i - 1]), xs.every(v => v < 300), f(-100, 300) === -f(100, 300)]; }""")
    check("bounce: rubberBand(0) is 0", r[0] == 0, r)
    check("bounce: rubberBand(100, 300) ~ 46.5", abs(r[1] - 46.5) <= 0.5, r)
    check("bounce: grows with the pull and never reaches the limit", r[2] and r[3], r)
    check("bounce: symmetric for pulling left", r[4], r)
    b.close()

def test_bar_bounce(pw):
    b, pg = open_panel(pw)
    box = pg.locator("#vol").bounding_box()
    pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2); pg.mouse.down()
    pg.mouse.move(box["x"] + box["width"] + 80, box["y"] + box["height"] / 2, steps=6)
    tf = pg.evaluate("getComputedStyle(document.getElementById('vol')).transform")
    check("bounce: volume bar stretches when pulled past the end", tf not in ("none", ""), tf)
    check("bounce: value stays at 100%", pg.evaluate("document.getElementById('volFill').style.width") == "100%")
    pg.mouse.up(); pg.wait_for_timeout(600)
    tf2 = pg.evaluate("getComputedStyle(document.getElementById('vol')).transform")
    check("bounce: springs back after release", tf2 in ("none", "matrix(1, 0, 0, 1, 0, 0)"), tf2)
    b.close()

def test_cancel_clamps(pw):
    errs = []
    b, pg = open_panel(pw, errors=errs)
    box = pg.locator("#prog").bounding_box()
    pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2); pg.mouse.down()
    pg.mouse.move(box["x"] - 200, box["y"] + box["height"] / 2, steps=6)
    pg.evaluate("document.getElementById('prog').dispatchEvent(new PointerEvent('pointercancel', {bubbles: true, pointerId: 1}))")
    pg.wait_for_timeout(600)
    check("bounce: cancelled drag clamps the song position to 0", pg.evaluate("document.getElementById('progFill').style.width") in ("0%", "0px"), pg.evaluate("document.getElementById('progFill').style.width"))
    tf = pg.evaluate("getComputedStyle(document.getElementById('prog')).transform")
    check("bounce: cancelled drag springs back", tf in ("none", "matrix(1, 0, 0, 1, 0, 0)"), tf)
    pg.mouse.up()
    check("bounce: no errors", not errs, errs[:2])
    b.close()

def test_reduced_motion_no_bounce(pw):
    b, pg = open_panel(pw, reduced_motion="reduce")
    box = pg.locator("#vol").bounding_box()
    pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + 4); pg.mouse.down()
    pg.mouse.move(box["x"] + box["width"] + 80, box["y"] + 4, steps=6)
    tf = pg.evaluate("getComputedStyle(document.getElementById('vol')).transform")
    check("bounce: off with reduce motion", tf in ("none", "matrix(1, 0, 0, 1, 0, 0)"), tf)
    pg.mouse.up(); b.close()
