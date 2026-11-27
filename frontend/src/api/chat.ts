import { postStream } from './client';

export interface ChatRequest {
  query: string;
  repo_id: string;
  mode?: 'hybrid' | 'dense' | 'fts';
  limit?: number;
  file_path_filter?: string;
  language?: string;
  linkify?: boolean;
}

export function streamChatMessage(
  payload: ChatRequest,
  onToken: (token: string) => void,
  signal?: AbortSignal
): Promise<string> {
  return postStream<ChatRequest>('/api/chat/stream', payload, onToken, signal);
}
