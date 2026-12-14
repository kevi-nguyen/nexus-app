import { useSharedValue, useDerivedValue } from 'react-native-reanimated';
import { CAMERA } from '../theme';

export const useCamera = (width: number, height: number) => {
    const translateX = useSharedValue(0);
    const translateY = useSharedValue(0);
    const scale = useSharedValue(1);

    const transform = useDerivedValue(() => [
        { translateX: width / 2 + translateX.value },
        { translateY: height / 2 + translateY.value },
        { scale: scale.value },
        { translateX: -width / 2 },
        { translateY: -height / 2 }
    ]);

    const labelOpacity = useDerivedValue(() =>
        scale.value > CAMERA.labelVisibilityThreshold ? 0.6 : 0
    );

    return {
        translateX,
        translateY,
        scale,
        transform,
        labelOpacity
    };
};
