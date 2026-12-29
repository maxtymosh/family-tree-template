/* Run with Playwright installed. Only synthetic records are loaded. */
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const root = path.resolve(__dirname, '..');
const url = name => pathToFileURL(path.resolve(root, name)).href;

(async () => {
  const browser = await chromium.launch({headless:true});
  const errors = [];
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'family-test-'));
  try {
    execFileSync('python3', [path.join(__dirname,'browser_fixture.py'), tmp]);
    for (const width of [1280,390]) {
      const page = await browser.newPage({viewport:{width,height:860}});
      page.setDefaultTimeout(4000);
      page.on('pageerror',err => errors.push(String(err)));
      page.on('console',msg => {if (msg.type()==='error') errors.push(msg.text());});
      await page.route(/^https?:/,route => route.abort());
      await page.goto(url('index.html'));
      await page.waitForSelector('.tile');
      assert.equal(await page.locator('.tile').count(),10);
      await page.locator('#generationDepth button[value="1"]').click();
      assert.ok(await page.locator('.tile').count()<10);
      await page.locator('#generationDepth button[value="all"]').click();
      await page.locator('.tile[data-person-key="root"]').evaluate(el=>el.click());
      assert.ok((await page.locator('#side').textContent()).includes('Олена'));
      await page.reload();
      await page.click('#mapTab');
      await page.click('#albumTab');
      await page.click('#treeTab');
      for (const folder of ['single','viewer']) {
        await page.goto(url(path.join(tmp,folder,'index.html')));
        await page.waitForSelector('.tile');
        assert.equal(await page.locator('.tile').count(),folder==='single' ? 1 : 2);
        await page.locator('.tile[data-person-key="root"]').evaluate(el=>el.click());
        const card = await page.locator('#side').textContent();
        assert.ok(card.includes('Марта'));
        if (folder === 'viewer') {
          assert.ok(card.includes('Можливі збіги') && card.includes('Тезка'));
          assert.ok(card.includes('Спогад про маму'));
          await page.locator('#side .footnote').first().click();
          assert.ok((await page.locator('#sourceBody').textContent()).includes('Лист'));
        }
      }
      for (const skill of ['family-tree','family-research','family-story']) {
        await page.goto(url('.claude/skills/'+skill+'/readme.html'));
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth));
        if (process.env.QA_DIR) await page.screenshot({animations:'disabled',fullPage:true,path:path.join(process.env.QA_DIR,skill+width+'.png')});
      }
      await page.close();
      console.log('Passed',width);
    }
    assert.deepEqual(errors,[]);
  } finally {
    if (errors.length) console.error(errors);
    await browser.close();
    fs.rmSync(tmp,{recursive:true,force:true});
  }
})().catch(err=>{console.error(err); process.exitCode=1});
