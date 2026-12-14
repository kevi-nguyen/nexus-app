import React, { useState } from 'react';
import {
    View,
    Text,
    StyleSheet,
    TouchableOpacity,
    ActivityIndicator,
    KeyboardAvoidingView,
    Platform,
} from 'react-native';
import { BlurView } from 'expo-blur';
import { X, Link2, Zap, Shield, Rocket, HelpCircle, Repeat } from 'lucide-react-native';
import { COLORS, SPACING } from '../theme';

interface MergeNodesSheetProps {
    sourceId: string | null;
    sourceName: string;
    targetId: string | null;
    targetName: string;
    isAlreadyLinked?: boolean;
    onClose: () => void;
    onSubmit: (relationType: string) => Promise<void>;
    onSwap: () => void;
}

const RELATION_TYPES = [
    { label: 'BLOCKS', icon: Shield, color: COLORS.semantic.danger, description: 'Source prevents target from firing' },
    { label: 'FUELS', icon: Zap, color: COLORS.accent.cyan, description: 'Source powers up the target' },
    { label: 'BOOSTS', icon: Rocket, color: COLORS.category.PULSE, description: 'Source enhances target performance' },
    { label: 'RELATED_TO', icon: HelpCircle, color: COLORS.text.secondary, description: 'General association' },
];

