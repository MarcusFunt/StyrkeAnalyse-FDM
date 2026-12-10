import { describe, expect, it } from "vitest";
import { alignedForceTrend, captureCsv, describePeakObservability, pairedForces, clockAdvance, currentForce, emptyProfile, JsonLines, parseHello, parseSample,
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

describe("bounded asynchronous force trend", () => {
  const phase = [
    { ...sample, seq: 1, t_ms: 40, left_age_ms: 40, right_age_ms: 0, left_new: false, right_new: true, left_index: 0, right_index: 1, right_raw: 40 },
    { ...sample, seq: 2, t_ms: 100, left_age_ms: 0, right_age_ms: 60, left_new: true, right_new: false, left_index: 1, left_raw: 50, right_index: 1, right_raw: 40 },
    { ...sample, seq: 3, t_ms: 140, left_age_ms: 40, right_age_ms: 0, left_new: false, right_new: true, left_index: 1, left_raw: 50, right_index: 2, right_raw: 140 },
  ].map(s => ({sample:s,elapsedMs:s.t_ms}));
  const calibrations=ctx.profile.calibrations;
  it("uses a measured bracket for a delayed trend and never substitutes it for strict pairing", () => {
    const trend=alignedForceTrend(phase,calibrations,ctx.zero);
    expect(trend.points).toHaveLength(1);
    expect(trend.latest).toMatchObject({elapsedMs:100,rightBracketMs:100,leftIndex:1,rightBeforeIndex:1,rightAfterIndex:2});
    expect(trend.latest?.forceN).toBeCloseTo(14.709975);
    expect(alignedForceTrend(phase.slice(0,2),calibrations,ctx.zero).points).toEqual([]);
    const capture=phase.map(row=>({...row,line:"fixture"}));
    expect(describePeakObservability(capture,ctx)).toMatchObject({peak_verified:false,paired_samples:0,observed_paired_max_n:null});
  });
  it("refuses to bridge corrupt lines, late readings, skipped conversions or USB loss", () => {
    const [a,b,c]=phase;
    const cases = [
      [a,b,{...c,sample:{...c.sample,seq:4}}],
      [a,b,{...c,sample:{...c.sample,right_index:3}}],
      [a,b,{...c,sample:{...c.sample,tx_dropped:1}}],
      [a,b,{...c,sample:{...c.sample,right_faults:1}}],
      [a,b,{...c,breakBefore:true}],
      [a,b,{sample:null,elapsedMs:null},c],
      [a,b,{...c,elapsedMs:240,sample:{...c.sample,t_ms:240}}],
    ];
    for (const rows of cases) expect(alignedForceTrend(rows,calibrations,ctx.zero).points).toEqual([]);
  });
  it("does not display stale trend values through a new sensor fault", () => {
    const rows=[...phase,{sample:{...phase[2].sample,seq:4,t_ms:150,right_valid:false},elapsedMs:150}];
    const trend=alignedForceTrend(rows,calibrations,ctx.zero);
    expect(trend.points).toHaveLength(1);
    expect(trend.latest).toBeNull();
  });
});

describe("force peak coverage", () => {
  const valid = (t: number, host = t) => ({line:"{}",elapsedMs:t,hostElapsedMs:host,sample:{...sample,t_ms:t}});
  const unpaired = (t: number, host = t) => ({...valid(t,host),sample:{...sample,t_ms:t,right_age_ms:40}});
  it("includes the long trailing blind interval in the sampled window", () => {
    expect(describePeakObservability([valid(0),valid(100),unpaired(10000)],ctx)).toMatchObject({
      sample_span_ms:10000, max_paired_interval_ms:100, leading_unpaired_ms:0,
      trailing_unpaired_ms:9900, max_uncovered_interval_ms:9900, paired_samples:2, peak_verified:false,
    });
  });
  it("covers both recording edges on the receipt clock, independently of device time", () => {
    expect(describePeakObservability([unpaired(0,200),valid(100,300),unpaired(500,400)],ctx,1000)).toMatchObject({
      leading_unpaired_ms:100,trailing_unpaired_ms:400,max_uncovered_interval_ms:400,
      host_recording_duration_ms:1000,host_time_to_first_pair_ms:300,
      host_time_after_last_pair_ms:700,host_max_uncovered_interval_ms:700,max_paired_interval_ms:null,
    });
  });
  it("reports all of an unpaired window as blind and does not invent legacy host timing", () => {
    expect(describePeakObservability([unpaired(0),unpaired(1000)],ctx)).toMatchObject({
      paired_samples:0,observed_paired_max_n:null,leading_unpaired_ms:null,trailing_unpaired_ms:null,
      max_uncovered_interval_ms:1000,host_max_uncovered_interval_ms:null,
    });
  });
  it("keeps a gap in frames unobserved, not as measured zero force", () => {
    expect(describePeakObservability([valid(0),{line:"bad",elapsedMs:null,sample:null},valid(600)],ctx)).toMatchObject({
      max_uncovered_interval_ms:600,peak_verified:false,paired_samples:2
    });
  });
});
