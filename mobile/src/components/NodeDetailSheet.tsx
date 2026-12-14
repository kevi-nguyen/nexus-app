import React, { useState } from 'react';
import {
    View,
    Text,
    StyleSheet,
    ScrollView,
    TouchableOpacity,
    ActivityIndicator,
    Alert,
    TextInput,
    KeyboardAvoidingView,
    Platform,
} from 'react-native';
import { BlurView } from 'expo-blur';
import { X, Calendar, Clock, Target, Pencil, Trash2, Zap, Activity, Check, History, Link2 } from 'lucide-react-native';
import { useNodeDetailQuery } from '../hooks';
import { COLORS, SPACING, calculateDecayedVoltage } from '../theme';
import { ActionHistorySheet } from './ActionHistorySheet';

interface NodeDetailSheetProps {
    nodeId: string | null;
    onClose: () => void;
    onEdit?: () => void;
    onDelete?: (nodeId: string) => Promise<void>;
    onLogProgress?: (nodeId: string, nodeName: string, voltage: number) => void;
    onFireEngine?: (nodeId: string, nodeName: string) => void;
    onStabilize?: (nodeId: string, solution: string) => Promise<void>;
    onLink?: (nodeId: string) => void;
}

const UPDATE_ICONS: Record<string, any> = {
    created: Target,
    progress: Clock,
    updated: Clock,
    completed: Target,
    stabilized: Activity,
};

