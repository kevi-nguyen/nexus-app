/**
 * LogProgressSheet - Manual voltage injection UI
 * 
 * Allows users to log progress on reactor nodes (Goal/Habit),
 * boosting their voltage and triggering surge animation.
 */
import React, { useState } from 'react';
import {
    View,
    Text,
    TextInput,
    StyleSheet,
    TouchableOpacity,
    ActivityIndicator,
    KeyboardAvoidingView,
    Platform,
} from 'react-native';
import { BlurView } from 'expo-blur';
import { X, Activity, Send } from 'lucide-react-native';
import { COLORS, SPACING } from '../theme';


interface LogProgressSheetProps {
    nodeId: string | null;
    nodeName: string;
    currentVoltage: number;
    onClose: () => void;

    onSubmit: (message: string) => Promise<void>;
}

export const LogProgressSheet: React.FC<LogProgressSheetProps> = ({
    nodeId,
    nodeName,
    currentVoltage,
    onClose,

    onSubmit,
}) => {
    const [message, setMessage] = useState('');
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);

    if (!nodeId) return null;

    const handleSubmit = async () => {
        if (!message.trim()) {
            setError('Please enter a progress message');
            return;
        }

        setLoading(true);
        setError(null);



        try {
            await onSubmit(message.trim());
            // Sheet is closed by parent/onSubmit success usually, or we can close here
            onClose();
        } catch (err: any) {
            setError(err.message || 'Network error');
            setLoading(false);
        }
    };

    const voltageColor = currentVoltage <= 0
        ? COLORS.voltage.dead
        : currentVoltage < 30
            ? COLORS.voltage.low
            : currentVoltage < 70
                ? COLORS.voltage.medium
                : COLORS.voltage.high;

    return (
        <View style={styles.overlay}>
            <TouchableOpacity
                style={styles.backdrop}
                activeOpacity={1}
                onPress={onClose}
            />

            <KeyboardAvoidingView
                behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
                style={styles.keyboardView}
            >
                <BlurView intensity={80} tint="dark" style={styles.container}>
                    {/* Header */}
                    <View style={styles.header}>
                        <View style={styles.titleRow}>
                            <Activity color={voltageColor} size={24} />
                            <Text style={styles.title}>Signal Injection</Text>
                        </View>
                        <TouchableOpacity onPress={onClose} style={styles.closeButton}>
                            <X color={COLORS.text.primary} size={24} />
                        </TouchableOpacity>
                    </View>

                    {/* Node Info */}
                    <View style={styles.nodeInfo}>
                        <Text style={styles.nodeName}>{nodeName}</Text>
                        <View style={styles.voltageRow}>
                            <Text style={styles.voltageLabel}>Current Voltage:</Text>
                            <Text style={[styles.voltageValue, { color: voltageColor }]}>
                                {currentVoltage.toFixed(1)}%
                            </Text>
                        </View>
                    </View>

                    {/* Input */}
                    <View style={styles.inputContainer}>
                        <Text style={styles.inputLabel}>Enter protocol update...</Text>
                        <TextInput
                            style={styles.input}
                            placeholder="e.g. Engine synchronization complete..."
                            placeholderTextColor={COLORS.text.placeholder}
                            value={message}
                            onChangeText={setMessage}
                            multiline
                            maxLength={280}
                            autoFocus
                        />
                        <Text style={styles.charCount}>{message.length}/280</Text>
                    </View>

                    {/* Error */}
                    {error && (
                        <View style={styles.errorContainer}>
                            <Text style={styles.errorText}>{error}</Text>
                        </View>
                    )}

                    {/* Submit Button */}
                    <TouchableOpacity
                        style={[styles.submitButton, !message.trim() && styles.submitButtonDisabled]}
                        onPress={handleSubmit}
                        disabled={loading || !message.trim()}
                    >
                        {loading ? (
                            <ActivityIndicator color={COLORS.accent.cyan} />
                        ) : (
                            <>
                                <Send color={COLORS.accent.cyan} size={18} />
                                <Text style={styles.submitText}>INJECT SIGNAL (+20V)</Text>
                            </>
                        )}
                    </TouchableOpacity>
                </BlurView>
            </KeyboardAvoidingView>
        </View>
    );
};

