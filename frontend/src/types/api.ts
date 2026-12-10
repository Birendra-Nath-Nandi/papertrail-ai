export type ProcessingStatus = "uploaded" | "processing" | "ready" | "failed";

export interface User {
  id: string;
  email: string;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface DocumentRecord {
  id: string;
  title: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  page_count: number | null;
  processing_status: ProcessingStatus;
  processing_error: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentSummary {
  id: string;
  title: string;
  page_count: number | null;
  processing_status: ProcessingStatus;
  created_at: string;
}

export interface DocumentListResponse {
  items: DocumentRecord[];
  total: number;
  limit: number;
  offset: number;
}

export interface PageText {
  page_number: number;
  text: string;
}

export interface DocumentPagesResponse {
  document_id: string;
  title: string;
  page_count: number | null;
  pages: PageText[];
}

export interface SearchResult {
  chunk_id: number;
  document_id: string;
  document_title: string;
  page_start: number;
  page_end: number;
  section_heading: string | null;
  content: string;
  similarity: number;
}

export interface SearchResponse {
  query: string;
  results: SearchResult[];
  documents_searched: number;
  scope: string;
  min_similarity: number;
  embedding_model: string;
}

export interface SearchRequest {
  query: string;
  document_ids?: string[];
  collection_id?: string;
  top_k?: number;
  min_similarity?: number;
}

export interface Collection {
  id: string;
  name: string;
  description: string | null;
  document_count: number;
  created_at: string;
  updated_at: string;
}

export interface CollectionDetail extends Collection {
  documents: DocumentSummary[];
}

export interface AnswerHistoryTurn {
  role: "user" | "assistant";
  content: string;
}

export interface AnswerRequest {
  question: string;
  document_ids?: string[];
  collection_id?: string;
  top_k?: number;
  history?: AnswerHistoryTurn[];
}

export interface AnswerSource {
  index: number;
  chunk_id: number;
  document_id: string;
  document_title: string;
  page_start: number;
  page_end: number;
  section_heading: string | null;
  content: string;
  similarity: number;
  cited: boolean;
}

export interface AnswerResponse {
  question: string;
  answer: string;
  sources: AnswerSource[];
  documents_searched: number;
  scope: string;
  model: string;
  cited_source_count: number;
  insufficient_evidence: boolean;
  elapsed_ms: number;
}

export interface DocumentInsights {
  document_id: string;
  summary: string;
  key_points: string[];
  key_questions: string[];
  source_pages: number[];
  model: string;
  generated_at: string;
  cached: boolean;
}

export interface AIConfig {
  enabled: boolean;
  model: string;
  provider: string;
  sends_document_text: boolean;
}

export interface Meta {
  app_name: string;
  version: string;
  environment: string;
  embedding: {
    provider: string;
    model: string;
    dimension: number;
    runs_locally: boolean;
  };
  chunking: { max_chars: number; overlap_chars: number };
  retrieval: { top_k: number; min_similarity: number };
  upload_limits: { max_size_mb: number; max_pages: number };
  ai: AIConfig;
  privacy_note: string;
}
