import { sm2 } from 'sm-crypto';
import type { PublicConfig } from '../api/types';

/**
 * Encrypt a sensitive string using the server-provided dynamic SM2 public key (C1C3C2).
 * Returns `{ value, encrypted }`.
 */
export function encryptField(
  plaintext: string,
  sm2Config: PublicConfig['sm2'] | null | undefined,
): { value: string; encrypted: boolean } {
  if (!sm2Config || !sm2Config.enabled || !sm2Config.public_key) {
    return { value: plaintext, encrypted: false };
  }
  const cipherHex = sm2.doEncrypt(plaintext, sm2Config.public_key, sm2Config.cipher_mode ?? 1);
  return { value: cipherHex, encrypted: true };
}
