from helpers import open_panel, check

SHOWN = "(() => { const e = document.querySelector('.bgglow.show'); return e ? e.style.backgroundImage || e.style.background : ''; })()"

def test_glow_colors(pw):
    b, pg = open_panel(pw)
    check("glow: Light glow is the default background", pg.evaluate("document.body.classList.contains('has-glow')"))
    check("glow: big room drawing hidden behind the glass", not pg.is_visible("#room"))
    bed = pg.evaluate("__panel.lightColor(__panel.S['light.bedroom_tapo_l930_bed'])")
    shown = pg.evaluate(SHOWN)
    check("glow: shown layer carries the bed light's colour", bed.replace(" ", "") in shown.replace(" ", ""), (bed, shown[:200]))
    pg.wait_for_timeout(2000)
    anims = pg.evaluate("[...document.querySelectorAll('.bgglow')].reduce((n, e) => n + e.getAnimations().length, 0)")
    check("glow: nothing animates once settled", anims == 0, anims)
    b.close()

def test_glow_all_off(pw):
    b, pg = open_panel(pw)
    pg.evaluate("""() => { for (const id of Object.keys(__panel.S)) if (id.startsWith('light.')) __panel.applyStateChange(id, {...__panel.S[id], state: 'off'}); }""")
    pg.wait_for_function("!(document.querySelector('.bgglow.show').style.background || '').includes('radial-gradient')", timeout=1500)
    shown = pg.evaluate(SHOWN)
    check("glow: all lights off -> calm neutral base, no light colours", "radial-gradient" not in shown and "linear-gradient" in shown, shown[:160])
    b.close()

def test_glow_no_change_no_fade(pw):
    b, pg = open_panel(pw)
    pg.wait_for_timeout(1500)
    before = pg.evaluate("__panel.glowSwaps")
    pg.evaluate("__panel.applyStateChange('weather.forecast_home', {...__panel.S['weather.forecast_home'], state: 'rainy'})")
    pg.evaluate("""() => { const s = __panel.S['light.bedroom_desk']; __panel.applyStateChange('light.bedroom_desk', JSON.parse(JSON.stringify(s))); }""")
    pg.wait_for_timeout(500)
    check("glow: unrelated or identical changes start no crossfade", pg.evaluate("__panel.glowSwaps") == before, (before, pg.evaluate("__panel.glowSwaps")))
    b.close()
