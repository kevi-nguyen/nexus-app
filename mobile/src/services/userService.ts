/**
 * User API service — profile CRUD + preferences management.
 */
import { api } from '../api/network';
import type {
    UserProfile,
    CreateProfileRequest,
    UpdateProfileRequest,
    UpdatePreferencesRequest,
} from '../types/user';

export class UserService {
    /**
     * Fetch the current user's profile.
     */
    static async getProfile(userId: string): Promise<UserProfile> {
        const response = await api.get<UserProfile>('/user/profile', {
            headers: { 'X-User-ID': userId },
        });
        return response.data;
    }

    /**
     * Create a new user profile (first launch bootstrap).
     * Idempotent: returns existing profile if user_id already exists.
     */
    static async createProfile(req: CreateProfileRequest): Promise<UserProfile> {
        const response = await api.post<UserProfile>('/user/profile', req);
        return response.data;
    }

    /**
     * Full profile update.
     */
    static async updateProfile(
        userId: string,
        req: UpdateProfileRequest,
    ): Promise<UserProfile> {
        const response = await api.put<UserProfile>('/user/profile', req, {
            headers: { 'X-User-ID': userId },
        });
        return response.data;
    }

    /**
     * Partial preferences update.
     */
    static async updatePreferences(
        userId: string,
        req: UpdatePreferencesRequest,
    ): Promise<UserProfile> {
        const response = await api.patch<UserProfile>('/user/preferences', req, {
            headers: { 'X-User-ID': userId },
        });
        return response.data;
    }

    /**
     * Soft-delete profile.
     */
    static async deleteProfile(userId: string): Promise<void> {
        await api.delete('/user/profile', {
            headers: { 'X-User-ID': userId },
        });
    }
}
