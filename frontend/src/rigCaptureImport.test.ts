import { sha256 } from "@noble/hashes/sha2.js";
import { bytesToHex } from "@noble/hashes/utils.js";
import { expect, it } from "vitest";
import { captureCsv, emptyProfile, type CaptureContext, type DeviceSample, captureFits, captureCapacity, captureRawLineCost, MAX_CAPTURE_RAW_BYTES } from "./flexureDeviceModel";
import { inspectRigCapture, newRigMetadata } from "./rigCaptureImport";

const hash = async (data: ArrayBuffer) => bytesToHex(sha256(new Uint8Array(data)));
const stats = {mean:0,sd:1,min:0,max:1,count:10};
const calibration = {countsPerKg:100,referenceMassKg:1,zero:stats,loaded:{...stats,mean:100},id:"synthetic",createdAt:"test"};
const ctx:CaptureContext = {id:"synthetic-protocol-2",deviceId:"0123456789abcdef01234567",firmware:"test",startedAt:"test",
  profile:{...emptyProfile(),calibrations:{left:calibration,right:calibration},mmPerEncoderRev:"1.25"},
  zero:{left:0,right:0},pairSkewMs:25};

function sample(t: number, seq: number, skew: number): DeviceSample {
  return {seq,t_ms:t,left_t_ms:t,right_t_ms:(t-skew)>>>0,left_new:true,right_new:false,left_age_ms:0,right_age_ms:skew,
    left_raw:(seq%100)*20,right_raw:(seq%100)*12,left_valid:true,right_valid:true,left_index:seq,right_index:(seq-1)>>>0,
    left_faults:0,right_faults:0,encoder_ok:true,encoder_status:32,encoder_t_ms:t,position_valid:true,encoder_raw:0,
    encoder_delta_counts:4096,encoder_reference:1,stop_latched:false,tx_dropped:0,format_faults:0};
}

async function bundle(skews:number[], overrides:Record<string,unknown> = {}, seqs?:number[], times?:number[]) {
  const clock = times ?? skews.map((_,i)=>500+50*i);
  const frames = skews.map((skew,i) => {
    const s = sample(clock[i],seqs?.[i] ?? i+10,skew);
    return {sample:s,line:JSON.stringify({type:"sample",...s}),elapsedMs:(clock[i]-clock[0])>>>0};
  });
  const raw_jsonl = frames.map(v=>v.line).join("\n")+"\n";
  const json = {schema_version:2,missed:0,malformed:0,tx_drops:0,format_faults:0,storage_failures:0,experimental_status:"draft_raw_capture",status:"completed",context:ctx,
    frames:frames.length,frames_committed:frames.length,stored_indices_contiguous:true,
    raw_jsonl,raw_jsonl_sha256:await hash(new TextEncoder().encode(raw_jsonl).buffer),
    csv:captureCsv(frames,ctx),aligned_force_trend_csv:"interpolated data must never be imported",...overrides};
  return new File(["  "+JSON.stringify(json,null,2)+"\n"],"test-capture.json");
}

it("retains intact original bytes, preserves strict blanks and leaves scientific metadata unconfirmed",async ()=>{
  const file = await bundle([5,40,5]);
  const result = await inspectRigCapture(file,hash);
  expect(result.original).toBe(file);
  expect(result.sha).toBe(await hash(await file.arrayBuffer()));
  expect(result).toMatchObject({pairs:2,total:3,incomplete:false});
  const csv = (await result.source.text()).split("\r\n");
  expect(csv[2].split(",")[4]).toBe('""');
  expect(newRigMetadata(result)).toMatchObject({source_origin:"",span_mm:null,
    machine:{displacement_method:"force_only"},csv:{direct_column:null,crosshead_column:null}});
});

it("does not substitute aligned trend for a 40 ms phase-offset stream",async ()=>{
  const result = await inspectRigCapture(await bundle([40,40,40]),hash);
  expect(result).toMatchObject({pairs:0,total:3,incomplete:false});
});

it("carries data loss forward even if file claims completed",async ()=>{
  const result = await inspectRigCapture(await bundle([5,5,5],{},[10,12,13]),hash);
  expect(result.incomplete).toBe(true);
  expect(newRigMetadata(result)).toMatchObject({exclusion_reason:"incomplete_rig_capture"});
});

it("rejects mismatching evidence and chronological discontinuities",async ()=>{
  await expect(inspectRigCapture(await bundle([5,5],{raw_jsonl_sha256:"0".repeat(64)}),hash)).rejects.toThrow("SHA-256");
  await expect(inspectRigCapture(await bundle([5,5],{csv:"aligned-force.csv"}),hash)).rejects.toThrow("disagrees");
  await expect(inspectRigCapture(await bundle([5,5],{},[10,3]),hash)).rejects.toThrow("interrupted");
});

it("preserves same-tick order, raw frame identity and unsigned clock rollover",async ()=>{
  const result=await inspectRigCapture(await bundle([5,40,5],{schema_version:3,csv:undefined},
    [0xfffffffe,0xffffffff,0],[0xffffffff,0xffffffff,0]),hash);
  const rows=(await result.source.text()).trim().split("\r\n").slice(1);
  expect(rows[0]).toMatch(/^"0","4294967295","4294967294","0","[0-9.]+"/);
  expect(rows.slice(1)).toEqual([
    '"0","4294967295","4294967295","1",""',
    '"0.001","0","0","2","0"',
  ]);
});

it.each(["missed","malformed","tx_drops","format_faults","storage_failures"] as const)(
  "makes missing legacy %s unknown and rejects its omission in v3",async key=>{
    const legacy=await inspectRigCapture(await bundle([5,5],{[key]:undefined}),hash);
    expect(legacy.incomplete).toBe(true);
    expect(legacy.loss[key]).toBeNull();
    await expect(inspectRigCapture(await bundle([5,5],{schema_version:3,csv:undefined,[key]:undefined}),hash))
      .rejects.toThrow(key);
    for(const invalid of [null,-1,0.5,"0",false])
      await expect(inspectRigCapture(await bundle([5,5],{[key]:invalid}),hash)).rejects.toThrow(key);
  });

it("bounds both frame count and exact escaped UTF-8 bytes before stopping",()=>{
  const text='é"\\\t';
  expect(captureRawLineCost(text)).toBe(new TextEncoder().encode(JSON.stringify(text+"\n")).byteLength-2);
  expect(captureCapacity(40_000,1)).toBe(.8);
  expect(captureFits(50_000,MAX_CAPTURE_RAW_BYTES)).toBe(true);
  expect(captureFits(50_001,1)).toBe(false);
  expect(captureFits(1,MAX_CAPTURE_RAW_BYTES+1)).toBe(false);
});
