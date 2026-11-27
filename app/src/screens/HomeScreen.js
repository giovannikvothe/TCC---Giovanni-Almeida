import React, { useState, useEffect } from 'react';
import { View, Text, StyleSheet, ScrollView, TouchableOpacity, ActivityIndicator, Alert, AppState } from 'react-native';
import UserForm from '../components/UserForm';
import TokenDisplay from '../components/TokenDisplay';
import { generateToken, getTokenWindowInfo, isTokenCurrent, validateInputs } from '../utils/tokenGenerator';
import { saveUserData, loadUserData, clearUserData } from '../utils/storage';

export default function HomeScreen() {
  const [record, setRecord] = useState(null);
  const [initialLoading, setInitialLoading] = useState(true);
  const [generatingToken, setGeneratingToken] = useState(false);
  const [saving, setSaving] = useState(false);
  const [userData, setUserData] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [loadError, setLoadError] = useState(null);
  const [generationError, setGenerationError] = useState(null);
  const [reload, setReload] = useState(0);
  const [retry, setRetry] = useState(0);
  const [now, setNow] = useState(() => new Date());
  const windowKey = getTokenWindowInfo(now).windowStart.getTime();

  useEffect(() => {
    let cancelled = false;
    setInitialLoading(true);
    setLoadError(null);
    loadUserData().then(data => {
      if (cancelled) return;
      setUserData(data);
      setShowForm(!data);
    }).catch(error => {
      if (!cancelled) setLoadError(error.message || 'Não foi possível abrir os dados salvos.');
    }).finally(() => {
      if (!cancelled) setInitialLoading(false);
    });
    return () => { cancelled = true; };
  }, [reload]);

  useEffect(() => {
    const tick = () => setNow(new Date());
    const interval = setInterval(tick, 1000);
    const subscription = AppState.addEventListener('change', state => {
      if (state === 'active') tick();
    });
    return () => {
      clearInterval(interval);
      subscription.remove();
    };
  }, []);

  useEffect(() => {
    if (!userData || showForm || loadError) return;
    let cancelled = false;
    const generatedAt = new Date();
    setRecord(null);
    setGeneratingToken(true);
    setGenerationError(null);
    generateToken(userData.fullName, userData.birthDate, userData.cpf, generatedAt)
      .then(token => {
        if (cancelled) return;
        const next = { token, ...getTokenWindowInfo(generatedAt) };
        if (isTokenCurrent(next)) setRecord(next);
        else setNow(new Date());
      })
      .catch(() => {
        if (!cancelled) setGenerationError('Não foi possível gerar o token.');
      })
      .finally(() => {
        if (!cancelled) setGeneratingToken(false);
      });
    // Um resultado atrasado nao pode restaurar dados editados nem um token vencido.
    return () => { cancelled = true; };
  }, [userData, showForm, loadError, windowKey, retry]);

  const handleSaveAndGenerate = async data => {
    const validation = validateInputs(data.fullName, data.birthDate, data.cpf);
    if (!validation.isValid) {
      Alert.alert('Confira os dados', validation.errors.join('\n'));
      return;
    }
    setSaving(true);
    try {
      await saveUserData(data);
      setUserData(data);
      setRecord(null);
      setShowForm(false);
      setNow(new Date());
    } catch (error) {
      Alert.alert('Erro ao salvar', error.message || 'Não foi possível salvar os dados.');
    } finally {
      setSaving(false);
    }
  };

  const handleClearData = () => {
    Alert.alert('Remover cadastro', 'Apagar os dados salvos neste dispositivo?', [
      { text: 'Cancelar', style: 'cancel' },
      { text: 'Apagar', style: 'destructive', onPress: async () => {
        setSaving(true);
        try {
          await clearUserData();
          setUserData(null);
          setRecord(null);
          setLoadError(null);
          setGenerationError(null);
          setShowForm(true);
        } catch (error) {
          Alert.alert('Erro ao apagar', error.message || 'Não foi possível remover os dados.');
        } finally {
          setSaving(false);
        }
      } },
    ]);
  };

  const currentRecord = isTokenCurrent(record, now) ? record : null;
  const remainingSeconds = currentRecord ? Math.max(0, Math.ceil((record.expiresAt - now) / 1000)) : 0;

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
      <View style={styles.header}>
        <Text style={styles.title}>Token Wi-Fi</Text>
        <Text style={styles.subtitle}>Protótipo acadêmico</Text>
      </View>
      {initialLoading ? (
        <ActivityIndicator style={styles.loading} size="large" color="#007AFF" />
      ) : loadError ? (
        <View style={styles.section}>
          <Text style={styles.error} accessibilityRole="alert">{loadError}</Text>
          <TouchableOpacity style={styles.button} onPress={() => setReload(value => value + 1)}>
            <Text style={styles.buttonText}>Tentar novamente</Text>
          </TouchableOpacity>
        </View>
      ) : showForm ? (
        <>
          <UserForm initialData={userData} submitting={saving} onDataSubmit={handleSaveAndGenerate} />
          {userData && (
            <TouchableOpacity style={styles.secondaryButton} disabled={saving} onPress={() => setShowForm(false)}>
              <Text style={styles.secondaryText}>Cancelar edição</Text>
            </TouchableOpacity>
          )}
        </>
      ) : (
        <>
          <View style={styles.section}>
            <Text style={styles.label}>Cadastro local</Text>
            <Text style={styles.name}>{userData?.fullName}</Text>
            <TouchableOpacity style={styles.secondaryButton} onPress={() => { setRecord(null); setShowForm(true); }}>
              <Text style={styles.secondaryText}>Editar dados</Text>
            </TouchableOpacity>
          </View>
          {generatingToken && <ActivityIndicator style={styles.loading} size="large" color="#007AFF" />}
          {generationError && (
            <View style={styles.section}>
              <Text style={styles.error} accessibilityRole="alert">{generationError}</Text>
              <TouchableOpacity style={styles.button} onPress={() => setRetry(value => value + 1)}>
                <Text style={styles.buttonText}>Tentar novamente</Text>
              </TouchableOpacity>
            </View>
          )}
          {currentRecord && (
            <TokenDisplay record={currentRecord} remainingSeconds={remainingSeconds} />
          )}
        </>
      )}
      {!initialLoading && (userData || loadError || showForm) && (
        <TouchableOpacity style={styles.secondaryButton} disabled={saving} onPress={handleClearData}>
          <Text style={styles.deleteText}>Remover dados salvos</Text>
        </TouchableOpacity>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#fff' },
  content: { paddingBottom: 24 },
  header: { padding: 20, backgroundColor: '#007AFF' },
  title: { fontSize: 24, fontWeight: 'bold', color: '#fff', textAlign: 'center' },
  subtitle: { fontSize: 14, color: '#fff', textAlign: 'center', marginTop: 8 },
  section: { padding: 20 },
  label: { fontSize: 14, color: '#666', marginBottom: 6 },
  name: { fontSize: 18, fontWeight: '600', color: '#222' },
  loading: { height: 80 },
  error: { color: '#ad2434', fontSize: 16, marginBottom: 16 },
  button: { padding: 16, borderRadius: 8, backgroundColor: '#007AFF', alignItems: 'center' },
  buttonText: { color: '#fff', fontSize: 16, fontWeight: '600' },
  secondaryButton: { padding: 16, minHeight: 48, alignItems: 'center' },
  secondaryText: { fontSize: 16, color: '#0065ce' },
  deleteText: { fontSize: 14, color: '#ad2434' },
});

