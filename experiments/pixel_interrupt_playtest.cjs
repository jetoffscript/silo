// Hold a real clock response in transit while a player opens the mayor's desk.
const {spawn} = require('node:child_process');
const {mkdtempSync,rmSync} = require('node:fs');
const {tmpdir} = require('node:os');
const {resolve,join} = require('node:path');
const {createInterface} = require('node:readline');
const assert = require('node:assert/strict');
const {chromium} = require('playwright');

async function check() {
  const root = resolve(__dirname,'..');
  const slot = mkdtempSync(join(tmpdir(),'silo-interrupt-'));
  const service = spawn(process.env.PYTHON || join(root,'.venv/bin/python'),
    ['-u',join(root,'pixel_server.py'),'--offline','--save',join(slot,'private.json')],{stdio:['ignore','pipe','ignore']});
  let browser;
  try {
    const url = await new Promise((ok,fail) => {
      createInterface({input:service.stdout}).once('line',ok);
      service.once('error',fail);
      service.once('exit',code=>fail(Error('游戏提前关闭 '+code)));
    });
    browser = await chromium.launch({headless:true, executablePath:process.env.CHROME_BIN || undefined});
    const page = await browser.newPage({viewport:{width:720,height:950},reducedMotion:'reduce'});
    await page.goto(url);
    await page.locator('#entry-skip').click();
    for (const id of ['notice','letter']) {
      let release,entered;
      const waiting = new Promise(ok=>{entered=ok;});
      const gate = new Promise(ok=>{release=ok;});
      const handler = async route => {
        if(route.request().postDataJSON().type === 'advance') { entered();await gate; }
        await route.continue();
      };
      await page.route('**/api/action',handler);
      await page.locator('#play').click();
      await waiting;
      try {
        assert(await page.locator('#'+id).isEnabled(), '时间推进中不能打开 '+id);
        await page.locator('#'+id).click();
      } finally {release();}
      await page.locator('#dialog textarea').waitFor();
      assert.equal(await page.locator('#clock-state').innerText(),'已暂停');
      const time = await page.locator('#clock').innerText();
      await page.locator('textarea').fill('交接前请保留一张工签。');
      await page.waitForTimeout(1500);
      assert.equal(await page.locator('#clock').innerText(),time);
      await page.locator('#dialog button[type=submit]').click();
      await page.waitForFunction(()=>!document.querySelector('#dialog').open);
      await page.unroute('**/api/action',handler);
      console.log(id,time,'写信时停表、提交成功');
    }
  } finally {
    try {if(browser)await browser.close();}
    finally {service.kill();rmSync(slot,{recursive:true,force:true});}
  }
}
check().catch(err=>{console.error(err);process.exitCode=1;});