export const NodeDetailSheet: React.FC<NodeDetailSheetProps> = ({
    nodeId,
    onClose,
    onEdit,
    onDelete,
    onLogProgress,
    onFireEngine,
    onStabilize,
    onLink,
}) => {
    const { data: nodeDetail, isLoading: loading, error, refetch } = useNodeDetailQuery(nodeId);
    const [deleting, setDeleting] = useState(false);
    const [showHistory, setShowHistory] = useState(false);

    // Stabilization State
    const [showStabilizeInput, setShowStabilizeInput] = useState(false);
    const [solution, setSolution] = useState('');
    const [stabilizing, setStabilizing] = useState(false);

    // Live update ticker for voltage
    const [, setTick] = useState(0);
    React.useEffect(() => {
        const interval = setInterval(() => setTick(t => t + 1), 300000);
        return () => clearInterval(interval);
    }, []);

    // Reset state on open
    React.useEffect(() => {
        setShowStabilizeInput(false);
        setSolution('');
        setStabilizing(false);
    }, [nodeId]);

    if (!nodeId) return null;

    const formatDate = (isoString: string) => {
        if (!isoString) return '';
        const date = new Date(isoString);
        return date.toLocaleDateString('en-US', {
            month: 'short',
            day: 'numeric',
            year: 'numeric'
        });
    };

    const formatTimeAgo = (isoString: string) => {
        if (!isoString) return '';
        const date = new Date(isoString);
        const now = new Date();
        const diffMs = now.getTime() - date.getTime();
        const diffMins = Math.floor(diffMs / 60000);
        const diffHours = Math.floor(diffMins / 60);
        const diffDays = Math.floor(diffHours / 24);

        if (diffMins < 1) return 'just now';
        if (diffMins < 60) return `${diffMins}m ago`;
        if (diffHours < 24) return `${diffHours}h ago`;
        if (diffDays < 7) return `${diffDays}d ago`;
        return formatDate(isoString);
    };

    const handleDelete = () => {
        if (!onDelete || !nodeDetail) return;

        Alert.alert(
            'Delete Node',
            `Are you sure you want to delete "${nodeDetail.name}"? This action cannot be undone.`,
            [
                { text: 'Cancel', style: 'cancel' },
                {
                    text: 'Delete',
                    style: 'destructive',
                    onPress: async () => {
                        setDeleting(true);
                        try {
                            await onDelete(nodeId);
                            onClose();
                        } catch (error: any) {
                            Alert.alert('Error', error.message || 'Failed to delete node');
                        } finally {
                            setDeleting(false);
                        }
                    },
                },
            ]
        );
    };

    const handleStabilizeSubmit = async () => {
        if (!onStabilize || !solution.trim()) return;
        setStabilizing(true);
        try {
            await onStabilize(nodeId, solution);
            onClose();
        } catch (error: any) {
            Alert.alert('Stabilization Failed', error.message);
        } finally {
            setStabilizing(false);
        }
    };

    const renderMetadataItem = (key: string, value: any) => {
        if (typeof value === 'object') return null;

        return (
            <View key={key} style={styles.metadataChip}>
                <Text style={styles.metadataKey}>{key}</Text>
                <Text style={styles.metadataValue}>{String(value)}</Text>
            </View>
        );
    };

    const labelNormalized = String(nodeDetail?.label || '').toUpperCase();
    const isDistortion = labelNormalized === 'DISTORTION' || labelNormalized === 'STRUGGLE';
    const isEngine = labelNormalized === 'ENGINE';
    const isAnchor = labelNormalized === 'ANCHOR';
    const isPulse = labelNormalized === 'PULSE';
    const isArchive = labelNormalized === 'ARCHIVE';
    const isReactor = isAnchor || isEngine || labelNormalized === 'HABIT' || labelNormalized === 'GOAL';

    return (
        <KeyboardAvoidingView
            behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
            style={styles.overlay}
        >
            <TouchableOpacity
                style={styles.backdrop}
                activeOpacity={1}
                onPress={onClose}
            />

            <BlurView intensity={80} tint="dark" style={styles.container}>
                {/* Header */}
                <View style={styles.header}>
                    <View style={styles.headerTop}>
                        <View style={styles.headerLeft}>
                            <Text style={styles.title} numberOfLines={2}>
                                {nodeDetail?.name || 'Loading...'}
                            </Text>
                            {nodeDetail?.label && (
                                <View
                                    style={[
                                        styles.labelBadge,
                                        { backgroundColor: COLORS.category[nodeDetail.label] || COLORS.category.default }
                                    ]}
                                >
                                    <Text style={styles.labelText}>{nodeDetail.label}</Text>
                                </View>
                            )}
                        </View>
                        <View style={styles.headerActions}>
                            {/* Log Progress button for ANCHOR nodes */}
                            {onLogProgress && nodeDetail && isAnchor && (
                                <TouchableOpacity
                                    onPress={() => onLogProgress(
                                        nodeId,
                                        nodeDetail.name,
                                        calculateDecayedVoltage(
                                            ((nodeDetail as any).effective_voltage ?? (nodeDetail as any).voltage ?? 0),
                                            nodeDetail.updated_at
                                        )
                                    )}
                                    style={[styles.actionButton, styles.voltageButton]}
                                >
                                    <Zap color={COLORS.accent.cyan} size={20} />
                                </TouchableOpacity>
                            )}
                            {/* Fire Engine button for ENGINE nodes */}
                            {onFireEngine && nodeDetail && isEngine && (
                                <TouchableOpacity
                                    onPress={() => onFireEngine(nodeId, nodeDetail.name)}
                                    style={[styles.actionButton, styles.engineButton]}
                                >
                                    <Zap color={COLORS.category.ENGINE} size={20} />
                                </TouchableOpacity>
                            )}
                            {/* Link button */}
                            {onLink && nodeDetail && (
                                <TouchableOpacity
                                    onPress={() => onLink(nodeId)}
                                    style={[styles.actionButton, styles.linkButton]}
                                >
                                    <Link2 color={COLORS.accent.cyan} size={20} />
                                </TouchableOpacity>
                            )}
                            {/* History button */}
                            {nodeDetail && (
                                <TouchableOpacity
                                    onPress={() => setShowHistory(true)}
                                    style={[styles.actionButton, styles.historyButton]}
                                >
                                    <History color={COLORS.accent.primary} size={20} />
                                </TouchableOpacity>
                            )}
                            {onEdit && nodeDetail && (
                                <TouchableOpacity
                                    onPress={onEdit}
                                    style={styles.actionButton}
                                >
                                    <Pencil color={COLORS.text.primary} size={20} />
                                </TouchableOpacity>
                            )}
                            {onDelete && nodeDetail && (
                                <TouchableOpacity
                                    onPress={handleDelete}
                                    style={[styles.actionButton, styles.deleteButton]}
                                    disabled={deleting}
                                >
                                    {deleting ? (
                                        <ActivityIndicator size="small" color={COLORS.semantic.danger} />
                                    ) : (
                                        <Trash2 color={COLORS.semantic.danger} size={20} />
                                    )}
                                </TouchableOpacity>
                            )}
                            <TouchableOpacity onPress={onClose} style={styles.closeButton}>
                                <X color={COLORS.text.primary} size={24} />
                            </TouchableOpacity>
                        </View>
                    </View>

                    {nodeDetail?.created_at && (
                        <View style={styles.dateRow}>
                            <Calendar color={COLORS.text.secondary} size={14} />
                            <Text style={[styles.dateText, { marginLeft: 6 }]}>
                                Created {formatDate(nodeDetail.created_at)}
                            </Text>
                        </View>
                    )}
                </View>

                {loading ? (
                    <View style={styles.loadingContainer}>
                        <ActivityIndicator size="large" color={COLORS.accent.primary} />
                    </View>
                ) : error ? (
                    <View style={styles.loadingContainer}>
                        <Text style={styles.errorText}>{error.message || 'Failed to load node details'}</Text>
                    </View>
                ) : (
                    <ScrollView
                        style={styles.content}
                        showsVerticalScrollIndicator={false}
                    >
                        {/* DISTORTION STABILIZATION UI */}
                        {isDistortion && onStabilize && (
                            <View style={styles.stabilizeSection}>
                                {!showStabilizeInput ? (
                                    <TouchableOpacity
                                        style={styles.stabilizeButton}
                                        onPress={() => setShowStabilizeInput(true)}
                                    >
                                        <Activity color="#fff" size={20} />
                                        <Text style={styles.stabilizeButtonText}>INITIATE STABILIZATION</Text>
                                    </TouchableOpacity>
                                ) : (
                                    <View style={styles.stabilizeInputContainer}>
                                        <Text style={styles.stabilizeLabel}>INPUT SOLUTION PROTOCOL:</Text>
                                        <TextInput
                                            style={styles.stabilizeInput}
                                            placeholder="How did you resolve this?"
                                            placeholderTextColor={COLORS.text.tertiary}
                                            value={solution}
                                            onChangeText={setSolution}
                                            autoFocus
                                            multiline
                                        />
                                        <View style={styles.stabilizeActions}>
                                            <TouchableOpacity
                                                style={styles.cancelButton}
                                                onPress={() => setShowStabilizeInput(false)}
                                            >
                                                <Text style={styles.cancelButtonText}>CANCEL</Text>
                                            </TouchableOpacity>
                                            <TouchableOpacity
                                                style={[styles.confirmButton, !solution.trim() && styles.disabledButton]}
                                                onPress={handleStabilizeSubmit}
                                                disabled={!solution.trim() || stabilizing}
                                            >
                                                {stabilizing ? (
                                                    <ActivityIndicator size="small" color="#fff" />
                                                ) : (
                                                    <>
                                                        <Check color="#fff" size={16} />
                                                        <Text style={styles.confirmButtonText}>STABILIZE</Text>
                                                    </>
                                                )}
                                            </TouchableOpacity>
                                        </View>
                                    </View>
                                )}
                            </View>
                        )}

                        {/* ─── ANCHOR: Voltage Metric ─── */}
                        {nodeDetail && isAnchor && (() => {
                            const v = calculateDecayedVoltage(
                                ((nodeDetail as any).effective_voltage ?? (nodeDetail as any).voltage ?? 0),
                                nodeDetail.updated_at
                            );
                            const vColor = v <= 0 ? COLORS.voltage.dead : v < 30 ? COLORS.voltage.low : v < 70 ? COLORS.voltage.medium : COLORS.voltage.high;
                            return (
                                <View style={styles.section}>
                                    <Text style={styles.sectionTitle}>SYSTEM VOLTAGE</Text>
                                    <View style={styles.metricRow}>
                                        <Zap color={vColor} size={22} fill={vColor} />
                                        <Text style={[styles.metricValue, { color: vColor }]}>{v.toFixed(1)}%</Text>
                                    </View>
                                    <View style={styles.metricBar}>
                                        <View style={[styles.metricBarFill, { width: `${Math.min(100, v)}%`, backgroundColor: vColor }]} />
                                    </View>
                                    <Text style={styles.metricHint}>Backend-computed effective voltage</Text>
                                </View>
                            );
                        })()}

                        {/* ─── ENGINE: RPM Metric ─── */}
                        {nodeDetail && isEngine && (() => {
                            const r = (nodeDetail as any).rpm || 0;
                            const rColor = r > 80 ? '#22c55e' : r > 40 ? COLORS.category.ENGINE : COLORS.text.secondary;
                            const overdrive = r > 90;
                            return (
                                <View style={styles.section}>
                                    <Text style={styles.sectionTitle}>ENGINE RPM</Text>
                                    <View style={styles.metricRow}>
                                        <Activity color={rColor} size={22} />
                                        <Text style={[styles.metricValue, { color: rColor }]}>{r.toFixed(0)}</Text>
                                        {overdrive && <Text style={styles.overdriveTag}>OVERDRIVE</Text>}
                                    </View>
                                    <View style={styles.metricBar}>
                                        <View style={[styles.metricBarFill, { width: `${Math.min(100, r)}%`, backgroundColor: rColor }]} />
                                    </View>
                                    <Text style={styles.metricHint}>Fire the engine to increase RPM</Text>
                                </View>
                            );
                        })()}

                        {/* ─── PULSE: Charge & Cadence ─── */}
                        {nodeDetail && isPulse && (() => {
                            const c = (nodeDetail as any).charge || 0;
                            const cadence = (nodeDetail as any).metadata?.cadence || (nodeDetail as any).properties?.cadence || 'daily';
                            return (
                                <View style={styles.section}>
                                    <Text style={styles.sectionTitle}>PULSE STATUS</Text>
                                    <View style={styles.metricRow}>
                                        <Activity color={'#a78bfa'} size={22} />
                                        <Text style={[styles.metricValue, { color: '#a78bfa' }]}>{c.toFixed(0)}%</Text>
                                    </View>
                                    <View style={styles.metricBar}>
                                        <View style={[styles.metricBarFill, { width: `${Math.min(100, c)}%`, backgroundColor: '#a78bfa' }]} />
                                    </View>
                                    <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginTop: 8 }}>
                                        <Text style={styles.metricHint}>Cadence: {String(cadence).toUpperCase()}</Text>
                                        <Text style={styles.metricHint}>Auto-fires on schedule</Text>
                                    </View>
                                </View>
                            );
                        })()}

                        {/* ─── DISTORTION: Severity ─── */}
                        {nodeDetail && isDistortion && (() => {
                            const sev = (nodeDetail as any).severity || (nodeDetail as any).properties?.severity || 'medium';
                            return (
                                <View style={styles.section}>
                                    <Text style={styles.sectionTitle}>THREAT LEVEL</Text>
                                    <View style={styles.metricRow}>
                                        <Target color={COLORS.semantic.danger} size={22} />
                                        <Text style={[styles.metricValue, { color: COLORS.semantic.danger }]}>{String(sev).toUpperCase()}</Text>
                                    </View>
                                    <Text style={styles.metricHint}>Blocking connected nodes with performance penalties</Text>
                                </View>
                            );
                        })()}

                        {/* Description */}
                        {nodeDetail?.description && (
                            <View style={styles.section}>
                                <Text style={styles.sectionTitle}>Description</Text>
                                <Text style={styles.descriptionText}>
                                    {nodeDetail.description}
                                </Text>
                            </View>
                        )}

                        {/* Metadata */}
                        {nodeDetail?.metadata && Object.keys(nodeDetail.metadata).length > 0 && (
                            <View style={styles.section}>
                                <Text style={styles.sectionTitle}>Details</Text>
                                <View style={styles.metadataContainer}>
                                    {Object.entries(nodeDetail.metadata).map(([key, value]) =>
                                        renderMetadataItem(key, value)
                                    )}
                                </View>
                            </View>
                        )}

                        {/* Timeline */}
                        {nodeDetail?.updates && nodeDetail.updates.length > 0 && (
                            <View style={styles.section}>
                                <Text style={styles.sectionTitle}>Timeline</Text>
                                <View style={styles.timeline}>
                                    {nodeDetail.updates.map((update, index) => {
                                        const Icon = UPDATE_ICONS[update.type] || Clock;
                                        return (
                                            <View key={index} style={styles.timelineItem}>
                                                <View style={styles.timelineIcon}>
                                                    <Icon color={COLORS.accent.primary} size={16} />
                                                </View>
                                                <View style={styles.timelineContent}>
                                                    <Text style={styles.updateMessage}>
                                                        {update.message}
                                                    </Text>
                                                    <Text style={styles.updateTime}>
                                                        {formatTimeAgo(update.timestamp)}
                                                    </Text>
                                                </View>
                                                {index < nodeDetail.updates.length - 1 && (
                                                    <View style={styles.timelineConnector} />
                                                )}
                                            </View>
                                        );
                                    })}
                                </View>
                            </View>
                        )}
                    </ScrollView>
                )}
            </BlurView>

            {/* Action History overlay */}
            {showHistory && (
                <ActionHistorySheet
                    nodeId={nodeId}
                    nodeName={nodeDetail?.name}
                    onClose={() => setShowHistory(false)}
                    onUndoComplete={() => refetch()}
                />
            )}
        </KeyboardAvoidingView>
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
        backgroundColor: 'rgba(0, 0, 0, 0.65)', // Slightly lighter backdrop to let the graph glow show
    },
    container: {
        position: 'absolute',
        bottom: 0,
        left: 0,
        right: 0,
        maxHeight: '90%',
        borderTopLeftRadius: 32, // Smoother, larger curves
        borderTopRightRadius: 32,
        overflow: 'hidden',
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)', // Thinner, crisper border
        backgroundColor: 'rgba(9, 9, 11, 0.6)', // Base color under the blur
    },
    header: {
        padding: SPACING.xl,
        paddingTop: 32, // More breathing room at top
        paddingBottom: SPACING.lg,
        borderBottomWidth: 1,
        borderBottomColor: 'rgba(255, 255, 255, 0.05)', // Subtle inner separator
    },
    headerTop: {
        flexDirection: 'row',
        justifyContent: 'space-between',
        alignItems: 'flex-start',
        marginBottom: SPACING.md,
    },
    headerLeft: {
        flex: 1,
        marginRight: SPACING.md,
    },
    headerActions: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: SPACING.sm, // Slightly wider gap
    },
    actionButton: {
        padding: 10,
        borderRadius: 12, // Softer buttons
        backgroundColor: 'rgba(255, 255, 255, 0.05)', // Glassy buttons
    },
    deleteButton: {
        backgroundColor: COLORS.semantic.dangerBg,
        borderColor: COLORS.semantic.dangerBorder,
        borderWidth: 1,
    },
    voltageButton: {
        backgroundColor: 'rgba(6, 182, 212, 0.1)',
        borderWidth: 1,
        borderColor: 'rgba(6, 182, 212, 0.3)',
    },
    engineButton: {
        backgroundColor: 'rgba(249, 115, 22, 0.1)',
        borderWidth: 1,
        borderColor: 'rgba(249, 115, 22, 0.3)',
    },
    historyButton: {
        backgroundColor: 'rgba(139, 92, 246, 0.1)',
        borderWidth: 1,
        borderColor: 'rgba(139, 92, 246, 0.3)',
    },
    linkButton: {
        backgroundColor: 'rgba(6, 182, 212, 0.1)',
        borderWidth: 1,
        borderColor: 'rgba(6, 182, 212, 0.3)',
    },
    metricRow: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 12,
        marginBottom: 12,
    },
    metricValue: {
        fontSize: 32, // Larger numbers
        fontWeight: '700',
        fontFamily: 'SpaceMono-Regular',
        letterSpacing: -1, // Tighter tracking for large numbers
    },
    metricBar: {
        height: 8, // Thicker bar
        borderRadius: 4,
        backgroundColor: 'rgba(255,255,255,0.05)',
        overflow: 'hidden',
    },
    metricBarFill: {
        height: '100%',
        borderRadius: 4,
    },
    metricHint: {
        color: COLORS.text.tertiary,
        fontSize: 13,
        marginTop: 8,
    },
    overdriveTag: {
        backgroundColor: 'rgba(34, 197, 94, 0.15)',
        color: '#4ade80', // Brighter green on dark
        fontSize: 11,
        fontWeight: 'bold',
        paddingHorizontal: 10,
        paddingVertical: 4,
        borderRadius: 6,
        overflow: 'hidden',
        letterSpacing: 1.5,
    },
    title: {
        fontSize: 28, // Pushed up slightly
        fontWeight: '800', // Extra bold for headers
        color: COLORS.text.primary,
        marginBottom: SPACING.md,
        letterSpacing: -0.5,
    },
    labelBadge: {
        alignSelf: 'flex-start',
        paddingHorizontal: 12,
        paddingVertical: 6,
        borderRadius: 8, // Less pill-like, more modern rounded
    },
    labelText: {
        fontSize: 12,
        fontWeight: '600',
        color: COLORS.text.primary,
        textTransform: 'uppercase',
    },
    closeButton: {
        padding: SPACING.xs,
    },
    dateRow: {
        flexDirection: 'row',
        alignItems: 'center',
    },
    dateText: {
        fontSize: 13,
        color: COLORS.text.secondary,
    },
    loadingContainer: {
        padding: 40,
        alignItems: 'center',
        justifyContent: 'center',
    },
    errorText: {
        color: COLORS.text.secondary,
        fontSize: 14,
    },
    content: {
        flex: 1,
    },
    section: {
        padding: SPACING.xl,
        borderBottomWidth: 1,
        borderBottomColor: COLORS.border,
    },
    sectionTitle: {
        fontSize: 14,
        fontWeight: '600',
        color: COLORS.text.secondary,
        textTransform: 'uppercase',
        letterSpacing: 0.5,
        marginBottom: SPACING.md,
    },
    descriptionText: {
        fontSize: 16,
        lineHeight: 24,
        color: COLORS.text.primary,
    },
    metadataContainer: {
        flexDirection: 'row',
        flexWrap: 'wrap',
        marginHorizontal: -SPACING.xs,
    },
    metadataChip: {
        backgroundColor: COLORS.accent.muted,
        paddingHorizontal: SPACING.md,
        paddingVertical: SPACING.sm,
        borderRadius: SPACING.sm,
        borderWidth: 1,
        borderColor: COLORS.accent.mutedBorder,
        margin: SPACING.xs,
    },
    metadataKey: {
        fontSize: 11,
        color: COLORS.text.secondary,
        marginBottom: 2,
    },
    metadataValue: {
        fontSize: 14,
        color: COLORS.text.primary,
        fontWeight: '500',
    },
    timeline: {
        position: 'relative',
    },
    timelineItem: {
        flexDirection: 'row',
        position: 'relative',
        marginBottom: SPACING.xl,
    },
    timelineIcon: {
        width: 32,
        height: 32,
        borderRadius: 16,
        backgroundColor: COLORS.accent.muted,
        borderWidth: 2,
        borderColor: COLORS.accent.primary,
        alignItems: 'center',
        justifyContent: 'center',
        marginRight: SPACING.md,
        zIndex: 2,
    },
    timelineContent: {
        flex: 1,
        paddingTop: SPACING.xs,
    },
    updateMessage: {
        fontSize: 15,
        color: COLORS.text.primary,
        marginBottom: SPACING.xs,
        lineHeight: 20,
    },
    updateTime: {
        fontSize: 13,
        color: COLORS.text.tertiary,
    },
    timelineConnector: {
        position: 'absolute',
        left: 15,
        top: 32,
        bottom: -20,
        width: 2,
        backgroundColor: COLORS.accent.mutedBorder,
    },
    stabilizeSection: {
        padding: SPACING.xl,
        backgroundColor: 'rgba(239, 68, 68, 0.1)', // Red tint
        borderBottomWidth: 1,
        borderBottomColor: COLORS.semantic.danger,
    },
    stabilizeButton: {
        flexDirection: 'row',
        alignItems: 'center',
        justifyContent: 'center',
        backgroundColor: COLORS.semantic.danger,
        padding: SPACING.md,
        borderRadius: 8,
        gap: SPACING.sm,
    },
    stabilizeButtonText: {
        color: '#fff',
        fontWeight: 'bold',
        fontSize: 14,
        letterSpacing: 1,
    },
    stabilizeInputContainer: {
        gap: SPACING.md,
    },
    stabilizeLabel: {
        color: COLORS.semantic.danger,
        fontWeight: 'bold',
        fontSize: 12,
        letterSpacing: 0.5,
    },
    stabilizeInput: {
        backgroundColor: COLORS.background.elevated,
        color: COLORS.text.primary,
        padding: SPACING.md,
        borderRadius: 8,
        fontSize: 16,
        borderWidth: 1,
        borderColor: COLORS.semantic.danger,
        minHeight: 80,
    },
    stabilizeActions: {
        flexDirection: 'row',
        gap: SPACING.md,
    },
    cancelButton: {
        flex: 1,
        padding: SPACING.md,
        alignItems: 'center',
        borderRadius: 8,
        borderWidth: 1,
        borderColor: COLORS.border,
    },
    cancelButtonText: {
        color: COLORS.text.secondary,
        fontWeight: '600',
    },
    confirmButton: {
        flex: 2,
        flexDirection: 'row',
        gap: 8,
        padding: SPACING.md,
        alignItems: 'center',
        justifyContent: 'center',
        borderRadius: 8,
        backgroundColor: COLORS.semantic.danger,
    },
    confirmButtonText: {
        color: '#fff',
        fontWeight: 'bold',
    },
    disabledButton: {
        opacity: 0.5,
    },
});
