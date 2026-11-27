import test from 'node:test';
import assert from 'node:assert/strict';
import { createProfileStorage, LEGACY_KEY, SECURE_KEY } from '../src/utils/profileStorage.js';

const profile = { fullName: 'Maria Silva', birthDate: '15/05/1995', cpf: '12345678901' };
function setup() {
  const values = new Map();
  const calls = [];
  const secure = {
    getItemAsync: async key => values.get(key) ?? null,
    setItemAsync: async (key, value) => { calls.push('encrypt'); values.set(key, value); },
    deleteItemAsync: async key => { calls.push('clear-secure'); values.delete(key); },
  };
  const legacy = {
    getItem: async key => values.get(key) ?? null,
    removeItem: async key => { calls.push('clear-legacy'); values.delete(key); },
  };
  return { storage: createProfileStorage(secure, legacy), values, calls, secure, legacy };
}

test('legacy profile is removed only after secure storage succeeds', async () => {
  const { storage, values, calls } = setup();
  values.set(LEGACY_KEY, JSON.stringify(profile));
  assert.deepEqual(await storage.load(), profile);
  assert.deepEqual(calls, ['encrypt', 'clear-legacy']);
  assert.equal(values.has(LEGACY_KEY), false);
  assert.deepEqual(JSON.parse(values.get(SECURE_KEY)), profile);
});

test('failed secure write preserves the original profile and surfaces the failure', async () => {
  const { storage, values, secure } = setup();
  values.set(LEGACY_KEY, JSON.stringify(profile));
  secure.setItemAsync = async () => { throw new Error('locked'); };
  await assert.rejects(storage.load(), /locked/);
  assert.equal(values.has(LEGACY_KEY), true);
});

test('secure read failure cannot fall back to plaintext storage', async () => {
  const { storage, values, secure } = setup();
  values.set(LEGACY_KEY, JSON.stringify(profile));
  secure.getItemAsync = async () => { throw new Error('locked'); };
  await assert.rejects(storage.load(), /locked/);
});

test('partial migration is completed on next launch without overwriting newer data', async () => {
  const { storage, values } = setup();
  values.set(SECURE_KEY, JSON.stringify(profile));
  values.set(LEGACY_KEY, JSON.stringify({ ...profile, fullName: 'Outro Nome' }));
  assert.deepEqual(await storage.load(), profile);
  assert.equal(values.has(LEGACY_KEY), false);
});

test('corrupt data is reported and can be removed', async () => {
  const { storage, values, calls } = setup();
  values.set(SECURE_KEY, '{invalid');
  await assert.rejects(storage.load());
  await storage.clear();
  assert.deepEqual(calls, ['clear-legacy', 'clear-secure']);
  assert.equal(await storage.load(), null);
});

test('saving validates data and never persists extra fields', async () => {
  const { storage, values } = setup();
  await assert.rejects(storage.save({ ...profile, cpf: null }));
  assert.equal(values.size, 0);
  await storage.save({ ...profile, password: 'not-a-profile-field' });
  assert.deepEqual(JSON.parse(values.get(SECURE_KEY)), profile);
});
