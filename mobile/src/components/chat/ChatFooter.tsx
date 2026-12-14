import React, { useState } from 'react';
import { View, StyleSheet, TouchableOpacity, Platform } from 'react-native';
import { BottomSheetFooter, BottomSheetTextInput, BottomSheetFooterProps } from '@gorhom/bottom-sheet';
import { Send } from 'lucide-react-native';
import { COLORS, SPACING, TYPOGRAPHY } from '../../theme';
import { ChatService } from '../../services';
import type { Message, GraphUpdateProposal, NodeUpdateProposal, NodeDeleteProposal, ProgressProposal } from '../../types';

interface ChatFooterProps extends BottomSheetFooterProps {
    messages: Message[];
    addMessage: (msg: Message) => void;
    loading: boolean;
    setLoading: (loading: boolean) => void;
    setProposal: (proposal: GraphUpdateProposal | null) => void;
    setUpdateProposal: (proposal: NodeUpdateProposal | null) => void;
    setDeleteProposal: (proposal: NodeDeleteProposal | null) => void;
    setProgressProposal: (proposal: ProgressProposal | null) => void;
}

export const ChatFooter = React.memo<ChatFooterProps>((props) => {
    const {
        messages,
        addMessage,
        loading,
        setLoading,
        setProposal,
        setUpdateProposal,
        setDeleteProposal,
        setProgressProposal,
        ...footerProps
    } = props;
    const [input, setInput] = useState('');

    const handleSend = async () => {
        if (!input.trim() || loading) return;
        const msg = input;
        setInput('');
        const userMsg: Message = { role: 'user', content: msg };
        addMessage(userMsg);
        setLoading(true);

        try {
            const res = await ChatService.sendMessage(msg, messages);
            addMessage({ role: 'assistant', content: res.response });
            if (res.proposal) {
                setProposal(res.proposal);
            }
            if (res.update_proposal) {
                setUpdateProposal(res.update_proposal);
            }
            if (res.delete_proposal) {
                setDeleteProposal(res.delete_proposal);
            }
            if (res.progress_proposal) {
                setProgressProposal(res.progress_proposal);
            }
        } catch (err: any) {
            console.error('Chat error:', err);
            addMessage({
                role: 'assistant',
                content: `Neural link lost: ${err.message || 'Check backend status'}.`
            });
        } finally {
            setLoading(false);
        }
    };

    return (
        <BottomSheetFooter {...footerProps} bottomInset={Platform.OS === 'ios' ? 20 : 0}>
            <View style={[styles.inputContainer, styles.footerContainer]}>
                <BottomSheetTextInput
                    style={styles.input}
                    value={input}
                    onChangeText={setInput}
                    placeholder="Type a thought..."
                    placeholderTextColor={COLORS.text.placeholder}
                />
                <TouchableOpacity
                    style={styles.sendButton}
                    onPress={handleSend}
                    disabled={loading || !input.trim()}
                >
                    <Send size={18} color="#fff" />
                </TouchableOpacity>
            </View>
        </BottomSheetFooter>
    );
});

const styles = StyleSheet.create({
    inputContainer: {
        flexDirection: 'row',
        backgroundColor: 'rgba(255,255,255,0.08)',
        borderRadius: 25,
        padding: 6,
        alignItems: 'center',
    },
    footerContainer: {
        marginHorizontal: SPACING.lg,
        marginBottom: SPACING.lg,
        backgroundColor: '#16161a',
        borderWidth: 1,
        borderColor: COLORS.border,
    },
    input: {
        flex: 1,
        color: '#fff',
        paddingHorizontal: 15,
        height: 44,
    },
    sendButton: {
        width: 36,
        height: 36,
        borderRadius: 18,
        backgroundColor: COLORS.accent.primary,
        alignItems: 'center',
        justifyContent: 'center',
        marginLeft: SPACING.sm,
    },
});
