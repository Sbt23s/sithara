// Stage 4 - every page for every role: loads, no JS errors, no crash text, full-screen width, RBAC, public pages, settings live, branding, reports.
// Needs: test backend 8769 + vite 5180, after stages 1-3 (ravi password NewPass@123). Run via Playwright run_code.
async (page) => {
  const R = []; const ok = (n, c, x = '') => R.push((c ? 'PASS ' : 'FAIL ') + n + (c ? '' : '  -> ' + String(x).slice(0, 200)));
  const B = 'http://localhost:5180';
  const errs = []; page.on('pageerror', e => errs.push(e.message));
  const cons = []; page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource|favicon/.test(m.text())) cons.push(m.text()); });
  try {
    await page.setViewportSize({ width: 1920, height: 1000 });
    const go = async (p) => { await page.goto(B + p, { waitUntil: 'networkidle' }); await page.waitForTimeout(500); };
    const login = async (e, p) => { for (let i = 0; i < 3; i++) { await go('/login'); await page.evaluate(() => localStorage.clear()); await go('/login'); await page.fill('input[name=email]', e); await page.fill('input[name=password]', p); await page.evaluate(() => document.querySelector('button[type=submit]').click()); try { await page.waitForSelector('.topbar', { timeout: 6000 }); return; } catch (x) { } } throw new Error('login failed ' + e); };
    const body = () => page.evaluate(() => document.body.innerText);
    const sweep = async (role, routes) => {
      for (const r of routes) {
        const before = errs.length + cons.length; await go(r);
        const t = await body(); const w = await page.evaluate(() => document.querySelector('.content')?.getBoundingClientRect().width || 0);
        ok(`${role} ${r}: renders, no crash`, t.length > 60 && !/Something went wrong|Cannot read|undefined is not|Unexpected token/.test(t), t.slice(0, 100));
        ok(`${role} ${r}: no JS/console errors`, errs.length + cons.length === before, errs.concat(cons).slice(before).join(' | '));
        ok(`${role} ${r}: uses the full screen width (>1500px at 1920)`, w > 1500, w);
      }
    };
    // ---- public pages
    for (const r of ['/login', '/register', '/forgot-password', '/reset-password?token=abc', '/verify-email?token=abc', '/no-such-page']) {
      const before = errs.length; await page.evaluate(() => localStorage.clear()); await go(r); const t = await body();
      ok(`public ${r}: renders`, t.length > 40 && !/Something went wrong/.test(t), t.slice(0, 80)); ok(`public ${r}: no JS errors`, errs.length === before, errs.slice(before));
    }
    ok('404 page shows not-found', /not found|404/i.test(await body()));
    await page.evaluate(() => localStorage.clear()); await go('/dashboard'); ok('anonymous /dashboard goes to login', new URL(page.url()).pathname === '/login');
    await go('/admin'); ok('anonymous /admin goes to login', new URL(page.url()).pathname === '/login');
    // ---- customer
    await login('ravi@test.com', 'NewPass@123');
    await sweep('customer', ['/dashboard', '/family', '/policies', '/payments', '/claims', '/insights', '/notifications', '/profile', '/assistant']);
    for (const r of ['/admin', '/admin/claims', '/admin/ml', '/admin/settings', '/admin/users']) { await go(r); ok(`customer blocked from ${r}`, !/Model versions|System Settings|Claims Review|Users & Roles/.test(await body()) && new URL(page.url()).pathname !== r || /not allowed|access|denied|forbidden/i.test(await body()), page.url()); }
    // ---- reviewer
    await login('rev@t.com', 'Strong#Pass123');
    await sweep('reviewer', ['/admin', '/admin/claims', '/notifications', '/profile', '/assistant']);
    for (const r of ['/admin/ml', '/admin/settings', '/admin/users', '/admin/audit', '/admin/companies', '/dashboard']) { await go(r); ok(`reviewer blocked from ${r}`, !/Model versions|Save settings|Audit log|Users & Roles/.test(await body()), (await body()).slice(0, 80)); }
    // ---- admin
    await login('admin@t.com', 'Strong#Pass123');
    await sweep('admin', ['/admin', '/admin/claims', '/admin/families', '/admin/policies', '/admin/companies', '/admin/users', '/admin/ml', '/admin/settings', '/admin/audit', '/admin/chatbot', '/admin/knowledge', '/notifications', '/profile', '/assistant']);
    // ---- settings are live (risk limits) and invalid values refused
    await go('/admin/settings');
    const api = (p, o) => page.evaluate(async ([p, o]) => { const t = localStorage.getItem('token'); const r = await fetch('http://localhost:8769' + p, { ...(o || {}), headers: { Authorization: 'Bearer ' + t, 'Content-Type': 'application/json' } }); return [r.status, await r.text()]; }, [p, o]);
    let r = await api('/admin/settings', { method: 'PUT', body: JSON.stringify({ values: { risk_low_max: 999 } }) }); ok('settings: invalid value refused (400/422)', [400, 422].includes(r[0]), r);
    r = await api('/admin/settings', { method: 'PUT', body: JSON.stringify({ values: { risk_low_max: 25 } }) }); ok('settings: valid value saved', r[0] === 200, r);
    r = await api('/admin/settings'); ok('settings: read back 25', r[1].includes('25'), r[1].slice(0, 120));
    await api('/admin/settings', { method: 'PUT', body: JSON.stringify({ values: { risk_low_max: 30 } }) });
    await go('/admin/settings'); const st = await body(); ok('settings page shows ML & Risk + Email + Branding + auto-activate', /ML & Risk/i.test(st) && /Email/i.test(st) && /Branding/i.test(st) && /Auto-activate/i.test(st), st.slice(0, 100));
    // ---- reports and exports respond
    r = await page.evaluate(async () => { const t = localStorage.getItem('token'); const x = await fetch('http://localhost:8769/reports/overview.pdf', { headers: { Authorization: 'Bearer ' + t } }); return [x.status, (await x.arrayBuffer()).byteLength]; }); ok('admin overview PDF downloads', r[0] === 200 && r[1] > 1000, r);
    // ---- sign out works
    await page.evaluate(() => [...document.querySelectorAll('button,.icon-btn')].find(b => /sign out|log ?out/i.test(b.getAttribute('aria-label') || b.title || b.textContent || ''))?.click()); await page.waitForTimeout(800);
    ok('sign out returns to login', new URL(page.url()).pathname === '/login', page.url());
    ok('no uncaught JS errors in whole run', errs.length === 0, errs.join(' | '));
  } catch (e) { R.push('ABORT: ' + e.message.split('\n')[0]); }
  R.push('TOTAL ' + R.filter(x => /^(PASS|FAIL)/.test(x)).length + ' FAIL ' + R.filter(x => x.startsWith('FAIL')).length);
  return R.filter(x => !x.startsWith('PASS')).join('\n') || 'ALL PASS';
}
