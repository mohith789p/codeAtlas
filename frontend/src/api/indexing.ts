import { postJson } from './client';

export interface IndexRepositoryRequest {
  url: string;
  ref?: string;
}

export interface RepositoryInfoResponse {
  original_url: string;
  normalized_url: string;
  owner: string;
  repo: string;
  full_name: string;
}

export interface IndexingMetricsResponse {
  repo_id: string;
  files_scanned: number;
  files_indexed: number;
  files_skipped: number;
  total_chunks: number;
  total_tokens: number;
  embedding_duration_seconds: number;
  storage_duration_seconds: number;
  total_duration_seconds: number;
}

export interface IndexRepositoryResponse {
  repository: {
    info: RepositoryInfoResponse;
    metadata: Record<string, unknown>;
    extraction: {
      extract_path: string;
      files_extracted: number;
      total_size_bytes: number;
      commit_ref: string;
    };
  };
  metrics: IndexingMetricsResponse;
}

export function indexRepository(
  payload: IndexRepositoryRequest,
  signal?: AbortSignal
): Promise<IndexRepositoryResponse> {
  return postJson<IndexRepositoryRequest, IndexRepositoryResponse>(
    '/api/index',
    payload,
    signal
  );
}
