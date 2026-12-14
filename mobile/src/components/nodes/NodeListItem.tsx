import React, { useCallback } from 'react';
import { View, Text, StyleSheet, TouchableOpacity, Alert } from 'react-native';
import {
    Anchor,
    Cog,
    Radio,
    AlertTriangle,
    Hash,
    Archive,
    Zap,
    Link2,
    ChevronRight,
} from 'lucide-react-native';
import { COLORS } from '../../theme';
import type { NodeSummary } from '../../types';
import { GraphService } from '../../services';

const TYPE_ICONS: Record<string, { icon: typeof Anchor; color: string }> = {
    ANCHOR: { icon: Anchor, color: COLORS.category.ANCHOR },
    ENGINE: { icon: Cog, color: COLORS.category.ENGINE },
    PULSE: { icon: Radio, color: COLORS.category.PULSE },
    DISTORTION: { icon: AlertTriangle, color: COLORS.category.DISTORTION },
    ARCHIVE: { icon: Archive, color: COLORS.category.ARCHIVE },
};

function getTypeIcon(type: string) {
    return TYPE_ICONS[type.toUpperCase()] ?? { icon: Hash, color: COLORS.category.default };
}

function formatTimeAgo(dateStr?: string): string {
    if (!dateStr) return '—';
    const date = new Date(dateStr.endsWith('Z') || dateStr.includes('+') ? dateStr : dateStr + 'Z');
    const now = Date.now();
    const diffMs = now - date.getTime();
    const diffMin = Math.floor(diffMs / 60000);
    if (diffMin < 1) return 'just now';
    if (diffMin < 60) return `${diffMin}m ago`;
    const diffHr = Math.floor(diffMin / 60);
    if (diffHr < 24) return `${diffHr}h ago`;
    const diffDay = Math.floor(diffHr / 24);
    if (diffDay < 7) return `${diffDay}d ago`;
    return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}

interface Props {
    item: NodeSummary;
    onPress: (item: NodeSummary) => void;
    onFireSuccess?: () => void;
    isSelected?: boolean;
    onLongPress?: (item: NodeSummary) => void;
    selectionMode?: boolean;
    onSelect?: (item: NodeSummary) => void;
}

export const NodeListItem = React.memo(function NodeListItem({
    item,
    onPress,
    onFireSuccess,
    isSelected,
    onLongPress,
    selectionMode,
    onSelect,
}: Props) {
    const { icon: Icon, color } = getTypeIcon(item.type);
    const voltagePercent = Math.min(100, Math.max(0, item.voltage));
    const isArchived = item.status === 'archived';

    const handlePress = useCallback(() => {
        if (selectionMode && onSelect) {
            onSelect(item);
        } else {
            onPress(item);
        }
    }, [item, onPress, selectionMode, onSelect]);

    const handleLongPress = useCallback(() => {
        onLongPress?.(item);
    }, [item, onLongPress]);

    const handleQuickFire = useCallback(async () => {
        try {
            if (item.type.toUpperCase() === 'ENGINE') {
                await GraphService.fireNode(item.id);
            } else {
                await GraphService.injectNode(item.id);
            }
            onFireSuccess?.();
        } catch (e) {
            Alert.alert('Error', 'Failed to fire node');
        }
    }, [item.id, item.type, onFireSuccess]);

    return (
        <TouchableOpacity
            style={[
                styles.container,
                isSelected && styles.selected,
                isArchived && styles.archived,
            ]}
            onPress={handlePress}
            onLongPress={handleLongPress}
            activeOpacity={0.7}
        >
            {/* Selection indicator */}
            {selectionMode && (
                <View style={[styles.checkbox, isSelected && styles.checkboxActive]}>
                    {isSelected && <View style={styles.checkboxInner} />}
                </View>
            )}

            {/* Type Icon */}
            <View style={[styles.iconWrap, { backgroundColor: color + '18' }]}>
                <Icon size={18} color={color} />
            </View>

            {/* Content */}
            <View style={styles.content}>
                <Text style={styles.name} numberOfLines={1}>
                    {item.name}
                </Text>
                {item.description ? (
                    <Text style={styles.description} numberOfLines={1}>
                        {item.description}
                    </Text>
                ) : null}

                {/* Metrics row */}
                <View style={styles.metricsRow}>
                    {/* Voltage bar */}
                    <View style={styles.voltageWrap}>
                        <Zap size={10} color={voltagePercent > 50 ? COLORS.voltage.high : COLORS.voltage.low} />
                        <View style={styles.voltageBarBg}>
                            <View
                                style={[
                                    styles.voltageBar,
                                    {
                                        width: `${voltagePercent}%`,
                                        backgroundColor:
                                            voltagePercent > 70
                                                ? COLORS.voltage.high
                                                : voltagePercent > 30
                                                    ? COLORS.voltage.medium
                                                    : COLORS.voltage.low,
                                    },
                                ]}
                            />
                        </View>
                        <Text style={styles.voltageText}>{Math.round(item.voltage)}</Text>
                    </View>

                    {/* Relations */}
                    <View style={styles.pill}>
                        <Link2 size={9} color={COLORS.text.tertiary} />
                        <Text style={styles.pillText}>{item.relation_count}</Text>
                    </View>

                    {/* Last activity */}
                    <Text style={styles.timeText}>{formatTimeAgo(item.last_activity)}</Text>
                </View>
            </View>

            {/* Quick action / status */}
            {!selectionMode && (
                <View style={styles.trailingWrap}>
                    {item.type.toUpperCase() === 'ENGINE' || item.type.toUpperCase() === 'ANCHOR' ? (
                        <TouchableOpacity
                            style={[styles.quickAction, { borderColor: color + '40' }]}
                            onPress={handleQuickFire}
                            hitSlop={{ top: 8, bottom: 8, left: 8, right: 8 }}
                        >
                            <Zap size={14} color={color} />
                        </TouchableOpacity>
                    ) : (
                        <ChevronRight size={16} color={COLORS.text.dim} />
                    )}
                </View>
            )}
        </TouchableOpacity>
    );
});

