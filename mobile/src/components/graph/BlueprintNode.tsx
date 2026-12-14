import React, { useMemo, useEffect } from 'react';
import {
    Group,
    Circle,
    Path,
    Skia,
    BlurMask,
} from '@shopify/react-native-skia';
import {
    useDerivedValue,
    useSharedValue,
    withRepeat,
    withTiming,
    withSequence,
    cancelAnimation,
    Easing,
    SharedValue,
} from 'react-native-reanimated';
import { calculateDecayedVoltage, COLORS } from '../../theme';

// ─── Colors (Synced to Theme) ────────────────────────
const ANCHOR_COLOR = COLORS.category.ANCHOR;
const ENGINE_COLOR_IDLE = COLORS.category.ENGINE;
const ENGINE_COLOR_ACTIVE = '#a3e635'; // Vibrant Lime Green for high RPM
const PULSE_COLOR = COLORS.category.PULSE;
const DISTORTION_COLOR = COLORS.category.DISTORTION;
const ARCHIVE_COLOR = COLORS.category.ARCHIVE;

// ─── Sizes ───────────────────────────────────────────
const HEXAGON_RADIUS = 24;  // Slightly larger feature nodes
const GEAR_RADIUS = 20;
const PULSE_RADIUS = 10;
const DISTORTION_SIZE = 28;
const ARCHIVE_SIZE = 20;

interface BlueprintNodeProps {
    x?: number;
    y?: number;
    label: string;
    properties: any;
    isSelected?: boolean;
    clock: SharedValue<number>;
    id: string;
    positions: SharedValue<Record<string, { x: number; y: number }>>;
}

// ─── Path Factories ──────────────────────────────────
const createHexagonPath = (r: number) => {
    const path = Skia.Path.Make();
    for (let i = 0; i < 6; i++) {
        const angle = (Math.PI / 3) * i;
        const x = r * Math.cos(angle);
        const y = r * Math.sin(angle);
        if (i === 0) path.moveTo(x, y);
        else path.lineTo(x, y);
    }
    path.close();
    return path;
};

const createGearPath = (r: number, teeth: number = 8) => {
    const path = Skia.Path.Make();
    const outerR = r;
    const innerR = r * 0.75; // Deeper gear teeth
    const holeR = r * 0.35;
    for (let i = 0; i < teeth * 2; i++) {
        const angle = (Math.PI / teeth) * i;
        const radius = i % 2 === 0 ? outerR : innerR;
        const x = radius * Math.cos(angle);
        const y = radius * Math.sin(angle);
        if (i === 0) path.moveTo(x, y);
        else path.lineTo(x, y);
    }
    path.close();
    path.addCircle(0, 0, holeR);
    return path;
};

const createDiamondPath = (r: number) => {
    const path = Skia.Path.Make();
    path.moveTo(0, -r);
    path.lineTo(r, 0);
    path.lineTo(0, r);
    path.lineTo(-r, 0);
    path.close();
    return path;
};

const createTrianglePath = (r: number) => {
    const path = Skia.Path.Make();
    path.moveTo(0, -r);
    path.lineTo(r * Math.sqrt(3) / 2, r / 2);
    path.lineTo(-r * Math.sqrt(3) / 2, r / 2);
    path.close();
    return path;
};