const styles = StyleSheet.create({
    overlay: {
        position: 'absolute',
        top: 0,
        left: 0,
        right: 0,
        bottom: 0,
        zIndex: 1000,
    },
    backdrop: {
        ...StyleSheet.absoluteFillObject,
        backgroundColor: 'rgba(0, 0, 0, 0.7)',
    },
    keyboardView: {
        flex: 1,
        justifyContent: 'flex-end',
    },
    container: {
        borderTopLeftRadius: 32,
        borderTopRightRadius: 32,
        overflow: 'hidden',
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
        backgroundColor: 'rgba(9, 9, 11, 0.65)',
    },
    header: {
        flexDirection: 'row',
        justifyContent: 'space-between',
        alignItems: 'center',
        padding: SPACING.xl,
        paddingTop: 32,
        borderBottomWidth: 1,
        borderBottomColor: 'rgba(255, 255, 255, 0.05)',
    },
    titleRow: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: SPACING.md,
    },
    title: {
        fontSize: 24,
        fontWeight: '800',
        color: COLORS.text.primary,
        letterSpacing: -0.5,
    },
    closeButton: {
        padding: SPACING.xs,
        backgroundColor: 'rgba(255, 255, 255, 0.05)',
        borderRadius: 12,
    },
    nodeInfo: {
        padding: SPACING.xl,
        paddingBottom: SPACING.lg,
    },
    nodeName: {
        fontSize: 20,
        fontWeight: '700',
        color: COLORS.text.primary,
        marginBottom: SPACING.sm,
    },
    voltageRow: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: SPACING.md,
    },
    voltageLabel: {
        fontSize: 14,
        color: COLORS.text.secondary,
        textTransform: 'uppercase',
        letterSpacing: 0.5,
    },
    voltageValue: {
        fontSize: 22,
        fontWeight: 'bold',
        fontFamily: 'SpaceMono-Regular',
    },
    inputContainer: {
        padding: SPACING.xl,
        paddingTop: 0,
    },
    inputLabel: {
        fontSize: 13,
        color: COLORS.text.secondary,
        textTransform: 'uppercase',
        letterSpacing: 0.5,
        marginBottom: SPACING.sm,
    },
    input: {
        backgroundColor: 'rgba(255, 255, 255, 0.03)',
        borderRadius: 16,
        padding: SPACING.lg,
        color: COLORS.text.primary,
        fontSize: 16,
        minHeight: 120,
        textAlignVertical: 'top',
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
    },
    charCount: {
        fontSize: 12,
        color: COLORS.text.tertiary,
        textAlign: 'right',
        marginTop: SPACING.sm,
        fontFamily: 'SpaceMono-Regular',
    },
    errorContainer: {
        paddingHorizontal: SPACING.xl,
        paddingBottom: SPACING.md,
    },
    errorText: {
        color: COLORS.semantic.danger,
        fontSize: 14,
        textAlign: 'center',
    },
    submitButton: {
        flexDirection: 'row',
        alignItems: 'center',
        justifyContent: 'center',
        gap: SPACING.sm,
        backgroundColor: 'rgba(6, 182, 212, 0.15)',
        borderColor: 'rgba(6, 182, 212, 0.4)',
        borderWidth: 1,
        margin: SPACING.xl,
        marginTop: 0,
        padding: SPACING.lg,
        borderRadius: 16,
    },
    submitButtonDisabled: {
        opacity: 0.4,
        backgroundColor: 'rgba(255, 255, 255, 0.05)',
        borderColor: 'rgba(255, 255, 255, 0.1)',
    },
    submitText: {
        color: COLORS.accent.cyan,
        fontSize: 16,
        fontWeight: 'bold',
        letterSpacing: 1,
    },
});
