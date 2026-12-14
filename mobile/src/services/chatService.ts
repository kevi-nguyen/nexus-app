import { api, endpoints } from '../api/network';
import type { Message, ChatResponse, GraphUpdateProposal, NodeUpdateProposal, NodeDeleteProposal, ProgressProposal } from '../types';

export class ChatService {
    static async sendMessage(message: string, history: Message[]): Promise<ChatResponse> {
        const response = await api.post<ChatResponse>(endpoints.chat, {
            message,
            history,
        });
        return response.data;
    }

    static async commitProposal(proposal: GraphUpdateProposal): Promise<void> {
        await api.post(endpoints.commit, proposal);
    }

    static async commitUpdate(proposal: NodeUpdateProposal): Promise<void> {
        await api.post(endpoints.commitUpdate, proposal);
    }

    static async commitDelete(proposal: NodeDeleteProposal): Promise<void> {
        await api.post(endpoints.commitDelete, proposal);
    }

    static async commitProgress(proposal: ProgressProposal): Promise<void> {
        const response = await api.post<{ success: boolean; message: string }>(endpoints.commitProgress, proposal);
        if (!response.data.success) {
            throw new Error(response.data.message);
        }
    }
}

