export const PHYSICS = {
    chargeStrength: -35,    // Repulsion between nodes (Reduced to bring them closer)
    linkDistance: 120,        // Preferred distance for links (Reduced)
    pollInterval: 30000,     // 30 seconds
    simulationCenter: {
        x: 0.5,
        y: 0.5,
    },
    decayRate: 20,           // Legacy fallback only (backend is authoritative)
};

export const CAMERA = {
    minScale: 0.1,           // Deep zoom to see isolated nodes
    maxScale: 4,             // Close up details
    labelVisibilityThreshold: 0.5, // Show labels earlier
};

/**
 * Backend-authoritative voltage projection.
 * Keeps compatibility with older call sites while preventing client-side drift.
 */
export const calculateDecayedVoltage = (storedVoltage: number, updatedAt?: string): number => {
    void updatedAt;
    const val = Math.max(0, Number(storedVoltage) || 0);
    return Math.round(val * 10) / 10;
};
