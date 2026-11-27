import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { buildTokenPayload, getTokenWindowInfo, isTokenCurrent, validateInputs, formatRemainingTime } from '../src/utils/tokenAlgorithm.js';

const vectors = JSON.parse(readFileSync(new URL('../../test-vectors/token-vectors.json', import.meta.url)));
for (const vector of vectors.valid) {
  test(`token: ${vector.name}`, () => {
    const payload = buildTokenPayload(vector.fullName, vector.birthDate, vector.cpf, new Date(vector.time));
    assert.equal(createHash('sha256').update(payload).digest('hex'), vector.token);
  });
}
for (const [index, vector] of vectors.invalid.entries()) {
  test(`reject malformed profile ${index}`, () => {
    assert.throws(() => buildTokenPayload(vector.fullName, vector.birthDate, vector.cpf));
    assert.equal(validateInputs(vector.fullName, vector.birthDate, vector.cpf).isValid, false);
  });
}

test('birth dates validate leap days and reject future dates without exceptions', () => {
  const now = new Date('2026-09-13T12:00:00Z');
  assert.equal(validateInputs('Maria Silva', '29/02/2000', '12345678901', now).isValid, true);
  assert.equal(validateInputs('Maria Silva', '14/09/2026', '12345678901', now).isValid, false);
  assert.equal(validateInputs('Maria Silva', '2000', '12345678901', now).isValid, false);
});

test('countdown and copy validity belong to the generated token, including clock rollback', () => {
  const record = { token: 'a'.repeat(64), ...getTokenWindowInfo(new Date('2026-12-31T23:59:59.999Z')) };
  assert.equal(record.remainingSeconds, 1);
  assert.equal(record.expiresAt.toISOString(), '2027-01-01T00:00:00.000Z');
  assert.equal(isTokenCurrent(record, new Date('2026-12-31T23:59:59.999Z')), true);
  assert.equal(isTokenCurrent(record, new Date('2027-01-01T00:00:00Z')), false);
  assert.equal(isTokenCurrent(record, new Date('2026-12-31T23:49:59Z')), false);
  assert.equal(formatRemainingTime(61.1), '1:02');
  assert.equal(formatRemainingTime(-3), '0:00');
});

test('hyphens and apostrophes have an explicit, deterministic normalization', () => {
  const now = new Date('2026-09-13T12:00:00Z');
  assert.equal(buildTokenPayload("Anne-Marie D'Avila", '01/01/2000', '12345678901', now),
    buildTokenPayload('Annemarie Davila', '2000-01-01', '12345678901', now));
});
