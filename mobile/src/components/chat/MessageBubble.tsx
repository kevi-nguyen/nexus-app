import React, { memo } from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { User, Brain, Info } from 'lucide-react-native';
import { COLORS, SPACING, TYPOGRAPHY } from '../../theme';
import type { Message } from '../../types';

interface MessageBubbleProps {
    message: Message;
}

export const MessageBubble = memo<MessageBubbleProps>(({ message }) => {
    const { role } = message;

    // System messages have unique centered layout
    if (role === 'system') {
        return (
            <View style={styles.systemContainer}>
                <View style={styles.systemBubble}>
                    <Info size={14} color={COLORS.chat.systemIcon} style={styles.systemIcon} />
                    <Text style={styles.systemText}>{message.content}</Text>
                </View>
            </View>
        );
    }

    const isUser = role === 'user';

    return (
        <View style={[
            styles.container,
            isUser ? styles.userContainer : styles.assistantContainer
        ]}>
            <View style={[
                styles.avatar,
                isUser ? styles.userAvatar : styles.assistantAvatar
            ]}>
                {isUser
                    ? <User size={14} color={COLORS.chat.userIcon} />
                    : <Brain size={14} color={COLORS.chat.assistantIcon} />
                }
            </View>
            <Text style={[
                styles.text,
                isUser ? styles.userText : styles.assistantText
            ]}>
                {message.content}
            </Text>
        </View>
    );
});

const styles = StyleSheet.create({
    // User & Assistant message containers
    container: {
        flexDirection: 'row',
        alignItems: 'flex-end',
        marginBottom: SPACING.lg,
        maxWidth: '85%',
    },
    userContainer: {
        alignSelf: 'flex-end',
        flexDirection: 'row-reverse',
    },
    assistantContainer: {
        alignSelf: 'flex-start',
    },

    // Avatar styles
    avatar: {
        width: 28,
        height: 28,
        borderRadius: 14,
        alignItems: 'center',
        justifyContent: 'center',
        marginHorizontal: SPACING.sm,
    },
    userAvatar: {
        backgroundColor: 'rgba(79, 70, 229, 0.25)',
    },
    assistantAvatar: {
        backgroundColor: 'rgba(0, 210, 255, 0.15)',
    },

    // Text bubble styles
    text: {
        color: COLORS.text.primary,
        fontSize: TYPOGRAPHY.sizes.lg,
        padding: SPACING.md,
        borderRadius: 20,
        lineHeight: 22,
        overflow: 'hidden',
    },
    userText: {
        backgroundColor: COLORS.chat.userBubble,
        borderBottomRightRadius: 6,
        borderWidth: 1,
        borderColor: 'rgba(129, 140, 248, 0.4)',
    },
    assistantText: {
        backgroundColor: COLORS.chat.assistantBubble,
        borderBottomLeftRadius: 6,
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
    },

    // System message styles
    systemContainer: {
        alignItems: 'center',
        marginVertical: SPACING.md,
        paddingHorizontal: SPACING.lg,
    },
    systemBubble: {
        flexDirection: 'row',
        alignItems: 'center',
        backgroundColor: COLORS.chat.systemBubble,
        borderWidth: 1,
        borderColor: COLORS.chat.systemBorder,
        borderRadius: 20,
        paddingVertical: SPACING.sm,
        paddingHorizontal: SPACING.md,
    },
    systemIcon: {
        marginRight: SPACING.xs,
    },
    systemText: {
        color: COLORS.text.secondary,
        fontSize: TYPOGRAPHY.sizes.sm,
        fontStyle: 'italic',
    },
});
