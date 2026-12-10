export const rigPages = [
  { id: "setup", title: "Setup", heading: "Connect and check sensors", hint: "Check both load cells, the encoder and the lower switch before recording." },
  { id: "calibrate", title: "Calibrate", heading: "Calibrate force and travel", hint: "Identify the supports, then set the force reference and encoder scale." },
  { id: "homing", title: "Homing", heading: "Homing and contact dry run", hint: "Rehearse startup, switch finding, insertion clearance and slow approach." },
  { id: "capture", title: "Capture", heading: "Record and recover captures", hint: "Record raw sensor frames or download a saved draft bundle." },
] as const;

export type RigPage = typeof rigPages[number]["id"];

export function parseRigPage(value?: string): RigPage {
  return rigPages.find(page => page.id === value)?.id ?? "setup";
}

export const rigHref = (page: RigPage) => "#/flexure/rig/" + page;
