/**
 * ProfileScreen — User profile & preferences management.
 *
 * Features: edit display name/bio, toggle AI preferences, view stats, reset.
 * Uses the existing COLORS theme and component patterns.
 */
import { useState, useCallback, useEffect } from 'react';
import {
    View,
    Text,
    TextInput,
    ScrollView,
    TouchableOpacity,
    StyleSheet,
    Alert,
    ActivityIndicator,
} from 'react-native';
import { User, Settings, Palette, Shield, RotateCcw, ChevronRight } from 'lucide-react-native';
import { COLORS } from '../theme';
import { useUserStore } from '../store/userStore';
import type {
    AIVerbosity,
    ProposalStyle,
    DefaultView,
    PrivacyMode,
    ThemeMode,
} from '../types/user';

// ── Reusable Section Components ─────────────────────────────────────────────

function SectionHeader({ icon: Icon, title }: { icon: typeof User; title: string }) {
    return (
        <View style={styles.sectionHeader}>
            <Icon size={18} color={COLORS.accent.cyan} />
            <Text style={styles.sectionTitle}>{title}</Text>
        </View>
    );
}

function OptionRow({
    label,
    value,
    options,
    onSelect,
}: {
    label: string;
    value: string;
    options: { key: string; label: string }[];
    onSelect: (key: string) => void;
}) {
    return (
        <View style={styles.optionRow}>
            <Text style={styles.optionLabel}>{label}</Text>
            <View style={styles.optionChips}>
                {options.map((opt) => (
                    <TouchableOpacity
                        key={opt.key}
                        style={[
                            styles.chip,
                            value === opt.key && styles.chipActive,
                        ]}
                        onPress={() => onSelect(opt.key)}
                        activeOpacity={0.7}
                    >
                        <Text
                            style={[
                                styles.chipText,
                                value === opt.key && styles.chipTextActive,
                            ]}
                        >
                            {opt.label}
                        </Text>
                    </TouchableOpacity>
                ))}
            </View>
        </View>
    );
}

// ── Profile Screen ──────────────────────────────────────────────────────────

