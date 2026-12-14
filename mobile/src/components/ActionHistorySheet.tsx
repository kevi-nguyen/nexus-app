/**
 * ActionHistorySheet — Node-level action timeline with undo support.
 *
 * Fetches action history via GraphService.fetchNodeTimeline and renders
 * each action as a timeline entry. Users can undo the most-recent action.
 */
import React, { useEffect, useState, useCallback } from 'react';
import {
    View,
    Text,
    StyleSheet,
    ScrollView,
    TouchableOpacity,
    ActivityIndicator,
    Alert,
    RefreshControl,
} from 'react-native';
import { BlurView } from 'expo-blur';
import {
    X,
    RotateCcw,
    Plus,
    Pencil,
    Trash2,
    Zap,
    Activity,
    Link2,
    Unlink,
    Clock,
    FileText,
    CheckCircle,
    XCircle,
    AlertCircle,
} from 'lucide-react-native';
import { COLORS, SPACING } from '../theme';
import { GraphService } from '../services';

/* ── Types ──────────────────────────────────────────────────────────── */

interface ActionRecord {
    id: string;
    type: string;
    actor: string;
    source: string;
    status: string;
    timestamp: string;
    payload: Record<string, unknown>;
    result?: Record<string, unknown>;
}

interface ActionHistorySheetProps {
    nodeId: string | null;
    nodeName?: string;
    onClose: () => void;
    onUndoComplete?: () => void;
}

/* ── Action metadata helpers ────────────────────────────────────────── */

const ACTION_META: Record<string, { icon: any; color: string; label: string }> = {
    create_node: { icon: Plus, color: '#22c55e', label: 'Created' },
    update_node: { icon: Pencil, color: COLORS.accent.cyan, label: 'Updated' },
    delete_node: { icon: Trash2, color: COLORS.semantic.danger, label: 'Deleted' },
    create_edge: { icon: Link2, color: '#8b5cf6', label: 'Connected' },
    delete_edge: { icon: Unlink, color: '#f59e0b', label: 'Disconnected' },
    fire_engine: { icon: Activity, color: COLORS.category.ENGINE, label: 'Engine Fired' },
    inject_voltage: { icon: Zap, color: COLORS.accent.cyan, label: 'Voltage Injected' },
    stabilize_distortion: { icon: CheckCircle, color: '#22c55e', label: 'Stabilized' },
    log_progress: { icon: FileText, color: COLORS.accent.primary, label: 'Progress Logged' },
    undo_action: { icon: RotateCcw, color: '#f59e0b', label: 'Undone' },
};

const STATUS_COLORS: Record<string, string> = {
    executed: '#22c55e',
    pending: '#f59e0b',
    failed: COLORS.semantic.danger,
    reverted: '#9ca3af',
    validated: '#8b5cf6',
};

/* ── Component ──────────────────────────────────────────────────────── */

