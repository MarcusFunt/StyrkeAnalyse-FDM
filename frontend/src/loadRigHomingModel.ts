import { GRAVITY_M_S2 } from "./flexureDeviceModel";

// No USB, timers, storage or real outputs in this module. Distances, loads
// and speeds are SIMULATION values, never defaults for a powered axis.
export const TICK_MS = 50;
const REPEAT_BACKOFF = 1;
const HOME_SEEK_LIMIT = 12;
const HOME_LATCH_LIMIT = 2;
const CONTACT_TRAVEL_LIMIT = 4;
const MAX_TICK_GAP = 150;
const CONTACT_RISE_N = 0.6;
const MAX_ONE_CELL_N = 1.5;
const MAX_TOTAL_N = 2.4;
const MAX_SKEW_MS = 25;
const HOME_TOLERANCE_MM = 0.15;
const STALL_MS = 750;
const BASELINE_LIMIT_N = 0.08;
const SIM_FULL_STEPS_PER_REV = 200;
const SIM_MICROSTEPS = 16;
const SIM_PULSES_PER_REV = SIM_FULL_STEPS_PER_REV * SIM_MICROSTEPS;
const SIM_MM_PER_REV = 1.25;
const ENCODER_COUNTS_PER_REV = 4096;
const SHAFT_ERROR_COUNTS = 10;
const SHAFT_FAULT_SAMPLES = 3;

const methods = {
  unloaded: [1000, -900], scale: [1020, -870], contactOffset: 2,
} as const;
export type Scenario = "normal" | "open-at-start" | "never-hits" | "never-releases" |
  "no-specimen" | "bad-calibration" | "missing-load" | "overload" | "wrong-direction" | "encoder-lost" | "unbalanced-contact" | "missed-step" | "encoder-spike";
export type Phase = "startup" | "cal-zero" | "cal-span" | "cal-verify" | "seek" | "release" |
  "reseek" | "clearance" | "parked" | "contact-baseline" | "contact-seek" | "done" | "fault";
export type Observation = { t: number; pos: number; limitOpen: boolean; plausiblePosition: boolean; alive: boolean;
  // Shaft counts are already unwrapped; issuedPulses is signed STEP-edge count.
  shaftCounts: number; issuedPulses: number;
  motorDemandPulses: number; motorRotorPulses: number;
  left: number; right: number; leftIndex: number; rightIndex: number; skewMs: number; ages: [number, number]; stop: boolean };
