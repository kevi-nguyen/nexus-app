import React, { memo, useState } from 'react';
import { View, Text, StyleSheet, TouchableOpacity, Switch } from 'react-native';
import { Sparkles, Check, X, Trash2, TrendingUp } from 'lucide-react-native';
import { COLORS, SPACING, TYPOGRAPHY } from '../../theme';
import type { GraphUpdateProposal, NodeUpdateProposal, NodeDeleteProposal, ProgressProposal } from '../../types';
import { generateUUID } from '../../utils/uuid';

type ProposalType = 'create' | 'update' | 'delete' | 'progress';

interface ProposalCardProps {
    proposal: GraphUpdateProposal | NodeUpdateProposal | NodeDeleteProposal | ProgressProposal;
    type?: ProposalType;
    onApprove: (proposal?: GraphUpdateProposal) => void;
    onReject: () => void;
    loading?: boolean;
}

const ProposalCard: React.FC<ProposalCardProps> = memo(({
    proposal,
    type = 'create',
    onApprove,
    onReject,
    loading = false
}) => {
    const [selectedEngines, setSelectedEngines] = useState<Set<number>>(new Set());
    const [selectedDistortions, setSelectedDistortions] = useState<Set<number>>(new Set());

    const toggleEngine = (index: number) => {
        const next = new Set(selectedEngines);
        if (next.has(index)) next.delete(index);
        else next.add(index);
        setSelectedEngines(next);
    };

    const toggleDistortion = (index: number) => {
        const next = new Set(selectedDistortions);
        if (next.has(index)) next.delete(index);
        else next.add(index);
        setSelectedDistortions(next);
    };

    const handleApprove = () => {
        if (loading) return;

        if (type !== 'create') {
            onApprove();
            return;
        }

        const p = proposal as GraphUpdateProposal;

        // If no suggestions selected, approve as is
        if (selectedEngines.size === 0 && selectedDistortions.size === 0) {
            onApprove();
            return;
        }

        // Clone and extend proposal
        const modifiedProposal = JSON.parse(JSON.stringify(p)) as GraphUpdateProposal;
        const mainNodeId = modifiedProposal.new_nodes[0]?.id; // Assuming first node is Anchor

        // Add selected engines
        if (p.next_suggestions?.engines) {
            p.next_suggestions.engines.forEach((engine, idx) => {
                if (selectedEngines.has(idx)) {
                    const engineId = generateUUID();
                    modifiedProposal.new_nodes.push({
                        id: engineId,
                        label: engine.label, // "Engine"
                        name: engine.name,
                        description: engine.description || `${engine.name} (${engine.label})`,
                        properties: {}, // Could be enriched
                        metadata: engine.metadata,
                        update_message: null
                    });

                    if (mainNodeId) {
                        modifiedProposal.new_edges = modifiedProposal.new_edges || [];
                        modifiedProposal.new_edges.push({
                            id: generateUUID(),
                            source: engineId,
                            target: mainNodeId,
                            type: 'FUELS',
                            metadata: {}
                        });
                    }
                }
            });
        }

        // Add selected distortions
        if (p.next_suggestions?.distortions) {
            p.next_suggestions.distortions.forEach((dist, idx) => {
                if (selectedDistortions.has(idx)) {
                    const distId = generateUUID();
                    modifiedProposal.new_nodes.push({
                        id: distId,
                        label: dist.label, // "Distortion"
                        name: dist.name,
                        description: dist.description || `${dist.name} (${dist.label})`,
                        properties: {},
                        metadata: dist.metadata,
                        update_message: null
                    });
                    if (mainNodeId) {
                        modifiedProposal.new_edges = modifiedProposal.new_edges || [];
                        modifiedProposal.new_edges.push({
                            id: generateUUID(),
                            source: distId,
                            target: mainNodeId,
                            type: 'BLOCKS', // Distortion BLOCKS Anchor
                            metadata: {}
                        });
                    }
                }
            });
        }

        onApprove(modifiedProposal);
    };

    const getTheme = () => {
        switch (type) {
            case 'update': return {
                color: COLORS.semantic.warning,
                bg: COLORS.semantic.warningBg,
                border: COLORS.semantic.warningBorder,
                button: COLORS.semantic.warningButton,
                title: 'UPDATE PROPOSAL'
            };
            case 'delete': return {
                color: COLORS.semantic.danger,
                bg: COLORS.semantic.dangerBg,
                border: COLORS.semantic.dangerBorder,
                button: COLORS.semantic.danger,
                title: 'DELETE PROPOSAL'
            };
            case 'progress': return {
                color: '#22c55e',
                bg: 'rgba(34, 197, 94, 0.1)',
                border: 'rgba(34, 197, 94, 0.3)',
                button: '#22c55e',
                title: 'LOG PROGRESS'
            };
            default: return {
                color: COLORS.accent.cyan,
                bg: COLORS.accent.muted,
                border: COLORS.accent.mutedBorder,
                button: COLORS.accent.primary,
                title: 'COGNITIVE PROPOSAL'
            };
        }
    };

    const theme = getTheme();

    const renderContent = () => {
        if (type === 'create') {
            const p = proposal as GraphUpdateProposal;
            return (
                <View>
                    {p.new_nodes?.map((node, index) => (
                        <View key={index} style={styles.detailsContainer}>
                            <Text style={styles.detailTitle}>NEW NODE</Text>
                            <Text style={[styles.nodeName, { color: theme.color }]}>{node.name}</Text>
                            <View style={styles.badge}>
                                <Text style={styles.badgeText}>{String(node.label).toUpperCase()}</Text>
                            </View>
                            <Text style={styles.detailText}>{node.description || 'No description provided.'}</Text>
                            {node.metadata && Object.keys(node.metadata).length > 0 && (
                                <View style={styles.metaRow}>
                                    {Object.entries(node.metadata).slice(0, 4).map(([k, v]) => (
                                        <View key={`${k}-${String(v)}`} style={styles.metaChip}>
                                            <Text style={styles.metaText}>{k}: {String(v)}</Text>
                                        </View>
                                    ))}
                                </View>
                            )}
                        </View>
                    ))}
                    {p.new_edges && p.new_edges.length > 0 && (
                        <View style={styles.detailsContainer}>
                            <Text style={styles.detailTitle}>RELATIONS</Text>
                            {p.new_edges.slice(0, 3).map((edge) => (
                                <Text key={edge.id} style={styles.detailText}>
                                    {edge.type}: {edge.source} → {edge.target}
                                </Text>
                            ))}
                        </View>
                    )}
                    {p.next_suggestions?.engines && p.next_suggestions.engines.length > 0 && (
                        <View style={styles.detailsContainer}>
                            <Text style={styles.detailTitle}>SUGGESTED ENGINES (Optional)</Text>
                            {p.next_suggestions.engines.slice(0, 2).map((engine, idx) => (
                                <View key={`${engine.name}-${idx}`} style={styles.suggestionRow}>
                                    <View style={{ flex: 1 }}>
                                        <Text style={styles.suggestionName}>{engine.name}</Text>
                                        <Text style={styles.suggestionDesc}>{engine.description}</Text>
                                    </View>
                                    <Switch
                                        value={selectedEngines.has(idx)}
                                        onValueChange={() => toggleEngine(idx)}
                                        trackColor={{ false: "#3e3e3e", true: COLORS.accent.primary }}
                                        thumbColor="#f4f3f4"
                                    />
                                </View>
                            ))}
                        </View>
                    )}
                    {p.next_suggestions?.distortions && p.next_suggestions.distortions.length > 0 && (
                        <View style={styles.detailsContainer}>
                            <Text style={styles.detailTitle}>SUGGESTED DISTORTIONS (Optional)</Text>
                            {p.next_suggestions.distortions.slice(0, 2).map((distortion, idx) => (
                                <View key={`${distortion.name}-${idx}`} style={styles.suggestionRow}>
                                    <View style={{ flex: 1 }}>
                                        <Text style={styles.suggestionName}>{distortion.name}</Text>
                                        <Text style={styles.suggestionDesc}>{distortion.description}</Text>
                                    </View>
                                    <Switch
                                        value={selectedDistortions.has(idx)}
                                        onValueChange={() => toggleDistortion(idx)}
                                        trackColor={{ false: "#3e3e3e", true: COLORS.semantic.danger }}
                                        thumbColor="#f4f3f4"
                                    />
                                </View>
                            ))}
                        </View>
                    )}
                </View>
            );
        }
        if (type === 'update') {
            const p = proposal as NodeUpdateProposal;
            return (
                <View style={styles.detailsContainer}>
                    <Text style={styles.detailTitle}>Changes to: {p.target_node_name}</Text>
                    {p.new_name && <Text style={[styles.detailText, { color: theme.color }]}>Rename → {p.new_name}</Text>}
                    {p.new_description && <Text style={[styles.detailText, { color: theme.color }]}>Update Description</Text>}
                    {p.new_label && <Text style={[styles.detailText, { color: theme.color }]}>Change Type → {p.new_label}</Text>}
                </View>
            );
        }
        if (type === 'delete') {
            const p = proposal as NodeDeleteProposal;
            return (
                <View style={styles.detailsContainer}>
                    <Text style={[styles.detailTitle, { color: theme.color }]}>Permanently deleting: {p.target_node_name}</Text>
                </View>
            );
        }
        if (type === 'progress') {
            const p = proposal as ProgressProposal;
            return (
                <View style={styles.detailsContainer}>
                    <Text style={styles.detailTitle}>Logging progress on: {p.target_node_name}</Text>
                    <Text style={[styles.detailText, { color: theme.color }]}>"{p.progress_message}"</Text>
                </View>
            );
        }
        return null; // Should not happen
    };

    const getIcon = () => {
        switch (type) {
            case 'delete': return <Trash2 size={16} color={theme.color} />;
            case 'progress': return <TrendingUp size={16} color={theme.color} />;
            default: return <Sparkles size={16} color={theme.color} />;
        }
    };

    const getButtonText = () => {
        if (loading) return 'FUSING...';
        switch (type) {
            case 'delete': return 'CONFIRM DELETE';
            case 'update': return 'CONFIRM UPDATE';
            case 'progress': return 'LOG PROGRESS';
            default:
                const count = selectedEngines.size + selectedDistortions.size;
                return count > 0 ? `FUSE (+${count} items)` : 'FUSE';
        }
    };

    return (
        <View style={[styles.container, { backgroundColor: theme.bg, borderColor: theme.border }]}>
            <View style={styles.header}>
                {getIcon()}
                <Text style={[styles.title, { color: theme.color }]}>{theme.title}</Text>
            </View>

            <Text style={styles.reasoning}>Why this suggestion: {proposal.reasoning}</Text>

            {renderContent()}

            <View style={styles.actions}>
                <TouchableOpacity
                    style={[
                        styles.approveButton,
                        { backgroundColor: theme.button },
                        loading && { opacity: 0.7 }
                    ]}
                    onPress={handleApprove}
                    disabled={loading}
                >
                    <Check size={16} color="#fff" />
                    <Text style={styles.buttonText}>{getButtonText()}</Text>
                </TouchableOpacity>
                <TouchableOpacity
                    style={[styles.rejectButton, loading && { opacity: 0.5 }]}
                    onPress={onReject}
                    disabled={loading}
                >
                    <X size={16} color="#aaa" />
                </TouchableOpacity>
            </View>
        </View>
    );
});

