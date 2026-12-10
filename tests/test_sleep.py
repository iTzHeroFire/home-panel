from helpers import open_panel, check

def _drift(pg):
    return pg.evaluate("(() => { const d = document.querySelector('#idle .drift'); return d ? d.getAnimations().filter(a => a.playState === 'running').length : -1; })()")

def test_sleep_content(pw):
    b, pg = open_panel(pw)
    pg.evaluate("sleep()"); pg.wait_for_timeout(1500)
    check("sleep: clock shown", pg.inner_text("#iClock").strip() != "")
    check("sleep: date shown", pg.inner_text("#iDate").strip() != "")
    p = pg.inner_text("#iPray")
    check("sleep: next-prayer pill", pg.is_visible("#iPray") and " in " in p.replace("\n", " ") and any(n in p for n in ("Fajr", "Dhuhr", "Asr", "Maghrib", "Isha")), p)
    check("sleep: 5 prayer times, next one highlighted", pg.locator("#iPrays > span").count() == 5 and pg.locator("#iPrays > span.nx").count() == 1)
    st = pg.inner_text("#iSum")
    check("sleep: status row has lights, AC, weather, music", all(x in st for x in ("light", "AC", "°", "Late night drive")), st)
    b.close()

def test_clock_centered(pw):
    b, pg = open_panel(pw)
    pg.evaluate("sleep()"); pg.wait_for_timeout(1500)
    off = pg.evaluate("(() => { const r = document.getElementById('iClock').getBoundingClientRect(); return (r.left + r.right) / 2 - innerWidth / 2; })()")
    check("sleep: clock digits centred (AM/PM doesn't push them)", abs(off) <= 2, off)
    b.close()

def test_drift_only_when_asleep(pw):
    b, pg = open_panel(pw)
    check("drift: nothing moves while awake", _drift(pg) == 0, _drift(pg))
    pg.evaluate("sleep()"); pg.wait_for_timeout(300)
    check("drift: drifts while asleep", _drift(pg) == 1, _drift(pg))
    pg.evaluate("wake()"); pg.wait_for_timeout(1600)
    check("drift: stops after waking", _drift(pg) == 0, _drift(pg))
    b.close()
    b, pg = open_panel(pw, reduced_motion="reduce")
    pg.evaluate("sleep()"); pg.wait_for_timeout(300)
    check("drift: never with reduce motion", _drift(pg) == 0, _drift(pg))
    b.close()

def test_sleep_no_overlap(pw):
    for w, h in ((1080, 810), (390, 844)):
        b, pg = open_panel(pw, w, h)
        pg.evaluate("sleep()"); pg.wait_for_timeout(1500)
        r = pg.evaluate("""(() => { const ids = ['iClock', 'iDate', 'iPray', 'iPrays', 'iSum'].map(i => document.getElementById(i).getBoundingClientRect());
            return ids.slice(1).map((r, i) => Math.round(r.top - ids[i].bottom)); })()""")
        check(f"sleep {w}: clock, date, prayer, times and status don't overlap", all(g >= 0 for g in r), r)
        bottom = pg.evaluate("innerHeight - document.getElementById('iSum').getBoundingClientRect().bottom")
        check(f"sleep {w}: status row sits at the bottom", 20 <= bottom <= 80, bottom)
        b.close()

def test_sleep_fades_in(pw):
    b, pg = open_panel(pw)
    pg.evaluate("sleep()")
    dur = pg.evaluate("parseFloat(getComputedStyle(document.getElementById('idle')).transitionDuration)")
    pg.wait_for_timeout(350)
    mid = pg.evaluate("+getComputedStyle(document.getElementById('idle')).opacity")
    check("sleep: fades in slowly (>= 1.5 s)", dur >= 1.5, dur)
    check("sleep: partway through after 0.35 s", 0 < mid < 0.9, mid)
    b.close()

def test_sleep_layers_stay_steady(pw):
    b, pg = open_panel(pw)
    r = pg.evaluate("""() => { const cs = id => getComputedStyle(document.getElementById(id));
        const c = cs('iClock'); return [c.transitionProperty + ' ' + c.transitionDuration, cs('iDrift').willChange, cs('idle').willChange, c.transitionDuration]; }""")
    check("sleep: clock doesn't slide (nothing to settle at the end of the fade)", "transform" not in r[0] and all(float(x.strip()[:-1]) == 0 for x in r[3].split(",")), r)
    check("sleep: drift and fade layers stay composited", "transform" in r[1] and "opacity" in r[2], r)
    b.close()