type Pair = [number, number];
export type HomingState = {
  phase: Phase; since: number; enteredPos: number; previous: Observation; lastMotion: number; command: number;
  clearance: number; samples: Pair[]; seenPair: Pair | null; lastPairAt: number; zero: Pair | null; sensitivity: Pair | null;
  firstHit: number | null; datum: number | null; baseline: Pair | null;
  consecutive: number; shaftErrorStreak: number; log: string[]; reason: string; force: Pair | null;
};
export function validClearance(mm: number) { return Number.isFinite(mm) && mm >= 3 && mm <= 15; }
const limits: Partial<Record<Phase, number>> = {
  startup:1000, "cal-zero":1500, "cal-span":1500, "cal-verify":1500, seek:13000, release:3000,
  reseek:12000, clearance:18000, "contact-baseline":1500, "contact-seek":31000,
};
export const stageName: Record<Phase, string> = {
  startup:"Startup checks", "cal-zero":"Unloaded zero", "cal-span":"Known-load calibration",
  "cal-verify":"Independent calibration check", seek:"Seek lower endstop", release:"Back off and verify switch release",
  reseek:"Slow repeat approach", clearance:"Raise to insertion clearance", parked:"Parked for specimen insertion",
  "contact-baseline":"Measure no-contact baseline", "contact-seek":"Creep down and verify load rise",
  done:"Contact verified; stopped", fault:"Stopped on fault",
};
function mean(data: Pair[]): Pair {
  return [data.reduce((sum,p)=>sum+p[0],0)/data.length,data.reduce((sum,p)=>sum+p[1],0)/data.length];
}
export function newHoming(clearance: number, o: Observation): HomingState {
  if (!validClearance(clearance)) throw new Error("Simulation clearance must be from 3 to 15 mm.");
  return {phase:"startup",since:o.t,enteredPos:o.pos,previous:o,lastMotion:o.t,command:0,clearance,samples:[],
    seenPair:null,lastPairAt:o.t,zero:null,sensitivity:null,firstHit:null,datum:null,baseline:null,consecutive:0,shaftErrorStreak:0,
    log:[stageName.startup],reason:"",force:null};
}
function transition(s: HomingState, phase: Phase, message = stageName[phase]): HomingState {
  return {...s,phase,since:s.previous.t,enteredPos:s.previous.pos,lastMotion:s.previous.t,
    command:0,samples:[],consecutive:0,log:[...s.log,message]};
}
function fault(s: HomingState, reason: string) {
  return {...transition(s,"fault",reason),reason};
}
export function stopHoming(s: HomingState) { return fault(s,"Operator stop. Start a new dry run to clear."); }
export function insertSpecimen(s: HomingState) {
  return s.phase === "parked" ? transition(s,"contact-baseline","Specimen inserted in simulation; checking zero-load baseline.") : s;
}
export function advanceHoming(s: HomingState, o: Observation): HomingState {
  if (s.phase === "done" || s.phase === "fault") return s;
  if (!Number.isFinite(o.t) || !Number.isFinite(o.pos) || o.t <= s.previous.t || o.t - s.previous.t > MAX_TICK_GAP ||
      o.stop || !o.alive || !o.plausiblePosition || !Number.isSafeInteger(o.shaftCounts) || !Number.isSafeInteger(o.issuedPulses)) return fault(s,"Stop, connection, timing or position invalid.");
  const delta = o.pos - s.previous.pos;
  if (s.command && delta * s.command < -0.0001) return fault(s,"Measured motion is opposite the commanded direction.");
  if (!s.command && Math.abs(delta) > 0.001) return fault(s,"Unexpected motion while stopped.");
  const lastMotion = Math.abs(delta) > 0.0001 ? o.t : s.lastMotion;
  // These are two observations of the motor shaft, not of nut or nose travel.
  // Never re-zero the residual at a direction reversal or phase transition.
  const expected = o.issuedPulses * ENCODER_COUNTS_PER_REV / SIM_PULSES_PER_REV;
  const shaftError = o.shaftCounts - expected;
  const bad = Math.abs(shaftError) >= SHAFT_ERROR_COUNTS;
  const sign = Math.sign(shaftError);
  const shaftErrorStreak = !bad ? 0 :
    Math.sign(s.shaftErrorStreak) === sign ? s.shaftErrorStreak + sign : sign;
  s = {...s,previous:o,lastMotion,shaftErrorStreak};
  if (Math.abs(shaftErrorStreak) >= SHAFT_FAULT_SAMPLES) {
    const degrees = 360 * shaftError / ENCODER_COUNTS_PER_REV;
    const steps = shaftError * SIM_FULL_STEPS_PER_REV / ENCODER_COUNTS_PER_REV;
    return fault(s,`MOTOR_POSITION_MISMATCH: suspected missed step. Shaft error: ${degrees.toFixed(2)}° (${Math.abs(steps).toFixed(1)} full steps); expected ${expected.toFixed(1)} counts, measured ${o.shaftCounts}.`);
  }
  const duration = limits[s.phase];
  if (duration !== undefined && o.t-s.since > duration) return fault(s,`${stageName[s.phase]} timed out.`);
  if (s.command && o.t - lastMotion > STALL_MS) return fault(s,"No position change while motion was commanded.");
  if (o.ages.some(age=>!Number.isFinite(age) || age < 0 || age > 150) ||
      !Number.isFinite(o.left) || !Number.isFinite(o.right)) return fault(s,"A load-cell reading is invalid or stale.");
  const paired = Number.isFinite(o.skewMs) && o.skewMs >= 0 && o.skewMs <= MAX_SKEW_MS;
  const freshPair = paired && (!s.seenPair || (o.leftIndex !== s.seenPair[0] && o.rightIndex !== s.seenPair[1]));
  if (freshPair) s = {...s,seenPair:[o.leftIndex,o.rightIndex],lastPairAt:o.t};
  if (s.sensitivity && s.zero) {
    const [zl,zr] = s.zero, [kl,kr] = s.sensitivity;
    s = {...s,force:[(o.left-zl)/kl,(o.right-zr)/kr]};
  }
  const movingPhase = ["seek","release","reseek","clearance","contact-seek"].includes(s.phase);
  if (movingPhase && !paired) return fault(s,"Load-cell timestamps are too far apart.");
  if (movingPhase && o.t-s.lastPairAt>150) return fault(s,"No new matched load-cell conversions.");
  if (movingPhase && s.force) {
    const [l,r] = s.force;
    if (Math.max(Math.abs(l),Math.abs(r)) >= MAX_ONE_CELL_N || Math.abs(l+r) >= MAX_TOTAL_N)
      return fault(s,"Simulated per-cell or total force limit exceeded.");
    if (s.phase !== "contact-seek" && Math.max(Math.abs(l),Math.abs(r)) > BASELINE_LIMIT_N)
      return fault(s,"Unexpected load during unloaded homing or clearance.");
  }

  switch(s.phase) {
    case "done":
    case "fault": return s;
    case "startup":
      if (o.limitOpen) return fault(s,"Lower endstop is already open (tripped or disconnected).");
      return freshPair ? transition(s,"cal-zero") : s;
    case "cal-zero":
    case "cal-span":
    case "cal-verify": {
      if (o.limitOpen) return fault(s,"Lower endstop opened before homing.");
      if (!freshPair) return s;
      const samples: Pair[] = [...s.samples,[o.left,o.right]];
      if (samples.length < 5) return {...s,samples};
      const value = mean(samples);
      if (s.phase === "cal-zero") return transition({...s,zero:value},"cal-span");
      if (s.phase === "cal-span") {
        const [zl,zr] = s.zero!;
        const sensitivity: Pair = [(value[0]-zl)/GRAVITY_M_S2, (value[1]-zr)/GRAVITY_M_S2];
        if (sensitivity.some(x=>Math.abs(x)<100)) return fault(s,"Known simulated load did not produce enough signal on both cells.");
        return transition({...s,sensitivity},"cal-verify");
      }
      const [zl,zr] = s.zero!;
      const [kl,kr] = s.sensitivity!;
      if (Math.abs((value[0]-zl)/kl - GRAVITY_M_S2/2)>0.05 ||
          Math.abs((value[1]-zr)/kr - GRAVITY_M_S2/2)>0.05)
        return fault(s,"Independent simulated reference check failed.");
      return transition(s,"seek","Calibration checked at a second load; simulated fixture is unloaded for home.");
    }
    case "seek":
      if (o.limitOpen) return transition({...s,firstHit:o.pos},"release","First open detected; stop immediately before backing off.");
      if (s.enteredPos-o.pos >= HOME_SEEK_LIMIT) return fault(s,"Lower switch did not open within seek travel.");
      return {...s,command:-1};
    case "release": {
      if (o.pos-s.enteredPos >= REPEAT_BACKOFF) {
        if (o.limitOpen) return fault(s,"Lower switch did not close on backoff (stuck or open wire).");
        return transition(s,"reseek","Switch closed on backoff; approaching again slowly.");
      }
      if (!o.limitOpen && o.pos-s.enteredPos >= REPEAT_BACKOFF-0.03) return transition(s,"reseek");
      return {...s,command:0.65};
    }
    case "reseek":
      if (o.limitOpen) {
        if (s.firstHit === null || Math.abs(o.pos-s.firstHit)>HOME_TOLERANCE_MM) return fault(s,"Repeat endstop positions disagree.");
        return transition({...s,datum:o.pos},"clearance","Repeat switch trip verified; set the virtual lower datum.");
      }
      if (s.enteredPos-o.pos >= HOME_LATCH_LIMIT) return fault(s,"Lower switch did not open on the slow repeat.");
      return {...s,command:-0.2};
    case "clearance":
      if (o.limitOpen && o.pos-s.enteredPos >= REPEAT_BACKOFF) return fault(s,"Lower switch failed to release while raising.");
      if (o.pos >= s.datum! + s.clearance - 0.0001) return transition(s,"parked");
      return {...s,command:Math.min(1,(s.datum!+s.clearance-o.pos)/(TICK_MS/1000))};
    case "parked":
      return o.limitOpen ? fault(s,"Lower switch open at insertion clearance.") : s;
    case "contact-baseline": {
      if (o.limitOpen || !s.force) return fault(s,"Endstop or calibration invalid before contact check.");
      if (Math.max(...s.force.map(Math.abs))>BASELINE_LIMIT_N) return fault(s,"Already in contact or loaded before creep-down.");
      if (!freshPair) return s;
      const samples = [...s.samples,s.force];
      return samples.length >= 5 ? transition({...s,baseline:mean(samples)},"contact-seek") : {...s,samples};
    }
    case "contact-seek": {
      if (o.limitOpen) return fault(s,"Reached the lower endstop instead of verifying contact.");
      if (s.enteredPos-o.pos >= CONTACT_TRAVEL_LIMIT) return fault(s,"No verified contact within the creep travel limit.");
      const dl=s.force![0]-s.baseline![0], dr=s.force![1]-s.baseline![1];
      if (Math.min(dl,dr)<-0.12) return fault(s,"A support unloaded or the load sign is wrong.");
      if (dl+dr>=CONTACT_RISE_N && Math.min(dl,dr)<(dl+dr)*0.15)
        return fault(s,"Contact rise is too unbalanced across the supports.");
      if (dl+dr>=CONTACT_RISE_N) {
        // Halt at first candidate, don't creep deeper while confirming.
        const consecutive = s.consecutive + (freshPair ? 1 : 0);
        return consecutive >= 3 ? transition(s,"done") : {...s,command:0,consecutive};
      }
      if (s.consecutive) return fault(s,"Candidate contact did not remain present for verification.");
      return {...s,command:-0.15};
    }
  }
}

