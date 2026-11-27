import AsyncStorage from '@react-native-async-storage/async-storage';
import * as SecureStore from 'expo-secure-store';
import { createProfileStorage } from './profileStorage.js';

const storage = createProfileStorage(SecureStore, AsyncStorage);
export const saveUserData = storage.save;
export const loadUserData = storage.load;
export const clearUserData = storage.clear;

