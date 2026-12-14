import React, { useState, useCallback, useMemo, useRef } from 'react';
import {
    View,
    Text,
    TextInput,
    StyleSheet,
    TouchableOpacity,
    ActivityIndicator,
    RefreshControl,
    Alert,
    Animated,
    SafeAreaView,
    ScrollView,
} from 'react-native';
import { FlashList } from '@shopify/flash-list';
import {
    Search,
    SlidersHorizontal,
    X,
    Archive,
    Trash2,
    ChevronDown,
    ArrowUpDown,
} from 'lucide-react-native';
import { COLORS, SPACING } from '../theme';
import { useNodeListQuery } from '../hooks/useNodeListQuery';
import { NodeListItem } from './nodes/NodeListItem';
import { NodeDetailSheet } from './NodeDetailSheet';
import { GraphService } from '../services';
import type { NodeSummary, NodeListParams } from '../types';

const NODE_TYPES = ['ANCHOR', 'ENGINE', 'PULSE', 'DISTORTION', 'ARCHIVE'] as const;
const STATUS_OPTIONS = ['active', 'archived'] as const;
const SORT_OPTIONS = [
    { key: 'updated_at', label: 'Last Updated' },
    { key: 'name', label: 'Name' },
    { key: 'voltage', label: 'Voltage' },
    { key: 'created_at', label: 'Created' },
    { key: 'relation_count', label: 'Relations' },
] as const;

