import { createHash } from "node:crypto";
import { execFileSync, spawn } from "node:child_process";
import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { createInterface } from "node:readline";
import AxeBuilder from "@axe-core/playwright";
import { readFile } from "node:fs/promises";
import { test, expect, type Page } from "@playwright/test";

type RigFixture = Window & {
  rigHello: () => void;
  rigSample: (changes?: {skip?:number; drops?:number; faults?:number; left?:number; right?:number; skew?:number}) => void;
  rigFeed: (line:string) => void;
  lastRigCommand?: string;
};

async function mockRig(page: Page) {
  await page.addInitScript(() => {
    const rig = window as unknown as RigFixture;
    let controller: ReadableStreamDefaultController<Uint8Array>;
    let seq = 0, t = 0, reference = 0, drops = 0, faults = 0;
    const encoder = new TextEncoder(), decoder = new TextDecoder();
    const readable = new ReadableStream<Uint8Array>({start(c) { controller = c; }});
    const feed = (s: string) => controller.enqueue(encoder.encode(s));
    const port = {readable, writable:new WritableStream<Uint8Array>({write(bytes) {
      const [cmd,id] = decoder.decode(bytes).trim().split(" ");
      rig.lastRigCommand = cmd;
      if (cmd === "ZERO") {
        ++reference;
        feed(JSON.stringify({type:"ack",cmd,id:Number(id),ok:true,reason:"referenced",encoder_reference:reference})+"\n");
      }
    }}), async open() {}, async close() {}, async setSignals() {}};
    Object.defineProperty(navigator,"serial",{value:{async requestPort() { return port; }}});
    rig.rigHello = () => {
      feed('{"type":"hello","protocol":"fdm-loadrig","protocol_');
      feed('version":2,"firmware_version":"test","device_id":"0123456789abcdef01234567","motion_enabled":false}\n');
    };
    rig.rigFeed = feed;
    rig.rigSample = (changes = {}) => {
      seq += 1 + (changes.skip ?? 0); t += 100;
      drops += changes.drops ?? 0; faults += changes.faults ?? 0;
      feed(JSON.stringify({type:"sample",seq,t_ms:t,left_t_ms:t,right_t_ms:t-(changes.skew ?? 0),left_age_ms:0,right_age_ms:changes.skew ?? 0,
        left_new:true,right_new:true,left_valid:true,right_valid:true,left_raw:changes.left ?? 100,right_raw:changes.right ?? 110,left_index:seq,
        right_index:seq,left_faults:0,right_faults:0,encoder_ok:true,encoder_status:32,encoder_t_ms:t,
        position_valid:reference>0,encoder_raw:7,encoder_reference:reference,encoder_delta_counts:0,stop_latched:false,
        lower_endstop_open:false,lower_endstop_stable:true,lower_endstop_edges:1,tx_dropped:drops,format_faults:faults})+"\n");
    };
  });
}

async function openRig(page: Page) {
  await page.goto("/#/flexure/rig/setup");
  await page.getByRole("button",{name:"Connect USB device"}).click();
  await expect(page.getByText("Handshaking…",{exact:true})).toBeVisible();
  await page.evaluate(() => (window as unknown as RigFixture).rigHello());
  await expect(page.getByText(/Firmware test · protocol 2/)).toBeVisible();
  await page.evaluate(() => (window as unknown as RigFixture).rigSample());
  await expect(page.getByText("Magnet valid",{exact:true})).toBeVisible();
  await expect(page.getByText("Closed: clear",{exact:true})).toBeVisible();
}

test("sensor GUI rejects the host-compiled motion firmware and sends no commands", async ({page},testInfo) => {
  const cpp=resolve(dirname(testInfo.file),"../../firmware/blackpill_f401cc/tests/bench_motion.cpp");
  const bin=testInfo.outputPath("bench-hello");
  mkdirSync(dirname(bin),{recursive:true});
  execFileSync("g++",["-std=c++17","-Wall","-Wextra","-Werror","-DFDM_BENCH_MOTION","-I",dirname(cpp),cpp,"-o",bin]);
  const hello=execFileSync(bin,["hello"],{encoding:"utf8"});
  expect(JSON.parse(hello)).toMatchObject({protocol:"fdm-loadrig-bench",protocol_version:3,motion_enabled:true});
  await mockRig(page);
  await page.goto("/#/flexure/rig/setup");
  await page.getByRole("button",{name:"Connect USB device"}).click();
  await expect(page.getByText("Handshaking…",{exact:true})).toBeVisible();
  await page.evaluate((reply)=>(window as unknown as RigFixture).rigFeed(reply),hello);
  await expect(page.getByRole("alert")).toContainText("Bench motor firmware detected.");
  await expect(page.getByRole("button",{name:"Connect USB device"})).toBeEnabled();
  expect(await page.evaluate(()=>(window as unknown as RigFixture).lastRigCommand ?? null)).toBeNull();
  await page.getByRole("link",{name:/^Capture/}).click();
  await expect(page.getByRole("button",{name:"Start capture"})).toBeDisabled();
});

