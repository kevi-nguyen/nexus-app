import { useEffect, useState, useCallback } from 'react';
import { forceSimulation, forceManyBody, forceCenter, forceLink } from 'd3-force';
import { useSharedValue } from 'react-native-reanimated';
import { PHYSICS } from '../theme';
import type { Node, Link } from '../types';

export const useGraphSimulation = (
    graphNodes: Node[],
    graphLinks: Link[],
    width: number,
    height: number
) => {
    // Structure state (triggers render only when topology changes)
    const [nodes, setNodes] = useState<Node[]>([]);
    const [links, setLinks] = useState<Link[]>([]);

    // Position state (driven by animation frame, no re-render)
    const positions = useSharedValue<Record<string, { x: number; y: number }>>({});

    useEffect(() => {
        if (graphNodes.length === 0) return;

        // Initialize nodes with previous positions if available
        const simulationNodes = graphNodes.map(n => {
            const currentPos = positions.value[n.id];
            return {
                ...n, // Copy all properties
                x: currentPos?.x ?? width * PHYSICS.simulationCenter.x,
                y: currentPos?.y ?? height * PHYSICS.simulationCenter.y,
                vx: 0,
                vy: 0
            };
        }) as any[];

        const simulationLinks = graphLinks.map(l => ({ ...l }));

        // Initial render of structure
        // Initial render of structure (Pass COPIES to React to avoid Reanimated freezing D3 objects)
        setNodes(simulationNodes.map(n => ({ ...n })));
        setLinks(simulationLinks);

        const simulation = forceSimulation(simulationNodes)
            .force('charge', forceManyBody().strength(PHYSICS.chargeStrength))
            .force('center', forceCenter(
                width * PHYSICS.simulationCenter.x,
                height * PHYSICS.simulationCenter.y
            ))
            .force('link', forceLink(simulationLinks)
                .id((d: any) => d.id)
                .distance(PHYSICS.linkDistance)
            )
            .on('tick', () => {
                // Bulk update shared value without triggering React render
                const newPositions: Record<string, { x: number; y: number }> = {};
                for (const node of simulationNodes) {
                    newPositions[node.id] = { x: node.x, y: node.y };
                }
                positions.value = newPositions;
            });

        return () => {
            simulation.stop();
        };
    }, [graphNodes, graphLinks, width, height]);

    return { nodes, links, positions };
};
