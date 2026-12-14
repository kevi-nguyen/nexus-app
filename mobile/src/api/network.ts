import axios from 'axios';
import { Platform } from 'react-native';

// In Expo/Simulator, localhost refers to the virtual device.
// We need to use 10.0.2.2 for Android or the host's IP for iOS to reach the Docker backend.
const HOST = Platform.OS === 'android' ? '10.0.2.2' : 'localhost';
const BASE_URL = `http://${HOST}:8000`;

export const api = axios.create({
    baseURL: BASE_URL,
    timeout: 10000, // 10s default for CRUD/read endpoints
});

// Chat endpoint gets a longer timeout (LLM pipeline can take 30-120s)
api.interceptors.request.use((config) => {
    if (config.url?.includes('/chat')) {
        config.timeout = 120000; // 120s for LLM pipeline
    }
    return config;
});

export const endpoints = {
    chat: '/chat',
    graph: '/graph',
    commit: '/commit',
    commitUpdate: '/commit/update',
    commitDelete: '/commit/delete',
    commitProgress: '/commit/progress',
    node: '/node',
    nodes: '/nodes',
    nodesStats: '/nodes/stats',
    nodesToday: '/nodes/today',
    nodesBulkArchive: '/nodes/bulk/archive',
    nodesBulkDelete: '/nodes/bulk/delete',
    nodesBulkUpdate: '/nodes/bulk/update',
    actions: '/actions',
    actionsHistory: '/actions/history',
    actionsUndo: '/actions/undo',
    userProfile: '/user/profile',
    userPreferences: '/user/preferences',
};

