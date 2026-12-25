// Opens every page at six sizes and uses it with real clicks, taps and keys.
// Run: python3 -m http.server 8898 --bind 127.0.0.1 (from this folder), then: node check.js [page]
const {chromium} = require('playwright'); (async () => { const b = await chromium.launch(), bad = [];
const sizes = [[1440, 900], [1280, 800], [1024, 768], [768, 1024], [390, 844], [360, 800]], pages = process.argv[2] ? [process.argv[2]] : ['network', 'style', 'words', 'reuse'];
for (const pg of pages) await Promise.all(sizes.map(async ([w, h]) => {
  const id = pg + w, t = w < 900, c = await b.newContext({viewport: {width: w, height: h}, hasTouch: t, isMobile: t, reducedMotion: w === 1280 ? 'reduce' : 'no-preference'}), p = await c.newPage(), err = m => bad.push(id + ': ' + m), wait = n => p.waitForTimeout(n);
  p.on('pageerror', e => err('ERR ' + e.message)); p.on('console', m => m.type() === 'error' && err(m.text().slice(0, 140)));
  const shot = async n => { await p.screenshot({path: `/tmp/shots/p_${id}_${n}.png`}); const o = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth); if (o > 0) err(n + ' overflow ' + o); };
  const hit = async (s, n = 0) => { const l = p.locator(s).nth(n); t ? await l.tap({timeout: 4000}) : await l.click({timeout: 4000}); await wait(900); }, text = (s, n = 0) => p.locator(s).nth(n).textContent(), want = (ok, m) => { if (!ok) err(m); };
  try {
    await p.goto('http://127.0.0.1:8898/' + pg + '/'); await p.waitForFunction('window.PAGE'); await wait(900); await shot(0);
    if (pg === 'network') {
      const a = await text('#sub'); await hit('#next'); want(await text('#sub') !== a, 'next'); await shot(1);
      await p.evaluate('PAGE.go(52)'); await wait(900); const c1 = await text('#cards'); await hit('#map g[role=button][aria-label^="ტარიელ"]'); want(await text('#cards') !== c1, 'hero'); await shot(2);
      await hit('#all'); want(await text('#sub') === a, 'back'); await p.keyboard.press('ArrowRight'); await wait(300); want(await text('#sub') !== a, 'key'); await p.keyboard.press('Escape'); await wait(300); want(await text('#sub') === a, 'escape');
      await hit('#play button:text-is("ჩართვა")').catch(() => err('play button')); await wait(2500); want(await text('#sub') !== a, 'play');
    } else if (pg === 'style') {
      const n = await text('.nm'); await hit('#ways button', 1); await shot(1); await hit('.nm', 1); want(await p.evaluate('PAGE.S.level') === 'one', 'one'); await shot(2);
      await p.evaluate('PAGE.set({level:"word",w:0})'); await wait(900); await shot(3); await p.keyboard.press('Escape'); await wait(900); want(await p.evaluate('PAGE.S.level') === 'map', 'escape');
    } else if (pg === 'words') {
      await hit('#pairs button', 2); want(await p.evaluate('PAGE.S.i') === 2, 'pair'); await shot(1); await hit('#L button', 1); want((await text('#L [aria-pressed=true]')).includes('კლასიკური'), 'period'); await shot(2);
      await p.keyboard.press('ArrowRight'); await wait(800); want(await p.evaluate('PAGE.S.i') === 3, 'key ' + await p.evaluate('PAGE.S.i'));
      await p.evaluate(() => scrollBy(0, innerHeight * .8)); await wait(900); want(await p.evaluate('PAGE.S.i') === 4, 'scroll'); await shot(3);
      const cut = await p.evaluate(() => document.querySelector('#say').getBoundingClientRect().bottom - innerHeight); want(cut <= 1, 'text below the screen ' + cut);
    } else {
      const a = await text('#who'); await hit('#verse button', 0); want(await text('#who') !== a, 'word'); await shot(1);
      const n = await p.locator('.st').count(); await hit('#sources button', 2); want(await p.locator('.st').count() < n, 'filter'); await shot(2); await hit('#sources button', 0);
      await p.locator('#text').scrollIntoViewIfNeeded(); await p.evaluate(() => document.querySelector('#list').scrollIntoView()); await hit('#spine svg'); await wait(1500); want(+(await p.evaluate(() => [...document.querySelectorAll('.st')].find(e => e.getBoundingClientRect().bottom > 100).id.slice(1))) > 600, 'spine'); await shot(3); const o = await p.locator('.o details').nth(0).getAttribute('open'); await p.locator('.o summary').nth(0).focus(); await p.keyboard.press('Enter'); want(await p.locator('.o details').nth(0).getAttribute('open') !== o, 'details');
    }
    await p.evaluate(() => scrollTo(0, 1e6)); await wait(300); await shot(4);
    const tiny = await p.evaluate(() => [...document.querySelectorAll('svg text,p,button,td')].filter(e => e.getBoundingClientRect().width && parseFloat(getComputedStyle(e).fontSize) < 13).map(e => e.textContent)); want(!tiny.length, 'tiny ' + tiny.length + tiny[0]);
  } catch (e) { err('STOP ' + e.message.slice(0, 300)); } await c.close(); }));
console.log(bad.length ? bad.join('\n') : 'ALL PASSED'); await b.close(); })();
