import React, { useState } from 'react';
import { View, Text, StyleSheet, TouchableOpacity, LayoutAnimation, Platform, UIManager } from 'react-native';
import { ChevronDown, ChevronUp, Layers } from 'lucide-react-native';
import { COLORS, SPACING, TYPOGRAPHY } from '../../theme';

if (Platform.OS === 'android') {
    if (UIManager.setLayoutAnimationEnabledExperimental) {
        UIManager.setLayoutAnimationEnabledExperimental(true);
    }
}

interface LegendProps {
    categories: Record<string, string>;
}

export const GraphLegend: React.FC<LegendProps> = ({ categories }) => {
    const [expanded, setExpanded] = useState(false);

    const toggleExpand = () => {
        LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut);
        setExpanded(!expanded);
    };

    return (
        <View style={styles.container}>
            <TouchableOpacity
                style={styles.header}
                onPress={toggleExpand}
                activeOpacity={0.7}
            >
                <View style={styles.headerTitle}>
                    <Layers size={14} color={COLORS.text.secondary} />
                    <Text style={styles.titleText}>LEGEND</Text>
                </View>
                {expanded ? (
                    <ChevronUp size={16} color={COLORS.text.secondary} />
                ) : (
                    <ChevronDown size={16} color={COLORS.text.secondary} />
                )}
            </TouchableOpacity>

            {expanded && (
                <View style={styles.list}>
                    {Object.entries(categories).slice(0, 10).map(([label, color]) => (
                        <View key={label} style={styles.item}>
                            <View style={[styles.dot, { backgroundColor: color }]} />
                            <Text style={styles.text}>{label.toUpperCase()}</Text>
                        </View>
                    ))}
                </View>
            )}
        </View>
    );
};

const styles = StyleSheet.create({
    container: {
        position: 'absolute',
        top: 60,
        left: SPACING.lg,
        backgroundColor: 'rgba(15, 15, 18, 0.6)', // More transparent
        borderRadius: 12,
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.1)',
        overflow: 'hidden',
        minWidth: 120,
    },
    header: {
        flexDirection: 'row',
        alignItems: 'center',
        justifyContent: 'space-between',
        paddingVertical: SPACING.sm,
        paddingHorizontal: SPACING.md,
    },
    headerTitle: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: 6,
    },
    titleText: {
        color: COLORS.text.secondary,
        fontSize: 10,
        fontWeight: 'bold',
        letterSpacing: 1,
    },
    list: {
        paddingHorizontal: SPACING.md,
        paddingBottom: SPACING.sm,
        gap: 8, // Increased gap for better touch targets/readability if needed, though this is visual
    },
    item: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: SPACING.sm,
    },
    dot: {
        width: 8,
        height: 8,
        borderRadius: 4,
    },
    text: {
        color: COLORS.text.primary,
        fontSize: 11,
        fontWeight: '600',
        letterSpacing: 0.5,
    },
});