export const ActionHistorySheet: React.FC<ActionHistorySheetProps> = ({
    nodeId,
    nodeName,
    onClose,
    onUndoComplete,
}) => {
    const [actions, setActions] = useState<ActionRecord[]>([]);
    const [loading, setLoading] = useState(true);
    const [undoing, setUndoing] = useState<string | null>(null);
    const [refreshing, setRefreshing] = useState(false);

    const loadTimeline = useCallback(async () => {
        if (!nodeId) return;
        try {
            const data = await GraphService.fetchNodeTimeline(nodeId, 50);
            setActions(data);
        } catch (err: any) {
            console.error('Failed to load action timeline:', err);
        } finally {
            setLoading(false);
            setRefreshing(false);
        }
    }, [nodeId]);

    useEffect(() => {
        setLoading(true);
        setActions([]);
        loadTimeline();
    }, [nodeId, loadTimeline]);

    const onRefresh = useCallback(() => {
        setRefreshing(true);
        loadTimeline();
    }, [loadTimeline]);

    const handleUndo = (actionId: string, actionLabel: string) => {
        Alert.alert(
            'Undo Action',
            `Revert "${actionLabel}"? This will attempt to restore the previous state.`,
            [
                { text: 'Cancel', style: 'cancel' },
                {
                    text: 'Undo',
                    style: 'destructive',
                    onPress: async () => {
                        setUndoing(actionId);
                        try {
                            await GraphService.undoAction(actionId);
                            await loadTimeline();
                            onUndoComplete?.();
                        } catch (err: any) {
                            Alert.alert('Undo Failed', err.message || 'Could not revert the action.');
                        } finally {
                            setUndoing(null);
                        }
                    },
                },
            ]
        );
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
        return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
    };

    const renderActionPayloadSummary = (action: ActionRecord) => {
        const p = action.payload || {};
        switch (action.type) {
            case 'inject_voltage':
                return p.message ? String(p.message) : `+${p.voltage_boost || 20} voltage`;
            case 'fire_engine':
                return p.message ? String(p.message) : 'Engine cycle executed';
            case 'update_node': {
                const keys = Object.keys(p).filter(k => k !== 'node_id');
                return keys.length > 0 ? `Changed: ${keys.join(', ')}` : 'Properties updated';
            }
            case 'log_progress':
                return p.message ? String(p.message) : 'Progress logged';
            case 'create_edge':
                return `${p.relation_type || 'RELATED_TO'} → ${p.target || 'target'}`;
            case 'stabilize_distortion':
                return p.solution ? String(p.solution) : 'Distortion resolved';
            default:
                return action.type.replace(/_/g, ' ');
        }
    };

    if (!nodeId) return null;

    return (
        <View style={styles.overlay}>
            <TouchableOpacity style={styles.backdrop} activeOpacity={1} onPress={onClose} />

            <BlurView intensity={80} tint="dark" style={styles.container}>
                {/* Header */}
                <View style={styles.header}>
                    <View style={styles.headerRow}>
                        <View style={{ flex: 1 }}>
                            <Text style={styles.title}>Action History</Text>
                            {nodeName && (
                                <Text style={styles.subtitle} numberOfLines={1}>
                                    {nodeName}
                                </Text>
                            )}
                        </View>
                        <TouchableOpacity onPress={onClose} style={styles.closeButton}>
                            <X color={COLORS.text.primary} size={24} />
                        </TouchableOpacity>
                    </View>
                    <View style={styles.countRow}>
                        <Text style={styles.countText}>
                            {actions.length} action{actions.length !== 1 ? 's' : ''}
                        </Text>
                    </View>
                </View>

                {/* Content */}
                {loading ? (
                    <View style={styles.loadingContainer}>
                        <ActivityIndicator size="large" color={COLORS.accent.primary} />
                        <Text style={styles.loadingText}>Loading timeline…</Text>
                    </View>
                ) : actions.length === 0 ? (
                    <View style={styles.emptyContainer}>
                        <Clock color={COLORS.text.tertiary} size={40} />
                        <Text style={styles.emptyTitle}>No Actions Yet</Text>
                        <Text style={styles.emptyDesc}>
                            Actions performed on this node will appear here.
                        </Text>
                    </View>
                ) : (
                    <ScrollView
                        style={styles.content}
                        showsVerticalScrollIndicator={false}
                        refreshControl={
                            <RefreshControl
                                refreshing={refreshing}
                                onRefresh={onRefresh}
                                tintColor={COLORS.accent.primary}
                            />
                        }
                    >
                        {actions.map((action, index) => {
                            const meta = ACTION_META[action.type] || {
                                icon: Clock,
                                color: COLORS.text.secondary,
                                label: action.type.replace(/_/g, ' '),
                            };
                            const Icon = meta.icon;
                            const statusColor = STATUS_COLORS[action.status] || COLORS.text.secondary;
                            const isUndoable = index === 0 && action.status === 'executed';
                            const isBeingUndone = undoing === action.id;

                            return (
                                <View key={action.id} style={styles.actionItem}>
                                    {/* Timeline connector */}
                                    {index < actions.length - 1 && (
                                        <View style={styles.connector} />
                                    )}

                                    {/* Icon badge */}
                                    <View style={[styles.iconBadge, { borderColor: meta.color }]}>
                                        <Icon color={meta.color} size={16} />
                                    </View>

                                    {/* Content */}
                                    <View style={styles.actionContent}>
                                        <View style={styles.actionHeader}>
                                            <Text style={[styles.actionLabel, { color: meta.color }]}>
                                                {meta.label}
                                            </Text>
                                            <View style={styles.actionMeta}>
                                                <View style={[styles.statusDot, { backgroundColor: statusColor }]} />
                                                <Text style={styles.timeText}>
                                                    {formatTimeAgo(action.timestamp)}
                                                </Text>
                                            </View>
                                        </View>

                                        <Text style={styles.actionSummary} numberOfLines={2}>
                                            {renderActionPayloadSummary(action)}
                                        </Text>

                                        <View style={styles.actionFooter}>
                                            <Text style={styles.sourceTag}>
                                                {action.source.toUpperCase()} · {action.actor}
                                            </Text>
                                            {isUndoable && (
                                                <TouchableOpacity
                                                    style={styles.undoButton}
                                                    onPress={() => handleUndo(action.id, meta.label)}
                                                    disabled={isBeingUndone}
                                                >
                                                    {isBeingUndone ? (
                                                        <ActivityIndicator size="small" color="#f59e0b" />
                                                    ) : (
                                                        <>
                                                            <RotateCcw color="#f59e0b" size={14} />
                                                            <Text style={styles.undoText}>UNDO</Text>
                                                        </>
                                                    )}
                                                </TouchableOpacity>
                                            )}
                                        </View>
                                    </View>
                                </View>
                            );
                        })}
                        <View style={{ height: 40 }} />
                    </ScrollView>
                )}
            </BlurView>
        </View>
    );
};