export function NodeListScreen() {
    // ── Filter State ────────────────────────────────────────────────────
    const [search, setSearch] = useState('');
    const [typeFilter, setTypeFilter] = useState<string | undefined>(undefined);
    const [statusFilter, setStatusFilter] = useState<string | undefined>(undefined);
    const [sortField, setSortField] = useState('updated_at');
    const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');
    const [showSortMenu, setShowSortMenu] = useState(false);

    // ── Selection State ─────────────────────────────────────────────────
    const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
    const selectionMode = selectedIds.size > 0;

    // ── Detail Sheet ────────────────────────────────────────────────────
    const [detailNodeId, setDetailNodeId] = useState<string | null>(null);

    // ── Query ───────────────────────────────────────────────────────────
    const params = useMemo<Omit<NodeListParams, 'limit' | 'offset'>>(() => ({
        search: search || undefined,
        type: typeFilter,
        status: statusFilter,
        sort: sortField,
        order: sortOrder,
    }), [search, typeFilter, statusFilter, sortField, sortOrder]);

    const {
        items,
        total,
        isLoading,
        isFetchingNextPage,
        hasNextPage,
        fetchNextPage,
        refetch,
        invalidate,
    } = useNodeListQuery(params);

    // ── Handlers ────────────────────────────────────────────────────────
    const handleNodePress = useCallback((item: NodeSummary) => {
        setDetailNodeId(item.id);
    }, []);

    const handleLongPress = useCallback((item: NodeSummary) => {
        setSelectedIds((prev) => {
            const next = new Set(prev);
            if (next.has(item.id)) {
                next.delete(item.id);
            } else {
                next.add(item.id);
            }
            return next;
        });
    }, []);

    const handleSelect = useCallback((item: NodeSummary) => {
        setSelectedIds((prev) => {
            const next = new Set(prev);
            if (next.has(item.id)) {
                next.delete(item.id);
            } else {
                next.add(item.id);
            }
            return next;
        });
    }, []);

    const clearSelection = useCallback(() => {
        setSelectedIds(new Set());
    }, []);

    const handleBulkArchive = useCallback(async () => {
        const ids = Array.from(selectedIds);
        Alert.alert(
            'Archive Nodes',
            `Archive ${ids.length} node(s)?`,
            [
                { text: 'Cancel', style: 'cancel' },
                {
                    text: 'Archive',
                    style: 'destructive',
                    onPress: async () => {
                        try {
                            await GraphService.bulkArchive(ids);
                            clearSelection();
                            invalidate();
                        } catch {
                            Alert.alert('Error', 'Failed to archive nodes');
                        }
                    },
                },
            ],
        );
    }, [selectedIds, clearSelection, invalidate]);

    const handleBulkDelete = useCallback(async () => {
        const ids = Array.from(selectedIds);
        Alert.alert(
            'Delete Nodes',
            `Delete ${ids.length} node(s)? This is a soft delete.`,
            [
                { text: 'Cancel', style: 'cancel' },
                {
                    text: 'Delete',
                    style: 'destructive',
                    onPress: async () => {
                        try {
                            await GraphService.bulkDelete(ids);
                            clearSelection();
                            invalidate();
                        } catch {
                            Alert.alert('Error', 'Failed to delete nodes');
                        }
                    },
                },
            ],
        );
    }, [selectedIds, clearSelection, invalidate]);

    const handleEndReached = useCallback(() => {
        if (hasNextPage && !isFetchingNextPage) {
            fetchNextPage();
        }
    }, [hasNextPage, isFetchingNextPage, fetchNextPage]);

    const toggleTypeFilter = useCallback((type: string) => {
        setTypeFilter((prev) => (prev === type ? undefined : type));
    }, []);

    const toggleStatusFilter = useCallback((status: string) => {
        setStatusFilter((prev) => (prev === status ? undefined : status));
    }, []);

    const handleFireSuccess = useCallback(() => {
        invalidate();
    }, [invalidate]);

    // ── Sort Label ──────────────────────────────────────────────────────
    const sortLabel = SORT_OPTIONS.find((s) => s.key === sortField)?.label ?? 'Sort';

    // ── Render ──────────────────────────────────────────────────────────
    const renderItem = useCallback(
        ({ item }: { item: NodeSummary }) => (
            <NodeListItem
                item={item}
                onPress={handleNodePress}
                onFireSuccess={handleFireSuccess}
                isSelected={selectedIds.has(item.id)}
                onLongPress={handleLongPress}
                selectionMode={selectionMode}
                onSelect={handleSelect}
            />
        ),
        [handleNodePress, handleFireSuccess, selectedIds, handleLongPress, selectionMode, handleSelect],
    );

    return (
        <SafeAreaView style={styles.container}>
            {/* ── Header ─────────────────────────────────────────────── */}
            <View style={styles.header}>
                {selectionMode ? (
                    <View style={styles.selectionHeader}>
                        <TouchableOpacity onPress={clearSelection} style={styles.clearBtn}>
                            <X size={18} color={COLORS.text.primary} />
                        </TouchableOpacity>
                        <Text style={styles.selectionCount}>
                            {selectedIds.size} selected
                        </Text>
                        <View style={styles.bulkActions}>
                            <TouchableOpacity style={styles.bulkBtn} onPress={handleBulkArchive}>
                                <Archive size={16} color={COLORS.semantic.warning} />
                            </TouchableOpacity>
                            <TouchableOpacity style={styles.bulkBtn} onPress={handleBulkDelete}>
                                <Trash2 size={16} color={COLORS.semantic.danger} />
                            </TouchableOpacity>
                        </View>
                    </View>
                ) : (
                    <>
                        <Text style={styles.title}>Nodes</Text>
                        <Text style={styles.subtitle}>{total} total</Text>
                    </>
                )}
            </View>

            {/* ── Search Bar ─────────────────────────────────────────── */}
            <View style={styles.searchRow}>
                <View style={styles.searchWrap}>
                    <Search size={16} color={COLORS.text.tertiary} />
                    <TextInput
                        style={styles.searchInput}
                        placeholder="Search nodes..."
                        placeholderTextColor={COLORS.text.placeholder}
                        value={search}
                        onChangeText={setSearch}
                        returnKeyType="search"
                    />
                    {search.length > 0 && (
                        <TouchableOpacity onPress={() => setSearch('')}>
                            <X size={14} color={COLORS.text.tertiary} />
                        </TouchableOpacity>
                    )}
                </View>
                <TouchableOpacity
                    style={styles.sortBtn}
                    onPress={() => setShowSortMenu(!showSortMenu)}
                >
                    <ArrowUpDown size={16} color={COLORS.text.secondary} />
                </TouchableOpacity>
            </View>

            {/* ── Sort Menu (inline dropdown) ────────────────────────── */}
            {showSortMenu && (
                <View style={styles.sortMenu}>
                    {SORT_OPTIONS.map((opt) => (
                        <TouchableOpacity
                            key={opt.key}
                            style={[
                                styles.sortOption,
                                sortField === opt.key && styles.sortOptionActive,
                            ]}
                            onPress={() => {
                                if (sortField === opt.key) {
                                    setSortOrder((o) => (o === 'asc' ? 'desc' : 'asc'));
                                } else {
                                    setSortField(opt.key);
                                    setSortOrder('desc');
                                }
                                setShowSortMenu(false);
                            }}
                        >
                            <Text
                                style={[
                                    styles.sortOptionText,
                                    sortField === opt.key && styles.sortOptionTextActive,
                                ]}
                            >
                                {opt.label}
                            </Text>
                            {sortField === opt.key && (
                                <Text style={styles.sortDir}>
                                    {sortOrder === 'asc' ? '↑' : '↓'}
                                </Text>
                            )}
                        </TouchableOpacity>
                    ))}
                </View>
            )}

            {/* ── Filter Chips ───────────────────────────────────────── */}
            <ScrollView
                horizontal
                showsHorizontalScrollIndicator={false}
                style={styles.filterScroll}
                contentContainerStyle={styles.filterContent}
            >
                {NODE_TYPES.map((t) => (
                    <TouchableOpacity
                        key={t}
                        style={[
                            styles.chip,
                            typeFilter === t && {
                                backgroundColor: (COLORS.category[t] || COLORS.category.default) + '25',
                                borderColor: (COLORS.category[t] || COLORS.category.default) + '60',
                            },
                        ]}
                        onPress={() => toggleTypeFilter(t)}
                    >
                        <View
                            style={[
                                styles.chipDot,
                                { backgroundColor: COLORS.category[t] || COLORS.category.default },
                            ]}
                        />
                        <Text
                            style={[
                                styles.chipText,
                                typeFilter === t && { color: COLORS.text.primary },
                            ]}
                        >
                            {t.charAt(0) + t.slice(1).toLowerCase()}
                        </Text>
                    </TouchableOpacity>
                ))}
                <View style={styles.chipSep} />
                {STATUS_OPTIONS.map((s) => (
                    <TouchableOpacity
                        key={s}
                        style={[
                            styles.chip,
                            statusFilter === s && styles.chipActive,
                        ]}
                        onPress={() => toggleStatusFilter(s)}
                    >
                        <Text
                            style={[
                                styles.chipText,
                                statusFilter === s && { color: COLORS.text.primary },
                            ]}
                        >
                            {s.charAt(0).toUpperCase() + s.slice(1)}
                        </Text>
                    </TouchableOpacity>
                ))}
            </ScrollView>

            {/* ── List ───────────────────────────────────────────────── */}
            {isLoading && items.length === 0 ? (
                <View style={styles.loadingWrap}>
                    <ActivityIndicator size="large" color={COLORS.accent.cyan} />
                </View>
            ) : (
                <FlashList
                    data={items}
                    renderItem={renderItem}
                    keyExtractor={(item) => item.id}
                    onEndReached={handleEndReached}
                    onEndReachedThreshold={0.5}
                    refreshControl={
                        <RefreshControl
                            refreshing={isLoading && items.length > 0}
                            onRefresh={refetch}
                            tintColor={COLORS.accent.cyan}
                        />
                    }
                    ListEmptyComponent={
                        <View style={styles.emptyWrap}>
                            <Text style={styles.emptyText}>No nodes found</Text>
                            <Text style={styles.emptySubtext}>
                                {search ? 'Try a different search term' : 'Create nodes via chat or the graph view'}
                            </Text>
                        </View>
                    }
                    ListFooterComponent={
                        isFetchingNextPage ? (
                            <View style={styles.footer}>
                                <ActivityIndicator size="small" color={COLORS.accent.cyan} />
                            </View>
                        ) : null
                    }
                />
            )}

            {/* ── Node Detail Sheet ──────────────────────────────────── */}
            {detailNodeId && (
                <NodeDetailSheet
                    nodeId={detailNodeId}
                    onClose={() => {
                        setDetailNodeId(null);
                        invalidate();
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
        paddingBottom: 4,
    },
    title: {
        color: COLORS.text.primary,
        fontSize: 28,
        fontWeight: '800',
        letterSpacing: -0.5,
    },
    subtitle: {
        color: COLORS.text.tertiary,
        fontSize: 14,
        marginTop: 2,
        fontWeight: '500',
    },
    selectionHeader: {
        flexDirection: 'row',
        alignItems: 'center',
    },
    clearBtn: {
        padding: 4,
        marginRight: 8,
    },
    selectionCount: {
        color: COLORS.accent.cyan,
        fontSize: 16,
        fontWeight: '600',
        flex: 1,
    },
    bulkActions: {
        flexDirection: 'row',
        gap: 12,
    },
    bulkBtn: {
        padding: 8,
        borderRadius: 12,
        backgroundColor: 'rgba(255, 255, 255, 0.03)',
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
    },
    searchRow: {
        flexDirection: 'row',
        alignItems: 'center',
        paddingHorizontal: 16,
        paddingVertical: 8,
        gap: 8,
    },
    searchWrap: {
        flex: 1,
        flexDirection: 'row',
        alignItems: 'center',
        backgroundColor: 'rgba(255, 255, 255, 0.03)',
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
        borderRadius: 16,
        paddingHorizontal: 12,
        height: 44,
        gap: 8,
    },
    searchInput: {
        flex: 1,
        color: COLORS.text.primary,
        fontSize: 15,
        height: 44,
    },
    sortBtn: {
        width: 44,
        height: 44,
        borderRadius: 16,
        backgroundColor: 'rgba(255, 255, 255, 0.03)',
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
        alignItems: 'center',
        justifyContent: 'center',
    },
    sortMenu: {
        marginHorizontal: 16,
        marginBottom: 4,
        backgroundColor: 'rgba(20,20,30,0.95)',
        borderRadius: 10,
        borderWidth: 1,
        borderColor: COLORS.border,
        overflow: 'hidden',
    },
    sortOption: {
        flexDirection: 'row',
        alignItems: 'center',
        justifyContent: 'space-between',
        paddingHorizontal: 14,
        paddingVertical: 10,
        borderBottomWidth: StyleSheet.hairlineWidth,
        borderBottomColor: COLORS.border,
    },
    sortOptionActive: {
        backgroundColor: 'rgba(0, 210, 255, 0.08)',
    },
    sortOptionText: {
        color: COLORS.text.secondary,
        fontSize: 14,
    },
    sortOptionTextActive: {
        color: COLORS.accent.cyan,
        fontWeight: '600',
    },
    sortDir: {
        color: COLORS.accent.cyan,
        fontSize: 14,
        fontWeight: '600',
    },
    filterScroll: {
        maxHeight: 40,
    },
    filterContent: {
        paddingHorizontal: 16,
        gap: 6,
        alignItems: 'center',
    },
    chip: {
        flexDirection: 'row',
        alignItems: 'center',
        paddingHorizontal: 12,
        paddingVertical: 6,
        borderRadius: 16,
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
        backgroundColor: 'rgba(255, 255, 255, 0.03)',
        gap: 6,
    },
    chipActive: {
        backgroundColor: 'rgba(0, 210, 255, 0.12)',
        borderColor: 'rgba(0, 210, 255, 0.3)',
    },
    chipDot: {
        width: 6,
        height: 6,
        borderRadius: 3,
    },
    chipText: {
        color: COLORS.text.secondary,
        fontSize: 12,
        fontWeight: '500',
    },
    chipSep: {
        width: 1,
        height: 20,
        backgroundColor: COLORS.border,
        marginHorizontal: 2,
    },
    loadingWrap: {
        flex: 1,
        alignItems: 'center',
        justifyContent: 'center',
    },
    emptyWrap: {
        paddingTop: 60,
        alignItems: 'center',
    },
    emptyText: {
        color: COLORS.text.secondary,
        fontSize: 16,
        fontWeight: '600',
    },
    emptySubtext: {
        color: COLORS.text.dim,
        fontSize: 13,
        marginTop: 8,
    },
    footer: {
        paddingVertical: 16,
        alignItems: 'center',
    },
});
