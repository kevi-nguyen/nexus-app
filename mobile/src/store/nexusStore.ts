import { create } from 'zustand';
import type {
    Message,
    GraphUpdateProposal,
    NodeUpdateProposal,
    NodeDeleteProposal,
    ProgressProposal,
    GraphData,
    ClarificationPayload,
} from '../types';

interface NexusState {
    messages: Message[];
    graph: GraphData;
    pendingProposal: GraphUpdateProposal | null;
    pendingUpdate: NodeUpdateProposal | null;
    pendingDelete: NodeDeleteProposal | null;
    pendingProgress: ProgressProposal | null;
    pendingClarification: ClarificationPayload | null;
    loading: boolean;
    addMessage: (msg: Message) => void;
    setGraph: (graph: GraphData) => void;
    setProposal: (proposal: GraphUpdateProposal | null) => void;
    setUpdateProposal: (proposal: NodeUpdateProposal | null) => void;
    setDeleteProposal: (proposal: NodeDeleteProposal | null) => void;
    setProgressProposal: (proposal: ProgressProposal | null) => void;
    setClarification: (clarification: ClarificationPayload | null) => void;
    setLoading: (loading: boolean) => void;
}

export const useNexusStore = create<NexusState>((set) => ({
    messages: [],
    graph: { nodes: [], links: [] },
    pendingProposal: null,
    pendingUpdate: null,
    pendingDelete: null,
    pendingProgress: null,
    pendingClarification: null,
    loading: false,
    addMessage: (msg) => set((state) => ({
        messages: [...state.messages, msg].slice(-200),
    })),
    setGraph: (graph) => set({ graph }),
    setProposal: (proposal) => set({ pendingProposal: proposal }),
    setUpdateProposal: (proposal) => set({ pendingUpdate: proposal }),
    setDeleteProposal: (proposal) => set({ pendingDelete: proposal }),
    setProgressProposal: (proposal) => set({ pendingProgress: proposal }),
    setClarification: (clarification) => set({ pendingClarification: clarification }),
    setLoading: (loading) => set({ loading }),
}));

// Re-export types for backward compatibility
export type { Message, GraphUpdateProposal, GraphData };