const styles = StyleSheet.create({
    container: {
        borderWidth: 1,
        borderRadius: 24,
        padding: SPACING.xl,
        marginTop: SPACING.lg,
        shadowColor: '#000',
        shadowOffset: { width: 0, height: 4 },
        shadowOpacity: 0.2,
        shadowRadius: 10,
        elevation: 5,
    },
    header: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: SPACING.sm,
        marginBottom: SPACING.md,
    },
    title: {
        fontSize: TYPOGRAPHY.sizes.sm,
        fontWeight: '800',
        letterSpacing: 1.5,
    },
    reasoning: {
        color: COLORS.text.secondary,
        fontSize: TYPOGRAPHY.sizes.md,
        fontStyle: 'italic',
        lineHeight: 20,
        marginBottom: SPACING.xl,
    },
    detailsContainer: {
        backgroundColor: 'rgba(255, 255, 255, 0.03)',
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.05)',
        padding: SPACING.lg,
        borderRadius: 16,
        marginBottom: SPACING.lg,
        gap: 6,
    },
    detailTitle: {
        color: COLORS.text.secondary,
        fontSize: 12,
        fontWeight: '800',
        letterSpacing: 1,
        marginBottom: 8,
    },
    detailText: {
        fontSize: 14,
        color: COLORS.text.primary,
        fontFamily: 'SpaceMono-Regular',
        marginTop: 2,
    },
    nodeName: {
        fontSize: 18,
        fontWeight: '800',
        marginBottom: 8,
        letterSpacing: 0.5,
    },
    badge: {
        alignSelf: 'flex-start',
        backgroundColor: 'rgba(255, 255, 255, 0.08)',
        paddingHorizontal: 10,
        paddingVertical: 4,
        borderRadius: 8,
        marginBottom: 10,
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.1)',
    },
    badgeText: {
        fontSize: 11,
        fontWeight: '800',
        color: COLORS.text.primary,
        letterSpacing: 0.5,
    },
    actions: {
        flexDirection: 'row',
        gap: SPACING.md,
        marginTop: SPACING.sm,
    },
    metaRow: {
        flexDirection: 'row',
        flexWrap: 'wrap',
        gap: 8,
        marginTop: 12,
    },
    metaChip: {
        backgroundColor: 'rgba(255, 255, 255, 0.05)',
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.1)',
        borderRadius: 12,
        paddingHorizontal: 10,
        paddingVertical: 4,
    },
    metaText: {
        color: COLORS.text.secondary,
        fontSize: 12,
        fontFamily: 'SpaceMono-Regular',
    },
    approveButton: {
        flex: 1,
        flexDirection: 'row',
        alignItems: 'center',
        justifyContent: 'center',
        gap: SPACING.sm,
        paddingVertical: SPACING.md,
        borderRadius: 16,
    },
    rejectButton: {
        width: 48,
        alignItems: 'center',
        justifyContent: 'center',
        backgroundColor: 'rgba(255, 255, 255, 0.05)',
        borderRadius: 16,
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.1)',
    },
    buttonText: {
        color: '#fff',
        fontSize: TYPOGRAPHY.sizes.md,
        fontWeight: '800',
        letterSpacing: 0.5,
    },
    suggestionRow: {
        flexDirection: 'row',
        alignItems: 'center',
        justifyContent: 'space-between',
        marginTop: 12,
        paddingVertical: 6,
        gap: 16,
    },
    suggestionName: {
        color: COLORS.text.primary,
        fontSize: 14,
        fontWeight: '700',
        marginBottom: 2,
    },
    suggestionDesc: {
        color: COLORS.text.tertiary,
        fontSize: 12,
        lineHeight: 16,
    }
});

export { ProposalCard };
