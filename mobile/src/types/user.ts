/**
 * User Profile TypeScript types.
 *
 * Mirrors the backend Pydantic models for API type safety.
 */

export type AIVerbosity = 'low' | 'medium' | 'high';
export type ProposalStyle = 'auto' | 'suggest' | 'ask-heavy';
export type DefaultView = 'orbit' | 'list';
export type PrivacyMode = 'local' | 'cloud' | 'hybrid';
export type ThemeMode = 'light' | 'dark' | 'system';

export interface NotificationSettings {
    enabled: boolean;
    pulse_reminders: boolean;
    engine_decay_alerts: boolean;
    proposal_notifications: boolean;
}

export interface UserPreferences {
    ai_verbosity: AIVerbosity;
    proposal_style: ProposalStyle;
    default_view: DefaultView;
    privacy_mode: PrivacyMode;
    notification_settings: NotificationSettings;
    theme: ThemeMode;
}

export interface UserProfile {
    user_id: string;
    username: string;
    display_name?: string | null;
    avatar_url?: string | null;
    timezone?: string | null;
    locale?: string | null;
    bio?: string | null;
    preferences: UserPreferences;
    created_at: string;
    last_active_at: string;
}

export interface CreateProfileRequest {
    user_id: string;
    username?: string;
    display_name?: string;
    timezone?: string;
    locale?: string;
    bio?: string;
}

export interface UpdateProfileRequest {
    username?: string;
    display_name?: string;
    avatar_url?: string;
    timezone?: string;
    locale?: string;
    bio?: string;
}

export interface UpdatePreferencesRequest {
    ai_verbosity?: AIVerbosity;
    proposal_style?: ProposalStyle;
    default_view?: DefaultView;
    privacy_mode?: PrivacyMode;
    notification_settings?: NotificationSettings;
    theme?: ThemeMode;
}
