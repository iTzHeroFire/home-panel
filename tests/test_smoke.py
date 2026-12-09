from helpers import open_panel, check

def test_smoke(pw):
    for w, h in ((1080, 810), (390, 844)):
        errs = []
        b, pg = open_panel(pw, w, h, errors=errs)
        check(f"smoke {w}: no errors", not errs, errs[:3])
        check(f"smoke {w}: clock filled", pg.inner_text("#clock").strip() != "--:--")
        check(f"smoke {w}: 4 lights", pg.locator("#lights .light").count() == 4)
        b.close()
