import { mkdir, readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";

const [port, origin, output, mode = "full"] = process.argv.slice(2);
const pages = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
const ws = new WebSocket(pages.find(page => page.type === "page").webSocketDebuggerUrl);
await new Promise(resolve => ws.addEventListener("open", resolve, { once: true }));
let sequence = 0;
const pending = new Map();
const errors = [];
ws.addEventListener("message", event => {
  const data = JSON.parse(event.data);
  if (data.method === "Runtime.exceptionThrown") errors.push(data.params.exceptionDetails);
  if (pending.has(data.id)) {
    const { resolve, reject } = pending.get(data.id);
    pending.delete(data.id);
    data.error ? reject(new Error(JSON.stringify(data.error))) : resolve(data.result);
  }
});
function cdp(method, params = {}) {
  const id = ++sequence;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
}
async function evaluate(expression) {
  const result = await cdp("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description || JSON.stringify(result.exceptionDetails));
  return result.result.value;
}
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
async function waitFor(expression) {
  for (let i = 0; i < 200; i++) {
    if (await evaluate(expression)) return;
    await delay(50);
  }
  throw new Error(`Timeout: ${expression}`);
}
const checks = [];
const measurements = {};
// "057b" mode (iteration only) records failures and keeps going; every other mode stops at the first one.
const failures = [];
function check(value, label) {
  if (!value) {
    if (mode !== "057b") throw new Error(`FAILED ${label}`);
    failures.push(label);
    console.error(`FAILED ${label}`);
    return;
  }
  checks.push(label);
}
async function screenshot(name) {
  await evaluate("Promise.all([...document.images].filter(i=>i.getAttribute('src')).map(i=>i.decode().catch(()=>{})))");
  await delay(120);
  const result = await cdp("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
  await writeFile(join(output, `${name}.png`), Buffer.from(result.data, "base64"));
}
async function viewport(width, height) {
  await cdp("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: width < 768 });
  await waitFor(`innerWidth===${width} && innerHeight===${height}`);
}
const VIEWS = [["desktop", 1280, 800], ["mobile", 375, 812]];

async function baselineRun() {
  // 057b: the pre-057 client (served via --baseline-client) with the 3- and 4-enemy fights.
  for (const count of [3, 4]) {
    for (const [width, height] of [[1280, 800], [375, 812], [320, 640]]) {
      await viewport(width, height);
      await evaluate(`show(fx.crowd${count}.busy, 'skill')`);
      measurements[`baseline-${count}-${width}x${height}`] = await evaluate("layout()");
      await screenshot(`enemies${count}-${width}x${height}`);
    }
  }
}

// 057b: every probe runs after the page's own re-fits (render, resize, tab switch, log toggle) have settled.
const frame = () => evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))");
const DUO = [["2-plain", "fx.plain"], ["2-statuses", "fx.statuses.session"], ["2-charging", "fx.charge.steps[0].session"]];
const CROWDS = [["3-plain", "fx.crowd3.plain"], ["3-busy", "fx.crowd3.busy"], ["4-plain", "fx.crowd4.plain"], ["4-busy", "fx.crowd4.busy"]];
const visibleBadges = row => `(() => { const r=document.querySelector(${JSON.stringify(row)}); const tops=[...r.children].filter(n=>n.getClientRects().length).map(n=>Math.round(n.getBoundingClientRect().top));
  return {shown:[...r.querySelectorAll('.combat-status')].filter(b=>b.getClientRects().length).map(b=>b.dataset.summary), more:r.querySelector('.status-more')?.textContent || '',
    total:r.querySelectorAll('.combat-status').length, lines:new Set(tops).size}; })()`;
// Compact record of a layout probe for checks.json.
const brief = m => ({ enemies: m.enemies.map(e => [Math.round(e.box.top), Math.round(e.box.bottom), Math.round(e.portrait)]), player: [Math.round(m.player.box.top), Math.round(m.player.box.bottom)],
  log: [Math.round(m.log.box.top), Math.round(m.log.box.bottom), m.log.whole], deckTop: Math.round(m.deck.top), actionRows: m.actionRows, arenaScroll: m.arenaScroll });
async function tabsOf() { return evaluate("[...els.combatActionTabs.querySelectorAll('[data-combat-tab]')].map(t=>t.dataset.combatTab)"); }
async function clickTab(tab) { await evaluate(`els.combatActionTabs.querySelector('[data-combat-tab=${tab}]').click()`); await frame(); }

async function run057b() {
  // B1 (F1): the same status state shows the same badges whatever order renders and re-fits ran in.
  for (const [width, height, source] of [[1280, 800, "fx.statuses.session"], [1280, 800, "fx.crowd4.busy"], [375, 812, "fx.statuses.session"], [375, 812, "fx.crowd4.busy"]]) {
    for (const [tab, other] of [["attack", "skill"], ["skill", "attack"]]) {
      await viewport(width, height);
      await evaluate(`show(${source}, '${tab}')`);
      await frame();
      const steps = [["first render", await evaluate(visibleBadges("#combatPlayerStatuses"))]];
      await viewport(1920, 1080); await viewport(width, height); await frame();
      steps.push(["window resized", await evaluate(visibleBadges("#combatPlayerStatuses"))]);
      await clickTab(other);
      steps.push([`tab ${other}`, await evaluate(visibleBadges("#combatPlayerStatuses"))]);
      await clickTab(tab);
      steps.push([`back to ${tab}`, await evaluate(visibleBadges("#combatPlayerStatuses"))]);
      if (width < 768) {
        for (const label of ["log expanded", "log collapsed"]) { await evaluate("els.combatLogToggle.click()"); await frame(); steps.push([label, await evaluate(visibleBadges("#combatPlayerStatuses"))]); }
      }
      await evaluate("fitStatusRows(els.combatScreen); fitStatusRows(els.combatScreen)");
      steps.push(["refit twice", await evaluate(visibleBadges("#combatPlayerStatuses"))]);
      const name = `B1 ${width}x${height} ${source} ${tab}`;
      measurements[name] = steps;
      const keys = steps.map(([, v]) => JSON.stringify([v.shown, v.more]));
      check(new Set(keys).size === 1, `${name}: same visible badges at every step ${JSON.stringify(steps.map(([k, v]) => [k, v.shown.length, v.more]))}`);
      if (width >= 768) check(steps.every(([, v]) => v.shown.length === v.total && v.total === 3 && !v.more), `${name}: all 3 player statuses visible, no +N`);
      else check(steps.every(([, v]) => v.lines === 1 && (v.shown.length === v.total ? !v.more : v.more === `+${v.total - v.shown.length}`)), `${name}: one line, overflow as +N`);
    }
  }
  await viewport(1280, 800);
  await evaluate("show(fx.crowd4.busy, 'skill')");
  await screenshot("b1-4enemies-statuses-skill-1280x800");

  // B2 (F2): desktop with 2-4 enemies on every tab.
  for (const [width, height] of [[1280, 800], [1920, 1080], [1024, 768]]) {
    await viewport(width, height);
    for (const [name, source] of [...DUO, ...CROWDS]) {
      await evaluate(`show(${source})`);
      for (const tab of await tabsOf()) {
        await clickTab(tab);
        const m = await evaluate("layout()");
        const label = `B2 ${width}x${height} ${name} ${tab}`;
        measurements[label] = brief(m);
        const count = m.enemies.length;
        check(m.arenaClear && m.enemies.every(e => e.clearOfDeck) && m.player.clearOfDeck && m.log.clearOfDeck, `${label}: battle area, enemy cards, player card and log clear of the command deck`);
        if (width === 1024) continue;
        check(m.enemies.every(e => e.inView) && m.player.inView, `${label}: every enemy card and the player card inside the viewport`);
        check(Math.max(...m.enemies.map(e => e.box.top)) - Math.min(...m.enemies.map(e => e.box.top)) <= 1, `${label}: ${count} enemy cards in one row`);
        const heights = m.enemies.map(e => e.portrait);
        check(Math.max(...heights) - Math.min(...heights) <= 1 && Math.min(...heights) >= 96, `${label}: enemy portraits equal and >= 96px (${heights.map(h => h.toFixed(1))})`);
        check(m.enemies.every(e => e.inside), `${label}: HP bar, status row and charge warning inside every card`);
        const need = Math.min(count <= 2 ? 2 : 1, m.log.entries);
        check(width !== 1280 || m.log.whole >= need, `${label}: ${m.log.whole} whole log entries (need ${need})`);
        check(m.log.whole >= 1, `${label}: at least one whole log entry`);
        check(m.arenaScroll.scroll <= m.arenaScroll.client + 1, `${label}: battle area has no vertical scroll ${JSON.stringify(m.arenaScroll)}`);
      }
      await clickTab("skill");
      if (name !== "2-plain" && name !== "2-charging") await screenshot(`b2-${name}-${width}x${height}`);
    }
  }

  // B3 (F3): narrow screens with 2-4 enemies, with and without statuses.
  for (const [width, height] of [[375, 812], [320, 640]]) {
    await viewport(width, height);
    for (const [name, source] of [...DUO, ...CROWDS]) {
      for (const tab of ["attack", "skill"]) {
        await evaluate(`show(${source}, '${tab}')`);
        await frame();
        const m = await evaluate("layout()");
        const label = `B3 ${width}x${height} ${name} ${tab}`;
        measurements[label] = brief(m);
        const count = m.enemies.length;
        check(m.player.bars.length === 3 && m.player.bars.every(Boolean), `${label}: player HP/MP/SP in view and uncovered ${JSON.stringify(m.player.bars)}`);
        if (width === 375) {
          check(m.enemies.every(e => e.name && e.hp), `${label}: every enemy name and HP bar in view and uncovered ${JSON.stringify(m.enemies.map(e => [e.name, e.hp]))}`);
          check(m.enemies.every(e => e.inside && e.unscrolled), `${label}: status row and charge warning whole inside every card, no scrolling ${JSON.stringify(m.enemies.map(e => [e.inside, e.unscrolled]))}`);
        }
        const need = Math.min(width === 375 && count <= 2 ? 2 : 1, m.actionRowsTotal);
        check(m.actionRows >= need, `${label}: ${m.actionRows} whole action rows (need ${need})`);
        check(m.noHorizontal, `${label}: no horizontal overflow`);
      }
      if (name !== "2-plain") await screenshot(`b3-${name}-${width}x${height}`);
    }
  }

  // B4 (F4): one name tag per enemy skill; a lone skill keeps its hit chance and element.
  await viewport(1280, 800);
  for (const source of ["fx.skill_row", "fx.crowd4.busy"]) {
    await evaluate(`show(${source})`);
    const rows = await evaluate(`${source}.combat.enemies.map(e => { const c=enemyCard(e.id); const row=c.querySelector('.enemy-skill-tags');
      const tags=row ? [...row.children] : []; const names=tags.filter(t=>t.classList.contains('skill-name')); const more=tags.find(t=>t.classList.contains('skill-more'));
      return {id:e.id, skills:(e.skills||[]).map(s=>({name:s.name, damage:s.damage, ratio:s.damage_max_hp_ratio, accuracy:s.accuracy, element:s.element ? elementLabel(s.element) : '', description:displayText(s.description||'')})),
        names:names.map(n=>n.textContent), titles:names.map(n=>n.title), more:more ? Number(more.textContent.slice(1)) : 0, others:tags.filter(t=>!t.classList.contains('skill-name') && t!==more).map(t=>t.textContent)}; })`);
    measurements[`B4 ${source}`] = rows;
    for (const row of rows) {
      const label = `B4 ${source} ${row.id} (${row.skills.length} skills)`;
      check(row.names.length + row.more === row.skills.length && row.names.length <= 4, `${label}: ${row.names.length} names + ${row.more} folded = skill count`);
      check(row.names.every((n, i) => n === row.skills[i].name), `${label}: names in skill order`);
      check(row.titles.every((t, i) => { const s = row.skills[i]; return (!s.description || t.includes(s.description)) && (s.accuracy === undefined || t.includes(`命中 ${s.accuracy}%`)) && (!s.element || t.includes(s.element)); }),
        `${label}: every name tag's title has description, hit chance and element`);
      if (row.skills.length === 1) {
        const s = row.skills[0];
        const power = s.damage && String(s.damage) !== "0" ? `威力 ${s.damage}` : !s.damage && Number(s.ratio) > 0 ? `威力 最大HPの${Math.round(s.ratio * 100)}%` : "";
        const expect = [power, s.accuracy !== undefined ? `命中 ${s.accuracy}%` : "", s.element].filter(Boolean);
        check(JSON.stringify(row.others) === JSON.stringify(expect), `${label}: lone skill shows name, power, hit and element ${JSON.stringify(row.others)}`);
      } else check(row.others.length === 0, `${label}: several skills show names only`);
    }
    if (source === "fx.skill_row") await screenshot("b4-skill-tags-1280x800");
  }
  // Minor: a long charged move name may wrap but stays inside its card.
  for (const [width, height] of [[1280, 800], [375, 812], [320, 640]]) {
    await viewport(width, height);
    await evaluate(`(() => { const s=structuredClone(fx.charge.steps[0].session); const e=s.combat.enemies.find(x=>x.charging);
      e.charging.ability.name='超長い名前の技能弐 ― 地獄の業火連撃乱舞ABCDEFGHIJKLMNOP'; show(s); })()`);
    const ok = await evaluate(`(() => { const n=document.querySelector('.combat-charge'); const c=n.closest('.combat-enemy').getBoundingClientRect(); const b=n.getBoundingClientRect();
      return b.left>=c.left-.5 && b.right<=c.right+.5 && n.scrollWidth<=n.clientWidth+1 && noOverflow(); })()`);
    check(ok, `minor ${width}x${height}: long charged move name wraps inside its card`);
  }
}

// 057c helpers: real pointer and key input through CDP.
async function pointerClick(expression) {
  // Like a player, scroll the target into view first (the enemy area may scroll at 320x640).
  const p = await evaluate(`(() => { const n=(${expression}); n.scrollIntoView({block:'nearest'}); const r=n.getBoundingClientRect(); return {x:r.left+r.width/2, y:r.top+r.height/2}; })()`);
  await cdp("Input.dispatchMouseEvent", { type: "mouseMoved", ...p });
  await cdp("Input.dispatchMouseEvent", { type: "mousePressed", ...p, button: "left", clickCount: 1 });
  await cdp("Input.dispatchMouseEvent", { type: "mouseReleased", ...p, button: "left", clickCount: 1 });
  await frame();
}
const KEYS = { Tab: 9, Enter: 13, Escape: 27, " ": 32 };
async function press(key) {
  const code = KEYS[key];
  const name = key === " " ? "Space" : key;
  await cdp("Input.dispatchKeyEvent", { type: "rawKeyDown", key, code: name, windowsVirtualKeyCode: code, nativeVirtualKeyCode: code });
  if (key === "Enter" || key === " ") await cdp("Input.dispatchKeyEvent", { type: "char", key, text: key === "Enter" ? "\r" : " " });
  await cdp("Input.dispatchKeyEvent", { type: "keyUp", key, code: name, windowsVirtualKeyCode: code, nativeVirtualKeyCode: code });
  await frame();
}

const PLACEHOLDER = String.fromCharCode(0x3010, 0x4EEE, 0x3011);
async function run057c() {
  // Fixtures built in the page from engine snapshots; descriptions and extra skills are in-memory additions.
  await evaluate(`(() => {
    const mark = placeholder;
    const busy = structuredClone(fx.crowd4.busy);
    const golem = busy.combat.enemies[0];
    const pool = fx.skill_row.combat.enemies[2].skills;
    golem.skills = [...golem.skills, ...structuredClone(pool.slice(0, 3))];
    golem.skills[0].description = mark + '赤熱した拳で殴りつける。';
    golem.skills[1].description = '結晶から熱線を放つ。';
    window.fxDetail = busy;
    const lone = structuredClone(fx.crowd4.busy); lone.combat.enemies[1].skills = [structuredClone(fx.lone_skill)];
    window.fxLone = lone;
    const duo = source => { const s = structuredClone(source); s.combat.enemies = s.combat.enemies.slice(0, 2); return s; };
    window.fxDuoBusy = duo(fx.crowd4.busy);
    window.fxDuoHeavy = duo(fx.crowd4.heavy);
    const long = duo(fx.crowd4.plain);
    long.combat.enemies[0].skills = ['とても長い名前の技能その壱の大断ち撃','超長い名前の技能弐 ― 地獄の業火連撃乱舞','ABCDEFGHIJKLMNOP','四つ目の技','五つ目の技']
      .map((name, i) => ({id:'long'+i, name, kind:'attack', damage:'1d8', accuracy:90, element:'physical', description:'説明'+i}));
    window.fxDuoLong = long;
    window.detailState = () => { const p=document.querySelector('#combatSkillDetail'); const open=p && !p.hidden;
      const deck=document.querySelector('.combat-command-deck').getBoundingClientRect(); const r=open ? p.getBoundingClientRect() : null;
      return {open, text: open ? p.innerText : '', items: open ? p.querySelectorAll('.skill-detail-item').length : 0,
        inView: !!r && r.left>=-.5 && r.top>=-.5 && r.right<=innerWidth+.5 && r.bottom<=innerHeight+.5, clearOfDeck: !!r && !hits(r, deck),
        expanded: [...document.querySelectorAll('[data-skill-detail][aria-expanded=true]')].length, panels: document.querySelectorAll('.combat-skill-detail:not([hidden])').length,
        target: state.combatTargetId, selected: document.querySelector('.combat-enemy.selected')?.dataset.combatTarget || '', round: els.combatRound.textContent, busy: state.combatBusy}; };
  })()`);

  // D1 (C1): skill detail opens from a name tag or "+N", shows the skill's data, closes three ways, never acts.
  for (const [width, height] of [[1280, 800], [375, 812], [320, 640]]) {
    await viewport(width, height);
    await evaluate("show(fxDetail, 'skill')");
    const golemTag = i => `enemyCard(fxDetail.combat.enemies[0].id).querySelector('[data-skill-detail="${i}"]')`;
    const before = await evaluate("detailState()");
    await evaluate("window.actions=0; window.realSubmit=submitCombatAction; submitCombatAction=(...a)=>{window.actions++;}");
    for (const index of [0, 1]) {
      await evaluate("closeSkillDetail()");
      await pointerClick(golemTag(index));
      const d = await evaluate("detailState()");
      const skill = await evaluate(`(() => { const s=fxDetail.combat.enemies[0].skills[${index}]; return {name:displayText(s.name), description:displayText(s.description||''),
        tags:[s.damage ? '威力 '+s.damage : '', s.accuracy!==undefined ? '命中 '+s.accuracy+'%' : '', s.element ? elementLabel(s.element) : ''].filter(Boolean)}; })()`);
      const label = `D1 ${width}x${height} skill ${index} (${skill.name})`;
      measurements[label] = d;
      check(d.open && d.items === 1 && d.expanded === 1, `${label}: detail opens for the tapped tag`);
      check(d.text.includes(skill.name) && (!skill.description || d.text.includes(skill.description)) && skill.tags.every(t => d.text.includes(t)), `${label}: name, description and power/hit/element match the data ${JSON.stringify(skill)}`);
      check(!d.text.includes(PLACEHOLDER), `${label}: no placeholder prefix`);
      check(d.inView && d.clearOfDeck, `${label}: detail inside the viewport and clear of the command deck`);
      check(d.target === before.target && d.selected === before.selected && d.round === before.round && !d.busy, `${label}: target ${d.target} and round ${d.round} unchanged`);
      if (index === 0) await screenshot(`d1-skill-${width}x${height}`);
    }
    // Opening another tag replaces the first; then the three ways to close.
    check((await evaluate("detailState()")).panels === 1, `D1 ${width}x${height}: one detail at a time`);
    await pointerClick(golemTag(1));
    check(!(await evaluate("detailState()")).open, `D1 ${width}x${height}: tapping the same tag closes it`);
    await pointerClick(golemTag(0));
    await pointerClick("els.combatTitle");
    check(!(await evaluate("detailState()")).open, `D1 ${width}x${height}: tapping elsewhere closes it`);
    await pointerClick(golemTag(0));
    await press("Escape");
    check(!(await evaluate("detailState()")).open, `D1 ${width}x${height}: Escape closes it`);
    await pointerClick(golemTag("rest"));
    const more = await evaluate("detailState()");
    const rest = await evaluate("fxDetail.combat.enemies[0].skills.slice(4).map(s=>displayText(s.name))");
    measurements[`D1 ${width}x${height} rest`] = more;
    check(more.open && more.items === rest.length && rest.every(n => more.text.includes(n)), `D1 ${width}x${height}: "+${rest.length}" lists the folded skills`);
    check(more.inView && more.clearOfDeck, `D1 ${width}x${height}: "+N" detail inside the viewport and clear of the command deck`);
    await screenshot(`d1-more-${width}x${height}`);
    await evaluate("closeSkillDetail()");
    // Keyboard: Tab from the card to the first skill tag, Enter opens.
    await evaluate("enemyCard(fxDetail.combat.enemies[0].id).focus()");
    let reached = false;
    for (let i = 0; i < 12 && !reached; i++) { await press("Tab"); reached = await evaluate("document.activeElement?.dataset?.skillDetail === '0'"); }
    check(reached, `D1 ${width}x${height}: Tab reaches the first skill tag`);
    await press("Enter");
    const keyed = await evaluate("detailState()");
    check(keyed.open && keyed.items === 1, `D1 ${width}x${height}: Enter on the focused tag opens the detail`);
    check(await evaluate("window.actions === 0"), `D1 ${width}x${height}: no combat action submitted`);
    await evaluate("submitCombatAction=window.realSubmit; closeSkillDetail()");
  }
  await viewport(1280, 800);
  await evaluate("show(fxDetail, 'skill')");
  await evaluate("enemyCard(fxDetail.combat.enemies[0].id).querySelector('[data-skill-detail=\"0\"]').click()");
  await evaluate("show(fxDetail, 'skill')");
  check(!(await evaluate("detailState()")).open, "D1: re-render closes the detail");

  // D2 (C2): a lone skill shows name, power, hit and element; nothing truncated in four narrow cards.
  for (const [width, height] of [[1280, 800], [375, 812], [320, 640]]) {
    await viewport(width, height);
    await evaluate("show(fxLone, 'skill')");
    const lone = await evaluate(`(() => { const e=fxLone.combat.enemies[1]; const c=enemyCard(e.id); const s=e.skills[0]; const row=c.querySelector('.enemy-skill-tags');
      const tags=[...row.children]; const card=c.getBoundingClientRect();
      return {texts:tags.map(t=>t.textContent), expected:[displayText(s.name), '威力 '+s.damage, '命中 '+s.accuracy+'%', elementLabel(s.element)],
        whole:tags.every(t=>t.scrollWidth<=t.clientWidth+1 && t.getBoundingClientRect().right<=card.right+.5 && t.getBoundingClientRect().left>=card.left-.5), overflow:noOverflow()}; })()`);
    measurements[`D2 ${width}x${height}`] = lone;
    check(JSON.stringify(lone.texts) === JSON.stringify(lone.expected), `D2 ${width}x${height}: lone skill tags ${JSON.stringify(lone.texts)}`);
    check(lone.whole && lone.overflow, `D2 ${width}x${height}: tags wrap inside the card, nothing truncated or overflowing`);
    if (width === 375) await screenshot("d2-lone-skill-375x812");
  }

  // D3 (C3): two enemies, one charging, statuses everywhere: no arena scroll at 1280x800 on both tabs.
  await viewport(1280, 800);
  for (const [name, source, all] of [["e2-chg-st3", "fxDuoBusy", true], ["e2-st10-chg", "fxDuoHeavy", false], ["e2-long", "fxDuoLong", true]]) {
    for (const tab of ["attack", "skill"]) {
      await evaluate(`show(${source}, '${tab}')`);
      await frame();
      const m = await evaluate("layout()");
      const p = await evaluate(`(() => { const a=document.querySelector('.combat-arena').getBoundingClientRect(), r=document.querySelector('.player-combatant').getBoundingClientRect();
        return {inside:r.top>=a.top-.5 && r.bottom<=a.bottom+.5, badges:${visibleBadges("#combatPlayerStatuses")}}; })()`);
      const label = `D3 1280x800 ${name} ${tab}`;
      measurements[label] = { ...brief(m), player: p };
      check(m.arenaScroll.scroll <= m.arenaScroll.client, `${label}: no arena scroll ${JSON.stringify(m.arenaScroll)}`);
      check(p.inside && m.player.bars.every(Boolean), `${label}: player card whole inside the arena`);
      if (p.badges.total) check(all ? p.badges.shown.length === p.badges.total && !p.badges.more : p.badges.more !== "" || p.badges.shown.length === p.badges.total, `${label}: player statuses ${all ? "all visible" : "folded as +N"} ${JSON.stringify([p.badges.shown.length, p.badges.total, p.badges.more])}`);
      check(m.log.whole >= 1, `${label}: ${m.log.whole} whole log entries`);
      if (tab === "skill") await screenshot(`d3-${name}-1280x800`);
    }
  }

  // D4 (C4): a collapsed narrow log is either hidden or at least one whole entry tall.
  for (const [width, height] of [[375, 812], [320, 640]]) {
    await viewport(width, height);
    for (const [name, source] of [...DUO, ...CROWDS, ["2-busy", "fxDuoBusy"]]) {
      for (const tab of ["attack", "skill"]) {
        await evaluate(`show(${source}, '${tab}')`);
        await frame();
        const log = await evaluate(`(() => { const l=els.combatLog; if (!l.getClientRects().length) return {visible:0, one:0};
          const cs=getComputedStyle(l); const last=l.lastElementChild; const a=document.querySelector('.combat-arena').getBoundingClientRect(), r=l.getBoundingClientRect();
          return {visible:Math.max(0, Math.min(r.bottom, a.bottom) - Math.max(r.top, a.top)), one:(last ? last.getBoundingClientRect().height : 0) + parseFloat(cs.paddingTop) + parseFloat(cs.paddingBottom)}; })()`);
        const label = `D4 ${width}x${height} ${name} ${tab}`;
        measurements[label] = log;
        check(log.visible === 0 || log.visible + .5 >= log.one, `${label}: collapsed log visible ${log.visible.toFixed(1)}px (0 or >= ${log.one.toFixed(1)})`);
      }
    }
  }
}

async function run057d() {
  // Skill data comes from the scenario pack as-is; only who carries it (and one charge on a damage skill) is arranged in memory.
  await evaluate(`(() => {
    const real = fx.real_enemies;
    const carry = (session, index, enemy) => { const e = session.combat.enemies[index]; e.name = enemy.name; e.description = enemy.description; e.skills = structuredClone(enemy.skills); return e; };
    const four = structuredClone(fx.crowd4.busy);
    carry(four, 1, real.ghoul); carry(four, 2, real.war_hound);
    window.fxReal4 = four;
    // The goblin king's engine-recorded charge of royal_cleave (damage_max_hp_ratio), as delivered.
    window.fxRatioCharge = fx.charge.steps[0].session;
    const fist = structuredClone(fx.crowd4.plain);
    const golem = fist.combat.enemies[0]; golem.skills = structuredClone(real.ruby_golem.skills);
    golem.charging = { ability: structuredClone(real.ruby_golem.skills.find(s => s.damage)), release_round: fist.combat.round + 1 };
    window.fxDamageCharge = fist;
    window.power = s => s.damage && String(s.damage) !== '0' ? '威力 ' + s.damage : (!s.damage && Number(s.damage_max_hp_ratio) > 0 ? '威力 最大HPの' + Math.round(s.damage_max_hp_ratio * 100) + '%' : '');
  })()`);

  // F1 (E1): ratio power on the card, in the detail and in charge warnings; nothing truncated in four cards.
  for (const [width, height] of [[1280, 800], [375, 812], [320, 640]]) {
    await viewport(width, height);
    await evaluate("show(fxReal4, 'skill')");
    const ghoul = await evaluate(`(() => { const e=fxReal4.combat.enemies[1], s=e.skills[0], c=enemyCard(e.id); const card=c.getBoundingClientRect();
      const tags=[...c.querySelectorAll('.enemy-skill-tags > *')]; return {expected:power(s), texts:tags.map(t=>t.textContent),
        whole:tags.every(t=>t.scrollWidth<=t.clientWidth+1 && t.getBoundingClientRect().right<=card.right+.5 && t.getBoundingClientRect().left>=card.left-.5), overflow:noOverflow()}; })()`);
    measurements[`F1 ${width}x${height} ghoul`] = ghoul;
    check(ghoul.expected === "威力 最大HPの20%" && ghoul.texts.includes(ghoul.expected), `F1 ${width}x${height}: ghoul card shows ${ghoul.expected} ${JSON.stringify(ghoul.texts)}`);
    check(ghoul.whole && ghoul.overflow, `F1 ${width}x${height}: ghoul tags whole inside the card, no horizontal overflow`);
    await pointerClick("enemyCard(fxReal4.combat.enemies[1].id).querySelector('[data-skill-detail=\"0\"]')");
    const detail = await evaluate("detailState()");
    check(detail.open && detail.text.includes("威力 最大HPの20%") && detail.inView && detail.clearOfDeck, `F1 ${width}x${height}: ghoul detail shows the ratio power`);
    if (width === 375) await screenshot("f1-ghoul-detail-375x812");
    await evaluate("closeSkillDetail()");
    // F2 (E2): zero damage shows no power, hit and element stay.
    await pointerClick(`[...enemyCard(fxReal4.combat.enemies[2].id).querySelectorAll('[data-skill-detail]')].find(t=>t.textContent==='威嚇の遠吠え')`);
    const howl = await evaluate(`(() => { const s=fxReal4.combat.enemies[2].skills.find(x=>x.name==='威嚇の遠吠え'); const p=document.querySelector('#combatSkillDetail');
      return {damage:s.damage, text:p.hidden ? '' : p.innerText, hit:'命中 '+s.accuracy+'%', element:elementLabel(s.element)}; })()`);
    check(howl.damage === "0" && howl.text && !howl.text.includes("威力") && howl.text.includes(howl.hit) && howl.text.includes(howl.element), `F2 ${width}x${height}: 威嚇の遠吠え detail has hit and element but no power`);
    await evaluate("closeSkillDetail()");
  }
  // F2 on a card: war hound as a lone-skill enemy carrying only the howl.
  await viewport(1280, 800);
  await evaluate(`(() => { const s=structuredClone(fxReal4); s.combat.enemies[2].skills=s.combat.enemies[2].skills.filter(x=>x.name==='威嚇の遠吠え'); window.fxHowl=s; show(s, 'skill'); })()`);
  const howlCard = await evaluate("[...enemyCard(fxHowl.combat.enemies[2].id).querySelectorAll('.enemy-skill-tags > *')].map(t=>t.textContent)");
  check(howlCard[0] === "威嚇の遠吠え" && !howlCard.some(t => t.startsWith("威力")) && howlCard.some(t => t.startsWith("命中")), `F2: 威嚇の遠吠え card tags without power ${JSON.stringify(howlCard)}`);
  for (const [width, height] of [[1280, 800], [375, 812]]) {
    await viewport(width, height);
    for (const [name, source] of [["ratio", "fxRatioCharge"], ["damage", "fxDamageCharge"]]) {
      await evaluate(`show(${source}, 'skill')`);
      const hint = await evaluate(`(() => { const e=${source}.combat.enemies.find(x=>x.charging); const n=enemyCard(e.id).querySelector('.combat-charge');
        return {expected:power(e.charging.ability), tags:[...n.querySelectorAll('.combat-charge-tags i')].map(i=>i.textContent)}; })()`);
      measurements[`F1 ${width}x${height} charge ${name}`] = hint;
      const powerAt = hint.tags.indexOf(hint.expected), hitAt = hint.tags.findIndex(t => t.startsWith("命中"));
      check(hint.expected && powerAt >= 0 && (hitAt < 0 || powerAt < hitAt), `F1 ${width}x${height}: ${name} charge warning shows ${hint.expected} before hit ${JSON.stringify(hint.tags)}`);
      if (width === 1280 && name === "ratio") await screenshot("f1-ratio-charge-1280x800");
    }
  }
  // C3 cases still fit at 1280x800 now that charge warnings carry power; 057d rework adds a lone ratio skill
  // charging with three statuses on everyone (goblin king, engine-recorded charge) and a four-skill charger.
  await evaluate(`(() => {
    const lone = structuredClone(fx.charge.steps[0].session); const st = fx.statuses.session;
    lone.combat.enemies.forEach(e => { e.statuses = structuredClone(st.combat.enemies[0].statuses); });
    lone.combat.player_statuses = structuredClone(st.combat.player_statuses);
    window.fxLoneCharge = lone;
    const four = structuredClone(fxDuoBusy); four.combat.enemies[0].skills.push(structuredClone(fx.skill_row.combat.enemies[2].skills[0]));
    window.fxDuoFour = four;
  })()`);
  await viewport(1280, 800);
  for (const source of ["fxDuoBusy", "fxDuoHeavy", "fxDuoLong", "fxDuoFour", "fxLoneCharge"]) {
    for (const tab of ["attack", "skill"]) {
      await evaluate(`show(${source}, '${tab}')`);
      await frame();
      const m = await evaluate("layout()");
      const p = await evaluate(`(() => { const a=document.querySelector('.combat-arena').getBoundingClientRect(), r=document.querySelector('.player-combatant').getBoundingClientRect();
        return {inside:r.top>=a.top-.5 && r.bottom<=a.bottom+.5, badges:${visibleBadges("#combatPlayerStatuses")}}; })()`);
      const label = `F1 1280x800 ${source} ${tab}`;
      measurements[label] = { scroll: m.arenaScroll.scroll - m.arenaScroll.client, log: m.log.whole, player: p };
      check(m.arenaScroll.scroll <= m.arenaScroll.client, `${label}: no arena scroll ${JSON.stringify(m.arenaScroll)}`);
      check(p.inside && m.player.bars.every(Boolean), `${label}: player card whole inside the arena`);
      check(p.badges.shown.length > 0 || p.badges.total === 0, `${label}: player statuses visible`);
      check(m.log.whole >= 1, `${label}: ${m.log.whole} whole log entries`);
      if (source === "fxLoneCharge" && tab === "skill") await screenshot("f1-lone-charge-statuses-1280x800");
    }
  }
  // F3 (E3): the one-line enemy description carries its full text as title.
  await evaluate("show(fxDuoBusy, 'skill')");
  const descriptions = await evaluate(`fxDuoBusy.combat.enemies.filter(e=>e.description).map(e => { const p=enemyCard(e.id).querySelector('p'); return {title:p.title, full:displayText(e.description), clipped:p.scrollWidth>p.clientWidth}; })`);
  measurements["F3 1280x800"] = descriptions;
  check(descriptions.length > 0 && descriptions.every(d => d.title === d.full && !d.title.includes(PLACEHOLDER)), `F3 1280x800: enemy description title is the full text ${JSON.stringify(descriptions.map(d => d.clipped))}`);
}

// 057e A: narrow screens show every charge warning without scrolling the enemy area.
// 320x568 is a known limit (057e ruling): reported with the clipped pixels, not required.
const H1_VIEWS = [[375, 812], [390, 844], [375, 635], [390, 664], [360, 640], [320, 640], [320, 568]];
async function run057e() {
  await evaluate(`(() => {
    const src = fx.charge.steps[0].session;
    const king = src.combat.enemies.find(e => e.charging);
    // n enemies; the charger is the tall golem or moth (crystal corridor) or the short goblin king; the charge is the engine-recorded royal_cleave.
    window.h1 = (n, charger, st, charging = true) => {
      const s = structuredClone(fx.crowd4.plain);
      const crystal = s.combat.enemies;
      let enemies, at;
      if (charger === 'goblin') { enemies = [structuredClone(king), ...crystal.slice(0, n - 1)]; at = 0; }
      else if (charger === 'moth') { enemies = n === 1 ? [crystal[1]] : crystal.slice(0, n); at = n === 1 ? 0 : 1; }
      else { enemies = crystal.slice(0, n); at = 0; }
      enemies.forEach(e => { delete e.charging; e.statuses = st ? structuredClone(fx.statuses.session.combat.enemies[0].statuses) : []; });
      if (charging) { enemies[at].charging = structuredClone(king.charging); if (charger !== 'goblin') enemies[at].skills = structuredClone(king.skills); }
      s.combat.player_statuses = st ? structuredClone(fx.statuses.session.combat.player_statuses) : [];
      s.combat.enemies = enemies;
      s.combat.round = src.combat.round;
      return s;
    };
    window.h1Probe = () => { const box = els.combatEnemies.getBoundingClientRect();
      const within = n => { const r = n.getBoundingClientRect(); return r.height > 0 && r.top >= box.top - .5 && r.bottom <= box.bottom + .5 && r.left >= box.left - .5 && r.right <= box.right + .5 && centerClear(n); };
      const cards = [...els.combatEnemies.querySelectorAll('.combat-enemy')];
      const chargers = cards.filter(c => c.querySelector('.combat-charge'));
      const hint = chargers[0]?.querySelector('.combat-charge')?.getBoundingClientRect();
      // Names and HP are checked on the charging cards (other cards of a 3-4 enemy fight may scroll, per 057b F3).
      const clip = Math.max(0, ...chargers.map(c => { const r = c.querySelector('.combat-charge').getBoundingClientRect(); return Math.max(r.bottom - box.bottom, box.top - r.top); }));
      return { clip: Math.round(clip), charge: chargers.map(c => within(c.querySelector('.combat-charge'))), names: chargers.map(c => within(c.querySelector('h3'))), hp: chargers.map(c => within(c.querySelector('.combat-resource.hp'))),
        detail: { box: [Math.round(box.top), Math.round(box.bottom)], hint: hint && [Math.round(hint.top), Math.round(hint.bottom)], cls: els.combatEnemies.className, deck: Math.round(document.querySelector('.combat-command-deck').getBoundingClientRect().height), player: Math.round(document.querySelector('.player-combatant').getBoundingClientRect().height) },
        overflow: els.combatEnemies.scrollHeight - els.combatEnemies.clientHeight, portraits: cards.map(c => c.querySelector('.combat-enemy-image')?.getBoundingClientRect().height || 0) };
    };
    window.rectsOf = root => [...root.querySelectorAll('*')].filter(n => n.getClientRects().length).map(n => { const r = n.getBoundingClientRect(); return [n.tagName + '.' + (n.className?.baseVal ?? n.className), Math.round(r.left * 10) / 10, Math.round(r.top * 10) / 10, Math.round(r.width * 10) / 10, Math.round(r.height * 10) / 10]; });
  })()`);
  const bad = [];
  let combos = 0;
  for (const [width, height] of H1_VIEWS) {
    await viewport(width, height);
    for (const n of [1, 2, 3, 4]) for (const charger of ["golem", "moth", "goblin"]) for (const st of [0, 3]) for (const tab of ["attack", "skill", "item"]) {
      await evaluate(`show(h1(${n}, '${charger}', ${st}), '${tab}'); els.combatEnemies.scrollTop = 0`);
      await frame();
      const m = await evaluate("h1Probe()");
      combos++;
      const label = `${width}x${height} n${n} ${charger} st${st} ${tab}`;
      const fails = [];
      if (!m.charge.length || !m.charge.every(Boolean)) fails.push(`charge clipped ${m.clip}px`);
      if (!m.names.every(Boolean) || !m.hp.every(Boolean)) fails.push("name/hp");
      if (n <= 2 && (width === 375 && height === 812 || width === 390 && height === 844) && m.overflow > 1) fails.push(`H2 overflow ${m.overflow}`);
      if (n <= 2 && Math.min(...m.portraits) < 64) fails.push(`H3 portrait ${Math.min(...m.portraits).toFixed(1)}`);
      if (fails.length) bad.push(`${label}: ${fails.join(", ")} ${JSON.stringify(m.detail)}`);
    }
  }
  measurements["H1 failing combinations"] = bad;
  console.log(`H1/H2: ${combos} combinations, ${bad.length} failing`);
  for (const line of bad) console.log(`  ${line}`);
  const required = bad.filter(line => !line.startsWith("320x568"));
  check(required.length === 0, `H1/H2/H3: every charge combination passes on ${H1_VIEWS.length - 1} required viewports (${required.length} failing)`);
  measurements["H1 known limit at 320x568"] = bad.length - required.length;
  // H8 review captures, next to the 057 folder.
  await mkdir(join(output, "..", "057e"), { recursive: true });
  for (const [width, height, n, name] of [[375, 812, 1, "a-charge-1enemy-375x812"], [375, 812, 2, "a-charge-2enemies-375x812"], [320, 568, 2, "a-charge-2enemies-320x568"], [360, 640, 2, "a-charge-2enemies-360x640-skill"]]) {
    await viewport(width, height);
    await evaluate(`show(h1(${n}, 'golem', 3), 'skill'); els.combatEnemies.scrollTop = 0`);
    await screenshot(`../057e/${name}`);
  }
  // H3: after the charge ends the layout is exactly the pre-charge layout.
  for (const [width, height] of H1_VIEWS) {
    await viewport(width, height);
    for (const [n, charger] of [[1, "golem"], [2, "moth"], [2, "goblin"], [4, "golem"]]) {
      await evaluate(`show(h1(${n}, '${charger}', 3, false), 'skill')`); await frame();
      const before = await evaluate("JSON.stringify(rectsOf(els.combatScreen))");
      await evaluate(`show(h1(${n}, '${charger}', 3, true), 'skill')`); await frame();
      await evaluate(`show(h1(${n}, '${charger}', 3, false), 'skill')`); await frame();
      check(before === await evaluate("JSON.stringify(rectsOf(els.combatScreen))"), `H3 ${width}x${height} n${n} ${charger}: layout returns to the pre-charge state`);
    }
  }
  // H4: desktop element rects; H4_DUMP saves them, H4_BASELINE compares with a dump taken on the previous commit.
  const dump = {};
  for (const [width, height] of [[1920, 1080], [1280, 800], [1024, 768]]) {
    await viewport(width, height);
    for (const n of [1, 2, 3, 4]) for (const charger of ["golem", "goblin"]) for (const charging of [false, true]) {
      await evaluate(`show(h1(${n}, '${charger}', 3, ${charging}), 'skill')`); await frame();
      dump[`${width}x${height} n${n} ${charger} ${charging}`] = await evaluate("rectsOf(els.combatScreen)");
    }
  }
  if (process.env.H4_DUMP) await writeFile(process.env.H4_DUMP, JSON.stringify(dump));
  if (process.env.H4_BASELINE) {
    const base = JSON.parse(await readFile(process.env.H4_BASELINE, "utf8"));
    const diff = Object.keys(base).filter(k => JSON.stringify(base[k]) !== JSON.stringify(dump[k]));
    measurements["H4 differing desktop states"] = diff;
    check(diff.length === 0 && Object.keys(base).length === Object.keys(dump).length, `H4: ${Object.keys(dump).length} desktop states identical to the baseline (${diff.length} differ)`);
  }
}

// 057e B: status badges and "+N" open a read-only detail in the shared panel.
async function run057eStatus() {
  await evaluate(`(() => {
    const s = h1(2, 'golem', 3, false);
    const base = s.combat.enemies[0].statuses;
    // Extra in-memory statuses so the enemy row folds into "+N"; one has neither rounds nor a description.
    s.combat.enemies[0].statuses = [...base, { id: 'mark', name: '謎の印', icon: '？' }, { ...structuredClone(base[0]), id: 'haste2', name: '加速' }, { ...structuredClone(base[1]), id: 'weaken2', name: '萎縮' }];
    window.fxStatus = s;
    // A spot of the battle screen that the open panel does not cover.
    window.outsideDetail = () => [els.combatTitle, els.combatRound, document.querySelector('.player-combatant')].find(n => { const r = n.getBoundingClientRect();
      const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return hit && !hit.closest('#combatSkillDetail'); });
    window.statusState = () => { const p = document.querySelector('#combatSkillDetail'); const open = !!p && !p.hidden; const r = open ? p.getBoundingClientRect() : null;
      // Four corners plus a 5x5 grid over the panel, 4px in so the 6px rounded corners count: nothing (MAP / MENU included) may sit on top of it.
      const grid = r ? [0, .25, .5, .75, 1].flatMap(fx => [0, .25, .5, .75, 1].map(fy => [r.left + 4 + fx * (r.width - 8), r.top + 4 + fy * (r.height - 8)])) : [];
      const corners = grid.map(([x, y]) => p.contains(document.elementFromPoint(x, y)));
      const blockers = grid.filter((_, i) => !corners[i]).map(([x, y]) => { const n = document.elementFromPoint(x, y); return [Math.round(x), Math.round(y), n ? n.tagName + '.' + n.className : null]; });
      return { open, sections: open ? [...p.querySelectorAll('.skill-detail-item')].map(sec => ({ title: sec.querySelector('h4').textContent, tags: [...sec.querySelectorAll('i')].map(i => i.textContent), text: sec.querySelector('p').textContent })) : [],
        inView: !!r && r.left >= -.5 && r.top >= -.5 && r.right <= innerWidth + .5 && r.bottom <= innerHeight + .5, corners, blockers, rect: r && [r.left, r.top, r.right, r.bottom].map(Math.round),
        expanded: document.querySelectorAll('[data-skill-detail][aria-expanded=true], [data-status-detail][aria-expanded=true]').length,
        target: state.combatTargetId, selected: document.querySelector('.combat-enemy.selected')?.dataset.combatTarget || '', requests: window.requests, actions: window.actions }; };
    // What the panel should say, straight from the session data.
    window.statusExpect = list => list.map(st => ({ title: displayText(st.name || st.id),
      tags: [STATUS_CATEGORY_LABELS[statusCategory(st)] || '', st.remaining_rounds != null ? '残り' + st.remaining_rounds + 'ターン' : '', Number(st.stacks || 1) > 1 ? st.stacks + '層' : ''].filter(Boolean),
      text: displayText(st.description || '') || '説明はありません。' }));
    window.statusTriggers = () => ({
      player: '#combatPlayerStatuses .combat-status:not([hidden])',
      enemy: '#combatEnemies .combat-enemy:first-child .combat-status:not([hidden])',
      more: '#combatEnemies .combat-enemy:first-child .status-more' });
    window.expectFor = sel => { const n = document.querySelector(sel); const combat = state.session.combat;
      const owner = n.closest('#combatPlayerStatuses') ? combat.player_statuses : combat.enemies.find(e => e.id === n.closest('[data-combat-target]').dataset.combatTarget).statuses;
      const sorted = sortStatuses(owner);
      const picked = n.classList.contains('status-more') ? [...n.parentElement.querySelectorAll('.combat-status[hidden]')].map(b => sorted[Number(b.dataset.statusDetail)]) : [sorted[Number(n.dataset.statusDetail)]];
      return { list: statusExpect(picked), count: n.classList.contains('status-more') ? Number(n.textContent.slice(1)) : 1 }; };
  })()`);
  const triggers = await evaluate("statusTriggers()");
  for (const [width, height] of [[375, 812], [320, 568], [1280, 800]]) {
    await viewport(width, height);
    await evaluate(`show(fxStatus, 'skill'); window.requests = 0; window.actions = 0; window.realFetch ??= window.fetch; window.fetch = (...a) => { window.requests++; return window.realFetch(...a); };
      window.realSubmit ??= submitCombatAction; submitCombatAction = (...a) => { window.actions++; }`);
    const before = await evaluate("statusState()");
    check(await evaluate(`!!document.querySelector(${JSON.stringify(triggers.more)})`), `H5 ${width}x${height}: the enemy status row folds into "+N"`);
    for (const [kind, sel] of Object.entries(triggers)) {
      const label = `H5 ${width}x${height} ${kind}`;
      const node = `document.querySelector(${JSON.stringify(sel)})`;
      await evaluate("closeSkillDetail()");
      const want = await evaluate(`expectFor(${JSON.stringify(sel)})`);
      await pointerClick(node);
      const d = await evaluate("statusState()");
      measurements[label] = d;
      check(d.open && d.expanded === 1 && await evaluate(`${node}.getAttribute('aria-expanded') === 'true'`), `${label}: tapping opens the detail`);
      check(JSON.stringify(d.sections) === JSON.stringify(want.list) && d.sections.length === want.count, `${label}: name, category, rounds, stacks and description match the data (${d.sections.length} sections)`);
      check(d.inView && d.corners.length === 25 && d.corners.every(Boolean), `${label}: detail inside the viewport and not covered at its corners or anywhere on a 5x5 grid`);
      check(await evaluate(`(() => { const r = ${node}.getBoundingClientRect(); const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return hit === ${node} || ${node}.contains(hit); })()`), `${label}: the detail leaves its trigger uncovered`);
      check(d.target === before.target && d.selected === before.selected && d.requests === 0 && d.actions === 0, `${label}: no request, no action, target unchanged`);
      if (width === 375 && kind !== "more" || kind === "more" && width === 375) await screenshot(`../057e/b-${kind}-375x812`);
      if (width === 1280 && kind === "enemy") await screenshot("../057e/b-enemy-1280x800");
      await pointerClick(node);
      check(!(await evaluate("statusState()")).open && await evaluate(`${node}.getAttribute('aria-expanded') === 'false'`), `${label}: tapping again closes it`);
      await pointerClick(node);
      await pointerClick("outsideDetail()");
      check(!(await evaluate("statusState()")).open, `${label}: tapping elsewhere closes it`);
      await pointerClick(node);
      await press("Escape");
      check(!(await evaluate("statusState()")).open && await evaluate(`document.activeElement === ${node}`), `${label}: Escape closes it and focus returns`);
    }
    // One panel at a time: skill tag and status detail replace each other (the open panel may cover the other trigger, so click it directly).
    await evaluate("closeSkillDetail(); document.querySelector('#combatEnemies .combat-enemy:first-child [data-skill-detail]').click()");
    await evaluate(`document.querySelector(${JSON.stringify(triggers.enemy)}).click()`);
    let d = await evaluate("statusState()");
    check(d.open && d.expanded === 1 && d.sections[0]?.title === (await evaluate(`expectFor(${JSON.stringify(triggers.enemy)})`)).list[0].title, `H5 ${width}x${height}: opening a status closes the skill detail`);
    await evaluate("document.querySelector('#combatEnemies .combat-enemy:first-child [data-skill-detail]').click()");
    d = await evaluate("statusState()");
    check(d.open && d.expanded === 1 && await evaluate("!!document.querySelector('[data-skill-detail][aria-expanded=true]') && !document.querySelector('.status-detail-item')"), `H5 ${width}x${height}: opening a skill closes the status detail`);
    // Re-render and refit close the panel.
    await evaluate("closeSkillDetail()");
    await pointerClick(`document.querySelector(${JSON.stringify(triggers.more)})`);
    check((await evaluate("statusState()")).open, `H5 ${width}x${height}: "+N" detail open before the refit`);
    await evaluate("refitCombat()");
    d = await evaluate("statusState()");
    check(!d.open && d.expanded === 0, `H5 ${width}x${height}: a status-row refit closes the detail`);
    await pointerClick(`document.querySelector(${JSON.stringify(triggers.player)})`);
    await evaluate("show(fxStatus, 'skill')");
    d = await evaluate("statusState()");
    check(!d.open && d.expanded === 0, `H5 ${width}x${height}: a re-render closes the detail`);

    // H6 keyboard: Tab reaches every visible badge and "+N"; Enter and Space open; Escape closes and returns focus.
    await evaluate("document.activeElement?.blur(); window.seen = new Set()");
    for (let i = 0; i < 80; i++) { await press("Tab"); await evaluate("document.activeElement?.matches?.('[data-status-detail]') && seen.add(document.activeElement)"); }
    const reach = await evaluate("(() => { const all = [...document.querySelectorAll('#combatScreen [data-status-detail]')].filter(n => !n.hidden); return [all.filter(n => seen.has(n)).length, all.length]; })()");
    check(reach[1] > 0 && reach[0] === reach[1], `H6 ${width}x${height}: Tab reaches ${reach[0]}/${reach[1]} status badges and "+N"`);
    for (const [kind, sel] of Object.entries(triggers)) for (const key of ["Enter", " "]) {
      const node = `document.querySelector(${JSON.stringify(sel)})`;
      await evaluate(`closeSkillDetail(); ${node}.focus()`);
      check(await evaluate(`getComputedStyle(${node}, '::after').content`) === "none", `H6 ${width}x${height} ${kind}: no focus bubble`);
      await press(key);
      const open = await evaluate("statusState()");
      check(open.open && await evaluate(`${node}.getAttribute('aria-expanded') === 'true'`), `H6 ${width}x${height} ${kind}: ${key === " " ? "Space" : key} opens the detail`);
      await press("Escape");
      check(!(await evaluate("statusState()")).open && await evaluate(`document.activeElement === ${node} && ${node}.getAttribute('aria-expanded') === 'false'`), `H6 ${width}x${height} ${kind}: Escape closes and returns focus`);
    }
    check((await evaluate("statusState()")).requests === 0 && await evaluate("window.actions === 0"), `H6 ${width}x${height}: no request or action from the keyboard`);
    await evaluate("window.fetch = window.realFetch; submitCombatAction = window.realSubmit; closeSkillDetail()");
  }
}

async function fullRun() {
  // A1: charge warning, timing wording vs. the engine's actual release round.
  const expected = turns => turns <= 1 ? "次の敵の行動で発動" : `発動まであと${turns}ターン`;
  for (const key of ["charge", "charge_long"]) {
    const data = await evaluate(`fx.${key}.steps.map(s => ({round:s.round, released:s.released_round, release:s.release_round, enemy:s.enemy_id, name:s.session.combat.enemies.find(e=>e.id===s.enemy_id).charging.ability.name}))`);
    measurements[key] = data;
    for (const [index, step] of data.entries()) {
      const views = key === "charge" ? VIEWS : [VIEWS[0]];
      for (const [label, width, height] of views) {
        await viewport(width, height);
        await evaluate(`show(fx.${key}.steps[${index}].session)`);
        const hint = await evaluate(`(() => { const n=enemyCard(${JSON.stringify(step.enemy)})?.querySelector('.combat-charge'); if (!n) return null;
          const t=n.querySelector('.combat-charge-timing').getBoundingClientRect(), g=n.querySelector('.combat-charge-tags i')?.getBoundingClientRect(), h=n.querySelector('strong').getBoundingClientRect();
          return {text:n.textContent.replace(/\\s+/g,' ').trim(), timing:n.querySelector('.combat-charge-timing').textContent, visible:inViewport(n) && unobscured(n), box:box(n), tags:n.querySelectorAll('.combat-charge-tags i').length,
            sameLine: !!g && Math.abs((t.top+t.bottom)/2-(g.top+g.bottom)/2) < 3, below: t.top >= h.bottom-1, titleLines: Math.round(h.height/parseFloat(getComputedStyle(n.querySelector('strong')).lineHeight))}; })()`);
        check(hint, `A1 ${key}[${index}] ${label}: charge hint present`);
        check(hint.text.includes(`⚠ 溜め中：${step.name}`), `A1 ${key}[${index}] ${label}: hint names ${step.name}`);
        check(hint.visible, `A1 ${key}[${index}] ${label}: hint inside ${width}x${height} viewport, unclipped and uncovered ${JSON.stringify(hint.box)}`);
        check(hint.tags > 0, `A1 ${key}[${index}] ${label}: hint carries ability tags`);
        if (label === "desktop") check(hint.titleLines === 1 && hint.below && hint.sameLine, `A1 ${key}[${index}] ${label}: two lines, timing and tags share the second (${JSON.stringify({lines:hint.titleLines, same:hint.sameLine})})`);
        const turns = step.released - step.round + 1;
        check(hint.timing === expected(turns), `A1 ${key}[${index}] ${label}: '${hint.timing}' matches engine release in R${step.released} (shown at R${step.round})`);
        if (index === 0) await screenshot(`a1-${key}-${label}`);
      }
    }
    await viewport(1280, 800);
    await evaluate(`show(fx.${key}.after)`);
    check(await evaluate("document.querySelectorAll('.combat-charge').length===0"), `A1 ${key}: hint gone after release`);
  }

  // A2: warning log styling and no placeholder text, including after event playback.
  for (const [label, width, height] of VIEWS) {
    await viewport(width, height);
    await evaluate("show(fx.charge.steps[0].session)");
    const styles = await evaluate(`(() => { const w=els.combatLog.querySelector('.combat-log-entry.warning'); const n=els.combatLog.querySelector('.combat-log-entry:not(.warning)');
      const s=x=>{const c=getComputedStyle(x); return {color:c.borderLeftColor, width:c.borderLeftWidth, style:c.borderLeftStyle};};
      return w && n && {warning:s(w), normal:s(n), before:getComputedStyle(w.querySelector('span'),'::before').content}; })()`);
    measurements[`a2-${label}`] = styles;
    check(styles && styles.warning.color !== styles.normal.color && styles.warning.style === "solid" && parseFloat(styles.warning.width) >= 3, `A2 ${label}: warning log has its own left border ${JSON.stringify(styles)}`);
    check(styles.before.includes("⚠"), `A2 ${label}: warning log prefixed with ⚠`);
    check(await evaluate("!document.body.innerText.includes(placeholder)"), `A2 ${label}: no placeholder in body text (charging)`);
  }
  await viewport(1280, 800);
  await evaluate(`show(fx.charge.steps[0].session); window.done=false;
    playCombatEvents(fx.charge.steps[0].session, fx.charge.after).then(()=>{window.done=true;}); void 0`);
  await delay(150);
  check(await evaluate("!document.body.innerText.includes(placeholder)"), "A2: no placeholder during release playback");
  await waitFor("window.done");
  await evaluate("show(fx.charge.after)");
  check(await evaluate("fx.charge.after.combat.log.some(e=>e.text.includes(placeholder)) && !document.body.innerText.includes(placeholder)"), "A2: release text (data keeps placeholder) displays without it");
  await screenshot("a2-release-desktop");

  // A3: cooldown tag, CT kept within the tag limit, single-line tags.
  for (const [label, width, height] of VIEWS) {
    await viewport(width, height);
    await evaluate("show(fx.cooldown.session, 'skill')");
    const n = await evaluate("fx.cooldown.cooldown_remaining");
    const button = await evaluate(`(() => { const b=els.combatActions.querySelector('[data-combat-action-id=' + JSON.stringify(fx.cooldown.action_id) + ']');
      return b && {tags:[...b.querySelectorAll('.combat-effect-tags i')].map(i=>i.textContent), disabled:b.disabled, opacity:getComputedStyle(b).opacity, border:getComputedStyle(b).borderTopStyle, text:b.textContent}; })()`);
    measurements[`a3-${label}`] = button;
    check(button && button.tags.includes(`CT 残り${n}`), `A3 ${label}: button shows CT 残り${n}`);
    check(button.disabled && Number(button.opacity) < 1, `A3 ${label}: cooled-down button is disabled-styled`);
    check(await evaluate("[...document.querySelectorAll('.combat-effect-tags i, .combat-charge-tags i')].filter(i=>i.getClientRects().length).every(singleLine)"), `A3 ${label}: every tag is one line`);
    await screenshot(`a3-cooldown-${label}`);
    await evaluate("show(fx.many_tags, 'skill')");
    const many = await evaluate(`(() => { const action=fx.many_tags.combat.actions.find(a=>a.id===fx.cooldown.action_id);
      const all=abilityTagTexts([action]); const b=els.combatActions.querySelector('[data-combat-action-id=' + JSON.stringify(action.id) + ']');
      const tags=[...b.querySelectorAll('.combat-effect-tags i')]; const ct=tags.find(i=>i.textContent.startsWith('CT')); const br=b.getBoundingClientRect(); const r=ct && ct.getBoundingClientRect();
      return {total:all.length, ctIndex:all.findIndex(t=>t.startsWith('CT')), shown:tags.map(i=>i.textContent), ctVisible:!!ct && r.width>0 && r.left>=br.left-.5 && r.right<=br.right+.5 && r.top>=br.top-.5 && r.bottom<=br.bottom+.5 && ct.scrollWidth<=ct.clientWidth}; })()`);
    measurements[`a3-many-${label}`] = many;
    check(many.total > 6 && many.ctIndex >= 0, `A3 ${label}: constructed skill has ${many.total} tags (CT at index ${many.ctIndex})`);
    // abilityTagTexts orders CT sixth at most, so the limit path is also exercised directly with CT pushed past six.
    check(await evaluate("(() => { const t=['a','b','c','d','e','f','g','CT 残り2','h']; const out=limitTags(t,6); return out.length===6 && out.includes('CT 残り2'); })()"), `A3 ${label}: limitTags keeps a CT tag that sits past the limit`);
    check(many.shown.length === 6 && many.ctVisible, `A3 ${label}: CT still visible among 6 shown tags`);
    check(await evaluate("[...document.querySelectorAll('.combat-effect-tags i')].filter(i=>i.getClientRects().length).every(singleLine)"), `A3 ${label}: many-tag button tags are one line`);
    await screenshot(`a3-many-tags-${label}`);
  }

  // A4 (enemy) / A10 (player): status categories, non-color distinction, stamp, one-line row with +N, contrast.
  async function statusChecks(tag, label, rowSelector, maxLines = 1) {
    const badges = await evaluate(`(() => { const row=document.querySelector(${JSON.stringify(rowSelector)}); const out={};
      const hidden=[...row.querySelectorAll('.combat-status[hidden]')].length; const more=row.querySelector('.status-more');
      const visible=[...row.children].filter(n=>n.getClientRects().length); const top=visible[0]?.getBoundingClientRect().top;
      const tops=visible.map(n=>n.getBoundingClientRect().top).sort((a,b)=>a-b).filter((t,i,a)=>i===0||t-a[i-1]>4);
      const card=row.closest('.combatant-panel, .combat-enemy').getBoundingClientRect();
      out.row={inCard: visible.every(n=>{const r=n.getBoundingClientRect(); return r.top>=card.top-.5 && r.bottom<=card.bottom+.5 && r.left>=card.left-.5 && r.right<=card.right+.5;}), lines:tops.length, hidden, more:more?.textContent || '', title:row.title, order:[...row.querySelectorAll('.combat-status')].map(b=>b.dataset.statusCategory)};
      // Styles are measured with every badge shown, then the row is folded again.
      row.querySelectorAll('.combat-status').forEach(b=>{b.hidden=false;}); row.querySelector('.status-more')?.remove();
      for (const cat of ['buff','debuff','dot']) { const b=row.querySelector('.combat-status.status-'+cat); if (!b) { fitStatusRows(els.combatScreen); return null; } const cs=getComputedStyle(b);
        const stamp=b.querySelector('.status-icon'); const parts=[b.querySelector('.status-name'), stamp, ...b.querySelectorAll('.status-mark,.status-rounds,.status-stacks')];
        out[cat]={color:cs.color, bg:cs.backgroundColor, borderStyle:cs.borderTopStyle, borderColor:cs.borderTopColor, mark:b.querySelector('.status-mark')?.textContent,
          stamp: stamp && {bg:getComputedStyle(stamp).backgroundColor, text:stamp.textContent, separate: stamp.getBoundingClientRect().right <= b.querySelector('.status-name').getBoundingClientRect().left},
          stacks:b.querySelector('.status-stacks')?.textContent || '', rounds:b.querySelector('.status-rounds')?.textContent || '',
          contrast:Math.min(...parts.map(contrast)), summary:b.dataset.summary}; }
      fitStatusRows(els.combatScreen); return out; })()`);
    measurements[`${tag}-${label}`] = badges;
    check(badges, `${tag} ${label}: buff, debuff and dot badges rendered`);
    const cats = ["buff", "debuff", "dot"];
    const key = c => JSON.stringify([badges[c].color, badges[c].bg, badges[c].borderStyle, badges[c].borderColor]);
    check(new Set(cats.map(key)).size === 3, `${tag} ${label}: computed styles pairwise different`);
    check(new Set(cats.map(c => badges[c].borderStyle)).size === 3 && new Set(cats.map(c => badges[c].mark)).size === 3, `${tag} ${label}: border style and prefix mark differ without color`);
    check(cats.every(c => badges[c].stamp && badges[c].stamp.separate && badges[c].stamp.bg !== badges[c].bg), `${tag} ${label}: icon is a separate stamp with its own background`);
    check(Number(badges.dot.stacks) >= 2, `${tag} ${label}: dot stacks shown as corner badge (${badges.dot.stacks})`);
    check(cats.every(c => /^残\d+$/.test(badges[c].rounds)), `${tag} ${label}: remaining rounds as 残N`);
    check(cats.every(c => badges[c].contrast >= 4.5), `${tag} ${label}: badge text contrast >= 4.5 (${cats.map(c => badges[c].contrast.toFixed(2)).join(", ")})`);
    check(badges.row.inCard, `${tag} ${label}: every shown status badge lies inside its card (not clipped)`);
    check(badges.row.lines <= maxLines && (badges.row.hidden === 0 ? !badges.row.more : badges.row.more === `+${badges.row.hidden}` && cats.every(c => badges.row.title.includes(badges[c].summary))),
      `${tag} ${label}: at most ${maxLines} status line(s), overflow as +N with full title (${JSON.stringify(badges.row)})`);
    check(JSON.stringify(badges.row.order) === JSON.stringify(["dot", "debuff", "buff"]), `${tag} ${label}: displayed dot -> debuff -> buff although the buff was applied first (${badges.row.order})`);
    if (maxLines > 1) check(badges.row.hidden === 0 && !badges.row.more, `${tag} ${label}: all statuses visible, no +N`);
  }
  for (const [label, width, height] of VIEWS) {
    await viewport(width, height);
    await evaluate("show(fx.statuses.session)");
    // 057b: measured after a re-fit, i.e. the state the player is left looking at.
    await evaluate("dispatchEvent(new Event('resize'))");
    await frame();
    await statusChecks("A4", label, "#combatEnemies .combat-enemy:first-child .combat-statuses");
    await statusChecks("A10", label, "#combatPlayerStatuses", label === "desktop" ? 3 : 1);
    await screenshot(`a4-statuses-${label}`);
  }

  // A5: narrow layouts without scrolling. 375x812: two action rows; 320x640: one row plus every bar and charge warning.
  for (const [width, height, minRows] of [[375, 812, 2], [320, 640, 1]]) {
    await viewport(width, height);
    for (const name of ["cooldown.session", "charge.steps[0].session", "statuses.session", "many_tags"]) {
      await evaluate(`show(fx.${name}, 'skill')`);
      check(await evaluate("noOverflow()"), `A5 ${width}x${height} ${name}: no horizontal overflow`);
      const seen = await evaluate(`(() => { const deck=document.querySelector('.combat-command-deck').getBoundingClientRect();
        const tops=new Set([...els.combatActions.children].map(b=>b.getBoundingClientRect()).filter(r=>r.height>0 && r.top>=deck.top-.5 && r.bottom<=Math.min(deck.bottom, innerHeight)+.5).map(r=>Math.round(r.top)));
        const all=new Set([...els.combatActions.children].map(b=>Math.round(b.getBoundingClientRect().top)));
        const ok=n=>inViewport(n) && unobscured(n);
        return {rows:tops.size, total:all.size, playerBars:[...document.querySelectorAll('.player-combatant .combat-resource')].map(ok),
          enemyHp:[...els.combatEnemies.querySelectorAll('.combat-enemy:not(.defeated) .combat-resource.hp')].map(ok),
          charge:[...els.combatEnemies.querySelectorAll('.combat-charge')].map(ok),
          playerStatus:(() => { const r=els.combatPlayerStatuses; if (!r.getClientRects().length) return null; const a=r.getBoundingClientRect(), d=document.querySelector('.combat-command-deck').getBoundingClientRect(), v=document.querySelector('.combat-arena').getBoundingClientRect();
            return {clear: a.bottom <= d.top || a.top >= d.bottom, inArena: a.top >= v.top-.5 && a.bottom <= v.bottom+.5, row:[a.top,a.bottom], deckTop:d.top, arenaBottom:v.bottom}; })()}; })()`);
      measurements[`a5-${width}x${height}-${name}`] = seen;
      check(seen.rows >= Math.min(minRows, seen.total), `A5 ${width}x${height} ${name}: ${seen.rows}/${seen.total} action rows fully visible (need ${minRows})`);
      check(seen.playerBars.length === 3 && seen.playerBars.every(Boolean), `A5 ${width}x${height} ${name}: player HP/MP/SP bars visible without scrolling ${JSON.stringify(seen.playerBars)}`);
      if (seen.playerStatus) check(seen.playerStatus.clear && seen.playerStatus.inArena, `A5 ${width}x${height} ${name}: player status row clear of the command deck and unclipped ${JSON.stringify(seen.playerStatus)}`);
      if (width === 320) {
        check(seen.enemyHp.length > 0 && seen.enemyHp.every(Boolean), `A5 320x640 ${name}: every enemy HP bar visible ${JSON.stringify(seen.enemyHp)}`);
        check(seen.charge.every(Boolean), `A5 320x640 ${name}: charge warnings visible (${seen.charge.length})`);
      }
    }
    await evaluate("show(fx.charge.steps[0].session, 'skill')");
    await screenshot(`a5-charge-${width}x${height}`);
  }

  // A9: stable portrait heights, nothing clipped, log keeps two whole entries on desktop.
  for (const [label, width, height] of VIEWS) {
    await viewport(width, height);
    const portraits = {};
    for (const [state, source] of [["plain", "fx.plain"], ["statuses", "fx.statuses.session"], ["charging", "fx.charge.steps[0].session"]]) {
      await evaluate(`show(${source})`);
      const m = await evaluate(`(() => { const cards=[...els.combatEnemies.children];
        const inside=(n,c)=>{ if(!n || !n.getClientRects().length) return true; const r=n.getBoundingClientRect(), b=c.getBoundingClientRect(); return r.left>=b.left-.5 && r.right<=b.right+.5 && r.top>=b.top-.5 && r.bottom<=b.bottom+.5 && c.scrollHeight<=c.clientHeight+1; };
        const log=els.combatLog.getBoundingClientRect(); const whole=[...els.combatLog.children].filter(e=>{const r=e.getBoundingClientRect(); return r.height>0 && r.top>=Math.max(log.top,0)-.5 && r.bottom<=Math.min(log.bottom,innerHeight)+.5 && unobscured(e);}).length;
        return {heights:cards.map(c=>c.querySelector('.combat-enemy-image').getBoundingClientRect().height), ids:cards.map(c=>c.dataset.combatTarget),
          player:document.querySelector('#combatPlayerImage').getBoundingClientRect().height,
          entries:els.combatLog.children.length, arenaBottom:document.querySelector('.combat-arena').getBoundingClientRect().bottom, deckTop:document.querySelector('.combat-command-deck').getBoundingClientRect().top,
          inside:cards.map(c=>[c.querySelector('.combat-resource.hp'), c.querySelector('.combat-statuses'), c.querySelector('.combat-charge')].every(n=>inside(n,c))), wholeLogEntries:whole}; })()`);
      measurements[`a9-${label}-${state}`] = m;
      portraits[state] = m;
      check(Math.max(...m.heights) - Math.min(...m.heights) <= 1, `A9 ${label} ${state}: enemy portraits equal (${m.heights.map(h => h.toFixed(1)).join(", ")})`);
      check(m.inside.every(Boolean), `A9 ${label} ${state}: HP bar, status row and charge warning inside their cards ${JSON.stringify(m.inside)}`);
      if (label === "desktop") {
        check(Math.min(...m.heights) >= 96, `A9 desktop ${state}: enemy portraits >= 96px`);
        check(m.wholeLogEntries >= Math.min(2, m.entries), `A9 desktop ${state}: ${m.wholeLogEntries} whole log entries visible of ${m.entries} (arena bottom ${m.arenaBottom}, deck top ${m.deckTop})`);
      }
    }
    const first = portraits.plain.ids[0];
    const same = Object.values(portraits).map(m => m.heights[m.ids.indexOf(first)]);
    check(Math.max(...same) - Math.min(...same) <= 1, `A9 ${label}: ${first} portrait stable across plain/statuses/charging (${same.map(h => h.toFixed(1)).join(", ")})`);
    const players = Object.values(portraits).map(m => m.player);
    check(Math.max(...players) - Math.min(...players) <= 1, `A9 ${label}: player portrait stable (${players.map(h => h.toFixed(1)).join(", ")})`);
  }

  // A11: log and command deck never overlap; the bottom visible log entry is whole.
  for (const [width, height] of [[1280, 800], [1920, 1080]]) {
    await viewport(width, height);
    for (const [state, source] of [["plain", "fx.plain"], ["statuses", "fx.statuses.session"], ["charging", "fx.charge.steps[0].session"]]) {
      await evaluate(`show(${source})`);
      const m = await evaluate(`(() => { const l=els.combatLog.getBoundingClientRect(), d=document.querySelector('.combat-command-deck').getBoundingClientRect();
        const rows=[...els.combatLog.children].map(e=>e.getBoundingClientRect()).filter(r=>r.height>0 && r.bottom>l.top+.5 && r.top<l.bottom-.5);
        const lastRow=rows.sort((a,b)=>b.bottom-a.bottom)[0]; const whole=rows.filter(r=>r.top>=l.top-.5 && r.bottom<=l.bottom+.5).length;
        return {log:[l.top,l.bottom], deckTop:d.top, disjoint:l.bottom<=d.top+.5 || l.top>=d.bottom, lastWhole:!lastRow || (lastRow.top>=l.top-.5 && lastRow.bottom<=l.bottom+.5), whole, entries:els.combatLog.children.length}; })()`);
      measurements[`a11-${width}x${height}-${state}`] = m;
      check(m.disjoint, `A11 ${width}x${height} ${state}: log ${JSON.stringify(m.log)} ends above command deck ${m.deckTop}`);
      check(m.lastWhole, `A11 ${width}x${height} ${state}: bottom visible log entry is whole`);
      if (width === 1280 && state !== "plain") check(m.whole >= 2, `A11 1280x800 ${state}: ${m.whole} whole log entries`);
    }
    if (width === 1280) await screenshot("a11-log-1280x800");
  }

  // A6: hazard warning line (hazard field copied from location data; see Python fixture).
  for (const [label, width, height] of VIEWS) {
    await viewport(width, height);
    await evaluate("show(fx.hazard.session); state.pendingChoices=fx.hazard.session.choices; state.choicesRevealed=true; renderChoices(fx.hazard.session.choices)");
    const hazard = await evaluate(`(() => { const n=document.querySelector('.choice-hazard'); const choice=fx.hazard.session.choices.find(c=>c.hazard);
      return n && {text:n.textContent, expected:'⚠ '+choice.hazard.warning, color:getComputedStyle(n).color, visible:n.getClientRects().length>0, inRisk:[...document.querySelectorAll('.choice-risk')].some(r=>r.textContent.includes(choice.hazard.warning))}; })()`);
    measurements[`a6-${label}`] = hazard;
    check(hazard && hazard.text === hazard.expected && hazard.visible, `A6 ${label}: separate ⚠ hazard line`);
    check(!hazard.inRisk, `A6 ${label}: warning no longer appended to risk text`);
    await screenshot(`a6-hazard-${label}`);
  }

  // A7: reduced motion stops the new pulse animation.
  await viewport(1280, 800);
  for (const reduced of [false, true]) {
    await cdp("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: reduced ? "reduce" : "no-preference" }] });
    await evaluate("show(fx.charge.steps[0].session)");
    const motion = await evaluate("(() => { const n=document.querySelector('.combat-charge'); return {name:getComputedStyle(n).animationName, running:n.getAnimations().length}; })()");
    measurements[`a7-${reduced}`] = motion;
    check(reduced ? motion.name === "none" && motion.running === 0 : motion.name !== "none" && motion.running > 0, `A7 reduced=${reduced}: pulse ${reduced ? "off" : "on"} (${JSON.stringify(motion)})`);
  }
  await cdp("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "no-preference" }] });

  // Review captures without assertions: 050 passive dialog, 051 multi-status battle.
  for (const [label, width, height] of VIEWS) {
    await viewport(width, height);
    await evaluate("show(fx.passive); openPassiveDialog()");
    await waitFor("document.querySelector('#passiveDialog').open");
    await screenshot(`review-050-passive-${label}`);
    await evaluate("document.querySelector('#passiveDialog').close(); show(fx.statuses.session)");
    await screenshot(`review-051-statuses-${label}`);
  }
}

try {
  await cdp("Page.enable");
  await cdp("Runtime.enable");
  await cdp("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "no-preference" }] });
  await viewport(1280, 800);
  await cdp("Page.navigate", { url: origin });
  await waitFor("document.readyState === 'complete' && document.querySelectorAll('.char-card').length > 0");
  await evaluate(`(async () => {
    window.fx = await fetchJson('/057-fixtures');
    window.show = (session, tab) => { state.combatBusy=false; state.combatIntroSeenId=session.combat?.id || '';
      if (tab) state.combatActionTab = tab;
      document.querySelector('#passiveDialog').open && document.querySelector('#passiveDialog').close();
      els.startScreen.style.display='none'; els.gameScreen.style.display=''; renderSession(structuredClone(session));
      const arena=document.querySelector('.combat-arena'); if (arena) arena.scrollTop=0; };
    window.box = el => { const r=el.getBoundingClientRect(); return {x:r.x,y:r.y,w:r.width,h:r.height,right:r.right,bottom:r.bottom}; };
    window.inViewport = el => { const r=el.getBoundingClientRect(); return r.width>0 && r.height>0 && r.left>=0 && r.top>=0 && r.right<=innerWidth+.5 && r.bottom<=innerHeight+.5; };
    // Visible means the painted pixels at the center and inset corners belong to the element (not clipped or covered).
    window.unobscured = el => { const r=el.getBoundingClientRect(); const pts=[[r.left+r.width/2,r.top+r.height/2],[r.left+3,r.top+3],[r.right-3,r.top+3],[r.left+3,r.bottom-3],[r.right-3,r.bottom-3]];
      return pts.every(([x,y]) => { const hit=document.elementFromPoint(x,y); return hit && (hit===el || el.contains(hit)); }); };
    window.enemyCard = id => [...els.combatEnemies.children].find(n => n.dataset.combatTarget === id);
    window.rgba = text => { const p=text.match(/rgba?\\(([^)]+)\\)/)[1].split(/[\\s,\\/]+/).filter(Boolean).map(Number); return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1}; };
    window.over = (top, bottom) => ({r:top.r*top.a+bottom.r*(1-top.a), g:top.g*top.a+bottom.g*(1-top.a), b:top.b*top.a+bottom.b*(1-top.a), a:1});
    window.background = el => { const layers=[]; for (let n=el; n; n=n.parentElement) { const c=rgba(getComputedStyle(n).backgroundColor); if (c.a>0) layers.push(c); if (c.a>=1) break; }
      let base={r:0,g:0,b:0,a:1}; for (const layer of layers.reverse()) base=over(layer, base); return base; };
    window.luminance = c => { const f=v=>{v/=255; return v<=.03928 ? v/12.92 : ((v+.055)/1.055)**2.4;}; return .2126*f(c.r)+.7152*f(c.g)+.0722*f(c.b); };
    window.contrast = el => { const bg=background(el); const fg=over(rgba(getComputedStyle(el).color), bg); const a=luminance(fg), b=luminance(bg); return (Math.max(a,b)+.05)/(Math.min(a,b)+.05); };
    window.singleLine = el => { const cs=getComputedStyle(el); const lh=parseFloat(cs.lineHeight) || parseFloat(cs.fontSize)*1.3; return el.getClientRects().length===1 && el.getBoundingClientRect().height < lh*2 && cs.whiteSpace==='nowrap'; };
    window.noOverflow = () => ['html','.combat-screen','.combat-arena','.combat-command-deck','#combatActions'].every(s => { const n=s==='html'?document.documentElement:document.querySelector(s); return !n || n.scrollWidth<=n.clientWidth; });
    window.placeholder = String.fromCharCode(0x3010, 0x4EEE, 0x3011);
    // 057b layout probe: what the player sees after every re-fit has run.
    window.hits = (a, b) => a.left < b.right - .5 && b.left < a.right - .5 && a.top < b.bottom - .5 && b.top < a.bottom - .5;
    window.centerClear = el => { if (!el || !el.getClientRects().length) return false; const r=el.getBoundingClientRect(); const x=r.left+r.width/2, y=r.top+r.height/2;
      if (r.width<=0 || r.height<=0 || x<0 || y<0 || x>innerWidth || y>innerHeight) return false; const hit=document.elementFromPoint(x,y); return !!hit && (hit===el || el.contains(hit)); };
    window.layout = () => { const deckNode=document.querySelector('.combat-command-deck'), deck=deckNode.getBoundingClientRect(), arenaNode=document.querySelector('.combat-arena'), arena=arenaNode.getBoundingClientRect();
      const r=n=>{const b=n.getBoundingClientRect(); return {left:b.left,top:b.top,right:b.right,bottom:b.bottom,width:b.width,height:b.height};};
      // Where the arena scrolls, only the part inside its visible box can meet the deck.
      const shown=b=>({left:Math.max(b.left,arena.left), top:Math.max(b.top,arena.top), right:Math.min(b.right,arena.right), bottom:Math.min(b.bottom,arena.bottom)});
      const clear=b=>{const v=shown(b); return v.right<=v.left || v.bottom<=v.top || !hits(v, deck);};
      const inView=b=>b.width>0 && b.height>0 && b.left>=-.5 && b.top>=-.5 && b.right<=innerWidth+.5 && b.bottom<=innerHeight+.5;
      const cards=[...els.combatEnemies.querySelectorAll('.combat-enemy')], player=document.querySelector('.player-combatant');
      const logBox=els.combatLog.getBoundingClientRect();
      const wholeLog=[...els.combatLog.children].filter(e=>{const b=e.getBoundingClientRect(); return b.height>0 && b.top>=Math.max(logBox.top,0)-.5 && b.bottom<=Math.min(logBox.bottom,innerHeight,deck.top)+.5 && centerClear(e);}).length;
      const actionRows=new Set([...els.combatActions.children].map(b=>b.getBoundingClientRect()).filter(b=>b.height>0 && b.top>=Math.max(deck.top,0)-.5 && b.bottom<=Math.min(deck.bottom,innerHeight)+.5).map(b=>Math.round(b.top))).size;
      const screen=els.combatScreen;
      return { enemies:cards.map(c=>({id:c.dataset.combatTarget, box:r(c), inView:inView(c.getBoundingClientRect()), clearOfDeck:clear(c.getBoundingClientRect()),
          portrait:c.querySelector('.combat-enemy-image')?.getBoundingClientRect().height || 0, name:centerClear(c.querySelector('h3')), hp:centerClear(c.querySelector('.combat-resource.hp i')),
          inside:[c.querySelector('.combat-resource.hp'), c.querySelector('.combat-statuses'), c.querySelector('.combat-charge')].filter(n=>n && n.getClientRects().length).every(n=>{const a=n.getBoundingClientRect(), b=c.getBoundingClientRect(); return a.left>=b.left-.5 && a.right<=b.right+.5 && a.top>=b.top-.5 && a.bottom<=b.bottom+.5;}),
          // Status row and charge warning not cut off by the enemy area's own scroll box.
          unscrolled:[c.querySelector('.combat-statuses'), c.querySelector('.combat-charge')].filter(n=>n && n.getClientRects().length).every(n=>{const a=n.getBoundingClientRect(), v=els.combatEnemies.getBoundingClientRect(); return a.top>=v.top-.5 && a.bottom<=v.bottom+.5;}) })),
        player:{box:r(player), inView:inView(player.getBoundingClientRect()), clearOfDeck:clear(player.getBoundingClientRect()), bars:[...player.querySelectorAll('.combat-resource')].map(n=>inView(n.getBoundingClientRect()) && centerClear(n.querySelector('i')))},
        log:{box:r(els.combatLog), clearOfDeck:clear(logBox), whole:wholeLog, entries:els.combatLog.children.length},
        deck:r(deckNode), arenaClear:!hits(arena, deck), actionRows, actionRowsTotal:new Set([...els.combatActions.children].map(b=>Math.round(b.getBoundingClientRect().top))).size,
        arenaScroll:{scroll:arenaNode.scrollHeight, client:arenaNode.clientHeight, overflowY:getComputedStyle(arenaNode).overflowY},
        screenScroll:{scroll:screen.scrollHeight, client:screen.clientHeight}, noHorizontal:noOverflow() && document.documentElement.scrollWidth<=innerWidth };
    };
  })()`);

  if (mode === "baseline") await baselineRun();
  else if (mode === "057b") { await run057b(); await run057c(); await run057d(); await run057e(); await run057eStatus(); }
  else { await fullRun(); await run057b(); await run057c(); await run057d(); await run057e(); await run057eStatus(); }
  if (failures.length) throw new Error(`${failures.length} checks failed`);
  check(errors.length === 0, "no browser exceptions");
  console.log(`${checks.length} browser checks passed`);
} catch (error) {
  try { await screenshot("failure"); } catch {}
  errors.push(String(error));
  console.error(error);
  process.exitCode = 1;
} finally {
  await writeFile(join(output, "checks.json"), JSON.stringify({ checks, measurements, errors }, null, 2) + "\n");
  ws.send(JSON.stringify({ id: ++sequence, method: "Browser.close" }));
  ws.close();
}
