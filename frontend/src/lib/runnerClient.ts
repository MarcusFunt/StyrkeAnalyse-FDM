export interface RunJob {
  id: string;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled";
  created_at: string;
  updated_at: string;
  started_at?: string;
  completed_at?: string;
  run_id: string | null;
  replay_of_run_id: string | null;
  retry_of_run_id?: string | null;
  error?: string | null;
}

export interface RunnerJobEnvelope {
  job?: RunJob;
  run?: {
    id: string;
    created_at: string;
    operation?: string;
    input_artifacts?: Array<{ sha256: string; media_type?: string }>;
    stages?: Array<{ git_commit?: string; image_digest?: string }>;
  };
  source_filename?: string | null;
  result?: Record<string, unknown>;
  error?: string;
}

export interface FieldIssue {
  field: string;
  message: string;
}

export class RequestError extends Error {
  constructor(message: string, readonly issues: FieldIssue[] = []) {
    super(message);
  }
}
export class AttemptCancelled extends Error {}

export async function fetchJson<T>(url: string, fallback: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  const payload = await response.json().catch(() => null);
  if (!response.ok || !payload) {
    throw new RequestError(
      typeof payload?.error === "string" ? payload.error : fallback,
      Array.isArray(payload?.issues) ? payload.issues : [],
    );
  }
  return payload as T;
}

export function postJson<T>(url: string, body: object, fallback: string): Promise<T> {
  return fetchJson<T>(url, fallback, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export async function submitRunAndWait(
  body: object,
  failureMessage: string,
  onStatus?: (status: RunJob["status"]) => void,
  onJob?: (job: RunJob) => void,
  endpoint = "/api/runs",
): Promise<RunnerJobEnvelope> {
  const queued = await postJson<RunnerJobEnvelope>(endpoint, body, failureMessage);
  const jobId = queued.job?.id;
  if (typeof jobId !== "string") throw new Error("The runner did not return a job ID.");
  onStatus?.("queued");
  onJob?.(queued.job!);
  return waitForRun(jobId, failureMessage, onStatus, onJob);
}

export async function waitForRun(
  jobId: string,
  failureMessage: string,
  onStatus?: (status: RunJob["status"]) => void,
  onJob?: (job: RunJob) => void,
): Promise<RunnerJobEnvelope> {
  // The runner persists the attempt so interrupted browsers can return to it.
  const deadline = Date.now() + 30 * 60 * 1000;
  while (Date.now() < deadline) {
    const payload = await fetchJson<RunnerJobEnvelope>(`/api/jobs/${jobId}`, failureMessage);
    if (!payload.job) throw new Error("The runner returned no job status.");
    onStatus?.(payload.job.status);
    onJob?.(payload.job);
    if (payload.job.status === "succeeded") {
      if (!payload.run || !payload.result) throw new Error("The completed job has no immutable run result.");
      return payload;
    }
    if (payload.job.status === "failed") throw new Error(payload.job.error || failureMessage);
    if (payload.job.status === "cancelled") throw new AttemptCancelled("The queued attempt was cancelled.");
    await new Promise((resolve) => window.setTimeout(resolve, 350));
  }
  throw new Error("This job is still pending. Check the attempt history to follow it.");
}
