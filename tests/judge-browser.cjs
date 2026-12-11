const { chromium } = require("playwright");
const {execFileSync} = require("node:child_process");
const {randomBytes} = require("node:crypto");
const assert = require("node:assert/strict");

(async()=>{
  const base=process.env.JUDGE_ORIGIN||"http://127.0.0.1:8803";
  if(new URL(base).hostname!=="127.0.0.1") throw Error("Use a localhost fixture desk");
  if(!process.env.JUDGE_DB)throw Error("Set JUDGE_DB to a dedicated disposable fixture database");
  const cli=(...args)=>execFileSync("python",["judge_demo.py","--db",process.env.JUDGE_DB,"--mode","fixture",...args],{encoding:"utf8"}).trim();
  const browser=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE||undefined});
  try{
    const ctx=await browser.newContext({viewport:{width:390,height:844},isMobile:true});
    const page=await ctx.newPage();
    // Supply speech events and playback boundaries; the page, wallet, operator and HTTP APIs are real.
    await ctx.addInitScript(()=>{
      window.SpeechRecognition=class{
        start(){window.judgeMic=this;}
        abort(){if(window.judgeMic===this)window.judgeMic=null;}
      };
      window.hear=(text,final=true)=>{
        const r=window.judgeMic;
        if(!r)throw Error("No active microphone adapter");
        const result=Object.assign([{transcript:text}],{isFinal:final});
        r.onresult({resultIndex:0,results:[result]});
      };
      Object.defineProperty(window,"speechSynthesis",{value:{speak(u){window.lastUtterance=u.text;},cancel(){window.lastUtterance=null;}}});
    });
    await page.route("**/api/speech",route=>route.fulfill({status:404,body:"fixture playback fallback"}));
    const name="browser-"+randomBytes(4).toString("hex"),password=randomBytes(16).toString("hex");
    const url=new URL("/account",base).href;
    await page.goto(url);
    await page.locator("#signup").click();
    await page.locator("[name=username]").fill(name);
    await page.locator("[name=password]").fill(password);
    await page.locator("#submit-account").click();
    await page.waitForURL("**/desk");
    cli("pair",name,"0001");
    await page.locator("#lang").selectOption("mix");
    await page.locator("#start").click();
    await page.waitForFunction(()=>window.judgeMic&&window.lastUtterance);
    let turns=0;page.on("request",r=>{if(new URL(r.url()).pathname==="/api/turn")turns++});
    await page.evaluate(()=>window.hear("Meri next EMI",false));
    assert.equal(turns,0);
    await page.evaluate(()=>window.hear("Meri next EMI kab hai, aur kitni baaki hain?"));
    await page.locator("#log").getByText(/2027-01-12/).waitFor();
    async function type(t){await page.locator("#words").fill(t);await page.locator("#send").click();}
    await type("temporary block Digital");
    await page.locator(".inline-approval a").waitFor();
    await type("Sorry, doosre account ka");
    await page.locator(".inline-approval .masked").getByText(/4102/).waitFor();
    const wallet=await ctx.newPage();const href=await page.locator(".inline-approval a").getAttribute("href");
    await wallet.goto(new URL(href,base).href);
    await wallet.locator("#login button").click();
    await wallet.locator("#cards input").check();
    assert.match(await wallet.locator("#review").innerText(),/(?:temporary block|अस्थायी रूप से ब्लॉक).*4102/);
    await wallet.locator("#approve").click();await wallet.locator("#review").getByText(/(?:temporary block|अस्थायी रूप से ब्लॉक).*4102.*[0-9A-F]{12}/).waitFor();
    await type("I need a human representative");await page.locator("#log").getByText(/CASE-/).waitFor();
    const op=await ctx.newPage();await op.goto(base+"/operator");await op.locator("#key").fill(cli("operator-key"));await op.locator("#unlock button").click();
    await op.locator("#cases article").first().waitFor();
    assert.match(await op.locator("#cases").textContent(),/confirmation requested/);
    await page.locator("#end").click();
    console.log("PASS mobile browser: signup, interim interruption, final EMI turn, corrected card approval, receipt, operator case and end.");
  }finally{await browser.close();}
})().catch(e=>{console.error(e.message);process.exitCode=1});
