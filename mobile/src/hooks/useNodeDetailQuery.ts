import { useQuery } from '@tanstack/react-query';
import { GraphService } from '../services';
import type { NodeDetail } from '../types';

export const useNodeDetailQuery = (nodeId: string | null) => {
    return useQuery<NodeDetail>({
        queryKey: ['nodeDetail', nodeId],
        queryFn: () => GraphService.fetchNodeDetails(nodeId!),
        enabled: !!nodeId, // Only fetch when nodeId is provided
        staleTime: 60 * 1000, // 1 minute stale time
    });
};