/* ── Styles ─────────────────────────────────────────────────────────── */

const styles = StyleSheet.create({
    overlay: {
        position: 'absolute',
        top: 0, left: 0, right: 0, bottom: 0,
        zIndex: 1001,
    },
    backdrop: {
        ...StyleSheet.absoluteFillObject,
        backgroundColor: 'rgba(0,0,0,0.7)',
    },
    container: {
        position: 'absolute',
        bottom: 0, left: 0, right: 0,
        maxHeight: '85%',
        borderTopLeftRadius: 32,
        borderTopRightRadius: 32,
        overflow: 'hidden',
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
        backgroundColor: 'rgba(9, 9, 11, 0.80)',
    },
    header: {
        padding: SPACING.xl,
        paddingBottom: SPACING.md,
        paddingTop: 32,
        borderBottomWidth: 1,
        borderBottomColor: 'rgba(255, 255, 255, 0.05)',
    },
    headerRow: {
        flexDirection: 'row',
        alignItems: 'flex-start',
        justifyContent: 'space-between',
    },
    title: {
        fontSize: 24,
        fontWeight: '800',
        color: COLORS.text.primary,
        letterSpacing: -0.5,
    },
    subtitle: {
        fontSize: 14,
        color: COLORS.text.secondary,
        marginTop: 4,
        fontWeight: '600',
    },
    closeButton: {
        padding: SPACING.xs,
        backgroundColor: 'rgba(255, 255, 255, 0.05)',
        borderRadius: 12,
    },
    countRow: {
        marginTop: SPACING.sm,
    },
    countText: {
        fontSize: 13,
        color: COLORS.text.tertiary,
        fontVariant: ['tabular-nums'],
    },
    loadingContainer: {
        padding: 60,
        alignItems: 'center',
        gap: SPACING.md,
    },
    loadingText: {
        color: COLORS.text.secondary,
        fontSize: 14,
    },
    emptyContainer: {
        padding: 60,
        alignItems: 'center',
        gap: SPACING.md,
    },
    emptyTitle: {
        fontSize: 18,
        fontWeight: '700',
        color: COLORS.text.secondary,
    },
    emptyDesc: {
        fontSize: 14,
        color: COLORS.text.tertiary,
        textAlign: 'center',
        maxWidth: 260,
    },
    content: {
        flex: 1,
        paddingHorizontal: SPACING.lg,
        paddingTop: SPACING.xl,
    },

    /* Timeline item */
    actionItem: {
        flexDirection: 'row',
        position: 'relative',
        marginBottom: SPACING.xl,
    },
    connector: {
        position: 'absolute',
        left: 17,
        top: 36,
        bottom: -24,
        width: 2,
        backgroundColor: 'rgba(255, 255, 255, 0.05)',
    },
    iconBadge: {
        width: 36,
        height: 36,
        borderRadius: 18,
        backgroundColor: 'rgba(9, 9, 11, 0.9)',
        borderWidth: 2,
        alignItems: 'center',
        justifyContent: 'center',
        marginRight: SPACING.md,
        zIndex: 2,
    },
    actionContent: {
        flex: 1,
        backgroundColor: 'rgba(255, 255, 255, 0.03)',
        borderRadius: 16,
        padding: SPACING.lg,
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
    },
    actionHeader: {
        flexDirection: 'row',
        justifyContent: 'space-between',
        alignItems: 'center',
        marginBottom: 8,
    },
    actionLabel: {
        fontSize: 13,
        fontWeight: '800',
        textTransform: 'uppercase',
        letterSpacing: 1,
    },
    actionMeta: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 8,
    },
    statusDot: {
        width: 6,
        height: 6,
        borderRadius: 3,
        shadowColor: '#fff',
        shadowOffset: { width: 0, height: 0 },
        shadowOpacity: 0.5,
        shadowRadius: 4,
    },
    timeText: {
        fontSize: 12,
        color: COLORS.text.tertiary,
        fontFamily: 'SpaceMono-Regular',
    },
    actionSummary: {
        fontSize: 15,
        color: COLORS.text.primary,
        lineHeight: 22,
    },
    actionFooter: {
        flexDirection: 'row',
        justifyContent: 'space-between',
        alignItems: 'center',
        marginTop: SPACING.md,
    },
    sourceTag: {
        fontSize: 11,
        color: COLORS.text.tertiary,
        textTransform: 'uppercase',
        letterSpacing: 1,
        fontWeight: '600',
    },
    undoButton: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 6,
        paddingVertical: 6,
        paddingHorizontal: 12,
        borderRadius: 8,
        backgroundColor: 'rgba(245, 158, 11, 0.15)',
        borderWidth: 1,
        borderColor: 'rgba(245, 158, 11, 0.4)',
    },
    undoText: {
        fontSize: 12,
        fontWeight: '800',
        color: '#f59e0b',
        letterSpacing: 0.5,
    },
});
