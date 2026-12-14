import React, { useCallback, useState } from 'react';
import {
    View,
    Text,
    StyleSheet,
    SectionList,
    ActivityIndicator,
    RefreshControl,
    SafeAreaView,
} from 'react-native';
import {
    Cog,
    Anchor,
    AlertTriangle,
    Radio,
    Inbox,
} from 'lucide-react-native';
import { COLORS } from '../theme';
import { useTodayQuery } from '../hooks/useTodayQuery';
import { NodeListItem } from './nodes/NodeListItem';
import { NodeDetailSheet } from './NodeDetailSheet';
import type { NodeSummary, TodaySectionKey } from '../types';

const SECTION_META: Record<TodaySectionKey, { title: string; icon: typeof Cog; color: string; emoji: string }> = {
    engines_due: { title: 'Engines Need Fuel', icon: Cog, color: COLORS.category.ENGINE, emoji: '🔥' },
    unstable_anchors: { title: 'Unstable Anchors', icon: Anchor, color: COLORS.category.ANCHOR, emoji: '⚓' },
    active_distortions: { title: 'Active Distortions', icon: AlertTriangle, color: COLORS.category.DISTORTION, emoji: '⚡' },
    recent_pulses: { title: 'Recent Pulses', icon: Radio, color: COLORS.category.PULSE, emoji: '🟣' },
};

export function TodayScreen() {
    const { data, totalItems, isLoading, refetch } = useTodayQuery();
    const [detailNodeId, setDetailNodeId] = useState<string | null>(null);

    const handleNodePress = useCallback((item: NodeSummary) => {
        setDetailNodeId(item.id);
    }, []);

    const handleFireSuccess = useCallback(() => {
        refetch();
    }, [refetch]);

    // Build section list data
    const sections = React.useMemo(() => {
        if (!data) return [];
        const keys: TodaySectionKey[] = ['engines_due', 'unstable_anchors', 'active_distortions', 'recent_pulses'];
        return keys
            .filter((key) => data[key] && data[key].length > 0)
            .map((key) => ({
                key,
                title: SECTION_META[key].title,
                emoji: SECTION_META[key].emoji,
                color: SECTION_META[key].color,
                data: data[key],
            }));
    }, [data]);

    const renderItem = useCallback(
        ({ item }: { item: NodeSummary }) => (
            <NodeListItem
                item={item}
                onPress={handleNodePress}
                onFireSuccess={handleFireSuccess}
            />
        ),
        [handleNodePress, handleFireSuccess],
    );

    const renderSectionHeader = useCallback(
        ({ section }: { section: { title: string; emoji: string; color: string; data: NodeSummary[] } }) => (
            <View style={styles.sectionHeader}>
                <Text style={styles.sectionEmoji}>{section.emoji}</Text>
                <Text style={styles.sectionTitle}>{section.title}</Text>
                <View style={[styles.countBadge, { backgroundColor: section.color + '25' }]}>
                    <Text style={[styles.countText, { color: section.color }]}>
                        {section.data.length}
                    </Text>
                </View>
            </View>
        ),
        [],
    );

    if (isLoading && !data) {
        return (
            <SafeAreaView style={styles.container}>
                <View style={styles.header}>
                    <Text style={styles.headerTitle}>Today</Text>
                </View>
                <View style={styles.loadingWrap}>
                    <ActivityIndicator size="large" color={COLORS.accent.cyan} />
                </View>
            </SafeAreaView>
        );
    }

    return (
        <SafeAreaView style={styles.container}>
            {/* Header */}
            <View style={styles.header}>
                <Text style={styles.headerTitle}>Today</Text>
                <Text style={styles.headerSubtitle}>
                    {totalItems > 0
                        ? `${totalItems} item${totalItems !== 1 ? 's' : ''} need attention`
                        : 'All clear — nothing needs attention'}
                </Text>
            </View>

            {sections.length === 0 ? (
                <View style={styles.emptyWrap}>
                    <Inbox size={48} color={COLORS.text.dim} />
                    <Text style={styles.emptyTitle}>All Clear</Text>
                    <Text style={styles.emptySubtext}>
                        No nodes need attention right now.{'\n'}Keep it up!
                    </Text>
                </View>
            ) : (
                <SectionList
                    sections={sections}
                    renderItem={renderItem}
                    renderSectionHeader={renderSectionHeader}
                    keyExtractor={(item) => item.id}
                    stickySectionHeadersEnabled={false}
                    refreshControl={
                        <RefreshControl
                            refreshing={isLoading}
                            onRefresh={refetch}
                            tintColor={COLORS.accent.cyan}
                        />
                    }
                    contentContainerStyle={styles.listContent}
                    SectionSeparatorComponent={() => <View style={styles.sectionSeparator} />}
                />
            )}

            {/* Node Detail Sheet */}
            {detailNodeId && (
                <NodeDetailSheet
                    nodeId={detailNodeId}
                    onClose={() => {
                        setDetailNodeId(null);
                        refetch();
                    }}
                />
            )}
        </SafeAreaView>
    );
}

const styles = StyleSheet.create({
    container: {
        flex: 1,
        backgroundColor: COLORS.background.primary,
    },
    header: {
        paddingHorizontal: 16,
        paddingTop: 8,
        paddingBottom: 12,
    },
    headerTitle: {
        color: COLORS.text.primary,
        fontSize: 28,
        fontWeight: '800',
        letterSpacing: -0.5,
    },
    headerSubtitle: {
        color: COLORS.text.tertiary,
        fontSize: 14,
        marginTop: 2,
        fontWeight: '500',
    },
    loadingWrap: {
        flex: 1,
        alignItems: 'center',
        justifyContent: 'center',
    },
    listContent: {
        paddingBottom: 20,
    },
    sectionHeader: {
        flexDirection: 'row',
        alignItems: 'center',
        paddingHorizontal: 16,
        paddingVertical: 12,
        backgroundColor: 'rgba(255, 255, 255, 0.03)',
        borderTopWidth: 1,
        borderBottomWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.05)',
        gap: 10,
    },
    sectionEmoji: {
        fontSize: 18,
    },
    sectionTitle: {
        color: COLORS.text.secondary,
        fontSize: 15,
        fontWeight: '800',
        letterSpacing: 0.5,
        flex: 1,
    },
    countBadge: {
        paddingHorizontal: 8,
        paddingVertical: 2,
        borderRadius: 10,
    },
    countText: {
        fontSize: 12,
        fontWeight: '600',
    },
    sectionSeparator: {
        height: 8,
    },
    emptyWrap: {
        flex: 1,
        alignItems: 'center',
        justifyContent: 'center',
        paddingHorizontal: 40,
    },
    emptyTitle: {
        color: COLORS.text.secondary,
        fontSize: 20,
        fontWeight: '600',
        marginTop: 16,
    },
    emptySubtext: {
        color: COLORS.text.dim,
        fontSize: 14,
        textAlign: 'center',
        marginTop: 8,
        lineHeight: 20,
    },
});
