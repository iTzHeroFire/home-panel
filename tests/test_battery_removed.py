from helpers import open_panel, check

def test_no_battery(pw):
    for w, h in ((1080, 810), (390, 844)):
        b, pg = open_panel(pw, w, h)
        check(f"battery {w}: no #bats element", pg.locator("#bats").count() == 0)
        check(f"battery {w}: no battery markup", "batter" not in pg.evaluate("document.body.innerHTML").lower())
        check(f"battery {w}: no battery code path", pg.evaluate("typeof window.renderBatteries") == "undefined")
        b.close()
