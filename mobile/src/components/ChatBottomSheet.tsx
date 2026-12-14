import React, { useMemo, useRef, useCallback, useEffect, useState } from 'react';
import { View, Text, StyleSheet, TouchableOpacity, Platform } from 'react-native';
import BottomSheet, { BottomSheetFlatList, BottomSheetTextInput, BottomSheetFooter, BottomSheetFooterProps } from '@gorhom/bottom-sheet';
import { ChevronDown, Send } from 'lucide-react-native';
import { useNexusStore } from '../store/nexusStore';
import { ChatService, GraphService } from '../services';
import { MessageBubble, ProposalCard } from './chat';
import { COLORS, SPACING, TYPOGRAPHY } from '../theme';
import type { Message } from '../types';

interface ChatProps {
    visible: boolean;
    onClose: () => void;
}

// Memoized input component that accesses store at send-time to avoid re-renders
interface ChatInputProps {
    loading: boolean;
    setLoading: (loading: boolean) => void;
}

const ChatInput: React.FC<ChatInputProps> = React.memo(({ loading, setLoading }) => {
    const [input, setInput] = useState('');

    const handleSend = useCallback(async () => {
        if (!input.trim() || loading) return;
        const msg = input;
        setInput('');

        // Access store at send-time to get current messages without subscribing to changes
        const {
            messages,
            addMessage,
            setProposal,
            setUpdateProposal,
            setDeleteProposal,
            setProgressProposal,
            setClarification,
        } = useNexusStore.getState();

        const userMsg: Message = { role: 'user', content: msg };
        addMessage(userMsg);
        setLoading(true);

        try {
            const res = await ChatService.sendMessage(msg, messages);
            addMessage({ role: 'assistant', content: res.response });
            if (res.proposal && (res.proposal as any).type !== 'clarification') {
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
            if (res.clarification) {
                setClarification(res.clarification);
            } else {
                setClarification(null);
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
    }, [input, loading, setLoading]);

    return (
        <View style={styles.inputContainer}>
            <BottomSheetTextInput
                style={styles.input}
                value={input}
                onChangeText={setInput}
                placeholder="Type a thought..."
                placeholderTextColor={COLORS.text.placeholder}
            />
            <TouchableOpacity
                style={[styles.sendButton, (!input.trim() || loading) && styles.sendButtonDisabled]}
                onPress={handleSend}
                disabled={loading || !input.trim()}
            >
                <Send size={18} color="#fff" />
            </TouchableOpacity>
        </View>
    );
});

export const ChatBottomSheet: React.FC<ChatProps> = ({ visible, onClose }) => {
    const {
        messages,
        addMessage,
        pendingProposal,
        pendingUpdate,
        pendingDelete,
        pendingProgress,
        pendingClarification,
        setProposal,
        setUpdateProposal,
        setDeleteProposal,
        setProgressProposal,
        setClarification,
        setGraph,
        loading,
        setLoading
    } = useNexusStore();
    const bottomSheetRef = useRef<BottomSheet>(null);
    const flatListRef = useRef<any>(null);

    const snapPoints = useMemo(() => ['75%', '95%'], []);

    // Auto-scroll to bottom when messages change
    useEffect(() => {
        if (messages.length > 0) {
            setTimeout(() => {
                flatListRef.current?.scrollToEnd({ animated: true });
            }, 100);
        }
    }, [messages]);

    // Control sheet via ref when visible prop changes
    useEffect(() => {
        if (visible) {
            bottomSheetRef.current?.snapToIndex(1);
        } else {
            bottomSheetRef.current?.close();
        }
    }, [visible]);

    const handleSheetChanges = useCallback((index: number) => {
        if (index === -1) {
            onClose();
        }
    }, [onClose]);

    const handleApprove = async (modifiedProposal?: any) => {
        const proposalToCommit = modifiedProposal || pendingProposal;
        if (!proposalToCommit) return;

        setLoading(true);
        try {
            await ChatService.commitProposal(proposalToCommit);
            addMessage({ role: 'system', content: "Successfully fused with your knowledge graph." });
            setProposal(null);
            setClarification(null);

            const updatedGraph = await GraphService.fetchGraph();
            setGraph(updatedGraph);
        } catch (err) {
            addMessage({ role: 'system', content: "Synapse failure: Could not update graph." });
        } finally {
            setLoading(false);
        }
    };

    const handleApproveUpdate = async () => {
        if (!pendingUpdate) return;
        setLoading(true);
        try {
            await ChatService.commitUpdate(pendingUpdate);
            addMessage({ role: 'system', content: "Node updated successfully." });
            setUpdateProposal(null);
            setClarification(null);

            const updatedGraph = await GraphService.fetchGraph();
            setGraph(updatedGraph);
        } catch (err) {
            addMessage({ role: 'system', content: "Update failed." });
        } finally {
            setLoading(false);
        }
    };

    const handleApproveDelete = async () => {
        if (!pendingDelete) return;
        setLoading(true);
        try {
            await ChatService.commitDelete(pendingDelete);
            addMessage({ role: 'system', content: "Node deleted successfully." });
            setDeleteProposal(null);
            setClarification(null);

            const updatedGraph = await GraphService.fetchGraph();
            setGraph(updatedGraph);
        } catch (err) {
            addMessage({ role: 'system', content: "Deletion failed." });
        } finally {
            setLoading(false);
        }
    };

    const handleApproveProgress = async () => {
        if (!pendingProgress) return;
        setLoading(true);
        try {
            await ChatService.commitProgress(pendingProgress);
            addMessage({ role: 'system', content: "Progress logged successfully." });
            setProgressProposal(null);
            setClarification(null);
        } catch (err: any) {
            console.error('Progress commit error:', err);
            const errorMsg = err.response?.data?.detail || err.message || "Unknown error";
            addMessage({ role: 'system', content: `Progress logging failed: ${errorMsg}` });
        } finally {
            setLoading(false);
        }
    };

    const renderMessage = ({ item }: { item: Message }) => (
        <MessageBubble message={item} />
    );

    const renderClarification = () => {
        if (!pendingClarification || pendingClarification.questions?.length <= 0) {
            return null;
        }
        const isAfterCreate = pendingClarification.mode === 'after_create';
        return (
            <View style={styles.clarifyCard}>
                <Text style={styles.clarifyTitle}>
                    {isAfterCreate ? 'AFTER CREATION, HELP ME FILL THESE IN' : 'CLARIFICATION NEEDED'}
                </Text>
                {pendingClarification.questions.slice(0, 3).map((q, idx) => (
                    <Text key={`${q.field}-${idx}`} style={styles.clarifyQuestion}>
                        {idx + 1}. {q.question}
                    </Text>
                ))}
                {pendingClarification.missing_fields?.length > 0 && (
                    <Text style={styles.clarifyMissing}>
                        Missing: {pendingClarification.missing_fields.join(', ')}
                    </Text>
                )}
            </View>
        );
    };

    const renderProposalCard = () => {
        if (pendingProposal) {
            return (
                <ProposalCard
                    proposal={pendingProposal}
                    type="create"
                    onApprove={handleApprove}
                    onReject={() => setProposal(null)}
                    loading={loading}
                />
            );
        }
        if (pendingUpdate) {
            return (
                <ProposalCard
                    proposal={pendingUpdate}
                    type="update"
                    onApprove={handleApproveUpdate}
                    onReject={() => setUpdateProposal(null)}
                    loading={loading}
                />
            );
        }
        if (pendingDelete) {
            return (
                <ProposalCard
                    proposal={pendingDelete}
                    type="delete"
                    onApprove={handleApproveDelete}
                    onReject={() => setDeleteProposal(null)}
                    loading={loading}
                />
            );
        }
        if (pendingProgress) {
            return (
                <ProposalCard
                    proposal={pendingProgress}
                    type="progress"
                    onApprove={handleApproveProgress}
                    onReject={() => setProgressProposal(null)}
                    loading={loading}
                />
            );
        }
        return null;
    };

    const renderProposal = () => {
        const proposalCard = renderProposalCard();
        const clarificationCard = renderClarification();
        if (!proposalCard && !clarificationCard) {
            return null;
        }
        if (!proposalCard) {
            return (
                clarificationCard
            );
        }
        return (
            <View>
                {proposalCard}
                {clarificationCard}
            </View>
        );
    };

    // Footer component with stabilized dependencies - ChatInput handles its own store access
    const renderFooter = useCallback(
        (props: BottomSheetFooterProps) => (
            <BottomSheetFooter {...props} bottomInset={Platform.OS === 'ios' ? 20 : 0}>
                <View style={styles.footerWrapper}>
                    <ChatInput
                        loading={loading}
                        setLoading={setLoading}
                    />
                </View>
            </BottomSheetFooter>
        ),
        [loading, setLoading]
    );

    return (
        <BottomSheet
            ref={bottomSheetRef}
            index={-1}
            snapPoints={snapPoints}
            enablePanDownToClose={true}
            onChange={handleSheetChanges}
            backgroundStyle={styles.bottomSheetBackground}
            handleIndicatorStyle={styles.handleIndicator}
            keyboardBehavior="extend"
            keyboardBlurBehavior="restore"
            footerComponent={renderFooter}
        >
            <View style={styles.contentContainer}>
                {/* Header */}
                <View style={styles.header}>
                    <Text style={styles.headerTitle}>NEXUS COMPANION</Text>
                    <TouchableOpacity
                        onPress={onClose}
                        style={styles.closeButton}
                        activeOpacity={0.7}
                        hitSlop={{ top: 20, bottom: 20, left: 20, right: 20 }}
                    >
                        <ChevronDown size={24} color="rgba(255,255,255,0.7)" />
                    </TouchableOpacity>
                </View>

                {/* Messages List */}
                <BottomSheetFlatList
                    ref={flatListRef}
                    data={messages}
                    keyExtractor={(item: Message, index: number) => index.toString()}
                    renderItem={renderMessage}
                    contentContainerStyle={styles.listContent}
                    ListFooterComponent={renderProposal()}
                    showsVerticalScrollIndicator={false}
                />
            </View>
        </BottomSheet>
    );
};

// Height of footer for padding calculation
const FOOTER_HEIGHT = 80;

const styles = StyleSheet.create({
    bottomSheetBackground: {
        backgroundColor: 'rgba(9, 9, 11, 0.85)',
        borderTopLeftRadius: 32,
        borderTopRightRadius: 32,
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
        overflow: 'hidden',
    },
    handleIndicator: {
        backgroundColor: 'rgba(255, 255, 255, 0.2)',
        width: 48,
        height: 5,
    },
    contentContainer: {
        flex: 1,
    },
    header: {
        flexDirection: 'row',
        alignItems: 'center',
        justifyContent: 'center',
        paddingHorizontal: SPACING.lg,
        paddingTop: SPACING.md,
        paddingBottom: SPACING.lg,
        position: 'relative',
        borderBottomWidth: 1,
        borderBottomColor: 'rgba(255, 255, 255, 0.05)',
    },
    headerTitle: {
        color: COLORS.text.primary,
        fontSize: TYPOGRAPHY.sizes.md,
        fontWeight: '800',
        letterSpacing: 2,
    },
    closeButton: {
        position: 'absolute',
        right: SPACING.lg,
        padding: 5,
        zIndex: 10,
        backgroundColor: 'rgba(255, 255, 255, 0.05)',
        borderRadius: 12,
    },
    listContent: {
        paddingHorizontal: SPACING.lg,
        paddingBottom: FOOTER_HEIGHT + SPACING.lg,
        paddingTop: SPACING.md,
    },
    footerWrapper: {
        paddingHorizontal: SPACING.lg,
        paddingTop: SPACING.md,
        paddingBottom: SPACING.sm,
    },
    clarifyCard: {
        borderRadius: 16,
        borderWidth: 1,
        borderColor: 'rgba(6, 182, 212, 0.3)',
        backgroundColor: 'rgba(6, 182, 212, 0.05)',
        padding: SPACING.xl,
        marginTop: SPACING.md,
        gap: SPACING.sm,
    },
    clarifyTitle: {
        color: COLORS.accent.cyan,
        fontSize: TYPOGRAPHY.sizes.sm,
        fontWeight: '800',
        letterSpacing: 1,
    },
    clarifyQuestion: {
        color: COLORS.text.primary,
        fontSize: TYPOGRAPHY.sizes.md,
        lineHeight: 22,
        fontWeight: '500',
    },
    clarifyMissing: {
        color: COLORS.text.secondary,
        fontSize: TYPOGRAPHY.sizes.sm,
        fontStyle: 'italic',
        marginTop: SPACING.xs,
    },
    inputContainer: {
        flexDirection: 'row',
        backgroundColor: 'rgba(255, 255, 255, 0.03)',
        borderRadius: 24,
        paddingVertical: 6,
        paddingHorizontal: 8,
        alignItems: 'center',
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
    },
    input: {
        flex: 1,
        color: COLORS.text.primary,
        paddingHorizontal: 16,
        height: 44,
        fontSize: 16,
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
    sendButtonDisabled: {
        opacity: 0.5,
        backgroundColor: 'rgba(255, 255, 255, 0.1)',
    },
});
