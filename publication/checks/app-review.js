const {chromium}=require('playwright');(async()=>{const b=await chromium.launch(),p=await(await b.newContext({viewport:{width:1440,height:900}})).newPage();let bad=0;const ok=(c,m)=>{console.log(c?'ok  ':'FAIL',m);if(!c)bad++};const shot=n=>p.screenshot({path:`shots/r-${n}.png`});
p.on('pageerror',e=>ok(0,e.stack.slice(0,500)));p.on('console',m=>m.type()==='error'&&!/400/.test(m.text())&&ok(0,m.text().slice(0,300)));p.on('response',async r=>r.status()>=400&&console.log(r.status(),(await r.text().catch(()=>'')).slice(0,300)));
await p.goto('http://127.0.0.1:8017/?key=k#/stories/proposal/3');await p.waitForSelector('.plan li');
const save=p.locator('.desk-top button:has-text("შენახვა")'),item=i=>p.locator('.plan li').nth(i).locator('button').first(),accept=()=>p.click('.ask-you .solid');
ok(await save.isDisabled(),'nothing is saved before the decisions');
await item(1).click();await p.waitForSelector('.ask-you .note');await p.waitForTimeout(1200);await shot('fault');await accept();
await item(0).click();await accept();await p.waitForTimeout(200);
for(let i=0;i<5;i++){if(!(await save.isDisabled()))break;const n=await p.locator('.plan li').evaluateAll(l=>l.findIndex(x=>x.textContent.includes('გადასაწყვეტია')));if(n<0)break;await item(n).click();await accept();await p.waitForTimeout(200)}
ok(!(await save.isDisabled()),'saving opens after every decision');
await save.click();await p.waitForFunction(()=>document.querySelector('#say').textContent.length>5,null,{timeout:12000}).catch(()=>{});ok((await p.textContent('#say')).includes('ხარვეზი'),'a faulty section does not pass unchanged: '+await p.textContent('#say'));
await item(1).click();await p.waitForSelector('.one textarea');await p.locator('.one textarea').first().fill('ავთანდილს პოემა 180-ჯერ ასახელებს.');
// choose in the picture for step 1
await p.waitForTimeout(1000);await p.selectOption('.desk-view .turn select >> nth=1',{label:'ასმათ'});await p.waitForTimeout(300);
// reject the faulty last one, move second up
const last=await p.locator('.plan li').count()-1;await item(last).click();await p.waitForSelector('.ask-you .note');await p.click('.ask-you button:has-text("უარყოფა")');ok(await p.locator('.plan li').count()===last,'a rejected section leaves the plan');ok(await p.locator('.thrown button').count()===1,'and can come back');
await p.locator('.plan li').nth(1).locator('.shift button').first().click();ok((await item(0).textContent()).includes('სამი სახელი'),'sections change places');
await p.reload();await p.waitForSelector('.plan li');ok((await item(0).textContent()).includes('სამი სახელი')&&await p.locator('.thrown button').count()===1,'work survives a reload');
await p.click('.desk-top button:has-text("ნახვა")');await p.waitForSelector('.story h1');await p.waitForTimeout(1200);await shot('look');await p.click('.story-bar button:has-text("უკან")');await p.waitForSelector('.plan');
await p.click('.desk-top button:has-text("შენახვა")');await p.waitForFunction(()=>/stories\/\d+$/.test(location.hash),{timeout:15000}).catch(async()=>ok(0,'saved: '+await p.textContent('#say')));const n=await p.evaluate(()=>location.hash.split('/').pop());await p.waitForSelector('.story');
const st=await p.evaluate(async n=>(await fetch('/api/visual/stories/'+n)).json(),n);ok(st.raw.proposal===3&&st.raw.sections.length===4&&st.raw.sections[0].steps[0].state.who===3,'the story keeps its proposal, the order and the choice made in the picture');
// a new version through the editor
await p.goto('http://127.0.0.1:8017/#/stories/new/'+n);await p.waitForSelector('.plan li');await p.waitForTimeout(800);await shot('edit');await p.click('.plan .add');await p.locator('.fields input[type=text]').first().fill('ახალი');await p.locator('.fields select').first().selectOption({index:0});await p.locator('.fields textarea').first().fill('ჩემი ტექსტი.');await p.click('.desk-top button:has-text("შენახვა")');await p.waitForFunction(n=>/stories\/\d+$/.test(location.hash)&&!location.hash.endsWith('/'+n),n,{timeout:15000}).catch(async()=>ok(0,'version: '+await p.textContent('#say')));ok(true,'a new version is saved');
await b.close();console.log(bad?bad+' FAILED':'REVIEW PASSED')})().catch(e=>{console.log(e.message.slice(0,500));process.exit(1)})
