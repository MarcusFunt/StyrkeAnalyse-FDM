import { useEffect, useState } from "react";
import { formatDate } from "./lib/flexure";
import { fetchJson, postJson, type RunJob } from "./lib/runnerClient";

type History = { jobs: RunJob[]; next_offset: number | null };

export default function RunHistory({ operation, onOpen, onFollow, onReplay, onRetry, refreshKey = "", busy }: {
  operation: "flexural" | "fdm-l2-isotropic";
  onOpen: (id: string) => void;
  onFollow: (id: string) => void;
  onReplay: (id: string) => void;
  onRetry: (id: string) => void;
  refreshKey?: string;
  busy: boolean;
}) {
  const [offset, setOffset] = useState(0);
  const [refresh, setRefresh] = useState(0);
  const [history, setHistory] = useState<History | null>(null);
  const [error, setError] = useState("");
  const [cancelling, setCancelling] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setError("");
    const params = new URLSearchParams({ operation, offset: String(offset) });
    fetchJson<History>("/api/job-history?" + params, "Could not read the runner's attempt history.", { signal: controller.signal })
      .then(setHistory)
      .catch((cause) => { if (!controller.signal.aborted) setError(cause.message); });
    return () => controller.abort();
  }, [operation, offset, refresh, refreshKey]);

  async function cancel(id: string) {
    setCancelling(id);
    setError("");
    try {
      const { job } = await postJson<{ job: RunJob }>("/api/jobs/" + id + "/cancel", {}, "Could not cancel this queued attempt.");
      setHistory((current) => current && ({ ...current, jobs: current.jobs.map((item) => item.id === id ? job : item) }));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The attempt might already be running. Refresh its status.");
    } finally { setCancelling(null); }
  }

  return <section className="flex-section" aria-label="Run attempt history">
    <div className="flex-inline-heading"><h3>Run attempts</h3>
      <button className="button button-secondary" onClick={() => setRefresh(refresh + 1)}>Refresh attempts</button>
    </div>
    {error && <p role="alert">{error}</p>}
    {!history && !error && <p role="status">Loading attempts…</p>}
    {history && !history.jobs.length && <p>No attempts have been recorded for this operation.</p>}
    {history && history.jobs.length > 0 && <div className="table-scroll flex-scroller" role="region" aria-label="Run attempts, scroll to see all columns" tabIndex={0}>
      <table>
        <thead><tr>{["Status", "Queued", "Started", "Completed", "Attempt and actions"].map((item) => <th scope="col" key={item}>{item}</th>)}</tr></thead>
        <tbody>{history.jobs.map((job) => <tr key={job.id}>
          <th scope="row">{job.status}</th><td>{formatDate(job.created_at)}</td>
          <td>{formatDate(job.started_at)}</td><td>{formatDate(job.completed_at ?? (job.status === "succeeded" || job.status === "failed" ? job.updated_at : null))}</td>
          <td><code>{job.id}</code>
            {job.replay_of_run_id && <p>Replay of <code>{job.replay_of_run_id}</code></p>}
            {job.retry_of_run_id && <p>Retry of <code>{job.retry_of_run_id}</code></p>}
            {job.error && <p>{job.error}</p>}
            <div className="flex-actions">
              {job.status === "succeeded" && job.run_id && <>
                <button className="text-button" disabled={busy} onClick={() => onOpen(job.run_id!)}>View run</button>
                <button className="text-button" disabled={busy} onClick={() => onReplay(job.run_id!)}>Replay sealed inputs</button>
              </>}
              {(job.status === "queued" || job.status === "running") && <button className="text-button" disabled={busy} onClick={() => onFollow(job.id)}>Follow attempt</button>}
              {job.status === "queued" && <button className="text-button" disabled={Boolean(cancelling)} onClick={() => void cancel(job.id)}>Cancel queued attempt</button>}
              {job.status === "failed" && job.run_id && <button className="text-button" disabled={busy} onClick={() => onRetry(job.run_id!)}>Retry saved inputs</button>}
            </div>
          </td>
        </tr>)}</tbody>
      </table>
    </div>}
    {history && (offset > 0 || history.next_offset !== null) && <div className="flex-actions flex-pagination">
      <button className="button button-secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 40))}>Previous attempts</button>
      <button className="button button-secondary" disabled={history.next_offset === null} onClick={() => setOffset(history.next_offset!)}>More attempts</button>
    </div>}
  </section>;
}
