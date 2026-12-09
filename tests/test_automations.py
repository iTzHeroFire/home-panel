from helpers import open_panel, check

DRAFTS = """[
 {id:'panel_auto_a', alias:'Morning off', when:{type:'time', at:'06:00', days:['mon','tue','wed','thu','fri','sat','sun']}, onlyIf:[], do:[{type:'everythingOff'}]},
 {id:'panel_auto_b', alias:'Study', when:{type:'time', at:'18:00', days:['mon','tue','wed','thu','fri']}, onlyIf:[{type:'window', after:'17:00', before:'23:00'}], do:[{type:'scene', key:'panel_study'}]},
 {id:'panel_auto_c', alias:'Sunset glow', when:{type:'sun', event:'sunset', offsetMin:-15}, onlyIf:[{type:'state', entity:'light.bedroom_desk', is:'off'}], do:[{type:'light', entity:'light.bedroom_desk', on:true, pct:40, color:{k:2700}}]},
 {id:'panel_auto_d', alias:'Fajr light', when:{type:'prayer', prayer:'Fajr', offsetMin:-10}, onlyIf:[{type:'state', entity:CLIMATE, is:'on'}], do:[{type:'light', entity:'light.bedroom_tapo_l930_bed', on:true, pct:30, color:{rgb:[255,180,120]}}, {type:'notify', message:'Fajr in 10 minutes'}]},
 {id:'panel_auto_e', alias:'Desk follows', when:{type:'device', entity:'light.bedroom_desk', to:'on'}, onlyIf:[], do:[{type:'ac', on:true, temp:24, mode:'cool'}, {type:'music', play:true}, {type:'light', entity:'light.bedroom_tapo_l930_ceiling', on:false}]},
 {id:'panel_auto_f', alias:'AC off', when:{type:'time', at:'07:30', days:['sat','sun']}, onlyIf:[], do:[{type:'ac', on:false}]}
]"""

def test_roundtrip(pw):
    b, pg = open_panel(pw)
    res = pg.evaluate(f"""() => {{ const CLIMATE = __panel.climate; const ds = {DRAFTS};
        const canon = o => JSON.stringify(o, Object.keys(o).sort ? undefined : undefined);
        const sortKeys = v => Array.isArray(v) ? v.map(sortKeys) : v && typeof v === 'object' ? Object.fromEntries(Object.keys(v).sort().map(k => [k, sortKeys(v[k])])) : v;
        return ds.map(d => {{ const back = __panel.fromHA(__panel.toHA(d)); return [d.alias, JSON.stringify(sortKeys(back)) === JSON.stringify(sortKeys(d)), JSON.stringify(sortKeys(back))]; }}); }}""")
    for name, ok, back in res:
        check(f"automations: round trip '{name}'", ok, back)
    b.close()

def test_existing_ac_off_editable(pw):
    b, pg = open_panel(pw)
    d = pg.evaluate("""() => __panel.fromHA({ id: 'panel_ac_off_0730', alias: 'Panel · AC off at 7:30 AM', description: 'Created by the wall panel',
        triggers: [{ trigger: 'time', at: '07:30:00' }],
        conditions: [{ condition: 'not', conditions: [{ condition: 'state', entity_id: __panel.climate, state: 'off' }] }],
        actions: [{ action: 'climate.set_hvac_mode', target: { entity_id: __panel.climate }, data: { hvac_mode: 'off' } }], mode: 'single' })""")
    check("automations: existing 7:30 AC off is editable", d is not None and d["when"] == {"type": "time", "at": "07:30", "days": ["mon","tue","wed","thu","fri","sat","sun"]} and d["do"] == [{"type": "ac", "on": False}], d)
    old = pg.evaluate("""() => __panel.fromHA({ id: 'x', alias: 'Old style', trigger: [{ platform: 'time', at: '05:00:00' }], condition: [], action: [{ service: 'light.turn_off', target: { entity_id: 'light.bedroom_desk' } }] })""")
    check("automations: old-style config (platform/service) also parses", old is not None and old["do"][0]["type"] == "light", old)
    b.close()

def test_unknown_is_readonly(pw):
    b, pg = open_panel(pw)
    check("automations: template trigger can't be represented", pg.evaluate("__panel.fromHA({id:'t', alias:'T', triggers:[{trigger:'template', value_template:'{{ true }}'}], conditions:[], actions:[{action:'light.turn_off', target:{entity_id:'light.bedroom_desk'}}]})") is None)
    pg.evaluate("""() => { __panel.demoAutos['hand_made'] = {id:'hand_made', alias:'Hand made', triggers:[{trigger:'template', value_template:'{{ true }}'}], conditions:[], actions:[{action:'light.turn_off', target:{entity_id:'light.bedroom_desk'}}]};
        __panel.applyStateChange('automation.hand_made', {entity_id:'automation.hand_made', state:'on', attributes:{id:'hand_made', friendly_name:'Hand made'}}); }""")
    pg.wait_for_timeout(300)
    pg.evaluate("__panel.autoApiLog.length = 0; openAutomationEditor('automation.hand_made')")
    pg.wait_for_timeout(400)
    body = pg.inner_text("#sheetBody")
    check("automations: hand-written automation opens read-only", "Made in Home Assistant" in body and pg.locator("#aSave").count() == 0, body[:200])
    check("automations: read-only never sends a save", not any(c[0] == "POST" for c in pg.evaluate("__panel.autoApiLog")))
    b.close()

