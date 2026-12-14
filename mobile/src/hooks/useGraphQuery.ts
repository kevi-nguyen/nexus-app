import { useQuery } from '@tanstack/react-query';
import { useNexusStore } from '../store/nexusStore';
import { GraphService } from '../services';
import { useEffect } from 'react';
import { PHYSICS } from '../theme';

export const useGraphQuery = () => {
    const { setGraph } = useNexusStore();

    const query = useQuery({
        queryKey: ['graph'],
        queryFn: GraphService.fetchGraph,
        refetchInterval: PHYSICS.pollInterval,
        staleTime: PHYSICS.pollInterval / 2,
    });

    // Sync to Zustand store when data changes
    useEffect(() => {
        if (query.data) {
            setGraph(query.data);
        }
    }, [query.data, setGraph]);

    return {
        isLoading: query.isLoading,
        error: query.error,
        refetch: query.refetch,
    };
};
