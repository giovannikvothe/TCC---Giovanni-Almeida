import React from 'react';
import { View, Text, TouchableOpacity, StyleSheet, Alert } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { formatRemainingTime, isTokenCurrent } from '../utils/tokenGenerator';

/**
 * Componente que exibe o token gerado e permite copiá-lo
 * 
 * Impacto: 
 * - Exibe o token de forma legível para o usuário
 * - Permite copiar o token com um toque
 * - Fornece feedback visual quando o token é copiado
 * 
 * Este é o componente mais importante da UX, pois é através dele
 * que o usuário obtém o token para usar na autenticação Wi-Fi.
 */
export default function TokenDisplay({ record, remainingSeconds }) {
  const { token, expiresAt } = record;
  const copyToClipboard = async () => {
    if (!isTokenCurrent(record)) {
      Alert.alert('Token expirado', 'Aguarde a geração do token atual.');
      return;
    }
    try {
      await Clipboard.setStringAsync(token);
      Alert.alert('Sucesso', 'Token copiado para a área de transferência!');
    } catch (error) {
      Alert.alert('Erro', 'Não foi possível copiar o token');
    }
  };

  if (!token) {
    return null;
  }

  const hasExpiration = typeof remainingSeconds === 'number';
  const isExpiringSoon = hasExpiration && remainingSeconds <= 60;
  const expirationTime = expiresAt
    ? expiresAt.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
    : null;

  return (
    <View style={styles.container}>
      <Text style={styles.label}>Seu Token Wi-Fi</Text>
      <View style={styles.tokenContainer}>
        <Text style={styles.token} selectable>
          {token}
        </Text>
      </View>
      {hasExpiration && (
        <View style={[styles.expirationBox, isExpiringSoon && styles.expirationBoxWarning]}>
          <Text style={[styles.expirationLabel, isExpiringSoon && styles.expirationLabelWarning]}>
            Expira em
          </Text>
          <Text style={[styles.expirationValue, isExpiringSoon && styles.expirationValueWarning]}>
            {formatRemainingTime(remainingSeconds)}
          </Text>
          {expirationTime && (
            <Text style={[styles.expirationHint, isExpiringSoon && styles.expirationHintWarning]}>
              válido até {expirationTime}
            </Text>
          )}
        </View>
      )}
      <TouchableOpacity style={styles.button} onPress={copyToClipboard}>
        <Text style={styles.buttonText}>Copiar Token</Text>
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    padding: 20,
    marginTop: 20,
  },
  label: {
    fontSize: 18,
    fontWeight: 'bold',
    marginBottom: 12,
    color: '#333',
    textAlign: 'center',
  },
  tokenContainer: {
    backgroundColor: '#f5f5f5',
    borderRadius: 8,
    padding: 16,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: '#ddd',
  },
  token: {
    fontSize: 14,
    fontFamily: 'monospace',
    color: '#333',
    textAlign: 'center',
  },
  expirationBox: {
    marginBottom: 16,
    padding: 12,
    backgroundColor: '#eef7f1',
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#cce8d5',
    alignItems: 'center',
  },
  expirationBoxWarning: {
    backgroundColor: '#fff7ed',
    borderColor: '#ffd4a8',
  },
  expirationLabel: {
    fontSize: 12,
    color: '#3b7a50',
    fontWeight: '600',
    marginBottom: 2,
  },
  expirationLabelWarning: {
    color: '#a34d00',
  },
  expirationValue: {
    fontSize: 28,
    color: '#1f6f3a',
    fontWeight: 'bold',
    fontFamily: 'monospace',
  },
  expirationValueWarning: {
    color: '#bf4f00',
  },
  expirationHint: {
    marginTop: 2,
    fontSize: 12,
    color: '#4b7258',
  },
  expirationHintWarning: {
    color: '#9a5a19',
  },
  button: {
    backgroundColor: '#007AFF',
    borderRadius: 8,
    padding: 16,
    alignItems: 'center',
    marginBottom: 12,
  },
  buttonText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
  },
});

