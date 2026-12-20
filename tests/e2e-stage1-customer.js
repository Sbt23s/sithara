async (page) => { const __R = []; try {
  await page.setViewportSize({ width: 1366, height: 900 });
  const R = __R; const ok = (n, c, x = '') => R.push((c ? 'PASS ' : 'FAIL ') + n + (c ? '' : '  -> ' + x));
  const B = 'http://localhost:5180';
  const F = 'D:/Downloads-old/sithara/insurance-ai/tests/fixtures/';
  const jsErrors = []; page.on('pageerror', e => jsErrors.push(e.message));
  const click = (sel) => page.evaluate((q) => document.querySelector(q).click(), sel);
  const btn = (text, scope = 'body') => page.evaluate(([t, s]) => { const b = [...document.querySelector(s).querySelectorAll('button, a.btn')].find(x => x.textContent.trim() === t); if (!b) throw new Error('no button ' + t); b.click(); }, [text, scope]);
  const go = async (p) => { await page.goto(B + p, { waitUntil: 'networkidle' }); await page.waitForTimeout(500); };
  const path = () => new URL(page.url()).pathname;
  const content = async () => page.locator('.content').innerText();
  const modal = async () => (await page.locator('.modal').count()) ? page.locator('.modal').innerText() : '';
  const fill = (n, v) => page.fill(`.modal [name="${n}"]`, v);
  const pick = (n, v) => page.selectOption(`.modal select[name="${n}"]`, v);
  const toastText = async () => { await page.waitForSelector('.toast', { timeout: 5000 }).catch(() => {}); return (await page.locator('.toast').allInnerTexts()).join(' | '); };
  const waitModalClosed = () => page.waitForSelector('.modal', { state: 'detached', timeout: 6000 }).then(() => true).catch(() => false);
  const login = async (e, p) => { await go('/login'); await page.evaluate(() => localStorage.clear()); await go('/login'); await page.fill('input[name=email]', e); await page.fill('input[name=password]', p); await click('button[type=submit]'); await page.waitForSelector('.topbar', { timeout: 8000 }); await page.waitForTimeout(800); };

  await login('ravi@test.com', 'Test@1234');
  ok('Ravi lands on dashboard', path() === '/dashboard');
  ok('empty dashboard shows No policies yet', (await content()).includes('No policies yet'));

  // ---------- FAMILY ----------
  await go('/family');
  ok('family: Self card + Account holder label', (await content()).includes('Ravi Kumar') && (await content()).includes('Account holder'));
  await btn('+ Add member'); await page.waitForSelector('.modal');
  await btn('Add member', '.modal'); await page.waitForTimeout(300);
  ok('family: empty form shows 2 errors', (await page.locator('.modal .field-error').count()) === 2);
  await fill('full_name', 'Meena Kumar'); await pick('relation', 'Mother'); await fill('date_of_birth', '1960-05-10');
  await btn('Add member', '.modal'); ok('family: add Meena closes modal', await waitModalClosed());
  ok('family: toast + card', (await toastText()).includes('added') && (await content()).includes('Meena Kumar') && (await content()).includes('66 yrs'), await content());
  await btn('+ Add member'); await page.waitForSelector('.modal'); await fill('full_name', 'Temp Person'); await pick('relation', 'Other'); await fill('date_of_birth', '2999-01-01');
  await btn('Add member', '.modal'); await page.waitForTimeout(300); ok('family: future DOB rejected', (await modal()).includes('cannot be in the future'));
  await fill('date_of_birth', ''); await btn('Add member', '.modal'); await waitModalClosed();
  await page.waitForFunction(() => document.querySelectorAll('.item-card').length === 3, null, { timeout: 5000 }).catch(() => {});
  ok('family: 3 cards', (await page.locator('.item-card').count()) === 3);
  // edit Temp
  await page.evaluate(() => { const c = [...document.querySelectorAll('.item-card')].find(x => x.textContent.includes('Temp Person')); [...c.querySelectorAll('button')].find(b => b.textContent === 'Edit').click(); });
  await page.waitForSelector('.modal'); await fill('full_name', 'Temp Edited'); await btn('Save changes', '.modal'); await waitModalClosed();
  await page.waitForFunction(() => document.querySelector('.content').innerText.includes('Temp Edited'), null, { timeout: 5000 }).catch(() => {});
  ok('family: edit works', (await content()).includes('Temp Edited'));
  // Self cannot change relation
  await page.evaluate(() => { const c = [...document.querySelectorAll('.item-card')].find(x => x.textContent.includes('Account holder')); [...c.querySelectorAll('button')].find(b => b.textContent === 'Edit').click(); });
  await page.waitForSelector('.modal'); ok('family: Self relation locked', await page.locator('.modal select[name=relation]').isDisabled()); await btn('Cancel', '.modal'); await waitModalClosed();
  // delete Temp
  await page.evaluate(() => { const c = [...document.querySelectorAll('.item-card')].find(x => x.textContent.includes('Temp Edited')); [...c.querySelectorAll('button')].find(b => b.textContent === 'Delete').click(); });
  await page.waitForSelector('.modal'); await btn('Yes, delete', '.modal'); await waitModalClosed();
  await page.waitForFunction(() => document.querySelectorAll('.item-card').length === 2, null, { timeout: 5000 }).catch(() => {});
  ok('family: delete works', !(await content()).includes('Temp Edited') && (await page.locator('.item-card').count()) === 2);

  // ---------- POLICIES ----------
  const today = new Date(); const iso = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const plus = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return iso(d); };
  await go('/policies');
  ok('policies: empty state', (await content()).includes('No policies yet'));
  await btn('+ Add policy'); await page.waitForSelector('.modal');
  await btn('Add policy', '.modal'); await page.waitForTimeout(300);
  ok('policies: empty form shows 6 errors', (await page.locator('.modal .field-error').count()) === 6, String(await page.locator('.modal .field-error').count()));
  await pick('company_id', { label: 'Star Health and Allied Insurance' }); await fill('policy_number', 'HLT-1001'); await fill('start_date', '2026-01-01'); await fill('end_date', '2025-01-01'); await fill('premium_amount', '12000'); await fill('coverage_amount', '500000');
  await btn('Add policy', '.modal'); await page.waitForTimeout(300); ok('policies: end before start rejected', (await modal()).includes('End date must be after'));
  await fill('start_date', '2025-01-01'); await fill('end_date', '2027-12-31'); await btn('Add policy', '.modal'); ok('policies: Health added', await waitModalClosed());
  const add = async (member, type, company, num, s, e, prem, cov, extra = {}) => {
    await btn('+ Add policy'); await page.waitForSelector('.modal');
    await pick('member_id', { label: member }); await pick('policy_type', type); await pick('company_id', { label: company });
    await fill('policy_number', num); await fill('start_date', s); await fill('end_date', e); await fill('premium_amount', String(prem)); await fill('coverage_amount', String(cov));
    for (const [k, v] of Object.entries(extra)) await fill(k, v);
    await btn('Add policy', '.modal'); return waitModalClosed();
  };
  ok('policies: Life added', await add('Ravi Kumar (Self)', 'Life', 'Life Insurance Corporation of India', 'LIF-2001', '2020-06-01', '2045-06-01', 25000, 2000000, { nominee: 'Meena Kumar' }));
  ok('policies: Vehicle added (expires in 10 days)', await add('Ravi Kumar (Self)', 'Vehicle', 'ICICI Lombard General Insurance', 'VEH-3001', plus(-355), plus(10), 8000, 600000, { vehicle_number: 'tn01ab1234' }));
  // unverified company warning + Mother health
  await btn('+ Add policy'); await page.waitForSelector('.modal'); await pick('company_id', { label: 'ABC Insurance (Demo) (Verification Required)' });
  ok('policies: unverified company warning in form', (await modal()).includes('Verification Required'));
  await btn('Cancel', '.modal'); await waitModalClosed();
  ok('policies: Mother Health (ABC) added', await add('Meena Kumar (Mother)', 'Health', 'ABC Insurance (Demo) (Verification Required)', 'HLT-4001', '2025-03-01', '2027-06-01', 9000, 300000));
  ok('policies: Property (QuickCover) added', await add('Ravi Kumar (Self)', 'Property', 'QuickCover Policies (Demo) (Unverified)', 'PRP-5001', plus(-20), plus(345), 15000, 2000000, { property_address: '12 Lake Road, Chennai' }));
  // duplicate policy number
  await btn('+ Add policy'); await page.waitForSelector('.modal');
  await pick('company_id', { label: 'Star Health and Allied Insurance' }); await fill('policy_number', 'HLT-1001'); await fill('start_date', '2025-01-01'); await fill('end_date', '2027-12-31'); await fill('premium_amount', '1'); await fill('coverage_amount', '1');
  await btn('Add policy', '.modal'); await page.waitForTimeout(800); ok('policies: duplicate number message', (await modal()).includes('already exists'));
  await btn('Cancel', '.modal'); await waitModalClosed();
  ok('policies: 5 cards', (await page.locator('.item-card').count()) === 5, String(await page.locator('.item-card').count()));
  let t = await content();
  ok('policies: Life has no running balance text', t.includes('no running balance'));
  ok('policies: Health remaining Rs. 5,00,000', t.includes('Rs. 5,00,000'));
  ok('policies: vehicle number upper-cased', t.includes('TN01AB1234'));
  ok('policies: 10 days left badge', t.includes('10 days left'));
  ok('policies: unverified badges shown', t.includes('Unverified') && t.includes('Verification Required'));
  await page.selectOption('.filters select[name=type]', 'Health'); await page.waitForTimeout(200);
  ok('policies: filter Health = 2', (await page.locator('.item-card').count()) === 2);
  await page.selectOption('.filters select[name=type]', ''); await page.fill('.filters input[name=q]', 'veh-30'); await page.waitForTimeout(200);
  ok('policies: search finds 1', (await page.locator('.item-card').count()) === 1);
  await page.fill('.filters input[name=q]', ''); await page.selectOption('.filters select[name=status]', 'Expired'); await page.waitForTimeout(200);
  ok('policies: Expired filter empty state', (await content()).includes('No matching policies'));
  await page.selectOption('.filters select[name=status]', '');

  await go('/dashboard'); t = await content();
  ok('dashboard: total coverage Rs. 54,00,000 (5L+20L+6L+3L+20L)', t.includes('Rs. 54,00,000'), t.slice(0, 400));
  ok('dashboard: unverified banner (2 policies)', t.includes('2 of your active policies are'));
  ok('dashboard: renewal VEH-3001', t.includes('VEH-3001') && t.includes('10 days left'));

  ok("no JS errors so far", jsErrors.length === 0, JSON.stringify(jsErrors));
  const bad = R.filter(x => x.startsWith('FAIL'));
  return R.join('\n') + `\n\nTOTAL ${R.length} FAIL ${bad.length}`;
} catch (e) { __R.push('ABORT: ' + e.message.split('\n')[0]); } return __R.join('\n'); }
