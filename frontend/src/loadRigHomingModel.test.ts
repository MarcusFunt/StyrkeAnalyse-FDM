import {describe,expect,it} from "vitest";
import {advanceHoming,insertSpecimen,newHoming,simulateObservation,stopHoming,type HomingState,type Scenario} from "./loadRigHomingModel";

function run(scenario:Scenario, insert=true) {
  let s = newHoming(8,simulateObservation(null,scenario));
  const trace:HomingState[]=[];
  for(let i=0;i<2000;i++){
    s=advanceHoming(s,simulateObservation(s,scenario));
    trace.push(s);
    if(s.phase==="parked") {
      if(!insert) break;
      s=insertSpecimen(s);
    }
    if(["done","fault"].includes(s.phase)) break;
  }
  return {s,trace};
}

describe("simulated startup, lower endstop home and contact check",()=>{
  it("verifies both sensors, double-latches the lower datum and parks at the exact requested clearance",()=>{
    const {s,trace}=run("normal",false);
    expect(s.phase).toBe("parked");
    expect(s.command).toBe(0);
    expect(s.previous.pos-s.datum!).toBeCloseTo(8,4);
    expect(s.previous.limitOpen).toBe(false);
    expect(s.sensitivity).toEqual([1020,-870]);
    expect(trace.find(f=>f.phase==="release")?.command).toBe(0);
    expect(trace.some(f=>f.phase==="reseek")).toBe(true);
    expect(trace.some(f=>f.phase==="contact-seek")).toBe(false);
  });
  it("waits for insertion, creeps at virtual 0.15 mm/s, and holds still through three fresh contact pairs",()=>{
    const {s,trace}=run("normal");
    expect(s.phase).toBe("done");
    expect(s.command).toBe(0);
    expect(s.force![0]).toBeGreaterThan(0);
    expect(s.force![1]).toBeGreaterThan(0);
    expect(trace.some(f=>f.phase==="contact-seek"&&f.command===-0.15)).toBe(true);
    expect(trace.filter(f=>f.consecutive>=1).map(f=>f.previous.pos)).toEqual([s.previous.pos,s.previous.pos]);
  });
  it.each([
    ["open-at-start",/already open/],["never-hits",/did not open/],["never-releases",/did not close/],
    ["no-specimen",/No verified contact/],["bad-calibration",/known simulated load/i],["missing-load",/stale/],
    ["overload",/force limit/],["wrong-direction",/opposite/],["encoder-lost",/position invalid/],
    ["unbalanced-contact",/unbalanced/],
  ] as const)("latches %s as a fault without continued motion",(scenario,reason)=>{
    const {s}=run(scenario);
    expect(s.phase).toBe("fault");
    expect(s.command).toBe(0);
    expect(s.reason).toMatch(reason);
    expect(advanceHoming(s,simulateObservation(s,"normal"))).toBe(s);
  });
  it("reports one missing full step even while the shaft still moves, then latches motion off",()=>{
    const {s,trace}=run("missed-step");
    expect(s.phase).toBe("fault");
    expect(s.reason).toMatch(/MOTOR_POSITION_MISMATCH.*suspected missed step.*1\.0 full steps/i);
    expect(s.command).toBe(0);
    expect(trace.slice(-3).every(f=>f.phase==="fault" || f.command<0)).toBe(true);
    expect(advanceHoming(s,simulateObservation(s,"normal"))).toBe(s);
  });
  it("does not latch a one-sample discrepancy, or use downstream travel for the shaft comparison",()=>{
    expect(run("encoder-spike").s.phase).toBe("done");
    const {trace}=run("normal");
    const seek=trace.find(f=>f.phase==="seek" && f.command<0)!;
    let s=seek;
    for(let i=0;i<5;i++){
      const o=simulateObservation(s,"normal");
      s=advanceHoming(s,{...o,pos:seek.previous.pos});
    }
    expect(s.phase).toBe("seek");
    expect(s.command).toBeLessThan(0);
  });
  it("does not accept motion during lost communication or invalid timing",()=>{
    const {trace}=run("normal");
    const s=trace.find(f=>f.phase==="seek"&&f.command<0)!;
    const o=simulateObservation(s,"normal");
    expect(advanceHoming(s,{...o,alive:false}).phase).toBe("fault");
    expect(advanceHoming(s,{...o,t:o.t+200}).phase).toBe("fault");
    expect(advanceHoming(s,{...o,skewMs:100}).phase).toBe("fault");
    expect(stopHoming(s).command).toBe(0);
  });
  it("does not count the same two force conversions twice",()=>{
    const {trace}=run("normal");
    const one=trace.find(f=>f.phase==="contact-seek"&&f.consecutive===1)!;
    const duplicate={...one.previous,t:one.previous.t+50};
    expect(advanceHoming(one,duplicate).consecutive).toBe(1);
    expect(advanceHoming(one,{...duplicate,t:one.previous.t+50,stop:true}).phase).toBe("fault");
  });
});
