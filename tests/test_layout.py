from helpers import open_panel, check

RECT = "el => { const r = el.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }"

def _visible_children_rects(pg, sel):
    return pg.evaluate(f"""() => [...document.querySelector('{sel}').children]
      .filter(e => getComputedStyle(e).display !== 'none' && e.offsetHeight > 0)
      .map(e => {{ const r = e.getBoundingClientRect(); return [r.top, r.bottom]; }})""")

def test_next_prayer_logic(pw):
    b, pg = open_panel(pw)
    r = pg.evaluate("""() => { const d = new Date(); const at = (h, m, plus=0) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + plus, h, m);
      const evening = __panel.nextPrayer(at(19, 30)), afternoon = __panel.nextPrayer(at(14, 0));
      return [evening && evening.name, evening && evening.at.getHours(), evening && evening.at.getDate() === at(0,0,1).getDate(),
              afternoon && afternoon.name, afternoon && afternoon.inText]; }""")
    check("prayer: after Isha the next is tomorrow's Fajr", r[0] == "Fajr" and r[1] == 5 and r[2], r)
    check("prayer: 2 PM -> Asr in 1h 36m", r[3] == "Asr" and r[4] == "in 1h 36m", r)
    b.close()

def test_prayer_pill(pw):
    b, pg = open_panel(pw)
    t = pg.inner_text("#prayerPill")
    check("prayer: iPad header pill shows a prayer and countdown", any(n in t for n in ("Fajr", "Dhuhr", "Asr", "Maghrib", "Isha")) and "in " in t, t)
    b.close()
    b, pg = open_panel(pw, 390, 844)
    d = pg.inner_text("#date")
    check("prayer: phone date line carries the prayer", " in " in d and any(n in d for n in ("Fajr", "Dhuhr", "Asr", "Maghrib", "Isha")), d)
    tiles = pg.locator("#prayRow > div")
    check("prayer: phone shows 5 prayer tiles", tiles.count() == 5, tiles.count())
    check("prayer: exactly one tile highlighted", pg.locator("#prayRow > div.nx").count() == 1)
    b.close()

def test_prayer_missing(pw):
    for w, h in ((1080, 810), (390, 844)):
        b, pg = open_panel(pw, w, h)
        pg.evaluate("""() => { for (const id of Object.keys(__panel.S)) if (/fajr|dhuhr|asr|maghrib|isha/.test(id)) __panel.S[id] = {...__panel.S[id], state: 'unknown'}; __panel.render(); }""")
        pg.wait_for_timeout(200)
        txt = pg.evaluate("document.body.innerText")
        check(f"prayer missing {w}: no NaN/Invalid text", "NaN" not in txt and "Invalid" not in txt)
        check(f"prayer missing {w}: pill hidden", not pg.is_visible("#prayerPill"))
        check(f"prayer missing {w}: phone row hidden", not pg.is_visible("#prayRow"))
        b.close()

def test_symmetry_ipad(pw):
    b, pg = open_panel(pw)
    for sel in (".side", ".rcol"):
        rs = _visible_children_rects(pg, sel)
        gaps = [round(rs[i + 1][0] - rs[i][1]) for i in range(len(rs) - 1)]
        check(f"symmetry iPad: {sel} gaps all 16px", gaps and all(abs(g - 16) <= 1 for g in gaps), gaps)
    app = pg.evaluate("() => { const a = document.getElementById('app'), s = a.querySelector('.side').getBoundingClientRect(), r = a.querySelector('.rcol').getBoundingClientRect(); return [s.left, innerWidth - r.right]; }")
    check("symmetry iPad: equal left/right margins", abs(app[0] - app[1]) <= 1, app)
    hs = pg.evaluate("[...document.querySelectorAll('#scenes .scene')].map(e => Math.round(e.getBoundingClientRect().height))")
    check("symmetry iPad: scene tiles equal height", len(set(hs)) == 1, hs)
    tops = pg.evaluate("[...document.querySelectorAll('#modes button')].map(e => e.offsetTop)")
    check("symmetry iPad: AC modes on one row", len(set(tops)) == 1, tops)
    check("polished: no internet card, automations card present", pg.locator("#net").count() == 0 and pg.is_visible("#autos"))
    check("polished: speed line inside weather card", pg.locator("#wx #wxSpeed").count() == 1 and "Mbps" in pg.inner_text("#wxSpeed"))
    check("polished: AC auto-off switch gone from AC card", pg.locator("#acAuto").count() == 0)
    check("polished: connection shown as a dot only (label is screen-reader only)", pg.evaluate("document.getElementById('connTxt').getBoundingClientRect().width") <= 1 and pg.is_visible("#conn"))
    b.close()

