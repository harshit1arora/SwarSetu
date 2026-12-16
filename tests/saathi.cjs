const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const url=process.env.JUDGE_ORIGIN;
assert.equal(new URL(url).hostname,'127.0.0.1');
(async()=>{
const b=await chromium.launch({channel:'chrome'});
try{
for(const width of [1366,390,320]){
 const p=await b.newPage({viewport:{width,height:width===320?568:820}});
 p.setDefaultTimeout(10000);
 p.on('pageerror',e=>console.error(e.message));
 await p.goto(url,{waitUntil:'domcontentloaded'});
 const host=p.locator('#saathi'),launch=host.locator('#launch');
 await launch.waitFor();
 await p.waitForTimeout(1300);
 const box=await launch.boundingBox();
 console.log(width,box);
 assert.equal(box.width,width>600?56:48);
 if(process.env.SAATHI_SHOTS)await p.screenshot({path:'../saathi-'+width+'-closed.jpg'});
 await launch.click();
 await p.waitForTimeout(400);
 const rect=await host.locator('section').boundingBox();
 assert.ok(rect.x>=0&&rect.y>=0&&rect.x+rect.width<=width);
 if(process.env.SAATHI_SHOTS)await p.screenshot({path:'../saathi-'+width+'.jpg'});
 await host.locator('input').fill('EMI');
 await p.keyboard.press('Enter');
 await host.locator('.reply [data-choice=emi]').waitFor();
 await p.keyboard.press('Escape');
 await launch.click();
 assert.equal(await host.locator('.user').innerText(),'EMI');
 await host.locator('#reset').click();
 assert.equal(await host.locator('.user').count(),0);
 await p.evaluate(()=>document.documentElement.dataset.theme='dark');
 await p.waitForTimeout(350);
 assert.equal(await host.locator('nav a').first().evaluate(a=>getComputedStyle(a).backgroundColor),'rgb(48, 43, 38)');
 if(process.env.SAATHI_SHOTS)await p.screenshot({path:'../saathi-'+width+'-dark.jpg'});
 await host.locator('#close').click();
 await launch.click();
 await host.locator('nav a').last().click();
 await p.waitForSelector('#calculator');
 assert.equal(await host.count(),0);
 await p.close();
}
}finally{await b.close()}
})();
