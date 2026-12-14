import { useInfiniteQuery, useQueryClient } from '@tanstack/react-query';
import { GraphService } from '../services';
import type { NodeListParams, NodeListResponse } from '../types';

const PAGE_SIZE = 50;

/**
 * Infinite-scroll query hook for the node list view.
 * Uses keyed query that includes all filter/sort params so
 * changing any filter triggers a fresh query.
 */
export const useNodeListQuery = (params: Omit<NodeListParams, 'limit' | 'offset'> = {}) => {
    const queryClient = useQueryClient();

    const query = useInfiniteQuery<NodeListResponse>({
        queryKey: ['nodeList', params],
        queryFn: async ({ pageParam = 0 }) => {
            return GraphService.fetchNodeList({
                ...params,
                limit: PAGE_SIZE,
                offset: pageParam as number,
            });
        },
        getNextPageParam: (lastPage) => {
            const nextOffset = lastPage.offset + lastPage.limit;
            return nextOffset < lastPage.total ? nextOffset : undefined;
        },
        initialPageParam: 0,
    });

    // Flatten all pages into a single items array
    const items = query.data?.pages.flatMap((page) => page.items) ?? [];
    const total = query.data?.pages[0]?.total ?? 0;

    const invalidate = () => {
        queryClient.invalidateQueries({ queryKey: ['nodeList'] });
    };

    return {
        items,
        total,
        isLoading: query.isLoading,
        isFetchingNextPage: query.isFetchingNextPage,
        hasNextPage: query.hasNextPage ?? false,
        fetchNextPage: query.fetchNextPage,
        refetch: query.refetch,
        invalidate,
        error: query.error,
    };
};
