import { describe, expect, it } from "vitest";
import { captureCsv, pairedForces, clockAdvance, currentForce, emptyProfile, JsonLines, parseHello, parseSample,
  type CaptureContext, type DeviceSample } from "./flexureDeviceModel";

const hello = { type: "hello", protocol: "fdm-loadrig", protocol_version: 2, motion_enabled: false,
  firmware_version: "0.2.0", device_id: "0123456789abcdef01234567" };
const sample: DeviceSample = {
  seq: 10,t_ms: 500,left_t_ms: 500,right_t_ms: 495,left_new: true,right_new: false,left_age_ms: 0,right_age_ms: 5,
  left_raw: 100,right_raw: 100,left_valid: true,right_valid: true,left_index: 10,right_index: 9,left_faults: 0,right_faults: 0,
  encoder_ok: true,encoder_status: 32,encoder_t_ms: 498,position_valid: true,encoder_raw: 0,encoder_delta_counts: 4096,
  encoder_reference: 1,stop_latched: false,tx_dropped: 0,format_faults: 0,
};
const stats = {mean: 0, sd: 1, min: 0, max: 1, count: 10};
const loaded = {...stats,mean:100};
const cal = {zero:stats,loaded,countsPerKg:100,referenceMassKg:1,id:"draft",createdAt:"test"};
const ctx: CaptureContext = {id:"test",deviceId:hello.device_id,firmware:"test",startedAt:"test",
  profile:{...emptyProfile(),calibrations:{left:cal,right:cal},mmPerEncoderRev:"1.25"},zero:{left:0,right:0},pairSkewMs:25};

describe("sensor-only protocol", () => {
  it("requires v2 identity and an explicit no-motion capability", () => {
    expect(parseHello(hello)?.id).toBe(hello.device_id);
    expect(parseHello({...hello,protocol_version:1})).toBeNull();
    expect(parseHello({...hello,motion_enabled:true})).toBeNull();
  });
  it("reassembles split lines and discards an entire oversized line", () => {
    const parser = new JsonLines();
    expect(parser.push('{"type":').lines).toEqual([]);
    expect(parser.push('"hello"}\r\n').lines).toEqual(['{"type":"hello"}']);
    expect(parser.push("x".repeat(1200)).dropped).toBe(0);
    expect(parser.push('ignored-tail\n{}\n')).toEqual({lines:["{}"],dropped:1});
  });
  it("accepts valid ranges and rejects silently malformed fields", () => {
    expect(parseSample(sample)).toEqual(sample);
    expect(parseSample({...sample,seq:0.1})).toBeNull();
    expect(parseSample({...sample,left_valid:undefined})).toBeNull();
    expect(parseSample({...sample,encoder_raw:4096})).toBeNull();
    expect(parseSample({...sample,encoder_status:0})).toBeNull();
  });
  it("rejects reset/duplicate frames, accepts actual rollover and exposes gaps", () => {
    expect(clockAdvance(sample,{...sample,seq:1,t_ms:20})).toBeNull();
    expect(clockAdvance(sample,sample)).toBeNull();
    expect(clockAdvance({...sample,seq:0xffffffff,t_ms:0xfffffffc},{...sample,seq:1,t_ms:2})).toEqual({millis:6,missed:1});
  });
  it("keeps per-sensor valid force but omits an unsynchronized total", () => {
    const bad = {...sample,right_age_ms:200};
    expect(currentForce(bad,"right",cal,0)).toBeCloseTo(GRAVITY);
    expect(currentForce({...bad,right_valid:false},"right",cal,0)).toBeNull();
    const [header,data] = captureCsv([{sample:bad,line:"{}",elapsedMs:0}],ctx).trim().split("\r\n");
    const keys = header.replaceAll('"',"").split(",");
    const values = data.split(",");
    expect(values[keys.indexOf("force_total_n_estimate")]).toBe('""');
    expect(values[keys.indexOf("crosshead_position_mm_estimate")]).toBe('"1.25"');
    expect(keys).toContain("left_t_ms");
  });
});
const GRAVITY=9.80665;

describe("live force pairing", () => {
  it("uses each cell's offset and signed scale before computing the sum", () => {
    const cells = {left:cal,right:{...cal,countsPerKg:-200}};
    expect(pairedForces({...sample,left_raw:140,right_raw:70},cells,{left:40,right:170},25))
      .toEqual({left:9.80665,right:4.903325,total:14.709975});
  });
  it("keeps individual readings but leaves an unpaired total blank", () => {
    const read = {...sample,right_age_ms:26};
    const cells = ctx.profile.calibrations;
    expect(pairedForces(read,cells,ctx.zero,25)).toEqual({left:9.80665,right:9.80665,total:null});
    expect(pairedForces({...sample,left_new:false,right_new:false},cells,ctx.zero,25).total).toBeNull();
    expect(pairedForces({...sample,right_age_ms:351},cells,ctx.zero,25)).toEqual({left:9.80665,right:null,total:null});
    expect(pairedForces(sample,{left:cal,right:null},ctx.zero,25).total).toBeNull();
  });
});