const styles = StyleSheet.create({
    container: {
        flexDirection: 'row',
        alignItems: 'center',
        paddingVertical: 14,
        paddingHorizontal: 16,
        borderBottomWidth: 1,
        borderBottomColor: 'rgba(255, 255, 255, 0.05)',
    },
    selected: {
        backgroundColor: 'rgba(0, 210, 255, 0.08)',
    },
    archived: {
        opacity: 0.5,
    },
    checkbox: {
        width: 20,
        height: 20,
        borderRadius: 10,
        borderWidth: 1.5,
        borderColor: COLORS.text.dim,
        marginRight: 10,
        alignItems: 'center',
        justifyContent: 'center',
    },
    checkboxActive: {
        borderColor: COLORS.accent.cyan,
        backgroundColor: COLORS.accent.cyan + '20',
    },
    checkboxInner: {
        width: 10,
        height: 10,
        borderRadius: 5,
        backgroundColor: COLORS.accent.cyan,
    },
    iconWrap: {
        width: 40,
        height: 40,
        borderRadius: 12,
        alignItems: 'center',
        justifyContent: 'center',
        marginRight: 14,
    },
    content: {
        flex: 1,
        marginRight: 8,
    },
    name: {
        color: COLORS.text.primary,
        fontSize: 16,
        fontWeight: '800',
        letterSpacing: 0.5,
    },
    description: {
        color: COLORS.text.secondary,
        fontSize: 12,
        marginTop: 2,
    },
    metricsRow: {
        flexDirection: 'row',
        alignItems: 'center',
        marginTop: 6,
        gap: 8,
    },
    voltageWrap: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 4,
    },
    voltageBarBg: {
        width: 40,
        height: 4,
        borderRadius: 2,
        backgroundColor: 'rgba(255,255,255,0.08)',
        overflow: 'hidden',
    },
    voltageBar: {
        height: 4,
        borderRadius: 2,
    },
    voltageText: {
        color: COLORS.text.tertiary,
        fontSize: 10,
        fontWeight: '500',
        minWidth: 18,
    },
    pill: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 2,
        backgroundColor: 'rgba(255,255,255,0.05)',
        paddingHorizontal: 5,
        paddingVertical: 2,
        borderRadius: 6,
    },
    pillText: {
        color: COLORS.text.tertiary,
        fontSize: 10,
    },
    timeText: {
        color: COLORS.text.dim,
        fontSize: 10,
    },
    trailingWrap: {
        paddingLeft: 4,
    },
    quickAction: {
        width: 32,
        height: 32,
        borderRadius: 10,
        borderWidth: 1,
        alignItems: 'center',
        justifyContent: 'center',
        backgroundColor: 'rgba(255, 255, 255, 0.03)',
    },
});
