// ML page browser test (admin + reviewer). Setup: tests/tools/setup_ml_demo.sh (demo data + 1500 labelled history + models v2, v3).
async (page) => {
  const R=[]; const ok=(n,c)=>R.push((c?"PASS ":"FAIL ")+n);
  const IMG="d:/Downloads-old/sithara/insurance-ai/docs/manual_img/";
  const U="http://localhost:5180";
  const txt=()=>page.evaluate(()=>document.body.innerText);
  const clickBtn=(t,exact)=>page.evaluate(([t,exact])=>{const b=[...document.querySelectorAll('button')].find(b=>exact?b.textContent.trim()===t:b.textContent.includes(t)); b.click();},[t,exact]);
  const login=async(e,p)=>{for(let i=0;i<3;i++){await page.goto(U+"/login");await page.evaluate(()=>localStorage.clear());await page.goto(U+"/login");await page.waitForSelector("input[name=email]");await page.waitForTimeout(700);await page.fill("input[name=email]",e);await page.fill("input[name=password]",p);await page.evaluate(()=>document.querySelector("button[type=submit]").click());try{await page.waitForSelector(".topbar",{timeout:6000});break;}catch(x){if(i===2)throw x;}}await page.waitForTimeout(600);};
  const hasLink=(l)=>page.evaluate((l)=>!![...document.querySelectorAll('a')].find(a=>a.textContent.trim()===l),l);
  await page.setViewportSize({width:1366,height:900});
  await login("admin@t.com","Strong#Pass123");
  ok("menu has ML Model", await hasLink("ML Model"));
  await page.goto(U+"/admin/ml"); await page.waitForSelector("text=Model versions"); await page.evaluate(()=>{window.confirm=()=>true;});
  let t=await txt();
  ok("shows v1 Live + v2 + v3", /v1[\s\S]*Live/.test(t) && t.includes("v2") && t.includes("v3"));
  ok("labelled count shown", /Labelled so far:\s*\d+/.test(t));
  
  await clickBtn("Calculate risk"); await page.waitForSelector('[data-testid=sim-result]');
  ok("simulator result", (await page.textContent('[data-testid=sim-result]')).includes("Risk score"));
  await page.evaluate(()=>document.querySelector('[data-testid=sim-result]').scrollIntoView({block:"center"}));
  
  await page.evaluate(()=>document.querySelector('[data-testid=hist]').scrollIntoView({block:"center"}));
  ok("histogram 10 bars", await page.evaluate(()=>document.querySelectorAll('[data-testid=hist] .hist-bar').length===10));
  
  await page.evaluate(()=>window.scrollTo(0,0));
  const act=(v)=>page.evaluate((v)=>{const tr=[...document.querySelectorAll('tbody tr')].find(r=>r.querySelector('strong')?.textContent===v); [...tr.querySelectorAll('button')].find(b=>b.textContent==="Activate").click();},v);
  const live=(v)=>page.evaluate((v)=>/Live/.test([...document.querySelectorAll('tbody tr')].find(r=>r.querySelector('strong')?.textContent===v).textContent),v);
  await act("v2"); await page.waitForTimeout(1500); ok("v2 live", await live("v2"));
  await act("v1"); await page.waitForTimeout(1500); ok("rolled back v1 live", await live("v1"));
  ok("feedback train enabled", await page.evaluate(()=>![...document.querySelectorAll('button')].find(b=>b.textContent.includes("Train from reviewer")).disabled));
  await clickBtn("Train from reviewer"); await page.waitForSelector("text=/Trained v\\d+ on/",{timeout:60000}); ok("UI training works", true);
  await page.goto(U+"/admin/settings"); await page.waitForSelector("text=Open ML Model page"); ok("settings links to ML page", true);
  ok("auto-train settings visible", (await txt()).includes("Auto-train candidate"));
  await login("rev@t.com","Strong#Pass123");
  ok("reviewer has no ML menu", !(await hasLink("ML Model")));
  await page.goto(U+"/admin/ml"); await page.waitForTimeout(900);
  ok("reviewer blocked from ML page", !(await txt()).includes("Model versions"));
  await page.goto(U+"/admin/claims"); await page.waitForSelector("tbody tr"); await page.locator('label:has-text("Search") input').fill("HLT-4001"); await clickBtn("Search",true); await page.waitForTimeout(1200);
  await page.evaluate(()=>[...document.querySelectorAll('tbody tr')].find(r=>r.textContent.includes("HLT-4001")).click());
  await page.waitForSelector("text=If rejecting");
  await page.fill('textarea',"Amount is far above the bill shown");
  await clickBtn("Reject",true); await page.waitForTimeout(700);
  ok("reject without choice shows message", (await txt()).includes("Choose why you are rejecting"));
  
  await page.selectOption('select:has(option[value=fraud])',"fraud");
  await clickBtn("Reject",true); await page.waitForTimeout(1800);
  ok("rejected (fraud label)", (await txt()).includes("Rejected"));
  return R.join("\n");
}