export const BlueprintNode: React.FC<BlueprintNodeProps> = ({
    x: initialX = 0,
    y: initialY = 0,
    label,
    properties,
    isSelected = false,
    clock,
    id,
    positions,
}) => {
    // ─── Extract Metrics ─────────────────────────────
    const voltage = calculateDecayedVoltage(
        properties.effective_voltage ?? properties.voltage ?? 0,
        properties.updated_at
    );
    const rpm = properties.rpm || 0;
    const charge = properties.charge || 0;
    const severityRaw = properties.severity;
    const severity = typeof severityRaw === 'number' ? severityRaw :
        severityRaw === 'critical' ? 9 :
            severityRaw === 'high' ? 7 :
                severityRaw === 'medium' ? 5 :
                    severityRaw === 'low' ? 3 : 5;
    const isArchived = properties.archived || label === 'ARCHIVE';

    // ─── Animation Values ────────────────────────────
    const rotation = useSharedValue(0);
    const pulseOpacity = useSharedValue(1);
    const jitterX = useSharedValue(0);
    const jitterY = useSharedValue(0);

    // ─── Animation Logic ─────────────────────────────
    useEffect(() => {
        cancelAnimation(rotation);
        cancelAnimation(pulseOpacity);
        cancelAnimation(jitterX);
        cancelAnimation(jitterY);
        rotation.value = 0;
        pulseOpacity.value = 1;
        jitterX.value = 0;
        jitterY.value = 0;

        if (isArchived) {
            // ARCHIVE: No animations, static
            return;
        }

        if (label === 'ANCHOR') {
            // Slow, majestic rotation — speed influenced by voltage
            // Full voltage = 40s/rev, dead = 120s/rev
            const voltageFactor = Math.max(0.1, voltage / 100);
            const duration = Math.max(20000, 120000 - (voltageFactor * 80000));
            rotation.value = withRepeat(
                withTiming(2 * Math.PI, { duration, easing: Easing.linear }),
                -1, false
            );
        } else if (label === 'ENGINE') {
            // Gear spin speed directly driven by RPM
            // RPM 0 = 12s/rev (crawl), RPM 100 = 200ms/rev (blur)
            const duration = Math.max(200, 12000 - (rpm * 118));
            rotation.value = withRepeat(
                withTiming(2 * Math.PI, { duration, easing: Easing.linear }),
                -1, false
            );
        } else if (label === 'PULSE') {
            // Breathing animation — charge drives opacity range
            // High charge = bright pulse (0.9 → 1.0), low charge = dim pulse (0.3 → 0.6)
            const minOpacity = charge > 50 ? 0.7 : 0.3;
            const maxOpacity = charge > 50 ? 1.0 : 0.6;
            pulseOpacity.value = maxOpacity;
            pulseOpacity.value = withRepeat(
                withTiming(minOpacity, { duration: 1200, easing: Easing.inOut(Easing.sin) }),
                -1, true
            );
        } else if (label === 'DISTORTION') {
            // Jitter intensity driven by severity (0-10)
            const amplitude = Math.max(1, (severity / 10) * 4);
            const speed = Math.max(30, 80 - severity * 5);
            jitterX.value = withRepeat(
                withSequence(
                    withTiming(amplitude, { duration: speed }),
                    withTiming(-amplitude, { duration: speed }),
                    withTiming(0, { duration: speed })
                ), -1, true
            );
            jitterY.value = withRepeat(
                withSequence(
                    withTiming(-amplitude * 0.8, { duration: speed * 0.8 }),
                    withTiming(amplitude * 0.8, { duration: speed * 1.2 }),
                    withTiming(0, { duration: speed })
                ), -1, true
            );
        }
    }, [label, rpm, voltage, charge, severity, isArchived]);

    // ─── Transform ───────────────────────────────────
    const transform = useDerivedValue(() => {
        const pos = positions.value[id];
        const cx = (pos ? pos.x : initialX) + jitterX.value;
        const cy = (pos ? pos.y : initialY) + jitterY.value;
        return [
            { translateX: cx },
            { translateY: cy },
            { rotate: rotation.value },
        ];
    });

    // ─── Path & Color ────────────────────────────────
    const path = useMemo(() => {
        switch (label) {
            case 'ANCHOR': return createHexagonPath(HEXAGON_RADIUS);
            case 'ENGINE': return createGearPath(GEAR_RADIUS);
            case 'PULSE': return createDiamondPath(PULSE_RADIUS);
            case 'DISTORTION': return createTrianglePath(DISTORTION_SIZE / 2);
            case 'ARCHIVE': return Skia.Path.Make().addRect({
                x: -ARCHIVE_SIZE / 2, y: -ARCHIVE_SIZE / 2,
                width: ARCHIVE_SIZE, height: ARCHIVE_SIZE
            });
            default: return Skia.Path.Make().addCircle(0, 0, 10);
        }
    }, [label]);

    const color = useMemo(() => {
        if (isArchived) return ARCHIVE_COLOR;
        switch (label) {
            case 'ANCHOR': return ANCHOR_COLOR;
            case 'ENGINE': return rpm > 50 ? ENGINE_COLOR_ACTIVE : ENGINE_COLOR_IDLE;
            case 'PULSE': return PULSE_COLOR;
            case 'DISTORTION': return DISTORTION_COLOR;
            case 'ARCHIVE': return ARCHIVE_COLOR;
            default: return '#cccccc';
        }
    }, [label, rpm, isArchived]);

    // ─── Glow Parameters ─────────────────────────────
    const glowRadius = useMemo(() => {
        if (isArchived) return 0;
        switch (label) {
            case 'ANCHOR': return Math.max(0, (voltage / 100) * HEXAGON_RADIUS + 12);
            case 'ENGINE': return rpm > 80 ? GEAR_RADIUS + 14 : rpm > 40 ? GEAR_RADIUS + 6 : 0;
            case 'DISTORTION': return DISTORTION_SIZE / 2 + 10;
            default: return 0;
        }
    }, [label, voltage, rpm, isArchived]);

    const glowBlur = useMemo(() => {
        if (isArchived) return 0;
        switch (label) {
            case 'ANCHOR': return Math.max(2, (voltage / 100) * 14);
            case 'ENGINE': return rpm > 80 ? 10 : rpm > 40 ? 4 : 0;
            case 'DISTORTION': return 8;
            default: return 0;
        }
    }, [label, voltage, rpm, isArchived]);

    const glowOpacity = useMemo(() => {
        if (isArchived) return 0;
        switch (label) {
            case 'ANCHOR': return Math.max(0.15, voltage / 100 * 0.85);
            case 'ENGINE': return rpm > 80 ? 0.75 : rpm > 40 ? 0.4 : 0;
            case 'DISTORTION': return 0.65;
            default: return 0;
        }
    }, [label, voltage, rpm, isArchived]);

    // Stroke/Fill styles
    const strokeWidth = (label === 'ANCHOR' || label === 'ENGINE' || label === 'DISTORTION') ? 2.5 : 2;
    const style = (label === 'PULSE' || label === 'ARCHIVE') ? 'fill' : 'stroke';
    const nodeOpacity = isArchived ? 0.35 : 1;

    return (
        <Group transform={transform}>
            {/* Ambient Background Fill (Glassy interior for structure) */}
            {(label === 'ANCHOR' || label === 'ENGINE' || label === 'DISTORTION') && !isArchived && (
                <Path
                    path={path}
                    style="fill"
                    color={color}
                    opacity={0.08}
                />
            )}

            {/* Glow Ring — Voltage/RPM/Severity driven */}
            {glowRadius > 0 && (
                <Circle
                    cx={0} cy={0}
                    r={glowRadius}
                    color={color}
                    opacity={glowOpacity}
                >
                    <BlurMask blur={glowBlur} style="normal" />
                </Circle>
            )}

            {/* Main Outer Edge */}
            <Path
                path={path}
                style={style}
                strokeWidth={strokeWidth}
                color={color}
                opacity={label === 'PULSE' ? pulseOpacity : nodeOpacity}
            />

            {/* ANCHOR Inner Core Detail */}
            {label === 'ANCHOR' && !isArchived && (
                <Group>
                    <Path
                        path={createHexagonPath(HEXAGON_RADIUS - 8)}
                        style="stroke"
                        strokeWidth={1.5}
                        color={color}
                        opacity={Math.max(0.25, voltage / 100 * 0.8)}
                    />
                    {/* Tiny glowing core if maxed voltage */}
                    {voltage > 90 && (
                        <Circle cx={0} cy={0} r={4} color="#ffffff" opacity={0.8}>
                            <BlurMask blur={3} style="normal" />
                        </Circle>
                    )}
                </Group>
            )}

            {/* ENGINE Overdrive Effect (RPM > 80) */}
            {label === 'ENGINE' && rpm > 80 && (
                <Group>
                    <Path
                        path={path}
                        style="stroke"
                        strokeWidth={3}
                        color={ENGINE_COLOR_ACTIVE}
                        opacity={0.7}
                    >
                        <BlurMask blur={5} style="normal" />
                    </Path>
                </Group>
            )}

            {/* ENGINE center dot — glows when active */}
            {label === 'ENGINE' && rpm > 0 && (
                <Circle
                    cx={0} cy={0}
                    r={4}
                    color={rpm > 50 ? ENGINE_COLOR_ACTIVE : ENGINE_COLOR_IDLE}
                    opacity={Math.min(1, rpm / 60)}
                />
            )}

            {/* DISTORTION Inner Core */}
            {label === 'DISTORTION' && (
                <Group>
                    <Circle
                        cx={0} cy={0}
                        r={DISTORTION_SIZE / 2 + 6}
                        color={DISTORTION_COLOR}
                        opacity={0.2}
                    >
                        <BlurMask blur={8} style="normal" />
                    </Circle>
                    {/* Hard jagged core */}
                    <Path
                        path={createTrianglePath(DISTORTION_SIZE / 3)}
                        style="fill"
                        color={DISTORTION_COLOR}
                        opacity={0.8}
                    />
                </Group>
            )}

            {/* Selection Highlight (Bright halo) */}
            {isSelected && (
                <Circle cx={0} cy={0} r={HEXAGON_RADIUS + 14} style="stroke" strokeWidth={1.5} color="#ffffff" opacity={0.6}>
                    <BlurMask blur={3} style="normal" />
                </Circle>
            )}
        </Group>
    );
};
