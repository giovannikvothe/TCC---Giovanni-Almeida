export const TOKEN_WINDOW_MINUTES = 10;
const WINDOW_MS = TOKEN_WINDOW_MINUTES * 60 * 1000;
const WORDS = ['zero', 'um', 'dois', 'tres', 'quatro', 'cinco', 'seis', 'sete', 'oito', 'nove'];

export function getTokenWindowInfo(referenceDate = new Date()) {
  const currentMs = referenceDate.getTime();
  if (!Number.isFinite(currentMs)) throw new Error('Horário inválido');
  const windowStart = new Date(Math.floor(currentMs / WINDOW_MS) * WINDOW_MS);
  const expiresAt = new Date(windowStart.getTime() + WINDOW_MS);
  return { windowStart, expiresAt, remainingSeconds: Math.ceil((expiresAt - referenceDate) / 1000) };
}

export function formatRemainingTime(totalSeconds) {
  const safe = Number.isFinite(totalSeconds) ? Math.max(0, Math.ceil(totalSeconds)) : 0;
  return `${Math.floor(safe / 60)}:${String(safe % 60).padStart(2, '0')}`;
}

export function isTokenCurrent(record, referenceDate = new Date()) {
  const now = referenceDate.getTime();
  return Boolean(record?.token && now >= record.windowStart.getTime() && now < record.expiresAt.getTime());
}

function parseBirthDate(value) {
  const input = value.trim();
  let day = 1;
  let month = 1;
  let year;
  if (/^[0-9]{4}$/.test(input)) {
    year = Number(input);
  } else if (/^[0-9]{2}\/[0-9]{2}\/[0-9]{4}$/.test(input)) {
    [day, month, year] = input.split('/').map(Number);
  } else if (/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(input)) {
    [year, month, day] = input.split('-').map(Number);
  } else {
    throw new Error('Data de nascimento inválida');
  }
  const date = new Date(0);
  date.setUTCFullYear(year, month - 1, day);
  if (year < 1 || date.getUTCFullYear() !== year || date.getUTCMonth() !== month - 1 || date.getUTCDate() !== day) {
    throw new Error('Data de nascimento inválida');
  }
  return { year: String(year).padStart(4, '0'), date };
}

export function normalizeUserInputs(fullName, birthDate, cpf) {
  if (![fullName, birthDate, cpf].every(value => typeof value === 'string')) {
    throw new Error('Preencha nome, data de nascimento e CPF');
  }
  if (fullName.length > 255) throw new Error('Nome muito longo');
  const parts = fullName.trim().toLowerCase().normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '').replace(/[-'\u2019]/g, '').split(/\s+/);
  if (parts.length < 2 || parts.some(part => !/^[a-z]+$/.test(part))) {
    throw new Error('Informe nome e sobrenome com letras latinas');
  }
  const birth = parseBirthDate(birthDate);
  const digits = cpf.replace(/[^0-9]/g, '');
  if (!/^[0-9.\-\s]+$/.test(cpf) || digits.length !== 11) throw new Error('CPF deve ter 11 dígitos');
  return { parts, birth, digits };
}

// Regra experimental legada. SHA-256 nao torna dados pessoais uma chave secreta.
export function buildTokenPayload(fullName, birthDate, cpf, referenceDate = new Date()) {
  const { parts, birth, digits } = normalizeUserInputs(fullName, birthDate, cpf);
  const yearWord = WORDS[Number(birth.year.slice(-1))].padEnd(6, 'abcdef');
  const combined = parts[0][0] + parts[0].slice(-1) + yearWord + parts[1].slice(0, 3).padEnd(3, 'xyz');
  const shifted = [...combined].map((char, index) => String.fromCharCode(
    97 + (char.charCodeAt(0) - 97 + Number(digits[index])) % 26
  )).join('');
  const timestamp = getTokenWindowInfo(referenceDate).windowStart.toISOString().replace(/[-.:]/g, '');
  return shifted + timestamp;
}

export function validateInputs(fullName, birthDate, cpf, referenceDate = new Date()) {
  try {
    const { birth } = normalizeUserInputs(fullName, birthDate, cpf);
    if (/^[0-9]{4}$/.test(birthDate.trim())) throw new Error('Informe a data completa de nascimento');
    const today = new Date(0);
    today.setUTCFullYear(referenceDate.getFullYear(), referenceDate.getMonth(), referenceDate.getDate());
    if (birth.date > today) throw new Error('Data de nascimento não pode ser no futuro');
    return { isValid: true, errors: [] };
  } catch (error) {
    return { isValid: false, errors: [error.message] };
  }
}