test("sensor-only USB handles a split hello, acknowledges zero and recovers stored captures", async ({page}) => {
  await mockRig(page);
  await openRig(page);
  await expect(page.getByRole("button",{name:/Jog|Arm driver/})).toHaveCount(0);
  await page.getByRole("button",{name:"Zero relative encoder"}).click();
  await page.waitForFunction(() => (window as unknown as RigFixture).lastRigCommand === "ZERO");
  await page.evaluate(() => (window as unknown as RigFixture).rigSample());
  await expect(page.getByText("Encoder reference accepted by the Black Pill.",{exact:true})).toBeVisible();
  const nav = page.getByRole("navigation",{name:"Black Pill rig pages"});
  await nav.getByRole("link",{name:/Capture/}).click();
  await page.getByRole("button",{name:"Start capture"}).click();
  await nav.getByRole("link",{name:/Setup/}).click();
  await expect(page.getByRole("status").filter({hasText:"Recording"})).toBeVisible();
  await page.evaluate(() => { for(let i=0;i<5;i++) (window as unknown as RigFixture).rigSample(); });
  await page.getByRole("button",{name:"Stop capture"}).click();
  await nav.getByRole("link",{name:/Capture/}).click();
  const saved = page.getByRole("button",{name:"Download capture bundle"});
  const download = page.waitForEvent("download");
  await saved.click();
  const file = await (await download).path();
  expect(file).toBeTruthy();
  const bundle = JSON.parse(await readFile(file!, "utf8"));
  expect(bundle.status).toBe("completed");
  expect(bundle.frames_committed).toBe(5);
  expect(bundle.raw_jsonl.trim().split("\n")).toHaveLength(5);
  expect(bundle.raw_jsonl_sha256).toMatch(/^[a-f0-9]{64}$/);
  await page.reload();
  await expect(saved).toBeEnabled();
});

async function downloadCapture(page: Page) {
  const wait = page.waitForEvent("download");
  await page.getByRole("button",{name:"Download capture bundle"}).click();
  return JSON.parse(await readFile((await (await wait).path())!, "utf8"));
}

async function downloadStrictCsv(page: Page) {
  const wait = page.waitForEvent("download");
  await page.getByRole("button",{name:"Download strict data CSV"}).click();
  return readFile((await (await wait).path())!, "utf8");
}

function syntheticRigFixture(frameCount: number) {
  const start = 4294967294;
  const lines=Array.from({length:frameCount},(_,i) => {
    const t=(start+Math.floor(i/2)*50)>>>0;
    return JSON.stringify({type:"sample",seq:(start+i)>>>0,t_ms:t,left_t_ms:t,right_t_ms:t,
      left_new:i%2===0,right_new:i%2===1,left_valid:true,right_valid:true,left_age_ms:0,right_age_ms:0,
      left_raw:100+i%300,right_raw:-220-i%300,left_index:i+1,right_index:i+1,left_faults:0,right_faults:0,
      encoder_ok:true,position_valid:true,encoder_raw:i%4096,encoder_t_ms:t,encoder_status:32,
      encoder_delta_counts:i,encoder_reference:1,stop_latched:false,lower_endstop_open:false,
      lower_endstop_stable:true,lower_endstop_edges:0,tx_dropped:0,format_faults:0});
  });
  const raw_jsonl=lines.join("\n")+"\n";
  const stats={mean:0,sd:0,min:0,max:0,count:10};
  const cell={countsPerKg:100,referenceMassKg:1,zero:stats,loaded:{...stats,mean:100},id:"syn",createdAt:"test"};
  return {schema_version:3,experimental_status:"draft_raw_capture",status:"completed",
    context:{id:"capture-A",deviceId:"0123456789abcdef01234567",firmware:"synthetic",startedAt:"test",
      profile:{calibrations:{left:cell,right:{...cell,countsPerKg:-100}},sign:1,mmPerEncoderRev:"1.25"},
      zero:{left:0,right:0},pairSkewMs:25},
    frames:frameCount,frames_committed:frameCount,stored_indices_contiguous:true,
    missed:0,malformed:0,tx_drops:0,format_faults:0,storage_failures:0,
    raw_jsonl,raw_jsonl_sha256:createHash("sha256").update(raw_jsonl).digest("hex")};
}

test("capture and analysis pages explain the evidence-preserving import route",async ({page})=>{
  await page.goto("/#/flexure/rig/capture");
  await expect(page.getByText(/strict CSV is for inspection/)).toBeVisible();
  await page.goto("/#/flexure");
  await expect(page.getByText(/select the capture JSON instead of the standalone strict CSV/)).toBeVisible();
  await expect(page.getByLabel("Black Pill rig capture JSON")).toBeVisible();
});

