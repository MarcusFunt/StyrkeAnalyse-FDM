import { describe, expect, it } from "vitest";
import { decodeSourceRows } from "./sourceRows";

describe("bounded source preview", () => {
  it("preserves numbering across blank records and common line endings", () => {
    expect(decodeSourceRows(new TextEncoder().encode("\ufeffheader\r\n\r\nunits\r1;2\n"),
      "utf-8-sig", false)).toEqual(["header", "", "units", "1;2"]);
  });
  it("supports Windows-1252 and does not show a partial last line", () => {
    expect(decodeSourceRows(Uint8Array.from([0xe9, 0x0a, 0x61]), "cp1252", true)).toEqual(["é"]);
  });
  it("does not silently replace invalid UTF-8", () => {
    expect(() => decodeSourceRows(Uint8Array.from([0xff]), "utf-8-sig", false)).toThrow();
  });
});
