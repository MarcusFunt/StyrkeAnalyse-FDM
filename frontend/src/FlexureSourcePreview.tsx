import { useEffect, useState } from "react";
import { decodeSourceRows, SOURCE_PREVIEW_BYTES, SOURCE_PREVIEW_ROWS } from "./lib/sourceRows";

export default function FlexureSourcePreview({ source, encoding }: { source: File; encoding: string }) {
  const [open, setOpen] = useState(false);
  const [rows, setRows] = useState<string[] | null>(null);
  const [error, setError] = useState("");
  const [offset, setOffset] = useState(0);
  const truncated = source.size > SOURCE_PREVIEW_BYTES;

  useEffect(() => {
    setRows(null);
    setError("");
    setOffset(0);
    if (!open) return;
    let active = true;
    source.slice(0, SOURCE_PREVIEW_BYTES).arrayBuffer()
      .then((buffer) => decodeSourceRows(new Uint8Array(buffer), encoding, truncated))
      .then((next) => { if (active) setRows(next); })
      .catch(() => { if (active) setError("Could not decode this preview. Check Text encoding in Map the native channels."); });
    return () => { active = false; };
  }, [source, encoding, truncated, open]);

  return <details className="flex-section" onToggle={(event) => setOpen(event.currentTarget.open)}>
    <summary>Inspect original file lines</summary>
    {open && <>
      <p>Use this preview to locate the header and units rows without opening a spreadsheet. These are physical lines, not parsed CSV records, and the original file is not changed.</p>
      {truncated && <p>Only complete lines from the first 256 KiB are shown. Preflight still checks the entire file.</p>}
      {error && <p role="status">{error}</p>}
      {!rows && !error && <p role="status">Reading file preview…</p>}
      {rows?.length === 0 && <p>No complete lines to preview.</p>}
      {rows && rows.length > 0 && <>
        <div className="table-scroll flex-scroller" tabIndex={0} role="region" aria-label="Original source file lines">
          <table><thead><tr><th scope="col">Line</th><th scope="col">Original text</th></tr></thead>
            <tbody>{rows.slice(offset, offset + SOURCE_PREVIEW_ROWS).map((text, index) => <tr key={offset + index}>
              <th scope="row">{offset + index + 1}</th>
              <td><code>{text.length > 250 ? text.slice(0, 250) + "…" : text}</code></td>
            </tr>)}</tbody>
          </table>
        </div>
        <div className="flex-actions flex-pagination">
          <button type="button" className="button button-secondary" disabled={!offset}
            onClick={() => setOffset((n) => Math.max(0, n - SOURCE_PREVIEW_ROWS))}>Previous lines</button>
          <span aria-live="polite">Lines {offset + 1}–{Math.min(rows.length, offset + SOURCE_PREVIEW_ROWS)} of {rows.length} previewed</span>
          <button type="button" className="button button-secondary" disabled={offset + SOURCE_PREVIEW_ROWS >= rows.length}
            onClick={() => setOffset((n) => n + SOURCE_PREVIEW_ROWS)}>Next lines</button>
        </div>
      </>}
    </>}
  </details>;
}
