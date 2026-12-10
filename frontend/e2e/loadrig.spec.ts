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
