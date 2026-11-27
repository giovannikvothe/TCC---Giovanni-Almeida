import { validateInputs } from './tokenAlgorithm.js';

export const LEGACY_KEY = '@wifi_token_user_data';
export const SECURE_KEY = 'wifi_token_user_data';

function parseProfile(serialized) {
  const data = JSON.parse(serialized);
  if (!data || !validateInputs(data.fullName, data.birthDate, data.cpf).isValid) {
    throw new Error('Dados salvos inválidos. Edite ou remova o cadastro.');
  }
  return { fullName: data.fullName, birthDate: data.birthDate, cpf: data.cpf };
}

// Adaptadores permitem testar migracao e falhas sem simular a criptografia nativa.
export function createProfileStorage(secure, legacy) {
  return {
    async save(userData) {
      const data = parseProfile(JSON.stringify(userData));
      await secure.setItemAsync(SECURE_KEY, JSON.stringify(data));
      await legacy.removeItem(LEGACY_KEY);
    },
    async load() {
      const current = await secure.getItemAsync(SECURE_KEY);
      if (current !== null) {
        const data = parseProfile(current);
        await legacy.removeItem(LEGACY_KEY);
        return data;
      }
      const previous = await legacy.getItem(LEGACY_KEY);
      if (previous === null) return null;
      const data = parseProfile(previous);
      await secure.setItemAsync(SECURE_KEY, JSON.stringify(data));
      await legacy.removeItem(LEGACY_KEY);
      return data;
    },
    async clear() {
      // Remover a origem primeiro impede uma migracao que restaure dados apagados.
      await legacy.removeItem(LEGACY_KEY);
      await secure.deleteItemAsync(SECURE_KEY);
    },
  };
}
