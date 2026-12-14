import React, { useEffect } from 'react';
import { Path, Skia, DashPathEffect, Group } from '@shopify/react-native-skia';
import { useDerivedValue, SharedValue, useSharedValue, withRepeat, withTiming, Easing } from 'react-native-reanimated';
import { COLORS } from '../../theme';

interface DriftingConnectionLayerProps {
    links: Array<{
        source: { id: string } | string;
        target: { id: string } | string;
        type?: string;
        flow?: {
            magnitude?: number;
            blocked_factor?: number;
            direction?: 'source_to_target' | 'target_to_source';
        };
    }>;
    positions: SharedValue<Record<string, { x: number; y: number }>>;
    clock: SharedValue<number>;
}

type FlowBucket = 'blocked' | 'high' | 'medium' | 'low';

// Function to generate the same seed as nodes
const getSeed = (id: string, index: number) => {
    'worklet';
    let hash = 0;
    for (let i = 0; i < id.length; i++) {
        hash = ((hash << 5) - hash) + id.charCodeAt(i);
        hash |= 0;
    }
    return Math.abs(hash) + index;
};

const makePathForBucket = (
    links: DriftingConnectionLayerProps['links'],
    positions: Record<string, { x: number; y: number }>,
    clock: number,
    bucket: FlowBucket,
) => {
    'worklet';
    const p = Skia.Path.Make();

    for (let i = 0; i < links.length; i++) {
        const link = links[i];
        const magnitude = link.flow?.magnitude ?? 0;
        const blocked = link.flow?.blocked_factor ?? 0;
        const type = String(link.type || '').toUpperCase();
        let currentBucket: FlowBucket = 'low';
        if (blocked >= 0.35 || type === 'BLOCKS') currentBucket = 'blocked';
        else if (magnitude >= 30) currentBucket = 'high';
        else if (magnitude >= 10) currentBucket = 'medium';

        if (currentBucket !== bucket) continue;

        const sourceId = typeof link.source === 'object' ? link.source.id : link.source;
        const targetId = typeof link.target === 'object' ? link.target.id : link.target;

        const sourcePos = positions[sourceId];
        const targetPos = positions[targetId];
        if (!sourcePos || !targetPos) continue;

        const sourceObj = link.source as any;
        const sourceIndex = typeof sourceObj === 'object' ? (sourceObj.index || 0) : 0;
        const sourceSeed = getSeed(sourceId, sourceIndex);
        const sPhaseX = sourceSeed % 1000;
        const sPhaseY = (sourceSeed * 1.5) % 1000;

        const sDriftX = Math.sin(clock * 0.001 + sPhaseX) * 5;
        const sDriftY = Math.cos(clock * 0.0013 + sPhaseY) * 5;

        const targetObj = link.target as any;
        const targetIndex = typeof targetObj === 'object' ? (targetObj.index || 0) : 0;
        const targetSeed = getSeed(targetId, targetIndex);
        const tPhaseX = targetSeed % 1000;
        const tPhaseY = (targetSeed * 1.5) % 1000;

        const tDriftX = Math.sin(clock * 0.001 + tPhaseX) * 5;
        const tDriftY = Math.cos(clock * 0.0013 + tPhaseY) * 5;

        const sx = sourcePos.x + sDriftX;
        const sy = sourcePos.y + sDriftY;
        const tx = targetPos.x + tDriftX;
        const ty = targetPos.y + tDriftY;

        p.moveTo(sx, sy);
        p.lineTo(tx, ty);
    }

    return p;
};

export const DriftingConnectionLayer: React.FC<DriftingConnectionLayerProps> = ({
    links,
    positions,
    clock,
}) => {
    const dashOffset = useSharedValue(0);

    useEffect(() => {
        dashOffset.value = withRepeat(
            withTiming(20, { duration: 1000, easing: Easing.linear }),
            -1, false
        );
    }, []);

    const lowPath = useDerivedValue(() => makePathForBucket(links, positions.value, clock.value, 'low'), [links]);
    const mediumPath = useDerivedValue(() => makePathForBucket(links, positions.value, clock.value, 'medium'), [links]);
    const highPath = useDerivedValue(() => makePathForBucket(links, positions.value, clock.value, 'high'), [links]);
    const blockedPath = useDerivedValue(() => makePathForBucket(links, positions.value, clock.value, 'blocked'), [links]);

    return (
        <>
            {/* Low traffic: faint, thin base wire */}
            <Path path={lowPath} color="rgba(255,255,255,0.15)" style="stroke" strokeWidth={1} />

            {/* Medium traffic: Standard dashed flow */}
            <Path path={mediumPath} color={COLORS.link} style="stroke" strokeWidth={1.5}>
                <DashPathEffect intervals={[8, 16]} phase={dashOffset} />
            </Path>

            {/* High traffic: Bright glowing beam */}
            <Group>
                {/* Glow layer */}
                <Path path={highPath} color={COLORS.accent.cyan} style="stroke" strokeWidth={4} opacity={0.4}>
                    <DashPathEffect intervals={[12, 12]} phase={dashOffset} />
                </Path>
                {/* Core laser layer */}
                <Path path={highPath} color="#ffffff" style="stroke" strokeWidth={1.5}>
                    <DashPathEffect intervals={[12, 12]} phase={dashOffset} />
                </Path>
            </Group>

            {/* Blocked traffic: Aggressive red pulse */}
            <Group>
                {/* Glow layer */}
                <Path path={blockedPath} color={COLORS.category.DISTORTION} style="stroke" strokeWidth={5} opacity={0.3}>
                    <DashPathEffect intervals={[5, 8]} phase={dashOffset} />
                </Path>
                {/* Core warning layer */}
                <Path path={blockedPath} color={COLORS.category.DISTORTION} style="stroke" strokeWidth={2}>
                    <DashPathEffect intervals={[5, 8]} phase={dashOffset} />
                </Path>
            </Group>
        </>
    );
};