def test_symmetry_phone(pw):
    b, pg = open_panel(pw, 390, 844)
    top = lambda s: pg.evaluate(f"document.querySelector('{s}').getBoundingClientRect().top")
    check("symmetry phone: weather row aligns with lights row", abs(top("#wx") - top("#lights")) <= 1, (top("#wx"), top("#lights")))
    check("symmetry phone: automations row aligns with AC row", abs(top("#autos") - top("#ac")) <= 1, (top("#autos"), top("#ac")))
    empty = pg.evaluate("""() => ['#ac', '#autos', '#wx'].map(s => { const c = document.querySelector(s), r = c.getBoundingClientRect(), pb = parseFloat(getComputedStyle(c).paddingBottom);
        const kids = [...c.querySelectorAll('*')].filter(e => getComputedStyle(e).display !== 'none' && e.offsetHeight > 0 && !e.closest('svg'));
        const lowest = Math.max(...kids.map(e => e.getBoundingClientRect().bottom)); return [s, Math.round(r.bottom - pb - lowest)]; })""")
    check("symmetry phone: no card has >24px empty space at the bottom", all(e[1] <= 24 for e in empty), empty)
    b.close()

def test_room_fills(pw):
    b, pg = open_panel(pw)
    r = pg.evaluate("""() => { const sv = document.querySelector('#roomMini svg');
      const wide = [...sv.querySelectorAll('rect')].filter(e => (+e.getAttribute('x') || 0) < 0 && (+e.getAttribute('x') || 0) + (+e.getAttribute('width')) > 1600);
      return [wide.length, sv.getAttribute('preserveAspectRatio')]; }""")
    check("room: wall and floor extend past the drawing", r[0] >= 2, r)
    check("room: card keeps the whole room (meet)", r[1] == "xMidYMid meet", r)
    b.close()

def _band_brightness(pg, sel):
    """Mean brightness (0-255) of the top 6% and side 4% of an element's screenshot."""
    import io
    from PIL import Image, ImageStat
    im = Image.open(io.BytesIO(pg.locator(sel).screenshot())).convert("L"); w, h = im.size
    top = ImageStat.Stat(im.crop((int(w * .2), 2, int(w * .8), max(3, int(h * .06))))).mean[0]
    side = ImageStat.Stat(im.crop((2, int(h * .3), max(3, int(w * .04)), int(h * .6)))).mean[0]
    return round(top), round(side)

def test_room_no_bars(pw):
    for w, h in ((1080, 810), (390, 844)):
        b, pg = open_panel(pw, w, h)
        if w < 600: pg.evaluate("document.getElementById('app').scrollLeft = 10000"); pg.wait_for_timeout(400)
        top, side = _band_brightness(pg, "#roomCard")
        check(f"room {w}: no dark bar at the top (wall colour)", top > 70, top)
        check(f"room {w}: no dark bar at the side (wall colour)", side > 70, side)
        b.close()

def test_no_stray_label_ipad(pw):
    b, pg = open_panel(pw)
    check("polished iPad: no 'Prayer times' label without its row", not pg.is_visible("#prayLab"))
    b.close()

