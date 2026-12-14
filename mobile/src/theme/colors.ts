export const COLORS = {
    background: {
        primary: '#09090B',  // Deeper cosmic void
        secondary: '#18181B', // Slightly lifted surface
        elevated: 'rgba(0,0,0,0.6)',
    },
    text: {
        primary: 'rgba(255,255,255,0.92)',
        secondary: 'rgba(255,255,255,0.65)',
        tertiary: 'rgba(255,255,255,0.45)',
        dim: 'rgba(255,255,255,0.25)',
        placeholder: 'rgba(255,255,255,0.35)',
    },
    accent: {
        primary: '#3b82f6',
        cyan: '#06b6d4',
        muted: 'rgba(59, 130, 246, 0.15)',
        mutedBorder: 'rgba(59, 130, 246, 0.3)',
    },
    // Voltage-based reactor colors
    voltage: {
        dead: '#1e1b4b',      // Dark violet - 0% voltage
        low: '#4c1d95',       // Violet - neglected (<30%)
        medium: '#0ea5e9',    // Light Blue - active (30-70%)
        high: '#2dd4bf',      // Teal - very active (>70%)
        surge: '#ffffff',     // White - injection flash
    },
    semantic: {
        warning: '#f59e0b',         // Dynamic Yellow
        warningBg: 'rgba(245, 158, 11, 0.08)',
        warningBorder: 'rgba(245, 158, 11, 0.25)',
        warningButton: '#d97706',
        danger: '#ef4444',          // Vibrant Red
        dangerBg: 'rgba(239, 68, 68, 0.08)',
        dangerBorder: 'rgba(239, 68, 68, 0.25)',
    },
    category: {
        ANCHOR: '#06b6d4',      // Intense Cyan
        ENGINE: '#f97316',      // Electric Orange
        PULSE: '#c084fc',       // Bright Violet
        ARCHIVE: '#3b82f6',     // Cool Blue
        DISTORTION: '#f43f5e',  // Neon Rose/Red
        default: '#94a3b8',
    } as Record<string, string>,
    border: 'rgba(255,255,255,0.08)',
    shadow: '#000000',
    link: 'rgba(255, 255, 255, 0.35)', // Adjusted for base wire connections
    chat: {
        userBubble: 'rgba(99, 102, 241, 0.8)', // Indigo
        userIcon: '#818cf8',
        assistantBubble: 'rgba(255, 255, 255, 0.06)',
        assistantIcon: '#06b6d4',
        systemBubble: 'rgba(6, 182, 212, 0.08)',
        systemBorder: 'rgba(6, 182, 212, 0.3)',
        systemIcon: '#06b6d4',
    },
};


