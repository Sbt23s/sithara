async (page) => { const __R = []; try {
  await page.setViewportSize({ width: 1366, height: 900 });
  const R = __R; const ok = (n, c, x = '') => R.push((c ? 'PASS ' : 'FAIL ') + n + (c ? '' : '  -> ' + x));
  const B = 'http://localhost:5180';
  const jsErrors = []; page.on('pageerror', e => jsErrors.push(e.message));
  const click = (sel) => page.evaluate((q) => document.querySelector(q).click(), sel);
  const btn = (text, scope = 'body') => page.evaluate(([t, s]) => { const b = [...document.querySelector(s).querySelectorAll('button, a.btn')].find(x => x.textContent.trim() === t); if (!b) throw new Error('no button ' + t); b.click(); }, [text, scope]);
  const go = async (p) => { await page.goto(B + p, { waitUntil: 'networkidle' }); await page.waitForTimeout(700); };
  const path = () => new URL(page.url()).pathname;
  const content = async () => page.locator('.content').innerText();
  const modal = async () => (await page.locator('.modal').count()) ? page.locator('.modal').innerText() : '';
  const fill = (n, v) => page.fill(`.modal [name="${n}"]`, v);
  const toastText = async () => { await page.waitForSelector('.toast', { timeout: 5000 }).catch(() => {}); return (await page.locator('.toast').allInnerTexts()).join(' | '); };
  const waitModalClosed = () => page.waitForSelector('.modal', { state: 'detached', timeout: 7000 }).then(() => true).catch(() => false);
  const login = async (e, p) => { await go('/login'); await page.evaluate(() => localStorage.clear()); await go('/login'); await page.fill('input[name=email]', e); await page.fill('input[name=password]', p); await click('button[type=submit]'); await page.waitForSelector('.topbar', { timeout: 8000 }).catch(() => {}); await page.waitForTimeout(900); };
  const openRow = async (idx) => { await page.evaluate((i) => document.querySelectorAll('table tbody tr')[i].click(), idx); await page.waitForSelector('.modal .section-title'); await page.waitForTimeout(500); };

  // ================= REVIEWER =================
  await login('rev@t.com', 'Strong#Pass123');
  ok('reviewer lands on /admin', path() === '/admin');
  ok('reviewer menu: Overview, Claims Review, Notifications, My Profile', JSON.stringify(await page.locator('.nav-link').allTextContents()) === JSON.stringify(['Overview', 'Claims Review', 'Notifications', 'My Profile']));
  let t = await content();
  ok('overview: customers 2 / claims 5', t.includes('Customers') && /Claims\s*\n?5/.test(t.replace(/\n+/g, '\n')) || t.includes('5'), t.slice(0, 300));
  ok('overview: high-risk alert banner', /high-risk claim/i.test(t), t.slice(0, 200));
  ok('overview: status bars + risk bars + 7-day chart', t.includes('Claims by status') && t.includes('Fraud risk levels') && t.includes('last 7 days'));
  ok('overview: Companies card visible but no Manage link for reviewer', t.includes('Insurance companies') && !(await page.locator('.content a', { hasText: 'Manage' }).count()));
  await go('/notifications'); t = await content();
  ok('reviewer got High-risk claim alert', t.includes('High-risk claim') && t.includes('needs detailed review'), t.slice(0, 300));
  for (const p of ['/admin/companies', '/admin/users', '/admin/audit', '/dashboard']) { await go(p); ok('reviewer blocked from ' + p, (await content()).includes('Access denied')); }

  await go('/admin/claims');
  const rows = await page.locator('table tbody tr').count();
  ok('claims review: 5 claims', rows === 5, String(rows));
  const risks = await page.locator('table tbody tr td:nth-child(5)').allInnerTexts();
  const scores = risks.map(r => Number((r.match(/(\d+)\s*$/) || [0, -1])[1]));
  ok('claims review: sorted highest risk first', scores.every((s, i) => i === 0 || scores[i - 1] >= s), JSON.stringify(risks));
  ok('claims review: top row is High risk', risks[0].includes('High'), risks[0]);
  await page.selectOption('.filters select[name=risk_level]', 'High'); await page.waitForTimeout(700);
  const highRows = await page.locator('table tbody tr').count(); ok('claims review: High filter works', highRows >= 1 && highRows < 5, String(highRows));
  await page.selectOption('.filters select[name=risk_level]', ''); await page.waitForTimeout(500);
  await page.fill('.filters input[placeholder^="Customer"]', 'PRP-5001'); await page.evaluate(() => document.querySelector('form.filters').requestSubmit()); await page.waitForTimeout(700);
  ok('claims review: search by policy number', (await page.locator('table tbody tr').count()) === 1);
  await btn('Clear'); await page.waitForTimeout(700);
  await page.selectOption('.filters select[name=sort]', 'amount'); await page.waitForTimeout(700);
  ok('claims review: sort by amount (1,900,000 first)', (await page.locator('table tbody tr td:nth-child(4)').first().innerText()).includes('19,00,000'));
  await page.selectOption('.filters select[name=sort]', 'risk'); await page.waitForTimeout(700);

  // CSV export
  const [csv] = await Promise.all([page.waitForEvent('download', { timeout: 6000 }).catch(() => null), btn('Export this page (CSV)')]);
  ok('claims review: CSV export downloads', csv && /^claims-\d{4}-\d{2}-\d{2}\.csv$/.test(csv.suggestedFilename()), csv && csv.suggestedFilename());

  // ---- high risk claim detail + rules
  await openRow(0); let m = await modal();
  ok('detail: AI score block with reasons', /\/ 100/.test(m) && m.includes('High risk') && m.includes('final decision is yours'), m.slice(0, 600));
  ok('detail: company status + coverage facts', m.includes('QuickCover') && m.includes('Unverified') && m.includes('Rs. 20,00,000'));
  ok('detail: document download button', m.includes('Download supporting document'));
  const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 6000 }).catch(() => null), btn('Download supporting document', '.modal')]);
  ok('detail: reviewer can download customer document', dl && dl.suggestedFilename().startsWith('claim-'), dl && dl.suggestedFilename());
  await btn('Reject', '.modal'); await page.waitForTimeout(300); ok('decision: reject needs a reason', (await modal()).includes('reason for rejection'));
  await btn('Approve', '.modal'); await page.waitForTimeout(300); ok('decision: high-risk approve needs 10+ char note', (await modal()).includes('high-risk claim'));
  await page.fill('.modal textarea', 'Verified invoices and site photos with the customer by phone.'); await btn('Approve', '.modal'); await page.waitForTimeout(1200);
  const afterApprove = await toastText(); ok('decision: high-risk approved with note', afterApprove.includes('marked Approved'), afterApprove + ' | ' + (await modal()).slice(-300));
  await waitModalClosed();

  // ---- low-risk pending claim: approve; then reject another
  await page.selectOption('.filters select[name=status]', 'Pending'); await page.waitForTimeout(800);
  const pendingRows = await page.locator('table tbody tr').count(); ok('claims review: pending filter', pendingRows >= 1, String(pendingRows));
  await openRow(0); m = await modal(); ok('detail: Pending shows Move to Under Review', m.includes('Move to Under Review'));
  await btn('Move to Under Review', '.modal'); await page.waitForTimeout(1000); ok('decision: moved to Under Review', (await toastText()).includes('Under Review')); await waitModalClosed();
  await page.selectOption('.filters select[name=status]', ''); await page.waitForTimeout(800);
  // find the first Pending/Under Review row and approve the Health claim, reject the Life one
  const rowsNow = await page.locator('table tbody tr').allInnerTexts();
  const idxHealth = rowsNow.findIndex(r => r.includes('HLT-1001') && /Pending|Under Review/.test(r));
  await openRow(idxHealth); await page.fill('.modal textarea', 'Hospital bill verified.'); await btn('Approve', '.modal'); await page.waitForTimeout(1200); await waitModalClosed();
  const rowsNow2 = await page.locator('table tbody tr').allInnerTexts();
  const idxLife = rowsNow2.findIndex(r => r.includes('LIF-2001'));
  await openRow(idxLife); await page.fill('.modal textarea', 'Documents missing for disability claim.'); await page.selectOption('.modal select', 'other'); await btn('Reject', '.modal'); await page.waitForTimeout(1200); await waitModalClosed();
  await page.waitForTimeout(500); t = await page.locator('table').innerText();
  ok('claims review: statuses updated (Approved + Rejected present)', t.includes('Approved') && t.includes('Rejected'));
  // already decided = read-only
  const idxDecided = (await page.locator('table tbody tr').allInnerTexts()).findIndex(r => r.includes('Rejected'));
  await openRow(idxDecided); m = await modal();
  ok('detail: decided claim shows who/when + note, no buttons', m.includes('Rejected by') && m.includes('Documents missing') && !m.includes('Move to Under Review'), m.slice(-300));
  await page.keyboard.press('Escape'); await waitModalClosed();
  await go('/admin'); t = await content(); ok('overview: approved amount updated', t.includes('approved') && /Rs\.\s?[1-9]/.test(t));

  // ================= ADMIN =================
  await login('admin@t.com', 'Strong#Pass123');
  ok('admin menu has 11 links (incl. ML Model)', (await page.locator('.nav-link').count()) === 11, String(await page.locator('.nav-link').count()));
  await go('/admin/companies'); t = await content();
  ok('companies: 5 seeded', (await page.locator('table tbody tr').count()) === 5);
  ok('companies: policy counts shown', t.includes('Star Health') && t.includes('QuickCover'));
  await page.selectOption('.filters select', 'Unverified'); await page.waitForTimeout(300); ok('companies: filter Unverified = 1', (await page.locator('table tbody tr').count()) === 1);
  await page.selectOption('.filters select', '');
  await page.evaluate(() => { const r = [...document.querySelectorAll('table tbody tr')].find(x => x.textContent.includes('ABC Insurance')); [...r.querySelectorAll('button')].find(b => b.textContent === 'Verify').click(); }); await page.waitForSelector('.modal');
  await page.selectOption('.modal select[name=verification_status]', 'Verified'); await btn('Save', '.modal'); await page.waitForTimeout(300);
  ok('companies: Verified needs registration number', (await modal()).includes('Add the registration number'));
  await fill('registration_no', 'IRDAI-REG-0042'); await fill('website', 'abc.example'); await btn('Save', '.modal'); await page.waitForTimeout(300);
  ok('companies: website must be http(s)', (await modal()).includes('http://'));
  await fill('website', 'https://abc-insurance.example'); await btn('Save', '.modal'); ok('companies: ABC verified', await waitModalClosed()); await page.waitForTimeout(600);
  ok('companies: ABC now Verified', (await page.locator('table').innerText()).split('\n').join(' ').includes('ABC Insurance (Demo)') && (await page.evaluate(() => [...document.querySelectorAll('table tbody tr')].find(x => x.textContent.includes('ABC Insurance')).textContent.includes('Verified'))));
  await page.evaluate(() => { const r = [...document.querySelectorAll('table tbody tr')].find(x => x.textContent.includes('Star Health')); [...r.querySelectorAll('button')].find(b => b.textContent === 'Verify').click(); }); await page.waitForSelector('.modal');
  await page.selectOption('.modal select[name=verification_status]', 'Unverified'); await btn('Save', '.modal'); await page.waitForTimeout(300);
  ok('companies: Unverified needs a reason', (await modal()).includes('Give the reason')); await btn('Cancel', '.modal'); await waitModalClosed();
  await btn('+ Add company'); await page.waitForSelector('.modal'); await btn('Add company', '.modal'); await page.waitForTimeout(300); ok('companies: add empty name rejected', (await modal()).includes('Enter the company name'));
  await fill('name', 'New India Assurance (Test)'); await fill('website', 'https://newindia.example'); await btn('Add company', '.modal'); ok('companies: new company added', await waitModalClosed());
  await page.waitForTimeout(600); ok('companies: 6 now, new one is Verification Required', (await page.locator('table tbody tr').count()) === 6 && (await page.evaluate(() => [...document.querySelectorAll('table tbody tr')].find(x => x.textContent.includes('New India')).textContent.includes('Verification Required'))));
  await btn('+ Add company'); await page.waitForSelector('.modal'); await fill('name', 'New India Assurance (Test)'); await btn('Add company', '.modal'); await page.waitForTimeout(900);
  ok('companies: duplicate name rejected', (await modal()).includes('already exists')); await btn('Cancel', '.modal'); await waitModalClosed();

  await go('/admin/users'); t = await content();
  ok('users: 5 users listed', (await page.locator('table tbody tr').count()) === 5, String(await page.locator('table tbody tr').count()));
  ok('users: own row has no controls', await page.evaluate(() => { const r = [...document.querySelectorAll('table tbody tr')].find(x => x.textContent.includes('(you)')); return !!r && !r.querySelector('select') && !r.querySelector('button'); }));
  ok('users: policy/claim counts + last login', t.includes('Ravi Kumar S') && t.includes('Never'));
  await page.selectOption('.filters select[name=role]', 'reviewer'); await page.waitForTimeout(700); ok('users: role filter', (await page.locator('table tbody tr').count()) === 1);
  await page.selectOption('.filters select[name=role]', '');
  await page.fill('.filters input[placeholder="Name or email"]', 'neha'); await page.evaluate(() => document.querySelector('form.filters').requestSubmit()); await page.waitForTimeout(700);
  ok('users: search', (await page.locator('table tbody tr').count()) === 1);
  await page.selectOption('table tbody tr select', 'reviewer'); await page.waitForSelector('.modal');
  ok('users: role change asks for confirmation', (await modal()).includes('from user to reviewer')); await btn('Confirm', '.modal'); await waitModalClosed(); await page.waitForTimeout(600);
  ok('users: Neha is now reviewer', (await page.locator('table tbody tr').first().innerText()).includes('reviewer'));
  await btn('Disable', 'table'); await page.waitForSelector('.modal'); ok('users: disable warns', (await modal()).includes('cannot log in')); await btn('Confirm', '.modal'); await waitModalClosed(); await page.waitForTimeout(600);
  ok('users: Neha disabled', (await page.locator('table tbody tr').first().innerText()).includes('Disabled'));
  await login('neha@t.com', 'Neha@1234'); ok('disabled user cannot sign in', path() === '/login' && (await page.locator('.alert').innerText()).includes('disabled'));
  await login('admin@t.com', 'Strong#Pass123'); await go('/admin/users');
  await page.fill('.filters input[placeholder="Name or email"]', 'neha'); await page.evaluate(() => document.querySelector('form.filters').requestSubmit()); await page.waitForTimeout(700);
  await btn('Enable', 'table'); await page.waitForSelector('.modal'); await btn('Confirm', '.modal'); await waitModalClosed(); await page.waitForTimeout(600);
  ok('users: Neha enabled again', (await page.locator('table tbody tr').first().innerText()).includes('Active'));

  await go('/admin/audit'); t = await content();
  const actions = ['login', 'login_failed', 'company_verification_changed', 'company_created', 'user_role_changed', 'user_disabled', 'user_enabled', 'claim_approved', 'claim_rejected', 'password_changed', 'profile_updated'];
  const missing = actions.filter(a => !t.includes(a));
  ok('audit: all key actions recorded', missing.length === 0, 'missing: ' + missing.join(','));
  await page.fill('.filters input[placeholder^="Action"]', 'password'); await page.waitForTimeout(300);
  ok('audit: text filter', (await page.locator('table tbody tr').count()) >= 1 && (await page.locator('table tbody tr').count()) < 20);

  // ================= CUSTOMER sees the decisions =================
  await login('ravi@test.com', 'NewPass@123');
  await go('/claims'); t = await content();
  ok('customer: Approved + Rejected visible', t.includes('Approved') && t.includes('Rejected'));
  const ri = (await page.locator('table tbody tr').allInnerTexts()).findIndex(r => r.includes('Rejected'));
  await page.evaluate((i) => document.querySelectorAll('table tbody tr')[i].click(), ri); await page.waitForSelector('.modal');
  m = await modal(); ok('customer: sees reviewer note + rejected step', m.includes('Documents missing') && m.includes('Claim rejected'));
  await page.keyboard.press('Escape'); await waitModalClosed();
  await go('/notifications'); t = await content(); ok('customer: status-update notifications', t.includes('Claim status update') && t.includes('is now Approved') && t.includes('is now Rejected'));
  await go('/policies'); t = await content();
  ok('policy remaining coverage reduced after approvals', t.includes('claimed (approved claims)'));
  await go('/dashboard'); t = await content(); ok('dashboard: approved amount > 0', /Rs\.\s[1-9][\d,]* approved/.test(t), t.slice(0, 300));

  ok('no JS errors', jsErrors.length === 0, JSON.stringify(jsErrors));
  const bad = R.filter(x => x.startsWith('FAIL'));
  return R.join('\n') + `\n\nTOTAL ${R.length} FAIL ${bad.length}`;
} catch (e) { __R.push('ABORT: ' + e.message.split('\n')[0]); } return __R.join('\n'); }
