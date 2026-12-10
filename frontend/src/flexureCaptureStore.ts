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
    let setupFailure: unknown;
    tx.onabort = () => reject(setupFailure ?? tx.error ?? new Error("Capture storage aborted."));
    try {
      tx.objectStore("captures").put(meta, meta.context.id);
      for (let i=0; i<batch.length; i++) tx.objectStore("frames").put(batch[i], [meta.context.id, first+i]);
    } catch (cause) {
      // A synchronous put exception must not commit the preceding writes.
      setupFailure = cause;
      try { tx.abort(); } catch { reject(cause); }
    }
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
export async function loadCapture(id: string) {
  const db = await database();
  return new Promise<{meta: CaptureMeta; frames: CaptureFrame[]; indices: number[]}>((resolve, reject) => {
    // Read the stop marker and data in one snapshot, including the actual frame keys.
    const tx = db.transaction(["captures", "frames"]);
    const store = tx.objectStore("frames");
    const range = IDBKeyRange.bound([id,0],[id,Number.MAX_SAFE_INTEGER]);
    const meta = tx.objectStore("captures").get(id);
    const frames = store.getAll(range);
    const keys = store.getAllKeys(range);
    tx.onabort = () => reject(tx.error ?? new Error("Capture read aborted."));
    tx.oncomplete = () => {
      if (!meta.result) { reject(new Error("Capture metadata is missing.")); return; }
      resolve({meta:meta.result as CaptureMeta,frames:frames.result as CaptureFrame[],
        indices:keys.result.map(key => (key as [string,number])[1])});
    };
  });
}