test("a failed replacement cannot submit a previously reviewed rig capture",async ({page},testInfo)=>{
  const fixture = syntheticRigFixture(9);
  const buffer=Buffer.from(JSON.stringify(fixture));
  const file={name:"capture-A.json",mimeType:"application/json",buffer};
  const digest=createHash("sha256").update(buffer).digest("hex");
  let uploads=0;
  let received:unknown;
  await page.route("**/api/runner-status",route=>route.fulfill({json:{operations:{flexural:{ready:true}, "flexure-trends":{ready:true}}}}));
  await page.route("**/api/flexure/preflight",route=>{
    const body=route.request().postDataJSON();
    expect(body.parameters.source_record_id).toBe("capture-A");
    expect(body.rig_capture.sha256).toBe(digest);
    return route.fulfill({json:{sample_count:9,loading_samples:7,preview:[],displacement_reason:"force_only"}});
  });
  await page.route("**/api/runs",route=>{
    if(route.request().method()==="POST"){
      uploads++;
      const body=route.request().postDataJSON();
      received={id:body.parameters.source_record_id,sha:body.rig_capture.sha256};
    }
    return route.fulfill({status:422,json:{error:"Test intercepted upload"}});
  });
  await page.goto("/#/flexure");
  const input=page.getByLabel("Black Pill rig capture JSON");
  const review=page.getByRole("checkbox",{name:/I reviewed the specimen/});
  const metadata=page.getByLabel("Flexure metadata JSON");
  const prepare=async()=>{
    await input.setInputFiles(file);
    await expect(page.getByText("Selected capture: capture-A.json")).toBeVisible();
    await expect(page.getByText("Original SHA-256: "+digest)).toBeVisible();
    await metadata.setInputFiles(resolve(dirname(testInfo.file),"../../examples/flexure/golden.json"));
    await review.check();
    await page.getByRole("button",{name:"Review inputs"}).click();
    await expect(page.getByRole("button",{name:"Analyze flexure"})).toBeEnabled();
  };
  await prepare();
  await input.setInputFiles({name:"broken-B.json",mimeType:"application/json",buffer:Buffer.from("{}")});
  await expect(page.getByRole("alert").filter({hasText:"Could not prepare broken-B.json. No capture is selected."})).toBeVisible();
  await expect(page.getByText(digest)).toHaveCount(0);
  await expect(page.getByRole("button",{name:"Analyze flexure"})).toHaveCount(0);
  await expect(page.getByRole("button",{name:"Review inputs"})).toBeDisabled();
  await page.locator("form").evaluate((form:HTMLFormElement)=>form.requestSubmit());
  expect(uploads).toBe(0);
  await prepare();
  await page.getByRole("button",{name:"Analyze flexure"}).click();
  await expect.poll(()=>uploads).toBe(1);
  expect(received).toEqual({id:"capture-A",sha:digest});
});

test("browser prepares distinct same-millisecond samples emitted by the host firmware",async ({page},testInfo)=>{
  const cpp=resolve(dirname(testInfo.file),"../../firmware/blackpill_f401cc/tests/host_rig.cpp");
  const bin=testInfo.outputPath(process.platform==="win32" ? "host-tick.exe" : "host-tick");
  mkdirSync(dirname(bin),{recursive:true});
  execFileSync("g++",["-std=c++17","-Wall","-Wextra","-Werror","-I",dirname(cpp),cpp,"-o",bin]);
  const stream=execFileSync(bin,["interactive"],{
    input:"open\nplant 10 10 300 250 0 0 0\n"+"advance 90\n".repeat(15),encoding:"utf8",
  });
  const lines=stream.split(/\r?\n/).filter(line=>line.startsWith("{") && JSON.parse(line).type==="sample");
  const times=lines.map(line=>JSON.parse(line).t_ms);
  expect(times.some((t,i)=>i>0 && times[i-1]===t)).toBe(true);
  const raw_jsonl=lines.join("\n")+"\n";
  const bundle={...syntheticRigFixture(1),frames:lines.length,frames_committed:lines.length,raw_jsonl,
    raw_jsonl_sha256:createHash("sha256").update(raw_jsonl).digest("hex")};
  await page.goto("/#/flexure");
  await page.getByLabel("Black Pill rig capture JSON").setInputFiles({
    name:"same-tick.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(bundle)),
  });
  await expect(page.getByRole("heading",{name:"Rig capture review"})).toBeVisible();
  await expect(page.getByText(new RegExp(`[1-9][0-9]* strict force pairs from ${lines.length} samples`))).toBeVisible();
});

test("browser opens a compact 50,000-frame capture above the old import limit", async ({page})=>{
  const fixture=syntheticRigFixture(50_000);
  const buffer=Buffer.from(JSON.stringify(fixture));
  expect(buffer.byteLength).toBeGreaterThan(20*1024**2);
  expect(buffer.byteLength).toBeLessThan(40*1024**2);
  await page.goto("/#/flexure");
  await page.getByLabel("Black Pill rig capture JSON").setInputFiles({name:"long.json",mimeType:"application/json",buffer});
  await expect(page.getByText("50000 strict force pairs from 50000 samples", {exact:false})).toBeVisible({timeout:25_000});
  await expect(page.getByText("Selected capture: long.json")).toBeVisible();
});

test("operator stop cannot mark a capture complete after an earlier storage batch aborts", async ({page}) => {
  await mockRig(page);
  await page.addInitScript(() => {
    const put = IDBObjectStore.prototype.put;
    let failed = false;
    IDBObjectStore.prototype.put = function(value, key) {
      const request = put.call(this, value, key);
      if (!failed && this.name === "frames" && Array.isArray(key) && key[1] === 32) {
        failed = true;
        const tx = this.transaction;
        const original = tx.onabort;
        tx.onabort = event => window.setTimeout(() => original?.call(tx,event), 750);
        queueMicrotask(() => tx.abort());
      }
      return request;
    };
  });
  await openRig(page);
  await page.getByRole("link",{name:/^Capture/}).click();
  await page.getByRole("button",{name:"Start capture"}).click();
  await page.evaluate(() => { for(let i=0;i<100;i++) (window as unknown as RigFixture).rigSample(); });
  await page.getByRole("button",{name:"Stop capture"}).click();
  await expect(page.getByRole("alert").filter({hasText:"Capture storage failed"})).toBeVisible();
  await page.reload();
  const bundle = await downloadCapture(page);
  expect(bundle.status).toBe("incomplete");
  expect(bundle.frames).toBe(100);
  expect(bundle.frames_committed).toBe(32);
  expect(bundle.storage_failures).toBe(1);
});