export function ProfileScreen() {
    const { profile, loading, updateProfile, updatePreferences, resetProfile, bootstrap } =
        useUserStore();

    const [displayName, setDisplayName] = useState(profile?.display_name ?? '');
    const [bio, setBio] = useState(profile?.bio ?? '');
    const [editingName, setEditingName] = useState(false);
    const [editingBio, setEditingBio] = useState(false);

    // Sync local state when profile changes
    useEffect(() => {
        if (profile) {
            setDisplayName(profile.display_name ?? '');
            setBio(profile.bio ?? '');
        }
    }, [profile]);

    const handleSaveName = useCallback(async () => {
        setEditingName(false);
        await updateProfile({ display_name: displayName || undefined } as any);
    }, [displayName, updateProfile]);

    const handleSaveBio = useCallback(async () => {
        setEditingBio(false);
        await updateProfile({ bio: bio || undefined } as any);
    }, [bio, updateProfile]);

    const handleReset = useCallback(() => {
        Alert.alert(
            'Reset Profile',
            'This will delete your profile and create a fresh one. All preferences will be reset to defaults.',
            [
                { text: 'Cancel', style: 'cancel' },
                {
                    text: 'Reset',
                    style: 'destructive',
                    onPress: async () => {
                        await resetProfile();
                    },
                },
            ],
        );
    }, [resetProfile]);

    if (!profile) {
        return (
            <View style={styles.loadingContainer}>
                <ActivityIndicator size="large" color={COLORS.accent.cyan} />
                <Text style={styles.loadingText}>Loading profile...</Text>
                <TouchableOpacity style={styles.retryButton} onPress={bootstrap}>
                    <Text style={styles.retryText}>Retry</Text>
                </TouchableOpacity>
            </View>
        );
    }

    const prefs = profile.preferences;

    return (
        <ScrollView
            style={styles.container}
            contentContainerStyle={styles.content}
            showsVerticalScrollIndicator={false}
        >
            {/* ── Header ──────────────────────────── */}
            <View style={styles.header}>
                <View style={styles.avatarCircle}>
                    <User size={32} color={COLORS.accent.cyan} />
                </View>
                <View style={styles.headerInfo}>
                    {editingName ? (
                        <TextInput
                            style={styles.nameInput}
                            value={displayName}
                            onChangeText={setDisplayName}
                            onBlur={handleSaveName}
                            onSubmitEditing={handleSaveName}
                            autoFocus
                            placeholder="Display name"
                            placeholderTextColor={COLORS.text.placeholder}
                        />
                    ) : (
                        <TouchableOpacity onPress={() => setEditingName(true)}>
                            <Text style={styles.displayName}>
                                {profile.display_name || profile.username}
                            </Text>
                        </TouchableOpacity>
                    )}
                    <Text style={styles.username}>@{profile.username}</Text>
                </View>
            </View>

            {/* ── Bio ─────────────────────────────── */}
            <View style={styles.section}>
                <SectionHeader icon={User} title="Bio" />
                {editingBio ? (
                    <TextInput
                        style={[styles.textInput, styles.bioInput]}
                        value={bio}
                        onChangeText={setBio}
                        onBlur={handleSaveBio}
                        multiline
                        placeholder="Tell Nexus about yourself..."
                        placeholderTextColor={COLORS.text.placeholder}
                    />
                ) : (
                    <TouchableOpacity onPress={() => setEditingBio(true)}>
                        <Text style={styles.bioText}>
                            {profile.bio || 'Tap to add a bio...'}
                        </Text>
                    </TouchableOpacity>
                )}
            </View>

            {/* ── AI Preferences ───────────────────── */}
            <View style={styles.section}>
                <SectionHeader icon={Settings} title="AI Behavior" />
                <OptionRow
                    label="Verbosity"
                    value={prefs.ai_verbosity}
                    options={[
                        { key: 'low', label: 'Concise' },
                        { key: 'medium', label: 'Balanced' },
                        { key: 'high', label: 'Detailed' },
                    ]}
                    onSelect={(v) =>
                        updatePreferences({ ai_verbosity: v as AIVerbosity })
                    }
                />
                <OptionRow
                    label="Proposals"
                    value={prefs.proposal_style}
                    options={[
                        { key: 'auto', label: 'Auto' },
                        { key: 'suggest', label: 'Suggest' },
                        { key: 'ask-heavy', label: 'Ask' },
                    ]}
                    onSelect={(v) =>
                        updatePreferences({ proposal_style: v as ProposalStyle })
                    }
                />
            </View>

            {/* ── Display Preferences ──────────────── */}
            <View style={styles.section}>
                <SectionHeader icon={Palette} title="Display" />
                <OptionRow
                    label="Default View"
                    value={prefs.default_view}
                    options={[
                        { key: 'orbit', label: 'Orbit' },
                        { key: 'list', label: 'List' },
                    ]}
                    onSelect={(v) =>
                        updatePreferences({ default_view: v as DefaultView })
                    }
                />
                <OptionRow
                    label="Theme"
                    value={prefs.theme}
                    options={[
                        { key: 'dark', label: 'Dark' },
                        { key: 'light', label: 'Light' },
                        { key: 'system', label: 'System' },
                    ]}
                    onSelect={(v) =>
                        updatePreferences({ theme: v as ThemeMode })
                    }
                />
            </View>

            {/* ── Privacy ──────────────────────────── */}
            <View style={styles.section}>
                <SectionHeader icon={Shield} title="Privacy" />
                <OptionRow
                    label="Data Mode"
                    value={prefs.privacy_mode}
                    options={[
                        { key: 'local', label: 'Local' },
                        { key: 'hybrid', label: 'Hybrid' },
                        { key: 'cloud', label: 'Cloud' },
                    ]}
                    onSelect={(v) =>
                        updatePreferences({ privacy_mode: v as PrivacyMode })
                    }
                />
            </View>

            {/* ── Stats ────────────────────────────── */}
            <View style={styles.section}>
                <View style={styles.statsRow}>
                    <View style={styles.statCard}>
                        <Text style={styles.statValue}>
                            {new Date(profile.created_at).toLocaleDateString()}
                        </Text>
                        <Text style={styles.statLabel}>Joined</Text>
                    </View>
                    <View style={styles.statCard}>
                        <Text style={styles.statValue}>
                            {new Date(profile.last_active_at).toLocaleDateString()}
                        </Text>
                        <Text style={styles.statLabel}>Last Active</Text>
                    </View>
                </View>
            </View>

            {/* ── Reset ────────────────────────────── */}
            <TouchableOpacity
                style={styles.resetButton}
                onPress={handleReset}
                activeOpacity={0.7}
            >
                <RotateCcw size={16} color={COLORS.semantic.danger} />
                <Text style={styles.resetText}>Reset Profile</Text>
            </TouchableOpacity>

            <View style={{ height: 40 }} />
        </ScrollView>
    );
}

// ── Styles ──────────────────────────────────────────────────────────────────