export const MergeNodesSheet: React.FC<MergeNodesSheetProps> = ({
    sourceId,
    sourceName,
    targetId,
    targetName,
    isAlreadyLinked = false,
    onClose,
    onSubmit,
    onSwap,
}) => {
    const [selectedType, setSelectedType] = useState('RELATED_TO');
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);

    if (!sourceId) return null;

    const handleConfirm = async () => {
        if (!targetId) return;
        setLoading(true);
        setError(null);
        try {
            await onSubmit(selectedType);
            onClose();
        } catch (err: any) {
            setError(err.message || 'Operation failed');
            setLoading(false);
        }
    };

    return (
        <View style={styles.overlay} pointerEvents="box-none">
            {targetId ? (
                <TouchableOpacity
                    style={styles.backdrop}
                    activeOpacity={1}
                    onPress={onClose}
                />
            ) : null}

            {!targetId && (
                <View style={styles.hintContainer} pointerEvents="box-none">
                    <View style={styles.hintBubble} pointerEvents="auto">
                        <Link2 color={COLORS.accent.cyan} size={20} />
                        <Text style={styles.hintText}>Select target node</Text>
                        <TouchableOpacity onPress={onClose} style={styles.hintClose}>
                            <X color="#fff" size={16} />
                        </TouchableOpacity>
                    </View>
                </View>
            )}

            <KeyboardAvoidingView
                behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
                style={styles.keyboardView}
                pointerEvents={targetId ? 'auto' : 'none'}
            >
                {targetId && (
                    <BlurView intensity={80} tint="dark" style={styles.container}>
                        {/* Header */}
                        <View style={styles.header}>
                            <View style={styles.titleRow}>
                                <Link2 color={COLORS.accent.cyan} size={24} />
                                <Text style={styles.title}>Establish Link</Text>
                            </View>
                            <TouchableOpacity onPress={onClose} style={styles.closeButton}>
                                <X color={COLORS.text.primary} size={24} />
                            </TouchableOpacity>
                        </View>

                        {/* Nodes Info */}
                        <View style={styles.nodesInfo}>
                            <View style={styles.nodeBox}>
                                <Text style={styles.nodeLabel}>SOURCE</Text>
                                <Text style={styles.nodeName}>{sourceName}</Text>
                            </View>
                            <TouchableOpacity style={styles.swapButton} onPress={onSwap}>
                                <Repeat color={COLORS.accent.cyan} size={20} />
                            </TouchableOpacity>
                            <View style={styles.nodeBox}>
                                <Text style={styles.nodeLabel}>TARGET</Text>
                                <Text style={styles.nodeName}>{targetName}</Text>
                            </View>
                        </View>

                        {/* Relation Types */}
                        <View style={styles.typeSection}>
                            <Text style={styles.sectionTitle}>Relationship Protocol</Text>
                            {RELATION_TYPES.map((type) => {
                                const Icon = type.icon;
                                const isSelected = selectedType === type.label;
                                return (
                                    <TouchableOpacity
                                        key={type.label}
                                        style={[
                                            styles.typeCard,
                                            isSelected && { borderColor: type.color, backgroundColor: 'rgba(255,255,255,0.05)' }
                                        ]}
                                        onPress={() => setSelectedType(type.label)}
                                    >
                                        <View style={[styles.typeIcon, { backgroundColor: `${type.color}20` }]}>
                                            <Icon color={type.color} size={20} />
                                        </View>
                                        <View style={styles.typeInfo}>
                                            <Text style={[styles.typeName, isSelected && { color: type.color }]}>
                                                {type.label}
                                            </Text>
                                            <Text style={styles.typeDescription}>{type.description}</Text>
                                        </View>
                                        {isSelected && (
                                            <View style={[styles.radioOuter, { borderColor: type.color }]}>
                                                <View style={[styles.radioInner, { backgroundColor: type.color }]} />
                                            </View>
                                        )}
                                    </TouchableOpacity>
                                );
                            })}
                        </View>

                        {/* Error or Duplication Warning */}
                        {(error || isAlreadyLinked) && (
                            <View style={styles.errorContainer}>
                                <Text style={styles.errorText}>
                                    {isAlreadyLinked ? 'Connection protocol already exists between these units.' : error}
                                </Text>
                            </View>
                        )}

                        {/* Submit Button */}
                        <TouchableOpacity
                            style={[styles.submitButton, isAlreadyLinked && styles.submitButtonDisabled]}
                            onPress={handleConfirm}
                            disabled={loading || isAlreadyLinked}
                        >
                            {loading ? (
                                <ActivityIndicator color="#fff" />
                            ) : (
                                <Text style={styles.submitText}>
                                    {isAlreadyLinked ? 'LINK ESTABLISHED' : 'INITIALIZE LINK'}
                                </Text>
                            )}
                        </TouchableOpacity>
                    </BlurView>
                )}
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
        zIndex: 2000,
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
    nodesInfo: {
        flexDirection: 'row',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: SPACING.xl,
        backgroundColor: 'rgba(255, 255, 255, 0.02)',
        borderBottomWidth: 1,
        borderBottomColor: 'rgba(255, 255, 255, 0.02)',
    },
    nodeBox: {
        flex: 1,
        alignItems: 'center',
    },
    nodeLabel: {
        fontSize: 11,
        color: COLORS.text.secondary,
        marginBottom: SPACING.xs,
        letterSpacing: 1,
        textTransform: 'uppercase',
        fontWeight: '600',
    },
    nodeName: {
        fontSize: 18,
        fontWeight: '700',
        color: COLORS.text.primary,
        textAlign: 'center',
    },
    connector: {
        paddingHorizontal: SPACING.md,
    },
    swapButton: {
        width: 44,
        height: 44,
        borderRadius: 22,
        backgroundColor: 'rgba(6, 182, 212, 0.1)',
        alignItems: 'center',
        justifyContent: 'center',
        borderWidth: 1,
        borderColor: 'rgba(6, 182, 212, 0.3)',
    },
    typeSection: {
        padding: SPACING.xl,
    },
    sectionTitle: {
        fontSize: 14,
        color: COLORS.text.secondary,
        marginBottom: SPACING.lg,
        fontWeight: '700',
        textTransform: 'uppercase',
        letterSpacing: 0.5,
    },
    typeCard: {
        flexDirection: 'row',
        alignItems: 'center',
        padding: SPACING.lg,
        borderRadius: 16,
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
        marginBottom: SPACING.md,
        backgroundColor: 'rgba(255, 255, 255, 0.02)',
    },
    typeIcon: {
        width: 44,
        height: 44,
        borderRadius: 22,
        alignItems: 'center',
        justifyContent: 'center',
        marginRight: SPACING.lg,
    },
    typeInfo: {
        flex: 1,
    },
    typeName: {
        fontSize: 16,
        fontWeight: '700',
        color: COLORS.text.primary,
        letterSpacing: 0.5,
    },
    typeDescription: {
        fontSize: 13,
        color: COLORS.text.tertiary,
        marginTop: 4,
    },
    radioOuter: {
        width: 24,
        height: 24,
        borderRadius: 12,
        borderWidth: 2,
        alignItems: 'center',
        justifyContent: 'center',
        marginLeft: SPACING.md,
    },
    radioInner: {
        width: 12,
        height: 12,
        borderRadius: 6,
    },
    errorContainer: {
        paddingHorizontal: SPACING.xl,
        paddingBottom: SPACING.md,
    },
    errorText: {
        color: COLORS.semantic.danger,
        fontSize: 14,
        textAlign: 'center',
        fontWeight: '600',
    },
    submitButton: {
        backgroundColor: 'rgba(6, 182, 212, 0.15)',
        borderColor: 'rgba(6, 182, 212, 0.4)',
        borderWidth: 1,
        margin: SPACING.xl,
        marginTop: 0,
        padding: SPACING.lg,
        borderRadius: 16,
        alignItems: 'center',
    },
    submitButtonDisabled: {
        backgroundColor: 'rgba(255, 255, 255, 0.05)',
        borderColor: 'rgba(255, 255, 255, 0.1)',
        opacity: 0.5,
    },
    submitText: {
        color: COLORS.accent.cyan,
        fontSize: 16,
        fontWeight: 'bold',
        letterSpacing: 1,
    },
    hintContainer: {
        flex: 1,
        alignItems: 'center',
        justifyContent: 'flex-start',
        paddingTop: 100,
    },
    hintBubble: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: SPACING.sm,
        backgroundColor: 'rgba(6, 182, 212, 0.2)',
        borderWidth: 1,
        borderColor: COLORS.accent.cyan,
        paddingHorizontal: SPACING.lg,
        paddingVertical: SPACING.md,
        borderRadius: 24,
    },
    hintText: {
        color: COLORS.accent.cyan,
        fontSize: 16,
        fontWeight: 'bold',
        letterSpacing: 0.5,
    },
    hintClose: {
        marginLeft: SPACING.md,
        padding: 6,
        backgroundColor: 'rgba(6, 182, 212, 0.15)',
        borderRadius: 16,
    },
});