test("capture reports transport faults before export and cannot present an operator stop as complete", async ({page}) => {
  await mockRig(page);
  await page.goto("/#/flexure/rig/setup");
  await expect(page.getByText("Motion commands unavailable",{exact:true})).toBeVisible();
  await expect(page.getByText("Firmware reports sensor-only mode",{exact:true})).toHaveCount(0);
  await expect(page.getByText("Motor disabled",{exact:true})).toHaveCount(0);
  await openRig(page);
  await expect(page.getByText("Firmware reports sensor-only mode",{exact:true})).toBeVisible();
  await page.getByRole("link",{name:/^Capture/}).click();
  await page.getByRole("button",{name:"Start capture"}).click();
  await page.evaluate(() => {
    const rig = window as unknown as RigFixture;
    rig.rigSample();
    rig.rigFeed("malformed\n");
    rig.rigSample({skip:2,drops:1,faults:1});
  });
  await page.getByRole("button",{name:"Stop capture"}).click();
  await expect(page.getByText(/2 missing sample frames.*1 malformed.*1 device transmit drop.*1 device format fault/)).toBeVisible();
  const bundle = await downloadCapture(page);
  expect(bundle).toMatchObject({status:"incomplete",frames_committed:3,missed:2,malformed:1,tx_drops:1,format_faults:1});
});

test("export detects a missing stored frame key in a previously completed capture", async ({page}) => {
  await mockRig(page);
  await openRig(page);
  await page.getByRole("link",{name:/^Capture/}).click();
  await page.getByRole("button",{name:"Start capture"}).click();
  await page.evaluate(() => { for(let i=0;i<3;i++) (window as unknown as RigFixture).rigSample(); });
  await page.getByRole("button",{name:"Stop capture"}).click();
  await expect(page.getByRole("button",{name:"Download capture bundle"})).toBeEnabled();
  const id = await page.getByLabel("Saved capture").inputValue();
  await page.evaluate(id => new Promise<void>((resolve,reject) => {
    const open = indexedDB.open("styrkeanalyse-loadrig-captures",1);
    open.onerror = () => reject(open.error);
    open.onsuccess = () => {
      const db = open.result;
      const tx = db.transaction("frames","readwrite");
      tx.objectStore("frames").delete([id,1]);
      tx.oncomplete = () => { db.close(); resolve(); };
      tx.onabort = () => { db.close(); reject(tx.error); };
    };
  }), id);
  const bundle = await downloadCapture(page);
  expect(bundle).toMatchObject({status:"incomplete",frames:3,frames_committed:2,
    stored_indices_contiguous:false,committed_frame_indices:[0,2]});
  await expect(page.getByRole("alert").filter({hasText:"Stored frame indices or count disagree"})).toBeVisible();
});

test("known-weight workflow calibrates each load cell independently", async ({page}) => {
  await mockRig(page);
  await openRig(page);
  await page.getByRole("link",{name:/^Calibrate/}).click();
  await page.getByLabel("left sensor ID").fill("L-physical");
  await page.getByLabel("right sensor ID").fill("R-physical");
  await page.getByRole("checkbox",{name:/verified these sensor IDs/}).check();
  const left = page.getByRole("region",{name:"Left load cell"});
  const right = page.getByRole("region",{name:"Right load cell"});
  // Keep the mock stream alive while Playwright scrolls between controls.
  const hold = async (left:number,right:number) => page.evaluate(([left,right]) => {
    const rig = window as unknown as RigFixture & {plateau?:number};
    window.clearInterval(rig.plateau);
    rig.rigSample({left,right});
    rig.plateau = window.setInterval(() => rig.rigSample({left,right}), 40);
  },[left,right]);

  await hold(100,111);
  await expect(left.getByRole("button",{name:"Capture known mass"})).toBeDisabled();
  await left.getByRole("button",{name:"Capture unloaded zero"}).click();
  await expect(left.getByText(/Zero captured: 100/)).toBeVisible();
  await left.getByLabel("Left known mass (kg)").fill("0.5");
  await hold(300,111);
  await left.getByRole("button",{name:"Capture known mass"}).click();
  await expect(left.getByText(/0.5 kg reference · 400 counts\/kg/)).toBeVisible();
  await expect(right.getByLabel("Right known mass (kg)")).toHaveValue("");
  await expect(right.getByText("Not calibrated",{exact:true})).toBeVisible();

  await hold(100,111);
  await right.getByRole("button",{name:"Capture unloaded zero"}).click();
  await expect(right.getByText(/Zero captured: 111/)).toBeVisible();
  await right.getByLabel("Right known mass (kg)").fill("2");
  await hold(100,-889);
  await right.getByRole("button",{name:"Capture known mass"}).click();
  await expect(right.getByText(/2 kg reference · -500 counts\/kg/)).toBeVisible();
  await expect(left.getByText(/0.5 kg reference · 400 counts\/kg/)).toBeVisible();

  const saved = await page.evaluate(() => JSON.parse(localStorage.getItem("styrkeanalyse-loadrig-v2-0123456789abcdef01234567")!));
  expect(saved.sensorIds).toEqual({left:"L-physical",right:"R-physical"});
  expect(saved.calibrations.left).toMatchObject({referenceMassKg:0.5,countsPerKg:400,zero:{mean:100,count:10}});
  expect(saved.calibrations.right).toMatchObject({referenceMassKg:2,countsPerKg:-500,zero:{mean:111,count:10}});
});

