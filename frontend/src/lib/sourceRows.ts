export const SOURCE_PREVIEW_BYTES = 256 * 1024;
export const SOURCE_PREVIEW_ROWS = 60;

export function decodeSourceRows(bytes: Uint8Array, encoding: string, truncated: boolean): string[] {
  const decoder = new TextDecoder(encoding === "cp1252" ? "windows-1252" : "utf-8", { fatal: true });
  const text = decoder.decode(bytes, { stream: truncated });
  const rows = text.split(/\r\n|\n|\r/);
  if (truncated || rows.at(-1) === "") rows.pop();
  return rows;
}
