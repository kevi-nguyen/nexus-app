import { useQuery, useQueryClient } from '@tanstack/react-query';
import { GraphService } from '../services';
import type { TodayData } from '../types';

/**
 * Query hook for the Today smart view.
 * Refreshes every 30 seconds to keep attention items current.
 */
export const useTodayQuery = () => {
    const queryClient = useQueryClient();

    const query = useQuery<TodayData>({
        queryKey: ['today'],
        queryFn: () => GraphService.fetchTodayNodes(),
        refetchInterval: 30000,
        staleTime: 15000,
    });

    const invalidate = () => {
        queryClient.invalidateQueries({ queryKey: ['today'] });
    };

    const totalItems =
        (query.data?.engines_due.length ?? 0) +
        (query.data?.unstable_anchors.length ?? 0) +
        (query.data?.active_distortions.length ?? 0) +
        (query.data?.recent_pulses.length ?? 0);

    return {
        data: query.data,
        totalItems,
        isLoading: query.isLoading,
        refetch: query.refetch,
        invalidate,
        error: query.error,
    };
};
