import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { COLORS, SPACING, TYPOGRAPHY } from '../../theme';

export const GraphGuide: React.FC = () => (
    <View style={styles.container}>
        <Text style={styles.text}>Drag to Pan • Pinch to Zoom</Text>
    </View>
);

const styles = StyleSheet.create({
    container: {
        position: 'absolute',
        bottom: 50,
        width: '100%',
        alignItems: 'center',
    },
    text: {
        color: COLORS.text.dim,
        fontSize: TYPOGRAPHY.sizes.sm,
    },
});