test("live graph shows calibrated support forces and blanks an out-of-sync total", async ({page}) => {
  await mockRig(page);
  await page.addInitScript(() => {
    const stats = {mean:100,sd:0,min:100,max:100,count:10};
    const cal = {zero:stats,loaded:{...stats,mean:200},countsPerKg:100,referenceMassKg:1,id:"test",createdAt:"test"};
    localStorage.setItem("styrkeanalyse-loadrig-v2-0123456789abcdef01234567",JSON.stringify({
      sensorIds:{left:"L-test",right:"R-test"},calibrations:{left:cal,right:cal},
    }));
  });
  await openRig(page);
  const graph = page.getByRole("region",{name:"Live load-cell force"});
  await expect(graph.getByText("Confirm both sensor channels and calibrate to plot force in newtons.")).toBeVisible();
  await page.getByRole("link",{name:/^Calibrate/}).click();
  await page.getByRole("checkbox",{name:/verified these sensor IDs/}).check();
  await page.getByRole("link",{name:/^Capture/}).click();
  await page.evaluate(() => (window as unknown as RigFixture).rigSample({left:200,right:150}));
  await expect(graph.getByRole("listitem").filter({hasText:"Left support"})).toContainText("9.81 N");
  await expect(graph.getByRole("listitem").filter({hasText:"Right support"})).toContainText("4.90 N");
  await expect(graph.getByRole("listitem").filter({hasText:"Total"})).toContainText("14.71 N");
  await page.waitForTimeout(70);
  await page.evaluate(() => (window as unknown as RigFixture).rigSample({left:200,right:150,skew:50}));
  await expect(graph.getByRole("listitem").filter({hasText:"Total"})).toContainText("—");
  await expect(graph.getByRole("listitem").filter({hasText:"Right support"})).toContainText("4.90 N");

  await page.getByRole("link",{name:/^Calibrate/}).click();
  const left = page.getByRole("region",{name:"Left load cell"});
  await left.getByRole("button",{name:"Tare for this session"}).click();
  await expect(page.getByText("Collecting 10 distinct left readings…",{exact:true})).toBeVisible();
  await page.evaluate(() => {
    for(let i=0;i<10;i++) (window as unknown as RigFixture).rigSample({left:200,right:150});
  });
  await expect(page.getByText(/left tare: 200.0 counts/)).toBeVisible();
  await page.getByRole("link",{name:/^Capture/}).click();
  await page.waitForTimeout(70);
  await page.evaluate(() => (window as unknown as RigFixture).rigSample({left:200,right:150}));
  await expect(graph.getByRole("listitem").filter({hasText:"Left support"})).toContainText("0.00 N");
  await expect(graph.getByRole("listitem").filter({hasText:"Total"})).toContainText("4.90 N");
  await page.waitForTimeout(70);
  await page.evaluate(() => (window as unknown as RigFixture).rigSample({left:300,right:150}));
  await expect(graph.getByRole("listitem").filter({hasText:"Left support"})).toContainText("9.81 N");
});

test("lower endstop commissioning dry run works without USB and stops on a failed contact", async ({page}) => {
  test.setTimeout(60_000);
  await page.goto("/#/flexure/rig/homing");
  await page.getByLabel("Simulated insertion clearance (mm)").fill("9");
  const start = page.getByRole("button",{name:"Run simulated startup and unloaded home"});
  const contact = page.getByRole("button",{name:"Simulate specimen insertion and verify contact"});
  await start.click();
  await expect(contact).toBeEnabled({timeout: 10000});
  await expect(page.getByText(/Virtual position (?:8\.9[5-9]|9\.0[0-4]) mm/)).toBeVisible();
  await contact.click();
  await expect(page.getByRole("status").filter({hasText:"Contact verified; stopped"})).toBeVisible({timeout:10000});
  await page.locator(".loadrig-homing-preview").screenshot({path:test.info().outputPath("homing-dry-run.png")});
  await page.getByLabel("Simulation scenario").selectOption("no-specimen");
  await start.click();
  await expect(contact).toBeEnabled({timeout:10000});
  await contact.click();
  await expect(page.getByRole("alert").filter({hasText:"No verified contact within the creep travel limit."})).toBeVisible({timeout:10000});
});