export function simulateObservation(state: HomingState | null, scenario: Scenario): Observation {
  const previous = state?.previous;
  const direction = scenario==="wrong-direction" ? -1 : 1;
  const travel = (state?.command ?? 0)*TICK_MS/1000;
  const motorDemandPulses = (previous?.motorDemandPulses ?? 0) + travel*SIM_PULSES_PER_REV/SIM_MM_PER_REV;
  const issuedPulses = Math.round(motorDemandPulses);
  const pulseDelta = issuedPulses-(previous?.issuedPulses ?? 0);
  // Drop one full step on the unloaded seek, far from switch or force transitions.
  const inject = state?.phase==="seek" && (previous?.issuedPulses ?? 0)>-640 && issuedPulses<=-640;
  const lost = scenario==="missed-step" && inject ? Math.sign(pulseDelta)*SIM_MICROSTEPS : 0;
  const motorRotorPulses = (previous?.motorRotorPulses ?? 0) + direction*pulseDelta-lost;
  const shaftCounts = Math.round(motorRotorPulses*ENCODER_COUNTS_PER_REV/SIM_PULSES_PER_REV) +
    (scenario==="encoder-spike" && inject ? 21 : 0);
  const pos = previous ? previous.pos+direction*travel-lost*SIM_MM_PER_REV/SIM_PULSES_PER_REV : 6;
  const t = (state?.previous.t ?? 0)+TICK_MS;
  const phase = state?.phase ?? "startup";
  const nominal=phase==="cal-span" ? GRAVITY_M_S2 : phase==="cal-verify" ? GRAVITY_M_S2/2 : 0;
  let force: Pair=[nominal, scenario==="bad-calibration" ? 0 : nominal];
  if (phase==="contact-seek" && state && scenario!=="no-specimen") {
    const compression = Math.max(0,state.enteredPos-methods.contactOffset-pos);
    force = scenario==="unbalanced-contact" ? [8*compression,0] : [4*compression,4*compression];
    if (scenario==="overload" && compression>0) force=[5,5];
  }
  const open = scenario==="never-hits" ? false : scenario==="open-at-start" ? true :
    scenario==="never-releases" && state?.firstHit!==null && state?.firstHit!==undefined ? true : pos<=0;
  return {t,pos,issuedPulses,motorDemandPulses,motorRotorPulses,shaftCounts,limitOpen:open,plausiblePosition:scenario!=="encoder-lost" || phase!=="seek",alive:true,
    left:methods.unloaded[0]+methods.scale[0]*force[0],right:methods.unloaded[1]+methods.scale[1]*force[1],
    leftIndex:t/TICK_MS,rightIndex:t/TICK_MS,skewMs:7,ages:[0,scenario==="missing-load" && phase==="contact-seek" ? 500 : 7],stop:false};
}
