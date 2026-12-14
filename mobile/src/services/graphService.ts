import { api, endpoints } from '../api/network';
import type { GraphData, NodeDetail, NodeUpdateRequest, NodeListResponse, NodeListParams, NodeStats, TodayData, NodeSummary } from '../types';

// ─── Action Pipeline Types ─────────────────────────────────────────────────

export type ActionType =
    | 'create_node'
    | 'update_node'
    | 'delete_node'
    | 'create_edge'
    | 'delete_edge'
    | 'fire_engine'
    | 'inject_voltage'
    | 'stabilize_distortion'
    | 'log_progress'
    | 'add_note'
    | 'undo_action'
    | 'merge_nodes';

export interface ActionRequest {
    type: ActionType;
    payload: Record<string, unknown>;
    source?: 'ui' | 'chat' | 'api';
    actor?: string;
}

export interface ActionResponse {
    success: boolean;
    action_id: string;
    message: string;
    data?: Record<string, unknown>;
}

export interface ActionRecord {
    id: string;
    type: string;
    actor: string;
    timestamp: string;
    source: string;
    status: string;
    payload: Record<string, unknown>;
    result?: Record<string, unknown>;
    error?: string | null;
}

// ─── Service ────────────────────────────────────────────────────────────────

export class GraphService {
    // ── Unified Action Pipeline ─────────────────────────────────────────

    /**
     * Submit any action through the unified pipeline.
     */
    static async submitAction(req: ActionRequest): Promise<ActionResponse> {
        const response = await api.post<ActionResponse>('/actions', {
            ...req,
            source: req.source ?? 'ui',
            actor: req.actor ?? 'user',
        });
        return response.data;
    }

    /**
     * Fetch action history with optional filters.
     */
    static async fetchActionHistory(params?: {
        limit?: number;
        offset?: number;
        node_id?: string;
        action_type?: string;
        source?: string;
    }): Promise<ActionRecord[]> {
        const response = await api.get<ActionRecord[]>('/actions/history', { params });
        return response.data;
    }

    /**
     * Undo a previously executed action.
     */
    static async undoAction(actionId: string): Promise<ActionResponse> {
        const response = await api.post<ActionResponse>('/actions/undo', {
            action_id: actionId,
        });
        return response.data;
    }

    /**
     * Fetch the action timeline for a specific node.
     */
    static async fetchNodeTimeline(nodeId: string, limit = 100): Promise<ActionRecord[]> {
        const response = await api.get<ActionRecord[]>(
            `/actions/node/${nodeId}/timeline`,
            { params: { limit } }
        );
        return response.data;
    }

    // ── Graph Data (read-only) ──────────────────────────────────────────

    static async fetchGraph(): Promise<GraphData> {
        const response = await api.get<GraphData>(endpoints.graph);
        return response.data;
    }

    static async fetchNodeDetails(nodeId: string): Promise<NodeDetail> {
        const response = await api.get<NodeDetail>(`${endpoints.node}/${nodeId}`);
        return response.data;
    }

    // ── Node CRUD (now via action pipeline) ─────────────────────────────

    /**
     * Create a new node with full metadata support.
     */
    static async createNode(
        name: string,
        label: string,
        description: string,
        metadata?: Record<string, unknown>
    ): Promise<ActionResponse> {
        return GraphService.submitAction({
            type: 'create_node',
            payload: {
                name,
                label,
                description,
                metadata: metadata ?? {},
            },
        });
    }

    /**
     * Update an existing node's properties.
     */
    static async updateNode(
        nodeId: string,
        updates: NodeUpdateRequest
    ): Promise<ActionResponse> {
        return GraphService.submitAction({
            type: 'update_node',
            payload: {
                node_id: nodeId,
                ...updates,
            },
        });
    }

    /**
     * Delete (soft-archive) a node.
     */
    static async deleteNode(nodeId: string): Promise<ActionResponse> {
        return GraphService.submitAction({
            type: 'delete_node',
            payload: { node_id: nodeId },
        });
    }

    // ── Energy & Mechanics ──────────────────────────────────────────────

    /**
     * Log progress and boost voltage on a node.
     */
    static async logVoltage(
        nodeId: string,
        message: string,
        voltageBoost: number = 20
    ): Promise<ActionResponse> {
        return GraphService.submitAction({
            type: 'inject_voltage',
            payload: {
                node_id: nodeId,
                message,
                voltage_boost: voltageBoost,
            },
        });
    }

    /**
     * Fire an ENGINE node (increase RPM).
     */
    static async fireEngine(
        nodeId: string,
        message: string = 'Engine fired.'
    ): Promise<ActionResponse> {
        return GraphService.submitAction({
            type: 'fire_engine',
            payload: { node_id: nodeId, message },
        });
    }