test("shaft mismatch stops simulated homing and reports a suspected missed step", async ({page}) => {
  await page.goto("/#/flexure/rig/homing");
  await page.getByLabel("Simulation scenario").selectOption("missed-step");
  await page.getByRole("button",{name:"Run simulated startup and unloaded home"}).click();
  await expect(page.getByRole("alert")).toContainText(/MOTOR_POSITION_MISMATCH.*suspected missed step.*1\.0 full steps/i);
  await expect(page.getByRole("status").filter({hasText:"Stopped on fault"})).toBeVisible();
  await expect(page.getByRole("button",{name:"Simulate specimen insertion and verify contact"})).toBeDisabled();
});

test("rig pages are deep-linkable, separate from analysis, and fit a phone", async ({page}) => {
  await page.setViewportSize({width:390,height:844});
  await page.goto("/#/flexure");
  await expect(page.getByRole("heading",{name:"Analyze a three-point bending test"})).toBeVisible();
  await page.getByRole("link",{name:"Black Pill live device"}).click({timeout:3000});
  await expect(page.getByRole("heading",{name:"Connect and check sensors"})).toBeVisible();
  await page.locator(".loadrig-panel").screenshot({path:test.info().outputPath("rig-setup-mobile.png")});
  await expect(page.getByRole("heading",{name:"Analyze a three-point bending test"})).toBeHidden();
  const nav = page.getByRole("navigation",{name:"Black Pill rig pages"});
  await nav.getByRole("link",{name:/Calibrate/}).click();
  await expect(page).toHaveURL(/#\/flexure\/rig\/calibrate$/);
  await expect(page.getByLabel("Left known mass (kg)")).toBeVisible();
  await expect(page.getByRole("button",{name:"Start capture"})).toBeHidden();
  await page.reload();
  await expect(nav.getByRole("link",{name:/Calibrate/})).toHaveAttribute("aria-current","page");
  await page.setViewportSize({width:1280,height:900});
  await page.locator(".loadrig-panel").screenshot({path:test.info().outputPath("rig-calibration-desktop.png")});
  await page.setViewportSize({width:390,height:844});
  await nav.getByRole("link",{name:/Capture/}).click();
  await expect(page.getByLabel("Left known mass (kg)")).toBeHidden();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.goBack();
  await expect(page.getByLabel("Left known mass (kg)")).toBeVisible();
});

test("every rig page passes serious accessibility checks", async ({page}) => {
  for (const section of ["setup", "calibrate", "homing", "capture"]) {
    await page.goto("/#/flexure/rig/" + section);
    await expect(page.getByRole("navigation",{name:"Black Pill rig pages"})).toBeVisible();
    const audit = await new AxeBuilder({page}).include(".loadrig-panel").analyze();
    expect(audit.violations.filter(issue => issue.impact === "serious" || issue.impact === "critical")
      .map(issue => ({id:issue.id, nodes:issue.nodes.map(node=>node.target)})), section).toEqual([]);
  }
});

test("host-compiled firmware: startup to calibration, virtual home, export and reboot recovery", async ({page},testInfo) => {
  test.setTimeout(60_000);
  const cpp = resolve(dirname(testInfo.file),"../../firmware/blackpill_f401cc/tests/host_rig.cpp");
  const bin = testInfo.outputPath("host-rig");
  mkdirSync(dirname(bin),{recursive:true});
  execFileSync("g++",["-std=c++17","-Wall","-Wextra","-Werror","-I",dirname(cpp),cpp,"-o",bin]);
  const startFirmware = () => {
    const child = spawn(bin,["interactive"],{stdio:["pipe","pipe","inherit"]});
    return {child, lines:createInterface({input:child.stdout})[Symbol.asyncIterator]()};
  };
  let firmware = startFirmware();
  let queue = Promise.resolve("");
  const commands: string[] = [];
  function exchange(action:string) {
    const run = queue.then(async () => {
      if (action === "reboot") {
        firmware.child.stdin.end();
        firmware = startFirmware();
        action = "open";
      }
      const {child,lines} = firmware;
      child.stdin.write(action+"\n");
      const reply:string[] = [];
      while (true) {
        const line = await lines.next();
        if (line.done) throw new Error("Host firmware process exited during "+action);
        if (line.value === "@end") break;
        reply.push(line.value+"\n");
      }
      return reply.join("");
    });
    queue=run;
    return run;
  }
  await page.exposeFunction("exchangeWithFirmware",(action:string) => {
    if (action.startsWith("cmd ")) commands.push(action);
    return exchange(action);
  });
  type HostWindow = Window & {
    exchangeWithFirmware:(action:string)=>Promise<string>;
    hostAction:(action:string)=>Promise<void>;
    hostHold:number[];
    hostRunning:boolean;
    hostPlant:boolean;
    hostPlantMs:number;
  };
  await page.addInitScript(() => {
    const w=window as unknown as HostWindow;
    const encoder=new TextEncoder(), decoder=new TextDecoder();
    let controller:ReadableStreamDefaultController<Uint8Array>;
    let closed = false, inTick = false;
    w.hostHold=[100,110,15];
    w.hostRunning=false;
    w.hostPlant=false;
    w.hostPlantMs=0;
    const readable=new ReadableStream<Uint8Array>({start(c){controller=c;},cancel(){closed=true;}});
    w.hostAction=async action => {
      const reply=await w.exchangeWithFirmware(action);
      if (closed) return;
      for(let i=0;i<reply.length;i+=17) controller.enqueue(encoder.encode(reply.slice(i,i+17)));
    };
    const port={readable,writable:new WritableStream<Uint8Array>({async write(bytes) {
      await w.hostAction("cmd "+decoder.decode(bytes).trim());
    }}), async open(){},async close(){},async setSignals({dataTerminalReady}:{dataTerminalReady:boolean}){
      await w.hostAction(dataTerminalReady?"open":"close");
      w.hostRunning=dataTerminalReady;
    }};
    window.setInterval(async () => {
      if(!w.hostRunning || closed || inTick)return;
      inTick=true;
      try {
        if(w.hostPlant) { await w.hostAction("advance 90"); w.hostPlantMs+=90; }
        else { await w.hostAction("sample "+w.hostHold.join(" ")); }
      } finally { inTick=false; }
    },45);
    Object.defineProperty(navigator,"serial",{value:{async requestPort(){return port;}}});
  });
  const action = (action:string) => page.evaluate(action => (window as unknown as HostWindow).hostAction(action),action);
  const hold = (l:number,r:number,a=15) => page.evaluate(async v => {
    const w=window as unknown as HostWindow;
    w.hostRunning=false;
    w.hostHold=v;
    await w.hostAction("sample "+v.join(" "));
    w.hostRunning=true;
  },[l,r,a]);
  try {
    await page.goto("/#/flexure/rig/setup");
    await page.getByRole("button",{name:"Connect USB device"}).click();
    await expect(page.getByText(/Firmware 0.2.1 · protocol 2/)).toBeVisible();
    await expect(page.getByText("Raw: 100 counts",{exact:true})).toBeVisible();
    await action("endstop 1");
    await expect(page.getByText("Open: tripped or disconnected",{exact:true})).toBeVisible();
    await action("endstop 0");
    await expect(page.getByText("Closed: clear",{exact:true})).toBeVisible();
    await page.getByRole("button",{name:"Zero relative encoder"}).click();
    await expect(page.getByText("Encoder reference accepted by the Black Pill.",{exact:true})).toBeVisible();
    expect(commands).toEqual(["cmd ZERO 1"]);
    await action("bad-encoder 1");
    await expect(page.getByText("Not valid",{exact:true})).toBeVisible();
    await action("bad-encoder 0");
    await expect(page.getByText("Magnet valid",{exact:true})).toBeVisible();
    await expect(page.getByText(/Needs zero/)).toBeVisible();
    await page.getByRole("button",{name:"Zero relative encoder"}).click();
    await expect(page.getByText("Encoder reference accepted by the Black Pill.",{exact:true})).toBeVisible();

    const nav=page.getByRole("navigation",{name:"Black Pill rig pages"});
    await nav.getByRole("link",{name:/^Calibrate/}).click();
    await page.getByLabel("left sensor ID").fill("HOST-L");
    await page.getByLabel("right sensor ID").fill("HOST-R");
    await page.getByRole("checkbox",{name:/verified these sensor IDs/}).check();
    const left=page.getByRole("region",{name:"Left load cell"});
    const right=page.getByRole("region",{name:"Right load cell"});
    await left.getByRole("button",{name:"Capture unloaded zero"}).click();
    await expect(left.getByText(/Zero captured: 100/)).toBeVisible();
    await left.getByLabel("Left known mass (kg)").fill("0.5");
    await hold(300,110);
    await left.getByRole("button",{name:"Capture known mass"}).click();
    await expect(left.getByText(/0.5 kg reference · 400 counts\/kg/)).toBeVisible();
    await hold(100,110);
    await right.getByRole("button",{name:"Capture unloaded zero"}).click();
    await expect(right.getByText(/Zero captured: 110/)).toBeVisible();
    await right.getByLabel("Right known mass (kg)").fill("1");
    await hold(100,-390);
    await right.getByRole("button",{name:"Capture known mass"}).click();
    await expect(right.getByText(/1 kg reference · -500 counts\/kg/)).toBeVisible();
    await hold(120,90);
    await left.getByRole("button",{name:"Tare for this session"}).click();
    await expect(page.getByText(/left tare: 120.0 counts/)).toBeVisible();
    await right.getByRole("button",{name:"Tare for this session"}).click();
    await expect(page.getByText(/right tare: 90.0 counts/)).toBeVisible();

    await nav.getByRole("link",{name:/^Homing/}).click();
    await page.getByRole("button",{name:"Run simulated startup and unloaded home"}).click();
    const insert=page.getByRole("button",{name:"Simulate specimen insertion and verify contact"});
    await expect(insert).toBeEnabled({timeout:10000});
    await insert.click();
    await expect(page.getByRole("status").filter({hasText:"Contact verified; stopped"})).toBeVisible({timeout:10000});
    expect(commands).toEqual(["cmd ZERO 1","cmd ZERO 2"]);

    await nav.getByRole("link",{name:/^Capture/}).click();
    await page.getByRole("button",{name:"Start capture"}).click();
    await hold(320,-410,18);
    await expect(page.getByRole("region",{name:"Live load-cell force"}).getByRole("listitem").filter({hasText:"Total"})).toContainText("14.71 N");
    await page.getByRole("button",{name:"Stop capture"}).click();
    const good=await downloadCapture(page);
    expect(good).toMatchObject({status:"completed",missed:0,malformed:0,context:{zero:{left:120,right:90}}});
    expect(good.schema_version).toBe(3);
    expect(good.csv).toBeUndefined();
    const rows=(await downloadStrictCsv(page)).trim().split(/\r?\n/).map((line:string)=>line.match(/"(?:[^"]|"")*"(?:,|$)/g));
    const total=rows[0].indexOf('"force_total_n_estimate"');
    expect(total).toBeGreaterThan(0);
    expect(rows.slice(1).some((row:string[])=>Math.abs(Number(row[total].slice(1,-1))-14.709975)<1e-5)).toBe(true);
    // Route the actual firmware's independently clocked mechanical scenario
    // through live UI, IndexedDB and CSV, not through a parallel test reducer.
    await page.evaluate(async () => {
      const w=window as unknown as HostWindow;
      w.hostRunning=false;
      await w.hostAction("plant 10 80 6000 250 0 0 1200");
      w.hostPlant=true;
    });
    await page.getByRole("button",{name:"Start capture"}).click();
    await page.evaluate(() => { (window as unknown as HostWindow).hostRunning=true; });
    await page.waitForFunction(() => (window as unknown as HostWindow).hostPlantMs>=4500);
    await page.getByRole("button",{name:"Stop capture"}).click();
    const bent=await downloadCapture(page);
    expect(bent.status).toBe("completed");
    const bentRows=(await downloadStrictCsv(page)).trim().split(/\r?\n/).slice(1).map((line:string) => line.match(/"(?:[^"]|"")*"(?:,|$)/g));
    const totalValues=bentRows.flatMap((row:string[]) => {
      const value=row[total].slice(1,-1);
      return value ? [Number(value)] : [];
    });
    expect(totalValues.length).toBeGreaterThan(30);
    expect(Math.max(...totalValues)).toBeGreaterThan(43);
    expect(Math.max(...totalValues)).toBeLessThan(49);
    expect(totalValues.at(-1)).toBeGreaterThan(6);
    expect(totalValues.at(-1)).toBeLessThan(8);

    await page.evaluate(async () => {
      const w=window as unknown as HostWindow;
      w.hostRunning=false;
      await w.hostAction("plant 10 10 40000 250 0 0 0");
      w.hostPlantMs=0;
      w.hostRunning=true;
    });
    await page.waitForFunction(() => (window as unknown as HostWindow).hostPlantMs>=1000);
    const trace=page.getByRole("region",{name:"Live load-cell force"});
    await expect(trace.getByRole("listitem").filter({hasText:"Left support"})).toContainText("N");
    await expect(trace.getByRole("listitem").filter({hasText:"Right support"})).toContainText("N");
    await expect(trace.getByRole("listitem").filter({hasText:"Total"})).toContainText("—");
    await expect(trace.getByRole("listitem").filter({hasText:"Aligned trend"})).toContainText("N");
    await page.getByRole("button",{name:"Start capture"}).click();
    await page.waitForFunction(() => (window as unknown as HostWindow).hostPlantMs>=1850);
    await page.getByRole("button",{name:"Stop capture"}).click();
    const phased=await downloadCapture(page);
    expect(phased.status).toBe("completed");
    expect(phased.force_peak_observability).toMatchObject({peak_verified:false,paired_samples:0,observed_paired_max_n:null});
    expect(phased.force_peak_observability.max_uncovered_interval_ms).toBe(phased.force_peak_observability.sample_span_ms);
    expect(phased.force_peak_observability.host_max_uncovered_interval_ms).toBe(phased.force_peak_observability.host_recording_duration_ms);
    expect(phased.aligned_force_trend_csv).toContain("force_aligned_trend_n");
    expect(phased.aligned_force_trend_csv.trim().split(/\r?\n/).length).toBeGreaterThan(3);

    await page.evaluate(() => { (window as unknown as HostWindow).hostPlant=false; });
    await page.getByRole("button",{name:"Start capture"}).click();
    await page.waitForTimeout(140);
    await action("reboot");
    await expect(page.getByText(/Device reset or sequence\/time discontinuity/)).toBeVisible();
    const rebooted=await downloadCapture(page);
    expect(rebooted.status).toBe("incomplete");
    await page.reload();
    await expect(page.getByRole("button",{name:"Download capture bundle"})).toBeEnabled();
    await page.getByLabel("Saved capture").selectOption(phased.context.id);
    await page.getByRole("button",{name:"Prepare capture for analysis"}).click();
    await expect(page.getByRole("heading",{name:"Rig capture review"})).toBeVisible();
    await expect(page.getByRole("alert").filter({hasText:/No usable strict force pairs/})).toBeVisible();

    await page.goto("/#/flexure/rig/capture");
    await page.getByLabel("Saved capture").selectOption(bent.context.id);
    await page.getByRole("button",{name:"Prepare capture for analysis"}).click();
    await expect(page.getByRole("heading",{name:"Rig capture review"})).toBeVisible();
    await expect(page.getByText(/\d+ strict force pairs from \d+ samples/)).toBeVisible();
    await expect(page.getByRole("checkbox",{name:/I reviewed the specimen, setup, calibration and source classification/})).not.toBeChecked();
    await expect(page.getByRole("button",{name:"Review inputs"})).toBeDisabled();
  } finally { firmware.child.stdin.end(); }
});
