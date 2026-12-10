import { readFile } from "node:fs/promises";
import { test, expect } from "@playwright/test";

type RigFixture = Window & {
  rigHello: () => void;
  rigSample: () => void;
  lastRigCommand?: string;
};

test("sensor-only USB handles a split hello, acknowledges zero and recovers stored captures", async ({page}) => {
  await page.addInitScript(() => {
    const rig = window as unknown as RigFixture;
    let controller: ReadableStreamDefaultController<Uint8Array>;
    let seq = 0, t = 0, reference = 0;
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
    rig.rigSample = () => {
      ++seq; t += 100;
      feed(JSON.stringify({type:"sample",seq,t_ms:t,left_t_ms:t,right_t_ms:t,left_age_ms:0,right_age_ms:0,
        left_new:true,right_new:true,left_valid:true,right_valid:true,left_raw:100,right_raw:110,left_index:seq,
        right_index:seq,left_faults:0,right_faults:0,encoder_ok:true,encoder_status:32,encoder_t_ms:t,
        position_valid:reference>0,encoder_raw:7,encoder_reference:reference,encoder_delta_counts:0,stop_latched:false,
        lower_endstop_open:false,lower_endstop_stable:true,lower_endstop_edges:1,tx_dropped:0,format_faults:0})+"\n");
    };
  });

  await page.goto("/#/flexure");
  await page.getByRole("button",{name:"Connect USB device"}).click();
  await expect(page.getByText("Handshaking…",{exact:true})).toBeVisible();
  await page.evaluate(() => (window as unknown as RigFixture).rigHello());
  await expect(page.getByText(/Firmware test · protocol 2/)).toBeVisible();
  await page.evaluate(() => (window as unknown as RigFixture).rigSample());
  await expect(page.getByText("Magnet valid",{exact:true})).toBeVisible();
  await expect(page.getByText("Closed: clear",{exact:true})).toBeVisible();
  await expect(page.getByRole("button",{name:/Jog|Arm driver/})).toHaveCount(0);
  await page.getByRole("button",{name:"Zero relative encoder"}).click();
  await page.waitForFunction(() => (window as unknown as RigFixture).lastRigCommand === "ZERO");
  await page.evaluate(() => (window as unknown as RigFixture).rigSample());
  await expect(page.getByText("Encoder reference accepted by the Black Pill.",{exact:true})).toBeVisible();
  await page.getByRole("button",{name:"Start capture"}).click();
  await page.evaluate(() => { for(let i=0;i<5;i++) (window as unknown as RigFixture).rigSample(); });
  await page.getByRole("button",{name:"Stop capture"}).click();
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

test("lower endstop commissioning dry run works without USB and stops on a failed contact", async ({page}) => {
  test.setTimeout(60_000);
  await page.goto("/#/flexure");
  await page.getByText("Homing and contact dry run",{exact:true}).click();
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
