import * as Crypto from 'expo-crypto';
import { buildTokenPayload } from './tokenAlgorithm.js';
export { getTokenWindowInfo, formatRemainingTime, validateInputs, TOKEN_WINDOW_MINUTES, isTokenCurrent } from './tokenAlgorithm.js';

export async function generateToken(fullName, birthDate, cpf, referenceDate = new Date()) {
  return Crypto.digestStringAsync(
    Crypto.CryptoDigestAlgorithm.SHA256,
    buildTokenPayload(fullName, birthDate, cpf, referenceDate),
    { encoding: Crypto.CryptoEncoding.HEX }
  );
}
