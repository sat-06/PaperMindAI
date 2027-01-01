export interface User {
  id: string;
  email: string;
  full_name: string;
  institution: string | null;
  research_focus: string | null;
  preferred_language: string;
  is_active: boolean;
  is_admin: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: User;
}

export interface Paper {
  id: string;
  title: string;
  authors: string | null;
  publication_year: number | null;
  venue: string | null;
  abstract: string | null;
  tags: string[];
  language: string;
  original_filename: string;
  file_size_bytes: number;
  page_count: number;
  chunk_count: number;
  extraction_method: string;
  is_scanned: boolean;
  status: "pending" | "queued" | "processing" | "completed" | "failed";
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface PaginationParams {
  limit?: number;
  offset?: number;
}

export interface PaperListParams extends PaginationParams {
  search?: string;
  status?: string;
  sort_by?: string;
  sort_dir?: string;
}

export type ReportListParams = PaginationParams;

export interface PaperChunk {
  id: string;
  paper_id: string;
  chunk_index: number;
  page_number: number;
  content: string;
  token_count: number;
}

export interface ProcessingJob {
  id: string;
  paper_id: string;
  job_type: string;
  status: string;
  progress_pct: number;
  pages_processed: number;
  total_pages: number;
  external_job_id: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface PaperDetail extends Paper {
  chunks_preview: PaperChunk[];
  latest_job: ProcessingJob | null;
  download_url: string | null;
}

export interface PaperStatusResponse {
  paper_id: string;
  status: Paper["status"];
  error_message: string | null;
  page_count: number;
  chunk_count: number;
  extraction_method: string;
  is_scanned: boolean;
  latest_job: ProcessingJob | null;
}

export interface CitationItem {
  paper_id: string;
  paper_title: string;
  page_number: number;
  chunk_id: string;
  excerpt: string;
  score: number;
}

export interface ChatMessage {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  citations: CitationItem[];
  follow_up_questions: string[];
  created_at: string;
}

export interface Conversation {
  id: string;
  title: string;
  paper_ids: string[];
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends Conversation {
  messages: ChatMessage[];
}

export interface Summary {
  id: string;
  paper_id: string;
  paper_title: string | null;
  detail_level: string;
  concise_summary: string;
  detailed_summary: string;
  objectives: string[];
  methodology: string;
  findings: string[];
  limitations: string[];
  conclusions: string;
  created_at: string;
}

export interface ComparisonMatrixRow {
  paper_id: string;
  paper_title: string;
  objectives: string;
  methodologies: string;
  datasets: string;
  models: string;
  results: string;
  limitations: string;
  contributions: string;
}

export interface Comparison {
  id: string;
  title: string;
  paper_ids: string[];
  comparison_matrix: ComparisonMatrixRow[];
  synthesis: string;
  created_at: string;
}

export interface ResearchGapAnalysis {
  id: string;
  title: string;
  paper_ids: string[];
  overview: string;
  common_themes: string[];
  existing_limitations: Array<{
    limitation: string;
    paper_title: string;
    page_reference: string;
  }>;
  conflicting_findings: Array<{
    topic: string;
    summary: string;
    papers_involved: string[];
  }>;
  unexplored_directions: string[];
  research_opportunities: Array<{
    title: string;
    rationale: string;
    proposed_approach: string;
  }>;
  source_supported_claims: Array<{
    claim: string;
    paper_title: string;
    page_reference: string;
  }>;
  ai_suggestions: Array<{
    suggestion: string;
    rationale: string;
    confidence: string;
  }>;
  created_at: string;
}

export interface SearchHit {
  chunk_id: string;
  paper_id: string;
  paper_title: string;
  page_number: number;
  chunk_index: number;
  content: string;
  score: number;
  tags: string[];
}

export interface SemanticSearchResponse {
  query: string;
  total_hits: number;
  hits: SearchHit[];
}

export interface LanguageOption {
  code: string;
  name: string;
  default_speaker?: string | null;
}

export interface TranslationResponse {
  source_language_code: string;
  target_language_code: string;
  translated_text: string;
  chunks_processed: number;
}

export interface AudioFile {
  id: string;
  summary_id: string | null;
  paper_id: string | null;
  title: string;
  language_code: string;
  speaker: string;
  mime_type: string;
  file_size_bytes: number;
  status: string;
  error_message: string | null;
  created_at: string;
}

export interface GeneratedReport {
  id: string;
  title: string;
  report_type: "summary" | "comparison" | "research_gaps";
  file_format: "pdf" | "docx";
  source_id: string;
  file_size_bytes: number;
  created_at: string;
}

export interface DashboardStats {
  total_papers: number;
  processed_papers: number;
  pending_papers: number;
  failed_papers: number;
  total_chunks: number;
  total_conversations: number;
  total_summaries: number;
  total_comparisons: number;
  total_gap_analyses: number;
  total_reports: number;
  total_audio_files: number;
  recent_uploads: Array<{
    id: string;
    title: string;
    status: string;
    page_count: number;
    chunk_count: number;
    created_at: string;
  }>;
  recent_jobs: Array<{
    id: string;
    paper_id: string;
    paper_title: string;
    job_type: string;
    status: string;
    progress_pct: number;
    created_at: string;
  }>;
  papers_by_status: Array<{ name: string; value: number }>;
  papers_by_language: Array<{ language: string; count: number }>;
}
