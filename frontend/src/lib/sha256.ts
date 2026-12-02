import { sha256 } from "@noble/hashes/sha2.js";
import { bytesToHex } from "@noble/hashes/utils.js";

/** Calculate the same SHA-256 on secure origins and plain-HTTP LAN origins. */
export async function sha256Hex(bytes: ArrayBuffer | Uint8Array): Promise<string> {
  const input = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  if (globalThis.crypto?.subtle) {
    const digest = await globalThis.crypto.subtle.digest("SHA-256", input.slice().buffer as ArrayBuffer);
    return bytesToHex(new Uint8Array(digest));
  }
  return bytesToHex(sha256(input));
}
