import React from 'react';
import { StyleSheet, Dimensions, View } from 'react-native';
import {
    Canvas,
    Circle,
    BlurMask,
    vec,
    Group,
} from '@shopify/react-native-skia';
import {
    useSharedValue,
    withRepeat,
    withTiming,
    Easing,
    useDerivedValue,
} from 'react-native-reanimated';
import { COLORS } from '../theme';

const { width, height } = Dimensions.get('window');

interface Blob {
    id: number;
    baseX: number;
    baseY: number;
    radius: number;
    color: string;
    speed: number;
    amplitude: number;
}

// Define the blobs with their properties
const createBlobs = (): Blob[] => [
    {
        id: 1,
        baseX: width * 0.3,
        baseY: height * 0.2,
        radius: 180,
        color: COLORS.accent.cyan,
        speed: 8000,
        amplitude: 40,
    },
    {
        id: 2,
        baseX: width * 0.7,
        baseY: height * 0.6,
        radius: 200,
        color: COLORS.category.Habit, // Purple
        speed: 10000,
        amplitude: 50,
    },
    {
        id: 3,
        baseX: width * 0.5,
        baseY: height * 0.8,
        radius: 150,
        color: COLORS.category.Interest, // Coral/Red
        speed: 12000,
        amplitude: 35,
    },
];

const BLOBS = createBlobs();

export const AnimatedBackground: React.FC = () => {
    // Animation progress values for each blob
    const progress1 = useSharedValue(0);
    const progress2 = useSharedValue(0);
    const progress3 = useSharedValue(0);

    // Start animations on mount
    React.useEffect(() => {
        progress1.value = withRepeat(
            withTiming(1, { duration: BLOBS[0].speed, easing: Easing.inOut(Easing.sin) }),
            -1,
            true
        );
        progress2.value = withRepeat(
            withTiming(1, { duration: BLOBS[1].speed, easing: Easing.inOut(Easing.sin) }),
            -1,
            true
        );
        progress3.value = withRepeat(
            withTiming(1, { duration: BLOBS[2].speed, easing: Easing.inOut(Easing.sin) }),
            -1,
            true
        );
    }, []);

    // Derived positions for smooth animation
    const blob1Pos = useDerivedValue(() => {
        const offsetX = Math.sin(progress1.value * Math.PI * 2) * BLOBS[0].amplitude;
        const offsetY = Math.cos(progress1.value * Math.PI * 2) * BLOBS[0].amplitude;
        return vec(BLOBS[0].baseX + offsetX, BLOBS[0].baseY + offsetY);
    });

    const blob2Pos = useDerivedValue(() => {
        const offsetX = Math.cos(progress2.value * Math.PI * 2) * BLOBS[1].amplitude;
        const offsetY = Math.sin(progress2.value * Math.PI * 2) * BLOBS[1].amplitude;
        return vec(BLOBS[1].baseX + offsetX, BLOBS[1].baseY + offsetY);
    });

    const blob3Pos = useDerivedValue(() => {
        const offsetX = Math.sin(progress3.value * Math.PI * 2 + 1) * BLOBS[2].amplitude;
        const offsetY = Math.cos(progress3.value * Math.PI * 2 + 1) * BLOBS[2].amplitude;
        return vec(BLOBS[2].baseX + offsetX, BLOBS[2].baseY + offsetY);
    });

    return (
        <View style={styles.container} pointerEvents="none">
            <Canvas style={styles.canvas}>
                <Group opacity={0.12}>
                    {/* Blob 1 - Cyan */}
                    <Circle c={blob1Pos} r={BLOBS[0].radius} color={BLOBS[0].color}>
                        <BlurMask blur={80} style="normal" />
                    </Circle>

                    {/* Blob 2 - Purple */}
                    <Circle c={blob2Pos} r={BLOBS[1].radius} color={BLOBS[1].color}>
                        <BlurMask blur={100} style="normal" />
                    </Circle>

                    {/* Blob 3 - Coral */}
                    <Circle c={blob3Pos} r={BLOBS[2].radius} color={BLOBS[2].color}>
                        <BlurMask blur={70} style="normal" />
                    </Circle>
                </Group>
            </Canvas>
        </View>
    );
};

const styles = StyleSheet.create({
    container: {
        ...StyleSheet.absoluteFillObject,
        zIndex: 0,
    },
    canvas: {
        flex: 1,
    },
});
