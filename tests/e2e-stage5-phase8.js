async (page) => { const __R = []; try {
  await page.setViewportSize({ width: 1366, height: 900 });
  const R = __R; const ok = (n, c, x = '') => R.push((c ? 'PASS ' : 'FAIL ') + n + (c ? '' : '  -> ' + x));
  const B = 'http://localhost:5180'; const F = 'D:/Downloads-old/sithara/insurance-ai/tests/fixtures/'; const IMG = 'D:/Downloads-old/sithara/insurance-ai/docs/manual_img/';
  const errs = []; page.on('pageerror', e => errs.push(e.message)); page.on('dialog', d => d.accept());
  const click = (sel) => page.evaluate((q) => document.querySelector(q).click(), sel);
  const btn = (text, scope = 'body') => page.evaluate(([t, s]) => { const b = [...document.querySelector(s).querySelectorAll('button, a.btn')].find(x => x.textContent.trim() === t); if (!b) throw new Error('no button ' + t); b.click(); }, [text, scope]);
  const go = async (p) => { await page.goto(B + p, { waitUntil: 'networkidle' }); await page.waitForTimeout(700); };
  const content = async () => page.locator('.content').innerText();
  const modal = async () => (await page.locator('.modal').count()) ? page.locator('.modal').innerText() : '';
  const shot = async (n) => { await page.waitForTimeout(400); await page.screenshot({ path: IMG + n + '.jpg', type: 'jpeg', quality: 80 }); };
  const login = async (e, p) => { for (let i = 0; i < 3; i++) { await go('/login'); await page.evaluate(() => localStorage.clear()); await go('/login'); await page.fill('input[name=email]', e); await page.fill('input[name=password]', p); await click('button[type=submit]'); await page.waitForTimeout(1500); if (!page.url().includes('/login')) return; } };
  const plus = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };

  await login('ravi@test.com', 'Test@1234');
  // 1. policy document intelligence with a SCANNED image (real OCR)
  await go('/policies'); await btn('+ Add policy'); await page.waitForSelector('.modal'); await shot('p01_policy_upload');
  await page.setInputFiles('#policy-doc', F + 'policy_scan.png');
  await page.waitForSelector('[data-testid=extract-result]', { timeout: 60000 }); await shot('p02_policy_prefilled');
  const m = await modal();
  ok('extract banner shows count', /Read \d+ of \d+ details/.test(m), m.slice(0, 300));
  ok('policy number prefilled', await page.inputValue('.modal [name=policy_number]') === 'SH-2026-445566');
  ok('dates prefilled', await page.inputValue('.modal [name=start_date]') === '2026-04-01' && await page.inputValue('.modal [name=end_date]') === '2027-03-31');
  ok('premium+cover prefilled', await page.inputValue('.modal [name=premium_amount]') === '18200' && await page.inputValue('.modal [name=coverage_amount]') === '700000');
  ok('company selected', (await page.locator('.modal select[name=company_id] option:checked').innerText()).startsWith('Star Health'));
  const before = await page.evaluate(() => fetch('/x').catch(() => 1) && 0);
  await btn('Cancel', '.modal'); await page.waitForTimeout(500);
  await go('/policies'); ok('cancel saved nothing', !(await content()).includes('SH-2026-445566'));
  await btn('+ Add policy'); await page.waitForSelector('.modal');
  await page.setInputFiles('#policy-doc', F + 'policy_scan.png'); await page.waitForSelector('[data-testid=extract-result]', { timeout: 60000 });
  await btn('Add policy', '.modal'); await page.waitForSelector('.modal', { state: 'detached', timeout: 7000 }).catch(() => {});
  await page.waitForTimeout(800); ok('user confirmed -> policy saved', (await content()).includes('SH-2026-445566'));
  await btn('+ Add policy'); await page.waitForSelector('.modal');
  await page.setInputFiles('#policy-doc', F + 'policy_vehicle_partial.pdf'); await page.waitForSelector('[data-testid=extract-result]', { timeout: 60000 }); await shot('p03_policy_missing');
  ok('missing fields listed', (await modal()).includes('Not found - please fill in'));
  await btn('Cancel', '.modal');

  // 2. duplicate invoice (two claims same bill)
  await go('/claims');
  const sub = async (amt, inv) => { await btn('+ Submit claim'); await page.waitForSelector('.modal'); const opts = await page.$$eval('.modal select[name=policy_id] option', o => o.filter(x => x.value).map(x => x.value)); await page.selectOption('.modal select[name=policy_id]', opts[0]); await page.fill('.modal [name=claim_amount]', String(amt)); await page.fill('.modal [name=incident_date]', plus(-2)); await page.fill('.modal [name=reason]', 'Hospital bill claim'); await page.fill('.modal [name=invoice_no]', inv); await btn('Submit claim', '.modal'); await page.waitForSelector('.modal', { state: 'detached', timeout: 8000 }).catch(() => {}); await page.waitForTimeout(800); };
  await btn('+ Submit claim'); await page.waitForSelector('.modal'); await page.fill('.modal [name=invoice_no]', 'INV-5001'); await shot('p04_claim_invoice'); await btn('Cancel', '.modal');
  await sub(1500, 'INV-5001'); await sub(1700, 'inv-5001');

  // reviewer sees reason
  await login('rev@t.com', 'Strong#Pass123');
  await go('/admin/claims');
  const rows = await page.locator('tbody tr').count(); ok('reviewer has claims', rows >= 2, rows);
  await page.locator('tbody tr').first().click().catch(() => {}); await page.waitForTimeout(800);
  let t = (await page.locator('body').innerText());
  if (!t.includes('already used')) { const b = page.locator('tbody tr button, tbody tr a').first(); await b.click().catch(() => {}); await page.waitForTimeout(900); t = await page.locator('body').innerText(); }
  ok('reviewer sees "already used in claim"', /Invoice INV-5001 already used in claim #\d+/.test(t), t.slice(0, 200)); await shot('p05_reviewer_duplicate');

  // 3. insights
  await login('ravi@test.com', 'Test@1234'); await go('/insights');
  const ins = await content(); ok('insights page', ins.includes('Protection score') && ins.includes('Suggested step'), ins.slice(0, 300)); await shot('p06_insights');
  ok('menu has AI Insights', (await page.locator('.sidebar').innerText()).includes('AI Insights'));
  const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }).catch(() => null), btn('Download insights PDF')]);
  ok('insights PDF downloads', !!dl && dl.suggestedFilename().endsWith('.pdf'));

  // 4 + 5 admin
  await login('admin@t.com', 'Strong#Pass123');
  await go('/admin/ml'); await page.waitForSelector('[data-testid=confusion]',{timeout:15000}).catch(()=>{}); const ml = await content();
  ok('ML page F1 column + matrix', ml.toLowerCase().includes('f1-score') && ml.toLowerCase().includes('predicted: flagged') && ml.toLowerCase().includes('actually fraud'), ml.slice(0, 200)); await shot('p07_ml_f1');
  await go('/admin/companies'); await page.waitForSelector('tbody tr',{timeout:15000}).catch(()=>{}); await page.waitForTimeout(500);
  const ct = await content(); ok('companies: last verified column + recheck badge', ct.toLowerCase().includes('last verified') && ct.toLowerCase().includes('re-check due'));
  await page.evaluate(() => { [...document.querySelectorAll('tbody tr')].find(r => r.innerText.includes('QuickCover'))?.querySelector('button').click(); }); await page.waitForSelector('.modal');
  await page.selectOption('.modal select[name=verification_status]', 'Verified'); await page.fill('.modal [name=registration_no]', 'IRDAI-777'); await page.fill('.modal [name=notes]', 'Verified on regulator site');
  await btn('Save', '.modal'); await page.waitForSelector('.modal', { state: 'detached', timeout: 7000 }).catch(() => {}); await page.waitForTimeout(800);
  await shot('p08_company_last_verified');
  await page.evaluate(() => { [...document.querySelectorAll('tbody tr')].find(r => r.innerText.includes('QuickCover'))?.querySelectorAll('button')[1].click(); }); await page.waitForSelector('[data-testid=history-table]');
  const ht = await modal(); ok('history modal lists change', ht.includes('IRDAI-777') && ht.includes('Verified on regulator site'), ht); await shot('p09_company_history');
  ok('no JS errors', errs.length === 0, errs.join('|'));
} catch (e) { __R.push('FAIL exception -> ' + e.message.slice(0, 400)); } return __R; }