    /**
     * Stabilize a DISTORTION node.
     */
    static async stabilizeDistortion(
        nodeId: string,
        solution: string
    ): Promise<ActionResponse> {
        return GraphService.submitAction({
            type: 'stabilize_distortion',
            payload: { node_id: nodeId, solution },
        });
    }

    /**
     * Create an edge between two nodes.
     */
    static async createEdge(
        source: string,
        target: string,
        relationType: string,
        metadata?: Record<string, unknown>
    ): Promise<ActionResponse> {
        return GraphService.submitAction({
            type: 'create_edge',
            payload: {
                source,
                target,
                relation_type: relationType,
                metadata: metadata ?? {},
            },
        });
    }

    /**
     * Merge two nodes by creating a relationship between them.
     */
    static async mergeNodes(
        source: string,
        target: string,
        relationType: string,
        metadata?: Record<string, unknown>
    ): Promise<ActionResponse> {
        return GraphService.submitAction({
            type: 'merge_nodes',
            payload: {
                source,
                target,
                relation_type: relationType,
                metadata: metadata ?? {},
            },
        });
    }

    /**
     * Delete an edge between two nodes.
     */
    static async deleteEdge(
        sourceId: string,
        targetId: string,
        relationType: string
    ): Promise<ActionResponse> {
        return GraphService.submitAction({
            type: 'delete_edge',
            payload: {
                source_id: sourceId,
                target_id: targetId,
                relation_type: relationType,
            },
        });
    }

    /**
     * Run due pulses (scheduled job).
     */
    static async runDuePulses(): Promise<{ success: boolean; executed: number; targets_updated: number; message: string }> {
        const response = await api.post<{
            success: boolean;
            executed: number;
            targets_updated: number;
            message: string;
        }>('/pulse/run-due', {});
        return response.data;
    }

    // ── Node List / Index ───────────────────────────────────────────────

    /**
     * Fetch a paginated, filtered, sorted list of nodes.
     */
    static async fetchNodeList(params?: NodeListParams): Promise<NodeListResponse> {
        const response = await api.get<NodeListResponse>(endpoints.nodes, { params });
        return response.data;
    }

    /**
     * Fetch aggregate graph statistics.
     */
    static async fetchNodeStats(): Promise<NodeStats> {
        const response = await api.get<NodeStats>(endpoints.nodesStats);
        return response.data;
    }

    /**
     * Fetch today's attention items.
     */
    static async fetchTodayNodes(): Promise<TodayData> {
        const response = await api.get<TodayData>(endpoints.nodesToday);
        return response.data;
    }

    /**
     * Fetch a single node summary with relation count.
     */
    static async fetchNodeSummary(nodeId: string): Promise<NodeSummary> {
        const response = await api.get<NodeSummary>(`${endpoints.nodes}/${nodeId}/summary`);
        return response.data;
    }

    // ── Inline Actions ──────────────────────────────────────────────────

    /**
     * Fire an engine node (convenience route).
     */
    static async fireNode(nodeId: string, message = 'Engine fired.'): Promise<ActionResponse> {
        const response = await api.post<ActionResponse>(`${endpoints.nodes}/${nodeId}/fire`, { message });
        return response.data;
    }

    /**
     * Inject voltage into any node (convenience route).
     */
    static async injectNode(nodeId: string, message = 'Voltage injected.', voltageBoost = 20): Promise<ActionResponse> {
        const response = await api.post<ActionResponse>(`${endpoints.nodes}/${nodeId}/inject`, {
            message,
            voltage_boost: voltageBoost,
        });
        return response.data;
    }

    /**
     * Log progress on a node (convenience route).
     */
    static async logNode(nodeId: string, message: string, voltageBoost = 20): Promise<ActionResponse> {
        const response = await api.post<ActionResponse>(`${endpoints.nodes}/${nodeId}/log`, {
            message,
            voltage_boost: voltageBoost,
        });
        return response.data;
    }

    // ── Bulk Operations ─────────────────────────────────────────────────

    /**
     * Archive multiple nodes.
     */
    static async bulkArchive(nodeIds: string[]): Promise<{ success: boolean; results: Array<{ node_id: string; success: boolean; message: string }> }> {
        const response = await api.post(endpoints.nodesBulkArchive, { node_ids: nodeIds });
        return response.data;
    }

    /**
     * Delete multiple nodes.
     */
    static async bulkDelete(nodeIds: string[]): Promise<{ success: boolean; results: Array<{ node_id: string; success: boolean; message: string }> }> {
        const response = await api.post(endpoints.nodesBulkDelete, { node_ids: nodeIds });
        return response.data;
    }

    /**
     * Update properties on multiple nodes.
     */
    static async bulkUpdate(
        nodeIds: string[],
        updates: Record<string, unknown>
    ): Promise<{ success: boolean; results: Array<{ node_id: string; success: boolean; message: string }> }> {
        const response = await api.post(endpoints.nodesBulkUpdate, { node_ids: nodeIds, updates });
        return response.data;
    }
}
