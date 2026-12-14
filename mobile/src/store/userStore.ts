/**
 * User Profile Store — Zustand with manual AsyncStorage persistence.
 *
 * Handles device UUID generation, profile bootstrap, offline caching,
 * and optimistic preference updates.
 *
 * NOTE: Uses expo-crypto for UUID generation (part of Expo SDK 54+)
 * and a small AsyncStorage shim via React Native's built-in storage.
 */
import { create } from 'zustand';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { UserService } from '../services/userService';
import type { UserProfile, UserPreferences, UpdatePreferencesRequest } from '../types/user';

const STORAGE_KEY = '@nexus_user_profile';
const USER_ID_KEY = '@nexus_device_user_id';

// ─── Generate a v4-like UUID without extra deps ─────────────────────────────
function generateUUID(): string {
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
        const r = (Math.random() * 16) | 0;
        const v = c === 'x' ? r : (r & 0x3) | 0x8;
        return v.toString(16);
    });
}

// ─── Store Interface ────────────────────────────────────────────────────────

interface UserState {
    /** Current user profile (null until bootstrapped). */
    profile: UserProfile | null;
    /** Device UUID (persisted). */
    userId: string | null;
    /** Whether the store has finished loading from storage. */
    hydrated: boolean;
    /** Whether a network operation is in progress. */
    loading: boolean;

    // Actions
    bootstrap: () => Promise<void>;
    loadFromStorage: () => Promise<void>;
    updateProfile: (updates: Partial<UserProfile>) => Promise<void>;
    updatePreferences: (prefs: UpdatePreferencesRequest) => Promise<void>;
    resetProfile: () => Promise<void>;
}

export const useUserStore = create<UserState>((set, get) => ({
    profile: null,
    userId: null,
    hydrated: false,
    loading: false,

    /**
     * Load cached profile and userId from AsyncStorage.
     */
    loadFromStorage: async () => {
        try {
            const [storedProfile, storedId] = await Promise.all([
                AsyncStorage.getItem(STORAGE_KEY),
                AsyncStorage.getItem(USER_ID_KEY),
            ]);
            set({
                profile: storedProfile ? JSON.parse(storedProfile) : null,
                userId: storedId,
                hydrated: true,
            });
        } catch {
            set({ hydrated: true });
        }
    },

    /**
     * Full bootstrap: ensure a device UUID exists and a profile is
     * registered on the backend.  Safe to call repeatedly.
     */
    bootstrap: async () => {
        const state = get();
        if (state.loading) return;

        set({ loading: true });
        try {
            // 1. Ensure we have a device UUID
            let userId = state.userId;
            if (!userId) {
                const stored = await AsyncStorage.getItem(USER_ID_KEY);
                if (stored) {
                    userId = stored;
                } else {
                    userId = generateUUID();
                    await AsyncStorage.setItem(USER_ID_KEY, userId);
                }
                set({ userId });
            }

            // 2. Register / fetch profile from backend
            const profile = await UserService.createProfile({ user_id: userId! });

            // 3. Persist locally
            await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(profile));
            set({ profile, loading: false });
        } catch {
            // Offline — use cached profile if available
            set({ loading: false });
        }
    },

    /**
     * Optimistic profile update: update local state immediately,
     * then sync to backend.
     */
    updateProfile: async (updates) => {
        const { profile, userId } = get();
        if (!profile || !userId) return;

        // Build a clean update request (strip nulls → undefined)
        const cleanUpdates: Record<string, string | undefined> = {};
        for (const [key, val] of Object.entries(updates)) {
            if (val !== undefined) {
                cleanUpdates[key] = val === null ? undefined : String(val);
            }
        }

        // Optimistic update
        const optimistic = { ...profile, ...updates };
        set({ profile: optimistic });
        await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(optimistic));

        try {
            const synced = await UserService.updateProfile(userId, cleanUpdates);
            set({ profile: synced });
            await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(synced));
        } catch {
            // Server update failed — local state already has optimistic data
            // On next bootstrap the server version will reconcile
        }
    },

    /**
     * Optimistic preference update with server sync.
     */
    updatePreferences: async (prefs) => {
        const { profile, userId } = get();
        if (!profile || !userId) return;

        // Optimistic merge
        const optimistic: UserProfile = {
            ...profile,
            preferences: { ...profile.preferences, ...prefs } as UserPreferences,
        };
        set({ profile: optimistic });
        await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(optimistic));

        try {
            const synced = await UserService.updatePreferences(userId, prefs);
            set({ profile: synced });
            await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(synced));
        } catch {
            // Keep optimistic data
        }
    },

    /**
     * Reset profile to defaults (re-bootstrap).
     */
    resetProfile: async () => {
        const { userId } = get();
        if (userId) {
            try {
                await UserService.deleteProfile(userId);
            } catch {
                // Continue even if server delete fails
            }
        }

        // Clear local state and re-generate
        await AsyncStorage.multiRemove([STORAGE_KEY, USER_ID_KEY]);
        set({ profile: null, userId: null, hydrated: false });

        // Re-bootstrap with new UUID
        const newId = generateUUID();
        await AsyncStorage.setItem(USER_ID_KEY, newId);
        set({ userId: newId });

        try {
            const profile = await UserService.createProfile({ user_id: newId });
            await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(profile));
            set({ profile, hydrated: true });
        } catch {
            set({ hydrated: true });
        }
    },
}));