def test_rcol_cards_fill(pw):
    b, pg = open_panel(pw)
    empty = pg.evaluate("""() => ['#ac', '#autos'].map(s => { const c = document.querySelector(s), r = c.getBoundingClientRect(), pb = parseFloat(getComputedStyle(c).paddingBottom);
        const kids = [...c.querySelectorAll('*')].filter(e => getComputedStyle(e).display !== 'none' && e.offsetHeight > 0 && !e.closest('svg') || e.matches('svg#trend'));
        return [s, Math.round(r.bottom - pb - Math.max(...kids.map(e => e.getBoundingClientRect().bottom)))]; })""")
    check("symmetry iPad: right-column cards have <=24px empty at the bottom", all(e[1] <= 24 for e in empty), empty)
    b.close()

def test_phone_weather_even(pw):
    b, pg = open_panel(pw, 390, 844)
    gaps = pg.evaluate("""() => { const kids = [...document.querySelector('#wx').children].filter(e => getComputedStyle(e).display !== 'none' && e.offsetHeight > 0)
        .map(e => e.getBoundingClientRect()); return kids.slice(1).map((r, i) => Math.round(r.top - kids[i].bottom)); }""")
    check("symmetry phone: weather card has no gap >24px inside", all(g <= 24 for g in gaps), gaps)
    b.close()

def test_focus_cards_no_errors(pw):
    for w, h in ((1080, 810), (390, 844)):
        errs = []
        b, pg = open_panel(pw, w, h, errors=errs)
        for f, card in (("ac", "#ac"), ("music", "#music"), ("wx", "#wx"), ("ly", "#lyp")):
            pg.evaluate(f"setFocus('{f}')")
            try: pg.wait_for_function(f"document.querySelector('{card}').classList.contains('big')", timeout=3000); ok = True
            except Exception: ok = False
            check(f"focus {w}: tapping {f} expands it", ok)
        pg.evaluate("setFocus('')"); pg.wait_for_timeout(600)
        check(f"focus {w}: expanding every card raises no error", not errs, errs[:2])
        b.close()

def test_room_temp_sanity(pw):
    b, pg = open_panel(pw)
    pg.evaluate("""() => { const id = __panel.climate; const s = __panel.S[id]; __panel.applyStateChange(id, {...s, attributes: {...s.attributes, current_temperature: 61}}); }""")
    pg.wait_for_timeout(300)
    check("AC: impossible room temperature (61°) is hidden", "61" not in pg.inner_text("#tSub"), pg.inner_text("#tSub"))
    pg.evaluate("""() => { const id = __panel.climate; const s = __panel.S[id]; __panel.applyStateChange(id, {...s, attributes: {...s.attributes, current_temperature: 26}}); }""")
    pg.wait_for_timeout(300)
    check("AC: normal room temperature still shown", "Room 26°" in pg.inner_text("#tSub"), pg.inner_text("#tSub"))
    b.close()

NAMED = "[...document.querySelectorAll('.app *')].filter(e => getComputedStyle(e).viewTransitionName !== 'none').map(e => e.id || e.className)"

def test_expand_animates_one_column(pw):
    b, pg = open_panel(pw)
    pg.evaluate(f"""() => {{ window.__vtNames = []; const orig = document.startViewTransition.bind(document);
        document.startViewTransition = fn => {{ window.__vtNames.push({NAMED}); return orig(fn); }}; }}""")
    for f, must in (("music", "music"), ("ac", "ac")):
        pg.evaluate(f"setFocus('{f}')"); pg.wait_for_timeout(700)
        names = pg.evaluate("window.__vtNames[window.__vtNames.length - 1]")
        check(f"expand {f}: only its column is animated (<=3 cards)", 0 < len(names) <= 3 and must in names, names)
        pg.evaluate("setFocus('')"); pg.wait_for_timeout(700)
    check("expand: nothing left named afterwards", pg.evaluate(f"{NAMED}.length") == 0, pg.evaluate(NAMED))
    b.close()
