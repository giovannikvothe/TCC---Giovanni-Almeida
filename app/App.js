import React from 'react';
import { StatusBar } from 'expo-status-bar';
import { StyleSheet } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import HomeScreen from './src/screens/HomeScreen';

/**
 * Componente raiz da aplicação
 * 
 * Este é o ponto de entrada do aplicativo.
 * 
 * Impacto:
 * - Define a estrutura básica da aplicação
 * - Configura a área segura (SafeAreaView) para evitar sobreposição
 * - Renderiza a tela principal (HomeScreen)
 * 
 * Qualquer mudança aqui afeta toda a aplicação.
 */
export default function App() {
  return (
    <SafeAreaProvider>
      <SafeAreaView style={styles.container}>
        <StatusBar style="dark" />
        <HomeScreen />
      </SafeAreaView>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#fff',
  },
});

