from helpers import open_panel, check

def _reset(pg):
    pg.evaluate("__panel.renderLog.length = 0")

def test_unrelated_change_does_no_render(pw):
    b, pg = open_panel(pw)
    _reset(pg)
    pg.evaluate("__panel.applyStateChange('sun.sun', {entity_id:'sun.sun', state:'below_horizon', attributes:{}})")
    pg.wait_for_timeout(400)
    check("speed: unrelated entity renders nothing", pg.evaluate("__panel.renderLog.length") == 0, pg.evaluate("__panel.renderLog"))
    b.close()

def test_light_change_renders_lights_only(pw):
    b, pg = open_panel(pw)
    _reset(pg)
    pg.evaluate("""() => { const s = JSON.parse(JSON.stringify(__panel.S['light.bedroom_desk']));
      s.state = 'on'; s.attributes.brightness = Math.round(255 * 0.42);
      __panel.applyStateChange('light.bedroom_desk', s); }""")
    pg.wait_for_function("__panel.renderLog.includes('renderLights')", timeout=3000)
    log = pg.evaluate("__panel.renderLog")
    check("speed: light change runs renderLights", "renderLights" in log, log)
    check("speed: light change skips renderWeather", "renderWeather" not in log, log)
    check("speed: desk tile shows 42%", "42%" in pg.inner_text("#L3 .ls"), pg.inner_text("#L3 .ls"))
    b.close()

def test_entity_list(pw):
    b, pg = open_panel(pw)
    pg.evaluate("""() => { __panel.S['automation.panel_ac_off_at_7_30_am'] = {entity_id:'automation.panel_ac_off_at_7_30_am', state:'on', attributes:{id:'panel_ac_off_0730'}};
      __panel.S['sun.sun'] = {entity_id:'sun.sun', state:'above_horizon', attributes:{}};
      __panel.S['binary_sensor.bedroom_desk_cloud_connection'] = {entity_id:'binary_sensor.bedroom_desk_cloud_connection', state:'on', attributes:{}}; }""")
    ids = pg.evaluate("__panel.panelEntityIds()")
    check("entities: includes automations", "automation.panel_ac_off_at_7_30_am" in ids)
    check("entities: includes lights + climate + media", all(any(i.startswith(d) for i in ids) for d in ("light.", "climate.", "media_player.")), ids)
    check("entities: excludes sun", "sun.sun" not in ids)
    check("entities: excludes cloud connection", "binary_sensor.bedroom_desk_cloud_connection" not in ids)
    pg.evaluate("__panel.S['automation.new_one'] = {entity_id:'automation.new_one', state:'on', attributes:{}}; __panel.resubscribeEntities()")
    check("entities: resubscribe picks up new automation", "automation.new_one" in pg.evaluate("__panel.subscribedIds"))
    b.close()

def test_refetch_drops_stale_automations(pw):
    b, pg = open_panel(pw)
    r = pg.evaluate("""() => { __panel.S['automation.guessed_name'] = {entity_id:'automation.guessed_name', state:'on', attributes:{id:'panel_auto_x', friendly_name:'X'}};
        const live = Object.values(__panel.S).filter(s => s.entity_id !== 'automation.guessed_name');
        live.push({entity_id:'automation.real_name', state:'on', attributes:{id:'panel_auto_x', friendly_name:'X'}});
        __panel.mergeStates(live); return [!!__panel.S['automation.guessed_name'], !!__panel.S['automation.real_name'], !!__panel.S['light.bedroom_desk']]; }""")
    check("refetch: a guessed automation id that HA doesn't have is dropped", r[0] is False, r)
    check("refetch: the real automation is added", r[1] is True, r)
    check("refetch: other entities are kept", r[2] is True, r)
    b.close()

def test_real_update_clears_pending_tap(pw):
    b, pg = open_panel(pw)
    r = pg.evaluate("""() => { const id = 'light.bedroom_tapo_l930_ceiling';
        __panel.S[id] = {...__panel.S[id], state: 'on', _opt: true};                      // what a tap does before HA answers
        __panel.onEntities({c: {[id]: {'+': {s: 'on', lc: Date.now() / 1000}}}});           // HA confirms it's on
        return [__panel.S[id].state, '_opt' in __panel.S[id]]; }""")
    check("lights: HA's confirmation clears the pending tap", r == ["on", False], r)
    b.close()
