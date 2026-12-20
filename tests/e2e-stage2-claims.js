async (page) => { const __R = []; try {
  await page.setViewportSize({ width: 1366, height: 900 });
  const R = __R; const ok = (n, c, x = '') => R.push((c ? 'PASS ' : 'FAIL ') + n + (c ? '' : '  -> ' + x));
  const B = 'http://localhost:5180';
  const F = 'D:/Downloads-old/sithara/insurance-ai/tests/fixtures/';
  const jsErrors = []; page.on('pageerror', e => jsErrors.push(e.message));
  const click = (sel) => page.evaluate((q) => document.querySelector(q).click(), sel);
  const btn = (text, scope = 'body') => page.evaluate(([t, s]) => { const b = [...document.querySelector(s).querySelectorAll('button, a.btn')].find(x => x.textContent.trim() === t); if (!b) throw new Error('no button ' + t); b.click(); }, [text, scope]);
  const go = async (p) => { await page.goto(B + p, { waitUntil: 'networkidle' }); await page.waitForTimeout(600); };
  const path = () => new URL(page.url()).pathname;
  const content = async () => page.locator('.content').innerText();
  const modal = async () => (await page.locator('.modal').count()) ? page.locator('.modal').innerText() : '';
  const fill = (n, v) => page.fill(`.modal [name="${n}"]`, v);
  const pick = (n, v) => page.selectOption(`.modal select[name="${n}"]`, v);
  const toastText = async () => { await page.waitForSelector('.toast', { timeout: 5000 }).catch(() => {}); return (await page.locator('.toast').allInnerTexts()).join(' | '); };
  const waitModalClosed = () => page.waitForSelector('.modal', { state: 'detached', timeout: 7000 }).then(() => true).catch(() => false);
  const login = async (e, p) => { await go('/login'); await page.evaluate(() => localStorage.clear()); await go('/login'); await page.fill('input[name=email]', e); await page.fill('input[name=password]', p); await click('button[type=submit]'); await page.waitForSelector('.topbar', { timeout: 8000 }); await page.waitForTimeout(800); };
  const iso = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const plus = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return iso(d); };
  const newClaim = async (policyValue, amount, date, reason, file) => {
    await btn('+ Submit claim'); await page.waitForSelector('.modal');
    await pick('policy_id', policyValue); await fill('claim_amount', String(amount)); await fill('incident_date', date); await fill('reason', reason);
    if (file) await page.setInputFiles('.modal input[type=file]', F + file);
    await btn('Submit claim', '.modal');
  };

  await login('ravi@test.com', 'Test@1234');
  await go('/claims'); ok('claims: empty state', (await content()).includes('No claims yet'));

  // preselect from policies page
  await go('/policies');
  await page.evaluate(() => { const c = [...document.querySelectorAll('.item-card')].find(x => x.textContent.includes('HLT-1001')); [...c.querySelectorAll('a.btn')].find(a => a.textContent.includes('Submit claim')).click(); });
  await page.waitForSelector('.modal');
  ok('claims: link opens form with policy preselected', path() === '/claims' && (await page.locator('.modal select[name=policy_id]').inputValue()) === '1', page.url());
  ok('claims: remaining coverage hint', (await modal()).includes('Remaining coverage: Rs. 5,00,000'));

  // validations
  await btn('Submit claim', '.modal'); await page.waitForTimeout(300);
  ok('claims: empty form -> 3 errors', (await page.locator('.modal .field-error').count()) === 3, String(await page.locator('.modal .field-error').count()));
  await fill('claim_amount', '600000'); await fill('incident_date', '2026-06-01'); await fill('reason', 'abc'); await btn('Submit claim', '.modal'); await page.waitForTimeout(300);
  let m = await modal(); ok('claims: amount above remaining rejected', m.includes('more than the available coverage'));
  ok('claims: short reason rejected', m.includes('at least 5 characters'));
  await fill('claim_amount', '30000'); await fill('incident_date', '2024-01-01'); await fill('reason', 'Hospital admission for fever treatment'); await btn('Submit claim', '.modal'); await page.waitForTimeout(300);
  ok('claims: incident before policy start rejected', (await modal()).includes('inside the policy period'));
  await fill('incident_date', '2026-06-01');
  await page.setInputFiles('.modal input[type=file]', F + 'note.txt'); await page.waitForTimeout(200);
  ok('claims: .txt rejected on the spot', (await modal()).includes('Only PDF, JPG or PNG'));
  await page.setInputFiles('.modal input[type=file]', F + 'big.pdf'); await page.waitForTimeout(200);
  ok('claims: 6 MB file rejected on the spot', (await modal()).includes('larger than 5 MB'));
  await page.setInputFiles('.modal input[type=file]', F + 'fake.pdf'); await page.waitForTimeout(200);
  await btn('Submit claim', '.modal'); await page.waitForTimeout(1200);
  ok('claims: fake PDF (wrong content) rejected by server', (await modal()).includes('does not match'), (await modal()).slice(0, 200));
  await page.setInputFiles('.modal input[type=file]', F + 'bill.pdf'); await page.waitForTimeout(200);
  await btn('Submit claim', '.modal'); ok('claims: valid claim #1 submitted', await waitModalClosed());
  ok('claims: toast shows number', (await toastText()).includes('Claim #1 submitted'));
  await page.waitForTimeout(600);
  let t = await content();
  ok('claims: row #1 Pending Rs. 30,000', t.includes('#1') && t.includes('Rs. 30,000') && t.includes('Pending'), t);
  ok('claims: URL param cleared', !page.url().includes('policy='));

  // detail + download
  await page.evaluate(() => document.querySelector('table tbody tr').click()); await page.waitForSelector('.modal');
  await page.waitForSelector('.modal >> text=Hospital admission', { timeout: 6000 }).catch(() => {});
  m = await modal();
  ok('claims: detail shows reason + progress step', m.includes('Hospital admission') && (m.includes('Waiting for review') || m.includes('Under review by our team')));
  const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 6000 }).catch(() => null), page.evaluate(() => [...document.querySelectorAll('.modal .linklike')].find(b => /Download/.test(b.textContent)).click())]);
  ok('claims: document download works (claim-1.pdf)', dl && dl.suggestedFilename() === 'claim-1.pdf', dl && dl.suggestedFilename());
  await page.keyboard.press('Escape'); ok('claims: Esc closes detail', await waitModalClosed());

  // duplicate (same amount in 30 days) -> flagged; other claims
  await newClaim('1', 30000, '2026-06-01', 'Follow-up hospital bill for same treatment'); await waitModalClosed();
  await newClaim('5', 1900000, plus(-5), 'House fire damage, urgent repairs needed', 'bill.pdf'); ok('claims: Property claim submitted', await waitModalClosed());
  await newClaim('4', 250000, '2026-12-10', 'Surgery for mother at city hospital'); await waitModalClosed();
  await newClaim('2', 100000, '2026-10-01', 'Accidental disability benefit claim'); await waitModalClosed();
  await page.waitForTimeout(800); t = await content();
  const rows = await page.locator('table tbody tr').count();
  ok('claims: 5 claims listed', rows === 5, String(rows));
  const statuses = await page.locator('table tbody tr td:last-child').allInnerTexts();
  ok('claims: risky claims are Under Review, others Pending', statuses.includes('Pending') && statuses.includes('Under Review'), JSON.stringify(statuses));
  ok('claims: customer NEVER sees risk score/fraud text', !/risk score|fraud|\/ 100|anomal/i.test(t + (await page.locator('body').innerText())));
  await page.selectOption('.filters select[name=status]', 'Under Review'); await page.waitForTimeout(250);
  ok('claims: status filter', (await page.locator('table tbody tr').count()) === statuses.filter(s => s === 'Under Review').length);
  await page.selectOption('.filters select[name=status]', ''); await page.fill('.filters input[name=q]', 'PRP-5001'); await page.waitForTimeout(250);
  ok('claims: search by policy number = 1', (await page.locator('table tbody tr').count()) === 1);
  await page.fill('.filters input[name=q]', '');

  // life claim above sum assured
  await newClaim('2', 3000000, '2026-10-02', 'Too large claim for life policy'); await page.waitForTimeout(400);
  ok('claims: Life claim above sum assured blocked', (await modal()).includes('more than the available coverage'), (await modal()).slice(0, 160));
  await btn('Cancel', '.modal'); await waitModalClosed();

  // ---------- NOTIFICATIONS ----------
  await go('/notifications');
  const unread0 = await page.locator('.bell .dot').count() ? await page.locator('.bell .dot').innerText() : '0';
  ok('bell: shows unread count', unread0 !== '0', unread0);
  t = await content();
  ok('notifications: claim submitted entries', (t.match(/Claim submitted/g) || []).length >= 4, t.slice(0, 300));
  ok('notifications: expiry reminder for VEH-3001', t.includes('Policy expiring soon') && t.includes('VEH-3001'));
  await page.evaluate(() => document.querySelector('.notif.unread').click()); await page.waitForTimeout(800);
  const unread1 = await page.locator('.bell .dot').count() ? await page.locator('.bell .dot').innerText() : '0';
  ok('notifications: clicking one marks read (count drops)', Number(unread1.replace('+', '')) < Number(unread0.replace('+', '')) || unread0 === '9+', `${unread0} -> ${unread1}`);
  await btn('Show unread only'); await page.waitForTimeout(400);
  ok('notifications: unread-only filter has items', (await page.locator('.notif').count()) > 0);
  await btn('Mark all as read'); await page.waitForTimeout(800);
  ok('notifications: mark all -> bell clears', (await page.locator('.bell .dot').count()) === 0);
  ok('notifications: unread-only now empty', (await content()).includes('No unread notifications'));

  // ---------- DASHBOARD with claims ----------
  await go('/dashboard'); t = await content();
  ok('dashboard: claims total 5', /Claims\s*\n?\s*5/.test(t) || t.includes('5\n'), t.slice(0, 500));

  // ---------- PROFILE ----------
  await go('/profile');
  await page.fill('input[name=mobile]', '123'); await page.evaluate(() => document.querySelectorAll('form')[0].requestSubmit()); await page.waitForTimeout(300);
  ok('profile: bad mobile rejected', (await content()).includes('exactly 10 digits'));
  await page.fill('input[name=full_name]', 'Ravi Kumar S'); await page.fill('input[name=mobile]', '9111111111'); await page.evaluate(() => document.querySelectorAll('form')[0].requestSubmit()); await page.waitForTimeout(900);
  ok('profile: saved + topbar name updated', (await toastText()).includes('Profile updated') && (await page.locator('.topbar').innerText()).includes('Ravi Kumar S'));
  await go('/family'); ok('profile: Self family member renamed too', (await content()).includes('Ravi Kumar S'));
  await go('/profile');
  const pw = async (c, n, k) => { await page.fill('input[name=current_password]', c); await page.fill('input[name=new_password]', n); await page.fill('input[name=confirm]', k); await page.evaluate(() => document.querySelectorAll('form')[1].requestSubmit()); await page.waitForTimeout(1200); };
  await pw('wrongpass1', 'NewPass@123', 'NewPass@123'); ok('profile: wrong current password rejected', (await content()).includes('Current password is incorrect'));
  await pw('Test@1234', 'NewPass@123', 'Mismatch@123'); ok('profile: mismatch rejected', (await content()).includes('do not match'));
  await pw('Test@1234', 'short', 'short'); ok('profile: weak password rejected', (await content()).includes('at least 8'));
  await pw('Test@1234', 'NewPass@123', 'NewPass@123'); ok('profile: password changed', (await toastText()).includes('Password changed'));
  await page.evaluate(() => localStorage.clear()); await go('/login'); await page.fill('input[name=email]', 'ravi@test.com'); await page.fill('input[name=password]', 'Test@1234'); await click('button[type=submit]'); await page.waitForTimeout(1200);
  ok('profile: OLD password no longer works', path() === '/login' && (await page.locator('.alert').innerText()).includes('Invalid'));
  await page.fill('input[name=password]', 'NewPass@123'); await click('button[type=submit]'); await page.waitForTimeout(1200);
  ok('profile: NEW password works', path() === '/dashboard');

  ok('no JS errors', jsErrors.length === 0, JSON.stringify(jsErrors));
  const bad = R.filter(x => x.startsWith('FAIL'));
  return R.join('\n') + `\n\nTOTAL ${R.length} FAIL ${bad.length}`;
} catch (e) { __R.push('ABORT: ' + e.message.split('\n')[0]); } return __R.join('\n'); }
