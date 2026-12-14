import React, { useState, useEffect, useRef, useMemo, useCallback } from 'react';
import {
    View,
    Text,
    StyleSheet,
    TouchableOpacity,
    ActivityIndicator,
    Alert,
    Keyboard,
    ScrollView,
} from 'react-native';
import BottomSheet, { BottomSheetTextInput, BottomSheetView, BottomSheetBackdrop, BottomSheetScrollView } from '@gorhom/bottom-sheet';
import { X, Save, ChevronDown, Info } from 'lucide-react-native';
import { COLORS, SPACING, TYPOGRAPHY } from '../theme';
import type { NodeDetail, NodeUpdateRequest } from '../types';

interface NodeEditSheetProps {
    /** Node to edit, null for create mode */
    node: NodeDetail | null;
    /** Whether the sheet is visible */
    visible: boolean;
    /** Called when the sheet should close */
    onClose: () => void;
    /** Called after successful save */
    onSave: () => void;
    /** Create node function */
    onCreate: (name: string, label: string, description: string, metadata: Record<string, string>) => Promise<void>;
    /** Update node function */
    onUpdate: (nodeId: string, updates: NodeUpdateRequest) => Promise<void>;
}

const LABELS = ['ANCHOR', 'ENGINE', 'PULSE', 'DISTORTION', 'ARCHIVE'];

/**
 * Metadata field definitions per node type.
 * Each field has: key, label, placeholder, and required flag.
 */
const METADATA_FIELDS: Record<string, Array<{
    key: string;
    label: string;
    placeholder: string;
    required: boolean;
}>> = {
    ANCHOR: [
        { key: 'outcome', label: 'Outcome', placeholder: 'What does success look like?', required: true },
        { key: 'horizon', label: 'Horizon', placeholder: 'e.g. 3 months, 1 year', required: true },
        { key: 'success_metric', label: 'Success Metric', placeholder: 'How will you measure progress?', required: true },
    ],
    ENGINE: [
        { key: 'cadence', label: 'Cadence', placeholder: 'e.g. daily, 3x/week', required: true },
        { key: 'trigger', label: 'Trigger', placeholder: 'What starts this habit?', required: true },
        { key: 'effort', label: 'Effort', placeholder: 'e.g. low, medium, high', required: true },
    ],
    PULSE: [
        { key: 'context', label: 'Context', placeholder: 'Where did this thought come from?', required: false },
        { key: 'depth', label: 'Depth', placeholder: 'e.g. surface, deep, paradigm', required: false },
    ],
    DISTORTION: [
        { key: 'severity', label: 'Severity', placeholder: 'e.g. low, medium, high, critical', required: true },
        { key: 'trigger', label: 'Trigger', placeholder: 'What causes this distortion?', required: false },
        { key: 'impact', label: 'Impact', placeholder: 'What does this block or distort?', required: false },
    ],
    ARCHIVE: [
        { key: 'archive_reason', label: 'Archive Reason', placeholder: 'What is being preserved here?', required: true },
    ],
};