def test_next_run(pw):
    b, pg = open_panel(pw)
    r = pg.evaluate("""() => { const sat = new Date(2026, 11, 12, 10, 0);       // Saturday 12 Dec 2026, 10:00
        const a = __panel.nextRun({when:{type:'time', at:'18:00', days:['mon','tue','wed','thu','fri']}}, sat);
        const now = new Date(); now.setHours(23, 0, 0, 0);
        const p = __panel.nextRun({when:{type:'prayer', prayer:'Fajr', offsetMin:-10}}, now);
        return [a && a.getDay(), a && a.getHours(), a && a.getDate(), p && p.getHours(), p && p.getMinutes(), p && (p - now) / 3600000]; }""")
    check("automations: weekdays 6 PM from Saturday -> Monday 6 PM", r[0] == 1 and r[1] == 18 and r[2] == 14, r)
    check("automations: Fajr -10 min at 11 PM -> 4:54 tomorrow", r[3] == 4 and r[4] == 54 and 0 < r[5] < 7, r)
    b.close()

def test_ui_flow(pw):
    errs = []
    b, pg = open_panel(pw, errors=errs)
    pg.click("#autosManage"); pg.wait_for_timeout(400)
    check("automations UI: list shows the 7:30 AC off with its next run", "AC off" in pg.inner_text("#sheetBody") and "Next" in pg.inner_text("#sheetBody"))
    pg.click("#sheetBody [data-new]"); pg.wait_for_timeout(300)
    pg.fill("#aTime", "06:00")
    pg.click("#sheetBody [data-addact]"); pg.wait_for_timeout(200)
    pg.click("#sheetBody [data-act='everythingOff']"); pg.wait_for_timeout(200)
    pg.click("#aSave"); pg.wait_for_timeout(500)
    body = pg.inner_text("#sheetBody")
    check("automations UI: saved automation appears in the list", "Everything off at 6:00 AM" in body, body[:300])
    check("automations UI: save went to Home Assistant", any(c[0] == "POST" for c in pg.evaluate("__panel.autoApiLog")))
    row = pg.locator("#sheetBody .arow", has_text="Everything off at 6:00 AM")
    tg = row.locator(".tgl"); was = "on" in (tg.get_attribute("class") or "")
    tg.click(); pg.wait_for_timeout(300)
    row = pg.locator("#sheetBody .arow", has_text="Everything off at 6:00 AM")
    check("automations UI: toggle flips it", ("on" in (row.locator(".tgl").get_attribute("class") or "")) != was)
    row.locator(".grow").click(); pg.wait_for_timeout(300)
    pg.click("#aDelete"); pg.wait_for_timeout(200)
    check("automations UI: delete asks to confirm first", "Tap again" in pg.inner_text("#aDelete"))
    pg.click("#aDelete"); pg.wait_for_timeout(500)
    check("automations UI: confirmed delete removes it", "Everything off at 6:00 AM" not in pg.inner_text("#sheetBody"))
    check("automations UI: no errors", not errs, errs[:2])
    b.close()

def test_color_choice(pw):
    b, pg = open_panel(pw)
    pg.evaluate("openAutomationEditor(null)"); pg.wait_for_timeout(200)
    pg.click("#sheetBody [data-addact]"); pg.click("#sheetBody [data-act='light']"); pg.wait_for_timeout(200)
    pg.locator("#sheetBody .chip", has_text="Purple").click(); pg.wait_for_timeout(200)
    a = pg.evaluate("__panel.toHA({id:'x', alias:'x', ...JSON.parse(JSON.stringify(window.__adraft()))}).actions[0]")
    check("automations: picking Purple saves an RGB colour", a.get("data", {}).get("rgb_color") == [160, 80, 255], a)
    pg.locator("#sheetBody .chip", has_text="Warm").click(); pg.wait_for_timeout(200)
    a = pg.evaluate("__panel.toHA({id:'x', alias:'x', ...JSON.parse(JSON.stringify(window.__adraft()))}).actions[0]")
    check("automations: picking Warm saves a colour temperature", a.get("data", {}).get("color_temp_kelvin") == 2700 and "rgb_color" not in a.get("data", {}), a)
    b.close()
