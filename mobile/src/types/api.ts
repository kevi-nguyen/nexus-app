import type {
    Message,
    GraphUpdateProposal,
    NodeUpdateProposal,
    NodeDeleteProposal,
    ProgressProposal,
    ClarificationPayload,
} from './chat';

export interface ChatRequest {
    message: string;
    history: Message[];
}

export interface ChatResponse {
    response: string;
    proposal?: GraphUpdateProposal;
    update_proposal?: NodeUpdateProposal;
    delete_proposal?: NodeDeleteProposal;
    progress_proposal?: ProgressProposal;
    clarification?: ClarificationPayload;
}

export interface CommitRequest {
    nodes: Array<{
        id: string;
        label: string;
        properties: Record<string, unknown>;
    }>;
    edges: Array<{
        from: string;
        to: string;
        type: string;
    }>;
    reasoning: string;
}

export interface NodeUpdateRequest {
    name?: string;
    description?: string;
    label?: string;
    metadata?: Record<string, unknown>;
}
