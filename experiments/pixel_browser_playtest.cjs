// Run against a temporary local world using Playwright and a Chromium browser.
// node experiments/pixel_browser_playtest.cjs 18 routine relief 390
const assert = require("node:assert/strict");
const {spawn} = require("node:child_process");
const {mkdtempSync, rmSync} = require("node:fs");
const {tmpdir} = require("node:os");
const {join, resolve} = require("node:path");
const {createInterface} = require("node:readline");
const {chromium} = require("playwright-core");

async function play(seed, opening, policy, width, filing) {
  assert(["post", "file", "hold"].includes(filing));
  const root = resolve(__dirname, "..");
  const scratch = mkdtempSync(join(tmpdir(), "silo-browser-"));
  const service = spawn(process.env.PYTHON || join(root, ".venv/bin/python"), [
    "-u", join(root, "pixel_server.py"), "--offline", "--save", join(scratch, "slot.json"),
  ], {stdio:["ignore", "pipe", "inherit"]});
  let browser;
  try {
    const url = await new Promise((ok, fail) => {
      const lines = createInterface({input:service.stdout});
      lines.once("line", (line) => {lines.close(); ok(line);});
      service.once("error", fail);
      service.once("exit", (code) => fail(Error("游戏服务已退出 " + code)));
    });
    browser = await chromium.launch({
      executablePath: process.env.CHROME_BIN || undefined, headless: true,
    });
    const page = await browser.newPage({viewport:{width, height:850},reducedMotion:"reduce"});
    const errors = [];
    page.on("pageerror", err => errors.push(err.message));
    await page.goto(url);
    await page.click("#entry-skip");
    await page.click("#new");
    await page.click('button[data-mode="campaign"]');
    const form = page.locator("#dialog-body form");
    await form.getByLabel("上任时的地堡").selectOption(opening);
    await form.getByLabel("居民性格与状态").selectOption("varied");
    await form.locator("input").fill(String(seed));
    async function worldChange(action) {
      const [response] = await Promise.all([
        page.waitForResponse(r => r.url().endsWith("/api/action")),
        action(),
      ]);
      assert.equal(response.status(),200,await response.statusText());
      await page.waitForFunction(() => !document.getElementById("save").disabled);
    }
    await worldChange(() => form.locator('[type="submit"]').click());
    if (await page.locator("#perspective").inputValue() !== "mayor")
      await worldChange(() => page.locator("#perspective").selectOption("mayor"));
    const openingBrief = await page.locator("#brief").innerText();
    async function clock() {
      const day = Number((await page.locator("#day").innerText()).match(/\d+/)[0]);
      const time = await page.locator("#clock").innerText();
      const [hour, minute] = time.split(":").map(Number);
      assert(day >= 1 && day <= 10 && hour >= 0 && hour < 24 && minute >= 0 && minute < 60, "任期时钟越界");
      return {day, time, stamp: day * 1440 + hour * 60 + minute};
    }
    const mailByDay = {}, samples = [];
    const filings = [];
    const counters = {steps:0, decisions:0, proposals:0, reloads:0};
    let previous = -1, lastStamp = "";
    while (!(await page.locator(".outcome-title").isVisible())) {
      const {day, time, stamp} = await clock();
      assert(stamp > previous, "按下一步后时钟没有推进");
      previous = stamp;
      lastStamp = day + "-" + time;
      const letter = page.locator("#first-letter:not([hidden])");
      if (await letter.count()) {
        mailByDay[day] = (mailByDay[day] || 0) + 1;
        if (day >= 4 && samples.length < 8) samples.push(lastStamp + " " + (await letter.innerText()).replace(/\s+/g," ").slice(0,150));
      }
      if(time === "08:00") {
        for (const action of (policy === "requisition" ? ["extend"] :
            policy === "relief" ? ["one", day % 2 ? "water" : "rest"] : [])) {
          const b=page.locator('#orders [data-order="'+action+'"]');
          if(await b.count()) {
            await worldChange(() => b.click());counters.decisions++;
          }
        }
      }
      const proposal=page.locator("#orders button").filter({hasText:/办理.*的提案/}).first();
      if (policy === "residents" && await proposal.count()) {
        await proposal.click();
        await worldChange(() => page.locator("#dialog-body button").filter({hasText:/^批准/}).first().click());
        counters.proposals++;
      }
      const pending = page.locator("#orders [data-keepsake-offer]").first();
      while (filing !== "hold" && await pending.count()) {
        const key = await pending.getAttribute("data-keepsake-offer");
        await pending.click();
        const quote = await page.locator("#dialog-body .object-record").innerText();
        const choice = page.locator('#dialog-body [data-order="keepsake/'+key+'/'+filing+'"]');
        assert.equal(await choice.count(), 1);
        await worldChange(() => choice.click());
        filings.push({day,time,key,quote});
      }
      if(time === "12:00" && day % 2 === 0) {
        await page.locator("#roster").click();
        await page.locator(".person-grid button").filter({hasText:"顾言"}).first().click();
        await page.reload();
        await page.waitForSelector(".follow-bar h3");
        assert.match(await page.locator(".follow-bar h3").innerText(),/顾言/);
        assert.equal(await page.locator("#clock").innerText(), time);
        counters.reloads++;
      }
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),"出现横向页面溢出");
      await worldChange(() => page.locator("#step").click());
      counters.steps++;
    }
    assert.deepEqual(errors,[]);
    const title = await page.locator(".outcome-title").innerText();
    const lastBrief = await page.locator("#brief").innerText();
    const revisit = page.getByRole("button",{name:/^回到第\d+天/});
    if (seed % 2 === 0 && await revisit.count()) {
      const label = await revisit.innerText();
      const [,day,hour] = label.match(/第(\d+)天 (\d+:\d+)/);
      await worldChange(() => revisit.click());
      assert.equal(await page.locator("#day").innerText(), "第 " + day + " 天");
      assert.equal(await page.locator("#clock").innerText(), hour);
      counters.revisited = label;
      let before = -1;
      while (!(await page.locator(".outcome-title").isVisible())) {
        const {stamp} = await clock();
        assert(stamp > before, "回到交班现场后时钟没有推进");
        before = stamp;
        await worldChange(() => page.locator("#step").click());
      }
    }
    await worldChange(() => page.getByRole("button",{name:"同一开局再试"}).click());
    await page.waitForFunction(()=>document.getElementById("clock").textContent==="08:00");
    const brief = await page.locator("#brief").innerText();
    assert.equal(brief, openingBrief);
    console.log(JSON.stringify({seed, opening, policy, width, ...counters, filing, filings, lastStamp, title, lastBrief, mailByDay, samples}));
  } finally {
    try {if (browser) await browser.close();}
    finally {service.kill(); rmSync(scratch, {recursive:true,force:true});}
  }
}
const [seed="18", opening="routine", policy="observe", width="1280", filing="hold"] = process.argv.slice(2);
play(Number(seed),opening,policy,Number(width),filing).catch(err => {console.error(err);process.exitCode=1;});
