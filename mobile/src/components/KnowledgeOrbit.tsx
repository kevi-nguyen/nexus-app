import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { View, StyleSheet, Dimensions, TouchableOpacity } from 'react-native';
import { Canvas, Circle, Line, Text, useFont, Shadow, vec, Group, RoundedRect } from '@shopify/react-native-skia';
import { GestureDetector, Gesture } from 'react-native-gesture-handler';
import { useSharedValue, runOnJS, withTiming, withRepeat, Easing } from 'react-native-reanimated';
import { Plus } from 'lucide-react-native';
import { useQueryClient } from '@tanstack/react-query';
import { useNexusStore } from '../store/nexusStore';
import { useCamera, useGraphSimulation, useGraphQuery, useNodeDetailQuery } from '../hooks';
import { DriftingLabel } from './graph/DriftingConnection';
import { DriftingConnectionLayer } from './graph/DriftingConnectionLayer';
import { GraphLegend, GraphGuide, BlueprintNode } from './graph';
import { NodeDetailSheet } from './NodeDetailSheet';
import { NodeEditSheet } from './NodeEditSheet';
import { LogProgressSheet } from './LogProgressSheet';

import { MergeNodesSheet } from './MergeNodesSheet';
import { GraphService } from '../services';
import { COLORS, PHYSICS, CAMERA, calculateDecayedVoltage } from '../theme';
import type { NodeUpdateRequest, Node } from '../types';

const { width, height } = Dimensions.get('window');

interface KnowledgeOrbitProps {
    anySheetOpen?: boolean;
    addNodeVisible: boolean;
    setAddNodeVisible: (visible: boolean) => void;
}

