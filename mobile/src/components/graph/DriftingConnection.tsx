import React, { useMemo } from 'react';
import { Line, vec, Group, Text, RoundedRect } from '@shopify/react-native-skia';
import { useDerivedValue, SharedValue } from 'react-native-reanimated';
import { COLORS } from '../../theme';

interface DriftingConnectionProps {
    source: { x: number; y: number; id: string; index?: number };
    target: { x: number; y: number; id: string; index?: number };
    clock: SharedValue<number>;
}

const getSeed = (id: string, index: number) => {
    let hash = 0;
    for (let i = 0; i < id.length; i++) {
        hash = ((hash << 5) - hash) + id.charCodeAt(i);
        hash |= 0;
    }
    return Math.abs(hash) + index;
};

export const DriftingConnection: React.FC<DriftingConnectionProps> = ({
    source,
    target,
    clock,
}) => {
    // Generate seeds for source and target
    const sourceSeed = useMemo(() => getSeed(source.id, source.index || 0), [source.id, source.index]);
    const targetSeed = useMemo(() => getSeed(target.id, target.index || 0), [target.id, target.index]);

    const sourcePhaseX = sourceSeed % 1000;
    const sourcePhaseY = (sourceSeed * 1.5) % 1000;
    const targetPhaseX = targetSeed % 1000;
    const targetPhaseY = (targetSeed * 1.5) % 1000;

    const p1 = useDerivedValue(() => {
        const driftX = Math.sin(clock.value * 0.001 + sourcePhaseX) * 5;
        const driftY = Math.cos(clock.value * 0.0013 + sourcePhaseY) * 5;
        return vec((source.x || 0) + driftX, (source.y || 0) + driftY);
    });

    const p2 = useDerivedValue(() => {
        const driftX = Math.sin(clock.value * 0.001 + targetPhaseX) * 5;
        const driftY = Math.cos(clock.value * 0.0013 + targetPhaseY) * 5;
        return vec((target.x || 0) + driftX, (target.y || 0) + driftY);
    });

    return (
        <Line
            p1={p1}
            p2={p2}
            color={COLORS.link}
            strokeWidth={2}
        />
    );
};

interface DriftingLabelProps {
    x?: number;
    y?: number;
    node: any;
    isReactor: boolean;
    font: any;
    labelOpacity: any; // SharedValue or DerivedValue
    clock: SharedValue<number>;
    index: number;
    positions: SharedValue<Record<string, { x: number; y: number }>>;
}

export const DriftingLabel: React.FC<DriftingLabelProps> = ({
    x: initialX = 0,
    y: initialY = 0,
    node,
    isReactor,
    font,
    labelOpacity,
    clock,
    index,
    positions,
}) => {
    // Generate seeded drift (MUST MATCH Node logic)
    const seed = useMemo(() => getSeed(node.id, index), [node.id, index]);
    const phaseX = seed % 1000;
    const phaseY = (seed * 1.5) % 1000;

    const transform = useDerivedValue(() => {
        const pos = positions?.value[node.id];
        const cx = pos ? pos.x : initialX;
        const cy = pos ? pos.y : initialY;

        const driftX = Math.sin(clock.value * 0.001 + phaseX) * 5;
        const driftY = Math.cos(clock.value * 0.0013 + phaseY) * 5;

        return [{ translateX: cx + driftX }, { translateY: cy + driftY }];
    });

    if (!font) return null;
    const textWidth = font.getTextWidth(node.name);
    const radius = isReactor ? 24 : 12; // Adjusted for larger PlanetNode
    const labelOffsetY = radius + 14;
    const bgPadding = 4;

    // Render relative to transformed group origin (0,0)
    // BUT we need to offset the label below the node radius
    const lx = 0;
    const ly = labelOffsetY;

    return (
        <Group transform={transform} opacity={labelOpacity}>
            {/* Label Background Pill */}
            <RoundedRect
                x={lx - textWidth / 2 - bgPadding}
                y={ly - 10}
                width={textWidth + bgPadding * 2}
                height={14}
                r={4}
                color="rgba(0,0,0,0.6)"
            />
            {/* Label Text */}
            <Text
                x={lx - textWidth / 2}
                y={ly}
                text={node.name}
                font={font}
                color="white"
            />
        </Group>
    );
};
