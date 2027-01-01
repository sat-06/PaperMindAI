import { apiDownloadBlob, apiRequest, TIMEOUTS } from "./api";
import type { ChatMessage, Conversation, ConversationDetail } from "../types";

export const chatApi = {
  listConversations: () =>
    apiRequest<Conversation[]>("/api/chat/conversations"),

  createConversation: (payload: { title?: string; paper_ids: string[] }) =>
    apiRequest<Conversation>("/api/chat/conversations", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getConversation: (conversationId: string) =>
    apiRequest<ConversationDetail>(`/api/chat/conversations/${conversationId}`),

  exportConversation: (conversationId: string) =>
    apiDownloadBlob(`/api/chat/conversations/${encodeURIComponent(conversationId)}/export`),

  sendMessage: (
    conversationId: string,
    payload: { question: string; paper_ids?: string[]; top_k?: number }
  ) =>
    apiRequest<ChatMessage[]>(
      `/api/chat/conversations/${conversationId}/messages`,
      {
        method: "POST",
        body: JSON.stringify(payload),
        timeoutMs: TIMEOUTS.LONG_RUNNING,
      }
    ),

  deleteConversation: (conversationId: string) =>
    apiRequest<void>(`/api/chat/conversations/${conversationId}`, {
      method: "DELETE",
    }),
};