const styles = StyleSheet.create({
    container: {
        flex: 1,
        backgroundColor: COLORS.background.primary,
    },
    content: {
        paddingHorizontal: 20,
        paddingTop: 60,
        paddingBottom: 40,
    },
    loadingContainer: {
        flex: 1,
        backgroundColor: COLORS.background.primary,
        alignItems: 'center',
        justifyContent: 'center',
        gap: 16,
    },
    loadingText: {
        color: COLORS.text.secondary,
        fontSize: 14,
    },
    retryButton: {
        paddingHorizontal: 20,
        paddingVertical: 8,
        borderRadius: 8,
        borderWidth: 1,
        borderColor: COLORS.accent.cyan,
    },
    retryText: {
        color: COLORS.accent.cyan,
        fontSize: 14,
        fontWeight: '600',
    },

    // Header
    header: {
        flexDirection: 'row',
        alignItems: 'center',
        marginBottom: 28,
    },
    avatarCircle: {
        width: 64,
        height: 64,
        borderRadius: 32,
        backgroundColor: 'rgba(0, 210, 255, 0.12)',
        borderWidth: 2,
        borderColor: 'rgba(0, 210, 255, 0.3)',
        alignItems: 'center',
        justifyContent: 'center',
    },
    headerInfo: {
        marginLeft: 16,
        flex: 1,
    },
    displayName: {
        color: COLORS.text.primary,
        fontSize: 24,
        fontWeight: '800',
        letterSpacing: -0.5,
    },
    username: {
        color: COLORS.text.tertiary,
        fontSize: 14,
        marginTop: 2,
        fontFamily: 'SpaceMono-Regular',
    },
    nameInput: {
        color: COLORS.text.primary,
        fontSize: 24,
        fontWeight: '800',
        letterSpacing: -0.5,
        borderBottomWidth: 1,
        borderBottomColor: COLORS.accent.cyan,
        paddingVertical: 2,
    },

    // Sections
    section: {
        marginBottom: 24,
        backgroundColor: 'rgba(255, 255, 255, 0.03)',
        borderRadius: 24,
        padding: 20,
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
    },
    sectionHeader: {
        flexDirection: 'row',
        alignItems: 'center',
        marginBottom: 16,
        gap: 8,
    },
    sectionTitle: {
        color: COLORS.text.primary,
        fontSize: 18,
        fontWeight: '800',
        letterSpacing: -0.5,
    },

    // Bio
    bioText: {
        color: COLORS.text.secondary,
        fontSize: 15,
        lineHeight: 22,
    },
    textInput: {
        color: COLORS.text.primary,
        fontSize: 15,
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
        backgroundColor: 'rgba(255, 255, 255, 0.03)',
        borderRadius: 12,
        padding: 12,
    },
    bioInput: {
        minHeight: 80,
        textAlignVertical: 'top',
    },

    // Option rows
    optionRow: {
        marginBottom: 14,
    },
    optionLabel: {
        color: COLORS.text.secondary,
        fontSize: 13,
        fontWeight: '700',
        marginBottom: 10,
        letterSpacing: 0.5,
        textTransform: 'uppercase',
    },
    optionChips: {
        flexDirection: 'row',
        gap: 8,
        flexWrap: 'wrap',
    },
    chip: {
        paddingHorizontal: 16,
        paddingVertical: 8,
        borderRadius: 20,
        backgroundColor: 'rgba(255, 255, 255, 0.03)',
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
    },
    chipActive: {
        backgroundColor: 'rgba(0, 210, 255, 0.15)',
        borderColor: COLORS.accent.cyan,
    },
    chipText: {
        color: COLORS.text.tertiary,
        fontSize: 13,
        fontWeight: '500',
    },
    chipTextActive: {
        color: COLORS.accent.cyan,
        fontWeight: '600',
    },

    // Stats
    statsRow: {
        flexDirection: 'row',
        gap: 12,
    },
    statCard: {
        flex: 1,
        backgroundColor: 'rgba(255, 255, 255, 0.03)',
        borderRadius: 16,
        padding: 16,
        alignItems: 'center',
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.05)',
    },
    statValue: {
        color: COLORS.text.primary,
        fontSize: 15,
        fontWeight: '800',
        fontFamily: 'SpaceMono-Regular',
        letterSpacing: 0.5,
    },
    statLabel: {
        color: COLORS.text.dim,
        fontSize: 11,
        marginTop: 6,
        fontWeight: '700',
        textTransform: 'uppercase',
        letterSpacing: 1,
    },

    // Reset
    resetButton: {
        flexDirection: 'row',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 8,
        paddingVertical: 14,
        borderRadius: 12,
        borderWidth: 1,
        borderColor: COLORS.semantic.dangerBorder,
        backgroundColor: COLORS.semantic.dangerBg,
    },
    resetText: {
        color: COLORS.semantic.danger,
        fontSize: 14,
        fontWeight: '600',
    },
});
