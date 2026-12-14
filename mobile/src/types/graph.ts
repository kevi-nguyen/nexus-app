export interface Node {
    id: string;
    name: string;
    label: string;
    description?: string;
    created_at?: string;
    updated_at?: string;
    // System Blueprint properties
    voltage?: number;      // Universal charge level (0-100)
    progress?: number;     // Completion level (0.0-1.0)
    stability?: number;    // ANCHOR stability (0.0-1.0)
    rpm?: number;          // ENGINE speed (0-100+)
    charge?: number;       // PULSE charge (0-100)
    severity?: number | string;  // DISTORTION severity
    distortion_penalty?: number;
    effective_voltage?: number;
    metrics?: {
        input_energy?: number;
        output_energy?: number;
        net_energy?: number;
        bottleneck_score?: number;
        distortion_score?: number;
        effective_voltage?: number;
    };
    archived?: boolean;    // Whether node is archived
    properties?: Record<string, unknown>;
    x?: number;
    y?: number;
    vx?: number;
    vy?: number;
    fx?: number | null;
    fy?: number | null;
}

export interface NodeUpdate {
    timestamp: string;
    message: string;
    type: 'created' | 'progress' | 'updated' | 'completed';
}

export interface NodeDetail extends Node {
    metadata: Record<string, unknown>;
    updates: NodeUpdate[];
}

export interface Link {
    id?: string;
    source: string | Node;
    target: string | Node;
    type: string;
    weight?: number;
    flow?: {
        direction: 'source_to_target' | 'target_to_source';
        magnitude: number;
        efficiency: number;
        loss: number;
        blocked_factor: number;
    };
}

export interface GraphData {
    nodes: Node[];
    links: Link[];
}

// ─── List View Types ────────────────────────────────────────────────────────

export interface NodeSummary {
    id: string;
    type: string;
    name: string;
    description?: string;
    voltage: number;
    rpm: number;
    stability: number;
    penalty: number;
    status: string;
    relation_count: number;
    last_activity?: string;
    created_at?: string;
    updated_at?: string;
}

export interface NodeListResponse {
    items: NodeSummary[];
    total: number;
    limit: number;
    offset: number;
}

export interface NodeListParams {
    type?: string;
    status?: string;
    min_voltage?: number;
    max_voltage?: number;
    search?: string;
    sort?: string;
    order?: 'asc' | 'desc';
    limit?: number;
    offset?: number;
}

export interface NodeStats {
    total: number;
    by_type: Record<string, number>;
    by_status: Record<string, number>;
    avg_voltage: number;
    active_count: number;
    archived_count: number;
}

export interface TodayData {
    engines_due: NodeSummary[];
    unstable_anchors: NodeSummary[];
    active_distortions: NodeSummary[];
    recent_pulses: NodeSummary[];
}

export type TodaySectionKey = keyof TodayData;
