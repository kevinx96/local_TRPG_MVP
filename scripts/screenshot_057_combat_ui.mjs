import { writeFile } from "node:fs/promises";
import { join } from "node:path";

const [port, origin, output] = process.argv.slice(2);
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
function check(value, label) {
  if (!value) throw new Error(`FAILED ${label}`);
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
  })()`);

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