export const KnowledgeOrbit: React.FC<KnowledgeOrbitProps> = ({
    anySheetOpen = false,
    addNodeVisible,
    setAddNodeVisible,
}) => {
    const { graph } = useNexusStore();
    const font = useFont(require('../../assets/fonts/SpaceMono-Regular.ttf'), 10);
    const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
    const [editingNode, setEditingNode] = useState<any>(null);

    // Voltage logging state
    const [voltageLogging, setVoltageLogging] = useState<{
        nodeId: string;
        nodeName: string;
        voltage: number;
    } | null>(null);

    // Linking state
    const [linkingSourceId, setLinkingSourceId] = useState<string | null>(null);
    const [mergeTargetId, setMergeTargetId] = useState<string | null>(null);

    // Live decay ticker (updates every second for real-time feel)
    const [, setTick] = useState(0);
    useEffect(() => {
        const interval = setInterval(() => {
            setTick(t => t + 1);
        }, 300000); // 5-minute updates
        return () => clearInterval(interval);
    }, []);

    const queryClient = useQueryClient();

    // Custom hooks for business logic
    // Custom hooks for business logic
    const { translateX, translateY, scale, transform, labelOpacity } = useCamera(width, height);
    const { nodes, links, positions } = useGraphSimulation(graph.nodes, graph.links, width, height);

    // Debug: Check if isolated nodes are present
    useEffect(() => {
        if (nodes.length > 0) {
            // console.log(`[KnowledgeOrbit] Rendering ${nodes.length} nodes, ${links.length} links`);
        }
    }, [nodes.length, links.length]);

    const { refetch } = useGraphQuery(); // React Query-based polling with caching
    const { data: selectedNodeDetail } = useNodeDetailQuery(selectedNodeId);

    // Gestures
    const panGesture = Gesture.Pan()
        .onChange((e: any) => {
            translateX.value += e.changeX;
            translateY.value += e.changeY;
        });

    const savedScale = useSharedValue(1);

    const pinchGesture = Gesture.Pinch()
        .onUpdate((e) => {
            const newScale = savedScale.value * e.scale;
            // Clamp scale: allow zooming out very far to see isolated nodes
            scale.value = Math.max(CAMERA.minScale, Math.min(newScale, CAMERA.maxScale));
        })
        .onEnd(() => {
            savedScale.value = scale.value;
        });

    const clock = useSharedValue(0);
    useEffect(() => {
        clock.value = withRepeat(
            withTiming(2000000000, { duration: 2000000000, easing: Easing.linear }),
            -1
        );
    }, []);

    // Prepare clean links for the drifting layer (sanitization for worklet)
    const renderableLinks = useMemo(() => {
        return links.map(link => {
            const source = (typeof link.source === 'object' ? link.source : {}) as any;
            const target = (typeof link.target === 'object' ? link.target : {}) as any;

            return {
                source: {
                    x: source.x || 0,
                    y: source.y || 0,
                    id: source.id || 'unknown',
                    index: source.index || 0
                },
                target: {
                    x: target.x || 0,
                    y: target.y || 0,
                    id: target.id || 'unknown',
                    index: target.index || 0
                },
                type: link.type,
                flow: link.flow,
            };
        });
    }, [links]);


    const handleNodeTap = useCallback((nodeId: string) => {
        if (linkingSourceId) {
            if (nodeId === linkingSourceId) {
                // Cancel linking if tapping same node
                setLinkingSourceId(null);
            } else {
                setMergeTargetId(nodeId);
            }
        } else {
            setSelectedNodeId(nodeId);
        }
    }, [linkingSourceId]);

    const doubleTapGesture = Gesture.Tap()
        .numberOfTaps(2)
        .onEnd(() => {
            'worklet';
            scale.value = withTiming(1);
            translateX.value = withTiming(0);
            translateY.value = withTiming(0);
            savedScale.value = 1;
        });

    const tapGesture = useMemo(() => Gesture.Tap()
        .onEnd((e: any) => {
            'worklet';
            // Transform screen coordinates to graph space (accounting for scale pivot at center)
            const graphX = (e.x - translateX.value - width / 2) / scale.value + width / 2;
            const graphY = (e.y - translateY.value - height / 2) / scale.value + height / 2;

            // Find tapped node (within 30px radius for easier tap)
            const currentPosMap = positions.value;

            let tappedId = null;
            const keys = Object.keys(currentPosMap);
            for (const id of keys) {
                const nodePos = currentPosMap[id];
                if (nodePos) {
                    const dx = nodePos.x - graphX;
                    const dy = nodePos.y - graphY;
                    const distance = Math.sqrt(dx * dx + dy * dy);
                    if (distance < 30) { // Increased radius
                        tappedId = id;
                        break;
                    }
                }
            }

            if (tappedId) {
                runOnJS(handleNodeTap)(tappedId);
            }
        }), [handleNodeTap, translateX, translateY, scale, positions]);

    const composed = useMemo(() => Gesture.Race(
        doubleTapGesture,
        tapGesture,
        Gesture.Simultaneous(panGesture, pinchGesture)
    ), [doubleTapGesture, tapGesture, panGesture, pinchGesture]);

    // CRUD handlers
    const handleCreateNode = async (name: string, label: string, description: string, metadata: Record<string, string> = {}) => {
        await GraphService.createNode(name, label, description, metadata);
        // Refetch graph to show new node
        await queryClient.invalidateQueries({ queryKey: ['graph'] });
    };

    const handleUpdateNode = async (nodeId: string, updates: NodeUpdateRequest) => {
        await GraphService.updateNode(nodeId, updates);
        // Invalidate both graph and node detail
        await queryClient.invalidateQueries({ queryKey: ['graph'] });
        await queryClient.invalidateQueries({ queryKey: ['nodeDetail', nodeId] });
    };

    const handleDeleteNode = async (nodeId: string) => {
        await GraphService.deleteNode(nodeId);
        // Invalidate graph and close the sheet
        await queryClient.invalidateQueries({ queryKey: ['graph'] });
        setSelectedNodeId(null);
    };

    const handleEditOpen = () => {
        if (selectedNodeDetail) {
            setEditingNode(selectedNodeDetail);
            setSelectedNodeId(null); // Close detail sheet
            setAddNodeVisible(true);
        }
    };

    const handleCreateOpen = () => {
        setEditingNode(null); // create mode
        setAddNodeVisible(true);
    };

    const handleEditClose = () => {
        setAddNodeVisible(false);
        setEditingNode(null);
    };

    const handleSaveComplete = () => {
        // Graph already invalidated in handlers
    };

    // Voltage logging handlers
    const [surgingNodeId, setSurgingNodeId] = useState<string | null>(null);

    const handleOpenLogProgress = (nodeId: string, nodeName: string, voltage: number) => {
        setSelectedNodeId(null); // Close detail sheet
        setVoltageLogging({ nodeId, nodeName, voltage });
    };

    const handleLogProgressSubmit = async (message: string) => {
        const nodeId = voltageLogging?.nodeId;
        if (!nodeId) return;

        const currentVoltage = voltageLogging.voltage;
        const optimisticVoltage = Math.min(100, currentVoltage + 20);

        // 1. Optimistic Update (Immediate Feedback)
        queryClient.setQueryData(['graph'], (oldData: any) => {
            if (!oldData) return oldData;
            return {
                ...oldData,
                nodes: oldData.nodes.map((node: any) =>
                    node.id === nodeId
                        ? { ...node, voltage: optimisticVoltage, updated_at: new Date().toISOString() }
                        : node
                )
            };
        });

        // Also update node detail cache if it exists
        queryClient.setQueryData(['nodeDetail', nodeId], (oldData: any) => {
            if (!oldData) return oldData;
            return { ...oldData, voltage: optimisticVoltage, updated_at: new Date().toISOString() };
        });

        // 2. Trigger Burst Animation
        setSurgingNodeId(nodeId);
        setTimeout(() => setSurgingNodeId(null), 1000);

        // 3. Close Sheet
        setVoltageLogging(null);

        // 4. Background API Call
        try {
            await GraphService.logVoltage(nodeId, message);
            // Eventually consistency:
            // await queryClient.invalidateQueries({ queryKey: ['graph'] });
        } catch (error) {
            console.error('Failed to log voltage', error);
            // On error, we should probably revert or just invalidate to fetch truth
            await queryClient.invalidateQueries({ queryKey: ['graph'] });
        }
    };

    // Fire Engine handler
    const handleFireEngine = async (nodeId: string, nodeName: string) => {
        setSelectedNodeId(null); // Close detail sheet
        try {
            await GraphService.fireEngine(nodeId, `Fired engine: ${nodeName}`);
            setSurgingNodeId(nodeId);
            setTimeout(() => setSurgingNodeId(null), 1000);
            await queryClient.invalidateQueries({ queryKey: ['graph'] });
            await queryClient.invalidateQueries({ queryKey: ['nodeDetail', nodeId] });
        } catch (error) {
            console.error('[KnowledgeOrbit] Fire engine failed:', error);
        }
    };

    // Stabilization Handler
    const handleStabilize = async (nodeId: string, solution: string) => {
        await GraphService.stabilizeDistortion(nodeId, solution);
        // Invalidate to reflect changes (node morphs to Archive)
        await queryClient.invalidateQueries({ queryKey: ['graph'] });
        await queryClient.invalidateQueries({ queryKey: ['nodeDetail', nodeId] });
    };

    // Merge handle
    const handleMergeNodes = async (relationType: string) => {
        if (!linkingSourceId || !mergeTargetId) return;

        try {
            await GraphService.mergeNodes(linkingSourceId, mergeTargetId, relationType);
            setLinkingSourceId(null);
            setMergeTargetId(null);
            await queryClient.invalidateQueries({ queryKey: ['graph'] });
        } catch (error) {
            console.error('[KnowledgeOrbit] Merge failed:', error);
            throw error;
        }
    };

    const isAlreadyLinked = useMemo(() => {
        if (!linkingSourceId || !mergeTargetId) return false;
        return graph.links.some(l =>
            (l.source === linkingSourceId && l.target === mergeTargetId) ||
            (l.source === mergeTargetId && l.target === linkingSourceId)
        );
    }, [linkingSourceId, mergeTargetId, graph.links]);

    const handleSwapNodes = useCallback(() => {
        const temp = linkingSourceId;
        setLinkingSourceId(mergeTargetId);
        setMergeTargetId(temp);
    }, [linkingSourceId, mergeTargetId]);

    const sourceName = nodes.find(n => n.id === linkingSourceId)?.name || 'Unknown';
    const targetName = nodes.find(n => n.id === mergeTargetId)?.name || 'Unknown';

    if (!font) return null;

    return (
        <View style={styles.container}>
            <GestureDetector gesture={composed}>
                <Canvas style={styles.canvas}>
                    <Group transform={transform}>
                        {/* Batched connections for performance - Optimization Phase 16 */}
                        <DriftingConnectionLayer links={renderableLinks} clock={clock} positions={positions} />
                        {nodes.map((node, i) => {
                            // Fallback coords
                            const x = node.x || 0;
                            const y = node.y || 0;
                            // Use index from d3 or array index as fallback
                            const nodeIndex = (node as any).index ?? i;

                            return (
                                <Group key={`node-${node.id}`}>
                                    <BlueprintNode
                                        x={x}
                                        y={y}
                                        label={node.label}
                                        properties={node}
                                        isSelected={selectedNodeId === node.id}
                                        clock={clock}
                                        id={node.id}
                                        positions={positions}
                                    />
                                    <DriftingLabel
                                        x={x}
                                        y={y}
                                        node={node}
                                        isReactor={node.label === 'ANCHOR' || node.label === 'ENGINE'}
                                        font={font}
                                        labelOpacity={labelOpacity}
                                        clock={clock}
                                        index={nodeIndex}
                                        positions={positions}
                                    />
                                </Group>
                            );
                        })}
                    </Group>
                </Canvas>
            </GestureDetector>

            <GraphLegend categories={COLORS.category} />
            <GraphGuide />

            {/* Add Node FAB - Hidden when any sheet is open */}
            {!anySheetOpen && (
                <TouchableOpacity
                    style={styles.addFab}
                    onPress={handleCreateOpen}
                    activeOpacity={0.8}
                >
                    <Plus color="#fff" size={24} />
                </TouchableOpacity>
            )}

            {/* Node Detail Sheet */}
            <NodeDetailSheet
                nodeId={selectedNodeId}
                onClose={() => setSelectedNodeId(null)}
                onEdit={handleEditOpen}
                onDelete={handleDeleteNode}
                onLogProgress={handleOpenLogProgress}
                onFireEngine={handleFireEngine}
                onStabilize={handleStabilize}
                onLink={(nodeId) => {
                    setSelectedNodeId(null);
                    setLinkingSourceId(nodeId);
                }}
            />

            {/* Node Edit/Create Sheet */}
            <NodeEditSheet
                node={editingNode}
                visible={addNodeVisible}
                onClose={handleEditClose}
                onSave={handleSaveComplete}
                onCreate={handleCreateNode}
                onUpdate={handleUpdateNode}
            />

            {/* Log Progress Sheet */}
            <LogProgressSheet
                nodeId={voltageLogging?.nodeId ?? null}
                nodeName={voltageLogging?.nodeName ?? ''}
                currentVoltage={voltageLogging?.voltage ?? 0}
                onClose={() => setVoltageLogging(null)}
                onSubmit={handleLogProgressSubmit}
            />

            {/* Merge Nodes (Linking) Sheet */}
            <MergeNodesSheet
                sourceId={linkingSourceId}
                sourceName={sourceName}
                targetId={mergeTargetId}
                targetName={targetName}
                isAlreadyLinked={isAlreadyLinked}
                onClose={() => {
                    setLinkingSourceId(null);
                    setMergeTargetId(null);
                }}
                onSubmit={handleMergeNodes}
                onSwap={handleSwapNodes}
            />
        </View>
    );
};

const styles = StyleSheet.create({
    container: {
        flex: 1,
        backgroundColor: COLORS.background.primary,
    },
    canvas: {
        flex: 1,
    },
    addFab: {
        position: 'absolute',
        bottom: 20, // 20px above tab bar top
        left: 20,
        width: 56,
        height: 56,
        borderRadius: 28,
        backgroundColor: COLORS.accent.cyan,
        alignItems: 'center',
        justifyContent: 'center',
        shadowColor: COLORS.accent.cyan,
        shadowOffset: { width: 0, height: 0 },
        shadowOpacity: 0.6,
        shadowRadius: 12,
        elevation: 8,
        zIndex: 10,
    },
});