export const NodeEditSheet: React.FC<NodeEditSheetProps> = ({
    node,
    visible,
    onClose,
    onSave,
    onCreate,
    onUpdate,
}) => {
    const bottomSheetRef = useRef<BottomSheet>(null);
    const snapPoints = useMemo(() => ['92%'], []);

    const [name, setName] = useState('');
    const [label, setLabel] = useState('PULSE');
    const [description, setDescription] = useState('');
    const [metadata, setMetadata] = useState<Record<string, string>>({});
    const [showLabelPicker, setShowLabelPicker] = useState(false);
    const [saving, setSaving] = useState(false);

    const isEditMode = !!node;

    // Get metadata fields for current label
    const metadataFields = METADATA_FIELDS[label] || [];

    // Control sheet via ref when visible prop changes
    useEffect(() => {
        if (visible) {
            // Slight delay to ensure layout is ready
            setTimeout(() => {
                bottomSheetRef.current?.snapToIndex(0);
            }, 50);
        } else {
            bottomSheetRef.current?.close();
            Keyboard.dismiss();
        }
    }, [visible]);

    // Cleanup form when sheet closes/opens
    useEffect(() => {
        if (visible) {
            if (node) {
                setName(node.name || '');
                setLabel(node.label || 'PULSE');
                setDescription(node.description || '');
                // Load existing metadata
                const existingMeta: Record<string, string> = {};
                if (node.metadata) {
                    for (const [k, v] of Object.entries(node.metadata)) {
                        existingMeta[k] = String(v ?? '');
                    }
                }
                setMetadata(existingMeta);
            } else {
                setName('');
                setLabel('PULSE');
                setDescription('');
                setMetadata({});
            }
            setShowLabelPicker(false);
        }
    }, [visible, node]);

    // Reset metadata when label changes in create mode
    useEffect(() => {
        if (!isEditMode && visible) {
            // Keep existing values for shared fields, clear the rest
            setMetadata(prev => {
                const fields = METADATA_FIELDS[label] || [];
                const keepKeys = new Set(fields.map(f => f.key));
                const next: Record<string, string> = {};
                for (const f of fields) {
                    next[f.key] = prev[f.key] || '';
                }
                return next;
            });
        }
    }, [label, isEditMode, visible]);

    const handleSheetChanges = useCallback((index: number) => {
        if (index === -1) {
            onClose();
        }
    }, [onClose]);

    const renderBackdrop = useCallback(
        (props: any) => (
            <BottomSheetBackdrop
                {...props}
                appearsOnIndex={0}
                disappearsOnIndex={-1}
                opacity={0.7}
            />
        ),
        []
    );

    const updateMetadataField = (key: string, value: string) => {
        setMetadata(prev => ({ ...prev, [key]: value }));
    };

    const handleSave = async () => {
        if (!name.trim()) {
            Alert.alert('Error', 'Node name is required');
            return;
        }

        // Validate required metadata
        const fields = METADATA_FIELDS[label] || [];
        const missingRequired = fields.filter(f => f.required && !metadata[f.key]?.trim());
        if (!isEditMode && missingRequired.length > 0) {
            Alert.alert(
                'Missing Fields',
                `Please fill in: ${missingRequired.map(f => f.label).join(', ')}`
            );
            return;
        }

        setSaving(true);
        try {
            if (isEditMode && node) {
                const updates: NodeUpdateRequest = {};
                if (name !== node.name) updates.name = name;
                if (label !== node.label) updates.label = label;
                if (description !== node.description) updates.description = description;

                // Include metadata changes
                const hasMetaChanges = Object.keys(metadata).some(
                    k => metadata[k] !== String(node.metadata?.[k] ?? '')
                );
                if (hasMetaChanges) {
                    // Only send non-empty metadata values
                    const cleanMeta: Record<string, unknown> = {};
                    for (const [k, v] of Object.entries(metadata)) {
                        if (v.trim()) cleanMeta[k] = v.trim();
                    }
                    updates.metadata = cleanMeta;
                }

                await onUpdate(node.id, updates);
            } else {
                // Clean metadata — only send non-empty values
                const cleanMeta: Record<string, string> = {};
                for (const [k, v] of Object.entries(metadata)) {
                    if (v.trim()) cleanMeta[k] = v.trim();
                }
                await onCreate(name.trim(), label, description.trim(), cleanMeta);
            }
            onSave();
            onClose();
        } catch (error: any) {
            Alert.alert('Error', error.message || 'Failed to save node');
        } finally {
            setSaving(false);
        }
    };

    return (
        <BottomSheet
            ref={bottomSheetRef}
            index={-1}
            snapPoints={snapPoints}
            enablePanDownToClose={true}
            onChange={handleSheetChanges}
            backdropComponent={renderBackdrop}
            backgroundStyle={styles.bottomSheetBackground}
            handleIndicatorStyle={styles.handleIndicator}
            keyboardBehavior="interactive"
            keyboardBlurBehavior="restore"
            android_keyboardInputMode="adjustResize"
        >
            <BottomSheetScrollView
                style={styles.scrollContainer}
                contentContainerStyle={styles.contentContainer}
                keyboardShouldPersistTaps="handled"
            >
                {/* Header */}
                <View style={styles.header}>
                    <Text style={styles.title}>
                        {isEditMode ? 'Edit Node' : 'Create Node'}
                    </Text>
                    <TouchableOpacity onPress={onClose} style={styles.closeButton}>
                        <X color={COLORS.text.primary} size={24} />
                    </TouchableOpacity>
                </View>

                {/* Name Input */}
                <View style={styles.inputGroup}>
                    <Text style={styles.label}>Name *</Text>
                    <BottomSheetTextInput
                        style={styles.input}
                        value={name}
                        onChangeText={setName}
                        placeholder="Enter node name"
                        placeholderTextColor={COLORS.text.placeholder}
                    />
                </View>

                {/* Label Picker */}
                <View style={styles.inputGroup}>
                    <Text style={styles.label}>Type</Text>
                    <TouchableOpacity
                        style={styles.pickerButton}
                        onPress={() => setShowLabelPicker(!showLabelPicker)}
                    >
                        <View style={styles.labelPreview}>
                            <View
                                style={[
                                    styles.labelDot,
                                    { backgroundColor: COLORS.category[label] || COLORS.category.default }
                                ]}
                            />
                            <Text style={styles.pickerText}>{label}</Text>
                        </View>
                        <ChevronDown
                            color={COLORS.text.secondary}
                            size={20}
                            style={{ transform: [{ rotate: showLabelPicker ? '180deg' : '0deg' }] }}
                        />
                    </TouchableOpacity>

                    {showLabelPicker && (
                        <View style={styles.labelOptions}>
                            {LABELS.map((l) => (
                                <TouchableOpacity
                                    key={l}
                                    style={[
                                        styles.labelOption,
                                        label === l && styles.labelOptionSelected
                                    ]}
                                    onPress={() => {
                                        setLabel(l);
                                        setShowLabelPicker(false);
                                    }}
                                >
                                    <View
                                        style={[
                                            styles.labelDot,
                                            { backgroundColor: COLORS.category[l] || COLORS.category.default }
                                        ]}
                                    />
                                    <Text style={[
                                        styles.labelOptionText,
                                        label === l && styles.labelOptionTextSelected
                                    ]}>
                                        {l}
                                    </Text>
                                </TouchableOpacity>
                            ))}
                        </View>
                    )}
                </View>

                {/* Description Input */}
                <View style={styles.inputGroup}>
                    <Text style={styles.label}>Description</Text>
                    <BottomSheetTextInput
                        style={[styles.input, styles.textArea]}
                        value={description}
                        onChangeText={setDescription}
                        placeholder="Enter description (optional)"
                        placeholderTextColor={COLORS.text.placeholder}
                        multiline
                        numberOfLines={3}
                        textAlignVertical="top"
                    />
                </View>

                {/* Metadata Fields — type-specific */}
                {metadataFields.length > 0 && (
                    <View style={styles.metadataSection}>
                        <View style={styles.metadataHeader}>
                            <Info color={COLORS.accent.cyan} size={16} />
                            <Text style={styles.metadataSectionTitle}>
                                {label} Properties
                            </Text>
                        </View>

                        {metadataFields.map((field) => (
                            <View key={field.key} style={styles.inputGroup}>
                                <Text style={styles.label}>
                                    {field.label} {field.required ? '*' : ''}
                                </Text>
                                <BottomSheetTextInput
                                    style={styles.input}
                                    value={metadata[field.key] || ''}
                                    onChangeText={(v) => updateMetadataField(field.key, v)}
                                    placeholder={field.placeholder}
                                    placeholderTextColor={COLORS.text.placeholder}
                                />
                            </View>
                        ))}
                    </View>
                )}

                {/* Actions */}
                <View style={styles.actions}>
                    <TouchableOpacity
                        style={styles.cancelButton}
                        onPress={onClose}
                        disabled={saving}
                    >
                        <Text style={styles.cancelButtonText}>Cancel</Text>
                    </TouchableOpacity>

                    <TouchableOpacity
                        style={[styles.saveButton, saving && styles.saveButtonDisabled]}
                        onPress={handleSave}
                        disabled={saving}
                    >
                        {saving ? (
                            <ActivityIndicator size="small" color="#fff" />
                        ) : (
                            <>
                                <Save color="#fff" size={18} />
                                <Text style={styles.saveButtonText}>
                                    {isEditMode ? 'Save Changes' : 'Create Node'}
                                </Text>
                            </>
                        )}
                    </TouchableOpacity>
                </View>
            </BottomSheetScrollView>
        </BottomSheet>
    );
};
const styles = StyleSheet.create({
    bottomSheetBackground: {
        backgroundColor: 'rgba(9, 9, 11, 0.85)',
        borderTopLeftRadius: 32,
        borderTopRightRadius: 32,
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
    },
    handleIndicator: {
        backgroundColor: 'rgba(255, 255, 255, 0.2)',
        width: 48,
        height: 5,
    },
    scrollContainer: {
        flex: 1,
    },
    contentContainer: {
        padding: SPACING.xl,
        paddingBottom: SPACING.xl * 2,
    },
    header: {
        flexDirection: 'row',
        justifyContent: 'space-between',
        alignItems: 'center',
        marginBottom: SPACING.xl,
        paddingBottom: SPACING.lg,
        borderBottomWidth: 1,
        borderBottomColor: 'rgba(255, 255, 255, 0.05)',
    },
    title: {
        fontSize: 26,
        fontWeight: '800',
        color: COLORS.text.primary,
        letterSpacing: -0.5,
    },
    closeButton: {
        padding: SPACING.xs,
        backgroundColor: 'rgba(255, 255, 255, 0.05)',
        borderRadius: 12,
    },
    inputGroup: {
        marginBottom: SPACING.xl,
    },
    label: {
        fontSize: 13,
        fontWeight: '600',
        color: COLORS.text.secondary,
        marginBottom: 10,
        textTransform: 'uppercase',
        letterSpacing: 0.5,
    },
    input: {
        backgroundColor: 'rgba(255, 255, 255, 0.03)',
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
        borderRadius: 16,
        padding: SPACING.lg,
        fontSize: 16,
        color: COLORS.text.primary,
    },
    textArea: {
        minHeight: 120,
        paddingTop: SPACING.lg,
    },
    pickerButton: {
        flexDirection: 'row',
        justifyContent: 'space-between',
        alignItems: 'center',
        backgroundColor: 'rgba(255, 255, 255, 0.03)',
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
        borderRadius: 16,
        padding: 16,
    },
    labelPreview: {
        flexDirection: 'row',
        alignItems: 'center',
    },
    pickerText: {
        fontSize: 16,
        fontWeight: '600',
        color: COLORS.text.primary,
        letterSpacing: 0.5,
    },
    labelDot: {
        width: 12,
        height: 12,
        borderRadius: 6,
        marginRight: SPACING.sm,
    },
    labelOptions: {
        marginTop: SPACING.sm,
        backgroundColor: 'rgba(24, 24, 27, 0.9)',
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.08)',
        borderRadius: 16,
        overflow: 'hidden',
    },
    labelOption: {
        flexDirection: 'row',
        alignItems: 'center',
        padding: 16,
        borderBottomWidth: 1,
        borderBottomColor: 'rgba(255, 255, 255, 0.05)',
    },
    labelOptionSelected: {
        backgroundColor: 'rgba(59, 130, 246, 0.1)',
    },
    labelOptionText: {
        fontSize: 16,
        color: COLORS.text.secondary,
        letterSpacing: 0.5,
    },
    labelOptionTextSelected: {
        fontWeight: '700',
        color: COLORS.text.primary,
    },
    metadataSection: {
        marginTop: SPACING.sm,
        marginBottom: SPACING.xl,
        padding: SPACING.lg,
        borderRadius: 16,
        backgroundColor: 'rgba(6, 182, 212, 0.05)',
        borderWidth: 1,
        borderColor: 'rgba(6, 182, 212, 0.15)',
    },
    metadataHeader: {
        flexDirection: 'row',
        alignItems: 'center',
        gap: SPACING.sm,
        marginBottom: SPACING.lg,
    },
    metadataSectionTitle: {
        fontSize: 14,
        fontWeight: '700',
        color: COLORS.accent.cyan,
        letterSpacing: 0.5,
        textTransform: 'uppercase',
    },
    actions: {
        flexDirection: 'row',
        paddingTop: SPACING.xl,
        borderTopWidth: 1,
        borderTopColor: 'rgba(255, 255, 255, 0.05)',
        gap: SPACING.md,
        marginTop: SPACING.sm,
    },
    cancelButton: {
        flex: 1,
        padding: SPACING.lg,
        borderRadius: 16,
        borderWidth: 1,
        borderColor: 'rgba(255, 255, 255, 0.1)',
        alignItems: 'center',
        backgroundColor: 'rgba(255, 255, 255, 0.02)',
    },
    cancelButtonText: {
        fontSize: 16,
        fontWeight: '600',
        color: COLORS.text.secondary,
    },
    saveButton: {
        flex: 2,
        flexDirection: 'row',
        justifyContent: 'center',
        alignItems: 'center',
        padding: SPACING.lg,
        borderRadius: 16,
        backgroundColor: COLORS.accent.primary,
        gap: SPACING.sm,
    },
    saveButtonDisabled: {
        opacity: 0.5,
        backgroundColor: 'rgba(59, 130, 246, 0.5)',
    },
    saveButtonText: {
        fontSize: 16,
        fontWeight: '700',
        color: '#fff',
        letterSpacing: 0.5,
    },
});
