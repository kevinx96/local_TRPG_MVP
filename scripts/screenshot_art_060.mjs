import { writeFile } from "node:fs/promises";
import { join } from "node:path";

const [port, origin, output, iconList] = process.argv.slice(2);
const newIcons = iconList.split(",");
const priest = "/static/images/npc_oaksdawn_priest.png";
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
async function waitFor(expression) {
  for (let attempt = 0; attempt < 200; attempt++) {
    if (await evaluate(expression)) return;
    await new Promise(resolve => setTimeout(resolve, 50));
  }
  throw new Error(`Timeout: ${expression}`);
}
const results = [];
let checks = [];
function check(value, label) {
  if (!value) throw new Error(label);
  checks.push(label);
}
// Paths of decoded, on-screen images inside root.
const visible = root => evaluate(`[...document.querySelectorAll('${root} img')].filter(i => {
  const r = i.getBoundingClientRect();
  return i.complete && i.naturalWidth > 0 && r.width > 0 && r.bottom > 0 && r.top < innerHeight && getComputedStyle(i).visibility !== 'hidden';
}).map(i => new URL(i.src).pathname)`);
async function shoot(name) {
  await new Promise(resolve => setTimeout(resolve, 250));
  const screenshot = await cdp("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
  await writeFile(join(output, `${name}.png`), Buffer.from(screenshot.data, "base64"));
  results.push({ view: name, width: 1440, height: 1080, ok: true, checks });
  console.log(`${name}: ${checks.length} checks passed`);
  checks = [];
}
async function open(view) {
  await cdp("Page.navigate", { url: `${origin}/?capture=060-${view}` });
  await waitFor(`location.search === '?capture=060-${view}' && document.querySelectorAll('.char-card').length === 4 && document.readyState === 'complete'`);
  await evaluate(`(async () => {
    const session = await fetchJson('/060-fixture?view=${view}');
    els.startScreen.style.display='none'; els.gameScreen.style.display=''; renderSession(session); revealPendingChoices();
  })()`);
  await evaluate("Promise.all([...document.images].filter(i=>i.getAttribute('src')).map(i=>i.decode().catch(()=>{})))");
}
try {
  await cdp("Page.enable");
  await cdp("Runtime.enable");
  await cdp("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
  await cdp("Emulation.setDeviceMetricsOverride", { width: 1440, height: 1080, deviceScaleFactor: 1, mobile: false });

  await open("inventory");
  await evaluate("els.menuToggleBtn.click(); els.inventory.scrollIntoView({block:'start'})");
  await waitFor("getComputedStyle(els.menuOverlay).display !== 'none'");
  await evaluate("Promise.all([...document.querySelectorAll('#inventory .item-icon')].map(i => i.decode()))");
  check(await evaluate("state.session.difficulty === 'normal'"), "normal difficulty session");
  check(await evaluate(`[...document.querySelectorAll('#inventory .item-icon')].every(i=>i.naturalWidth===128 && i.width===32)`), "icons are 128px shown at 32px");
  const seen = new Set(await visible("#inventory"));
  let missing = newIcons.filter(icon => !seen.has(icon));
  check(seen.size > 0, `inventory screen 1 shows ${newIcons.length - missing.length}/12 new icons`);
  await shoot("inventory");
  if (missing.length) {
    await evaluate(`[...document.querySelectorAll('#inventory .item-icon')].find(i => new URL(i.src).pathname === '${missing.at(-1)}').scrollIntoView({block:'end'})`);
    for (const icon of await visible("#inventory")) seen.add(icon);
    missing = newIcons.filter(icon => !seen.has(icon));
    check(missing.length === 0, `all 12 new icons shown across two inventory screens (${missing.join(",")})`);
    await shoot("inventory-2");
  }

  await open("combat");
  await evaluate("els.combatIntroContinue.click(); document.querySelector('[data-combat-tab=item]').click()");
  await waitFor("!els.combatScreen.classList.contains('intro-active') && state.combatActionTab === 'item'");
  await evaluate("Promise.all([...document.querySelectorAll('#combatActions .item-icon')].map(i => i.decode()))");
  const combatIcons = (await visible("#combatActions")).filter(icon => newIcons.includes(icon));
  check(combatIcons.length >= 3, `combat item tab shows ${combatIcons.length} new icons (>=3)`);
  await shoot("combat-items");

  await open("chapel");
  check(await evaluate("state.session.location_npc_portraits.map(p=>p.id).join() === 'oaksdawn_priest'"), "priest is the chapel NPC");
  check((await visible("#gameScreen")).includes(priest), "priest portrait visible in chapel");
  check(await evaluate("els.messageText.textContent.length > 0"), "chapel narration visible");
  await shoot("priest-dialogue");

  await open("priest_battle");
  await evaluate("els.combatIntroContinue.click()");
  await waitFor("!els.combatScreen.classList.contains('intro-active')");
  await evaluate("Promise.all([...document.images].filter(i=>i.getAttribute('src')).map(i=>i.decode().catch(()=>{})))");
  check(await evaluate(`state.session.in_combat && state.session.enemies.every(e => e.image === '${priest}')`), "priest enemy uses the same portrait");
  check((await visible("body")).includes(priest), "priest portrait visible in battle");
  check(errors.length === 0, "no browser exceptions in any view");
  await shoot("priest-battle");
} catch (error) {
  const screenshot = await cdp("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
  await writeFile(join(output, "failure.png"), Buffer.from(screenshot.data, "base64"));
  results.push({ ok: false, checks, error: String(error), browserErrors: errors });
  console.error(error);
  process.exitCode = 1;
} finally {
  await writeFile(join(output, "checks.json"), JSON.stringify(results, null, 2) + "\n");
  ws.send(JSON.stringify({ id: ++sequence, method: "Browser.close" }));
  ws.close();
}
