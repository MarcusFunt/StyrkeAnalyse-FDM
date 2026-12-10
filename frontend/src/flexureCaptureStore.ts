import type { CaptureFrame, CaptureMeta } from "./flexureDeviceModel";

let dbPromise: Promise<IDBDatabase> | null = null;
function database() {
  if (dbPromise) return dbPromise;
  dbPromise = new Promise<IDBDatabase>((resolve, reject) => {
    const request = indexedDB.open("styrkeanalyse-loadrig-captures", 1);
    request.onupgradeneeded = () => {
      request.result.createObjectStore("captures");
      request.result.createObjectStore("frames");
    };
    request.onerror = () => { dbPromise = null; reject(request.error); };
    request.onsuccess = () => resolve(request.result);
  });
  return dbPromise;
}
export async function saveCapture(meta: CaptureMeta, batch: CaptureFrame[], first: number) {
  const db = await database();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(["captures", "frames"], "readwrite");
    tx.oncomplete = () => resolve();
    tx.onabort = () => reject(tx.error ?? new Error("Capture storage aborted."));
    tx.objectStore("captures").put(meta, meta.context.id);
    for (let i=0; i<batch.length; i++) tx.objectStore("frames").put(batch[i], [meta.context.id, first+i]);
  });
}
export async function listCaptures(): Promise<CaptureMeta[]> {
  const db = await database();
  return new Promise((resolve, reject) => {
    const req = db.transaction("captures").objectStore("captures").getAll();
    req.onerror = () => reject(req.error);
    req.onsuccess = () => resolve((req.result as CaptureMeta[]).sort((a,b) => b.context.startedAt.localeCompare(a.context.startedAt)));
  });
}
export async function loadCapture(id: string): Promise<CaptureFrame[]> {
  const db = await database();
  return new Promise((resolve, reject) => {
    const req = db.transaction("frames").objectStore("frames").getAll(IDBKeyRange.bound([id,0],[id,Number.MAX_SAFE_INTEGER]));
    req.onerror = () => reject(req.error);
    req.onsuccess = () => resolve(req.result as CaptureFrame[]);
  });
}
