import { afterEach, describe, expect, it, vi } from "vitest";
import { sha256Hex } from "./sha256";

const encoder = new TextEncoder();
const abc = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad";
const empty = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855";

afterEach(() => vi.unstubAllGlobals());

describe("sha256Hex", () => {
  it("matches known SHA-256 vectors on the native browser path", async () => {
    expect(await sha256Hex(encoder.encode("abc"))).toBe(abc);
    expect(await sha256Hex(new Uint8Array())).toBe(empty);
  });

  it("matches known vectors without Web Crypto and respects typed array offsets", async () => {
    vi.stubGlobal("crypto", { subtle: undefined });
    const view = encoder.encode("xabcx").subarray(1, 4);
    expect(await sha256Hex(view)).toBe(abc);
    expect(await sha256Hex(new ArrayBuffer(0))).toBe(empty);
    const multiBlock = encoder.encode("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq");
    expect(await sha256Hex(multiBlock)).toBe("248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
  });
});
