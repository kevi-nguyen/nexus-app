export interface Message {
    role: 'user' | 'assistant' | 'system';
    content: string;
}

export interface GraphEdgeProposal {
    id: string;
    source: string;
    target: string;
    type: 'FUELS' | 'BLOCKS' | 'BOOSTS' | 'ARCHIVES';
    metadata?: Record<string, unknown>;
}

export interface ConfidenceBreakdown {
    overall?: number;
    intent?: number;
    resolution?: number;
    slot_completeness?: number;
    conflict?: number;
    threshold?: number;
}

export interface EngineSuggestion {
    name: string;
    label: string;
    description: string;
    metadata: Record<string, unknown>;
}

export interface GraphUpdateProposal {
    confidence: 'high' | 'medium' | 'low';
    new_nodes: Array<{
        id: string;
        label: string; // "ANCHOR", "ENGINE", etc.
        name: string;
        description: string;
        properties: Record<string, unknown>;
        metadata: Record<string, unknown>;
        update_message: string | null;
    }>;
    new_edges?: GraphEdgeProposal[];
    updates: NodeUpdateProposal[];
    deletions: NodeDeleteProposal[];
    progress: ProgressProposal[];
    confidence_breakdown?: ConfidenceBreakdown;
    next_suggestions?: {
        engines?: EngineSuggestion[];
        distortions?: EngineSuggestion[];
    };
    follow_up_questions?: ClarificationQuestion[];
    missing_fields?: string[];
    reasoning: string;
}

export interface NodeUpdateProposal {
    target_node_id: string;
    target_node_name: string;
    new_name?: string;
    new_description?: string;
    new_label?: string;
    metadata_updates?: Record<string, unknown>;
    confidence_breakdown?: ConfidenceBreakdown;
    reasoning: string;
    message: string;
}

export interface NodeDeleteProposal {
    target_node_id: string;
    target_node_name: string;
    confidence_breakdown?: ConfidenceBreakdown;
    reasoning: string;
    message: string;
}

export interface ProgressProposal {
    target_node_id: string;
    target_node_name: string;
    progress_message: string;
    metadata?: Record<string, unknown>;
    confidence_breakdown?: ConfidenceBreakdown;
    reasoning: string;
    message: string;
}

export interface ClarificationQuestion {
    field: string;
    question: string;
    reason?: string;
    options?: string[];
}

export interface ClarificationPayload {
    questions: ClarificationQuestion[];
    missing_fields: string[];
    confidence_breakdown?: ConfidenceBreakdown;
    mode?: 'blocking' | 'after_create';
}
