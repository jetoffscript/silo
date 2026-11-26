// NODE_PATH and CHROME_BIN may point to a locally installed Playwright/Chromium.
// Each old slot is generated with its own map's simulation, then opened in the UI.
const assert = require("node:assert/strict");
const { spawn, execFileSync } = require("node:child_process");
const { mkdtempSync, rmSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { join, resolve } = require("node:path");
const { createInterface } = require("node:readline");
const { chromium } = require("playwright");

const root = resolve(__dirname, "..");
const python = process.env.PYTHON || join(root, ".venv/bin/python");
const oldSlot = [
  "from pathlib import Path",
  "import json, sys",
  "from pixel_campaign import Campaign",
  "version = int(sys.argv[2])",
  "game = Campaign(18, opening='routine', map_version=version)",
  "while not game.data['outcome']:",
  "    game.act(dict(type='order', id='extend'))",
  "    game.act(dict(type='advance', target='day'))",
  "world = game.dump()",
  "if version == 1: world.pop('mapVersion')",
  "Path(sys.argv[1]).write_text(json.dumps(dict(mode='campaign', world=world)))",
].join("\n");

async function action(page, trigger) {
  const [response] = await Promise.all([
    page.waitForResponse((r) => r.url().endsWith("/api/action")),
    trigger(),
  ]);
  assert.equal(response.status(), 200);
  await page.waitForFunction(() => !document.querySelector("#save").disabled);
  return response.json();
}

async function check(version, browser) {
  const scratch = mkdtempSync(join(tmpdir(), "silo-map-ui-"));
  const slot = join(scratch, "manual.json");
  let server, page;
  try {
    execFileSync(python, ["-c", oldSlot, slot, String(version)], { cwd: root });
    server = spawn(
      python,
      ["-u", "pixel_server.py", "--offline", "--save", slot],
      { cwd: root },
    );
    const url = await new Promise((ok, fail) => {
      const lines = createInterface({ input: server.stdout });
      lines.once("line", (line) => {
        lines.close();
        ok(line);
      });
      server.once("error", fail);
      server.once("exit", (code) => fail(Error("服务退出 " + code)));
    });
    page = await browser.newPage({
      viewport: { width: 390, height: 844 },
      hasTouch: true,
      isMobile: true,
      reducedMotion: "reduce",
    });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(url);
    await page.locator("#load").click();
    const restored = await action(page, () =>
      page.getByRole("button", { name: "读取存档", exact: true }).click(),
    );
    assert.equal(restored.map.version, version);
    if (!(await page.getByRole("button", { name: "同一开局再试" }).isVisible()))
      await page.getByRole("button", { name: "查看结算" }).click();
    const retry = await action(page, () =>
      page.getByRole("button", { name: "同一开局再试" }).click(),
    );
    assert.equal(retry.seed, restored.seed);
    assert.equal(retry.opening, restored.opening);
    assert.deepEqual(retry.map, restored.map);
    assert.equal(retry.day, 1);
    assert.equal(retry.time, "08:00");
    await page.reload();
    await page.locator("#new").click();
    await page.locator('button[data-mode="campaign"]').click();
    const form = page.locator("#dialog-body form");
    await form.locator("input").fill("18");
    const current = await action(page, () =>
      form.locator('[type="submit"]').click(),
    );
    assert.equal(current.map.version, 3);
    const camera = page.locator(".map-scroll");
    const floor = (f) =>
      page.locator('#floor-switch [data-floor="' + f + '"]').click();
    await floor(2);
    await camera.evaluate((el) => (el.scrollLeft = el.scrollWidth));
    const east = await camera.evaluate((el) => el.scrollLeft);
    assert(east > 0);
    await floor(1);
    assert((await camera.evaluate((el) => el.scrollLeft)) < east / 3);
    await floor(3);
    assert((await camera.evaluate((el) => el.scrollLeft)) < east / 3);
    await floor(2);
    assert(Math.abs((await camera.evaluate((el) => el.scrollLeft)) - east) < 2);
    await action(page, () => page.locator("#step").click());
    const noon = await action(page, () => page.locator("#step").click());
    assert.equal(noon.time, "12:00");
    const walkers = noon.people.filter((p) => p.route.length > 1).map((p) => p.name);
    const replay = page.locator("#replay-path");
    await replay.focus();
    await page.keyboard.press("Enter");
    const choices = page.locator(".crowd-pick button:not(.crowd-dismiss)");
    assert.deepEqual((await choices.allTextContents()).sort(), walkers.sort());
    await page.keyboard.press("Escape");
    assert(await replay.evaluate((button) => button === document.activeElement));
    await page.keyboard.press("Enter");
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("Enter");
    assert.match(await page.locator("#route-status").innerText(), /^行程 · /);
    await page.locator('#tabs [data-record-tab="live"]').click();
    const history = page.locator(".encounter-link").first();
    while (!(await history.count())) await page.locator("#journal .more").click();
    await history.click();
    const stage = page.locator(".encounter-stage canvas");
    const atMeeting = await stage.evaluate((canvas) => canvas.toDataURL());
    const replayMeeting = page.locator(".encounter-quote button");
    await replayMeeting.click();
    assert.notEqual(await stage.evaluate((canvas) => canvas.toDataURL()), atMeeting);
    const id = await history.getAttribute("data-event");
    const meeting = noon.events.find((event) => event.id === id);
    for (let frame = 1; frame < meeting.approach[meeting.from].length; frame++)
      await replayMeeting.press("Enter");
    assert.equal(await stage.evaluate((canvas) => canvas.toDataURL()), atMeeting);
    await page.keyboard.press("Escape");
    assert.equal(await page.locator("#clock").innerText(), noon.time);
    await page.setViewportSize({width: 1366, height: 768});
    await page.evaluate(() => window.scrollTo(0, 0));
    const controls = await page.locator("#step").boundingBox();
    assert(controls.y >= 0 && controls.y + controls.height <= 768);
    const nextShift = await action(page, () => page.locator("#step").click());
    assert.equal(nextShift.time, "14:00");
    assert.deepEqual(errors, []);
    console.log(
      "V" +
        version +
        " 存档 → 结算再试 V" +
        version +
        " → 新开 V3；手机三层视窗通过。",
    );
  } finally {
    if (page) await page.close();
    if (server) server.kill();
    rmSync(scratch, { recursive: true, force: true });
  }
}

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_BIN || undefined,
    headless: true,
  });
  try {
    for (const version of [1, 2]) await check(version, browser);
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
