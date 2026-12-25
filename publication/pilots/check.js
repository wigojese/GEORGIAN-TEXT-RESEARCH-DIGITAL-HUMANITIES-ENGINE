const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();
const sizes=[[1440,900],[1280,800],[1024,768],[768,1024],[390,844],[360,800]],pages=['network','style','words','reuse'],bad=[];
for(const pg of process.argv[2]?[process.argv[2]]:pages)await Promise.all(sizes.map(async([w,h])=>{const id=pg+w,t=w<900;const c=await b.newContext({viewport:{width:w,height:h},hasTouch:t,isMobile:t});const p=await c.newPage();const err=m=>bad.push(id+': '+m);p.on('pageerror',e=>err('ERR '+e.message));p.on('console',m=>m.type()=='error'&&err(m.text().slice(0,140)));
const shot=n=>p.screenshot({path:`${process.env.SHOTS||'/tmp'}/p_${id}_${n}.png`});const over=async n=>{const o=await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth);if(o>0)err(n+' overflow '+o)};
const hit=async(sel,n=0)=>{const l=p.locator(sel).nth(n);t?await l.tap({timeout:4000}):await l.click({timeout:4000})};const title=s=>p.locator(s).textContent();
try{await p.goto('http://127.0.0.1:8899/'+pg+'/');await p.waitForFunction('window.PAGE');await p.waitForTimeout(300);await shot(0);await over(0);
if(pg=='network'){
 await hit('#row g[aria-label^="ტარიელ, 122"]');await p.waitForTimeout(900);if(await title('#title')!='ტარიელ')err('char '+await title('#title'));await shot(1);await over(1);
 await hit('#row g[aria-label^="ტარიელ და ასმათ: 7"]');await p.waitForTimeout(200);if(!(await title('#title')).includes('7 საერთო'))err('pair '+await title('#title'));await shot(2);await over(2);
 await hit('#read g[role=button]',2);await p.waitForTimeout(200);if(!(await title('#title')).startsWith('სტროფი'))err('stanza');const a=await title('#title');await hit('#read .pick button',1);if(a==await title('#title'))err('next');await shot(3);await over(3);
 await hit('#path button',0);await p.waitForTimeout(100);const n0=await p.locator('#row path[stroke="var(--mark)"]').count();
 await p.evaluate(()=>scrollTo(0,1800));await p.waitForTimeout(250);const n1=await p.locator('#row path[stroke="var(--mark)"]').count();if(!(n1<n0))err('scroll '+n0+' '+n1);await shot(4);
 await p.locator('#time').focus();const v=await p.locator('#time').getAttribute('aria-valuenow');await p.keyboard.press('ArrowRight');await p.waitForTimeout(200);if(+await p.locator('#time').getAttribute('aria-valuenow')!=+v+1)err('key '+v);
 await p.locator('#row g[role=button]').first().focus();await p.keyboard.press('Enter');await p.waitForTimeout(800);if(await p.evaluate('PAGE.S.level')!='pair')err('enter');await p.keyboard.press('Escape');await p.keyboard.press('Escape');if(await p.evaluate('PAGE.S.level')!='net')err('escape')
}else if(pg=='style'){
 await hit('#metric button',1);await p.waitForTimeout(900);if(!(await title('#say b')).startsWith('თეიმურაზ I'))err('burrows');await shot(1);
 await p.locator('#words').focus();await p.keyboard.press('ArrowRight');if(await p.evaluate('PAGE.S.k')!=250)err('slider');await p.waitForTimeout(800);
 await hit('#map g[aria-label^="ვისრამიანი"] text');await p.waitForTimeout(200);if(!(await title('#title')).includes('ვისრამიანი'))err('text');await shot(2);await over(2);
 await hit('#map g[role=button]',3);await p.waitForTimeout(200);if(await p.evaluate('PAGE.S.level')!='word')err('word');await shot(3);await over(3);await hit('#path button',0);await p.waitForTimeout(200);await hit('#all thead button',3);await p.waitForTimeout(600);if(await p.evaluate('PAGE.S.k')!=500)err('table');await p.evaluate(()=>document.querySelector('#all').scrollIntoView());await shot(4)
}else if(pg=='words'){
 await hit('#field button.new:text-is("რომ")');await p.waitForTimeout(900);if(await title('#word')!='რომ')err('word');await shot(1);
 await hit('#bars g[role=button]',4);await p.waitForTimeout(100);await over(1);
 await p.evaluate(()=>document.querySelector('#walk').scrollIntoView());await hit('#where button',2);await p.waitForTimeout(1100);if((await title('#where [aria-pressed=true]'))!='აღორძინება')err('rail '+await title('#where [aria-pressed=true]'));await shot(2);await over(2);
 await p.locator('#rail').focus();await p.keyboard.press('ArrowRight');await p.waitForTimeout(1100);if((await title('#where [aria-pressed=true]'))!='XIX-XX')err('railkey');await p.evaluate(()=>scrollTo(0,500));await shot(3)
}else{
 await hit('#map g[aria-label^="თეიმურაზ I:"]');await p.waitForTimeout(200);if(!(await title('#title')).includes('11'))err('text');await shot(1);await over(1);
 await p.evaluate(()=>scrollTo(0,200));await hit('#map g[aria-label^="სტროფი"]',2);await p.waitForTimeout(800);await shot(2);await over(2);await p.evaluate(()=>scrollTo(0,0));await hit('#path button',0);await p.waitForTimeout(200);const n=await p.locator('#map svg path[class=hit]').count();await hit('#kinds button',3);const m=await p.locator('#map svg path[class=hit]').count();if(n!=105||m!=54)err('filter '+n+' '+m);await hit('#kinds button',3);
 await p.evaluate(()=>document.querySelector('#line').scrollIntoView());await shot(3);await over(3)
}}catch(e){err('STOP '+e.message.slice(0,400))}
// letters too small, targets too low
const tiny=await p.evaluate(()=>[...document.querySelectorAll('svg text,p,button,td')].filter(e=>e.getBoundingClientRect().width&&parseFloat(getComputedStyle(e).fontSize)<13).length);if(tiny)err('tiny text '+tiny);await c.close()}));
console.log(bad.length?bad.join('\n'):'ALL PASSED');await b.close()})()
