import React, { useState } from 'react';
import { View, Text, TextInput, StyleSheet, Alert, TouchableOpacity } from 'react-native';
import { validateInputs } from '../utils/tokenAlgorithm';

/**
 * Componente de formulário para entrada de dados do usuário
 * 
 * Este componente coleta:
 * - Nome completo
 * - Data de nascimento (DD/MM/AAAA)
 * - CPF
 * 
 * Impacto: Sem esses dados, não é possível gerar o token.
 * Os dados são validados antes de serem passados para geração do token.
 * 
 * IMPORTANTE: Este formulário aparece apenas na configuração inicial do app.
 * Não aparece durante conexão Wi-Fi - isso é feito nas configurações do celular.
 * 
 * A edição preserva o cadastro atual; CPF fica visível para conferência.
 */
export default function UserForm({ onDataSubmit, initialData, submitting = false }) {
  const [fullName, setFullName] = useState(initialData?.fullName || '');
  const [birthDate, setBirthDate] = useState(initialData?.birthDate || '');
  const [cpf, setCpf] = useState(initialData?.cpf || '');
  
  const handleSubmit = () => {
    if (submitting) return;
    const validation = validateInputs(fullName, birthDate, cpf);
    if (!validation.isValid) {
      Alert.alert('Confira os dados', validation.errors.join('\n'));
      return;
    }
    const cpfNumbers = cpf.replace(/[^0-9]/g, '');

    // Passa os dados para o componente pai
    onDataSubmit({
      fullName: fullName.trim(),
      birthDate: birthDate.trim(),
      cpf: cpfNumbers
    });
  };

  // Formata CPF enquanto digita (XXX.XXX.XXX-XX)
  const formatCpf = (text) => {
    const numbers = text.replace(/\D/g, '');
    if (numbers.length <= 11) {
      const formatted = numbers
        .replace(/(\d{3})(\d)/, '$1.$2')
        .replace(/(\d{3})(\d)/, '$1.$2')
        .replace(/(\d{3})(\d{1,2})$/, '$1-$2');
      setCpf(formatted);
    }
  };

  // Formata data enquanto digita (DD/MM/YYYY)
  const formatDate = (text) => {
    // Remove tudo que não é número
    const numbers = text.replace(/\D/g, '');
    
    // Limita a 8 dígitos (DDMMYYYY)
    const limited = numbers.substring(0, 8);
    
    // Formata: DD/MM/YYYY
    let formatted = '';
    if (limited.length > 0) {
      formatted = limited.substring(0, 2);
      if (limited.length > 2) {
        formatted += '/' + limited.substring(2, 4);
      }
      if (limited.length > 4) {
        formatted += '/' + limited.substring(4, 8);
      }
    }
    
    setBirthDate(formatted);
  };

  return (
    <View style={styles.container}>
      <Text style={styles.label}>Nome Completo</Text>
      <TextInput
        style={styles.input}
        value={fullName}
        onChangeText={setFullName}
        placeholder="Ex: João Silva"
        autoCapitalize="words"
        maxLength={255}
        editable={!submitting}
        accessibilityLabel="Nome completo"
      />

      <Text style={styles.label}>Data de Nascimento</Text>
      <TextInput
        style={styles.input}
        value={birthDate}
        onChangeText={formatDate}
        placeholder="DD/MM/AAAA"
        keyboardType="numeric"
        maxLength={10}
        editable={!submitting}
        accessibilityLabel="Data de nascimento"
      />

      <Text style={styles.label}>CPF</Text>
      <TextInput
        style={styles.input}
        value={cpf}
        onChangeText={formatCpf}
        placeholder="000.000.000-00"
        keyboardType="numeric"
        maxLength={14}
        editable={!submitting}
        accessibilityLabel="CPF"
      />

      <TouchableOpacity style={[styles.button, submitting && { opacity: 0.5 }]} disabled={submitting} onPress={handleSubmit}>
        <Text style={styles.buttonText}>{submitting ? 'Salvando...' : 'Salvar e gerar token'}</Text>
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    padding: 20,
  },
  label: {
    fontSize: 16,
    fontWeight: '600',
    marginBottom: 8,
    marginTop: 16,
    color: '#333',
  },
  input: {
    borderWidth: 1,
    borderColor: '#ddd',
    borderRadius: 8,
    padding: 12,
    fontSize: 16,
    backgroundColor: '#fff',
  },
  button: {
    backgroundColor: '#007AFF',
    borderRadius: 8,
    padding: 16,
    alignItems: 'center',
    marginTop: 24,
  },
  buttonText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
  },
});

