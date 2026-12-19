import type {
  AudioFile,
  Comparison,
  Conversation,
  ConversationDetail,
  DashboardStats,
  GeneratedReport,
  LanguageOption,
  Paper,
  PaperDetail,
  ResearchGapAnalysis,
  SearchHit,
  Summary,
} from "../types";

export const DEMO_PAPERS: Paper[] = [
  {
    id: "demo-paper-indictrans2",
    title: "IndicTrans2: High-Quality and Accessible Machine Translation Models for all 22 Scheduled Indian Languages",
    authors: "Jay Gala, Pranjal A. Chitale, Raghavan AK, Varun Gumma, et al.",
    publication_year: 2023,
    venue: "TMLR (Transactions on Machine Learning Research)",
    abstract:
      "Sample Paper: Introduces IndicTrans2, an open-source Transformer-based multilingual neural machine translation suite covering all 22 scheduled Indian languages. Demonstrates script-unified tokenization, back-translation mining, and significant chrF++ / BLEU gains on low-resource pairs including Assamese, Maithili, and Santali.",
    tags: ["indic-nlp", "machine-translation", "multilingual"],
    language: "en-IN",
    original_filename: "sample_indictrans2_2023.pdf",
    file_size_bytes: 2_480_120,
    page_count: 18,
    chunk_count: 42,
    extraction_method: "pypdf (sample)",
    is_scanned: false,
    status: "completed",
    error_message: null,
    created_at: "2026-12-10T09:30:00Z",
    updated_at: "2026-12-10T09:31:15Z",
  },
  {
    id: "demo-paper-sangraha",
    title: "AI4Bharat Sangraha: A Cleaned, OCR-Verified Pretraining Corpus of 251B Tokens for Indic LLMs",
    authors: "Mohammed Safi Ur Rahman Khan, Priyanshi Mehta, Ananth Sankar, et al.",
    publication_year: 2024,
    venue: "ACL Findings",
    abstract:
      "Sample Paper: Presents Sangraha, a large-scale pretraining dataset spanning 22 Indian languages across web-mined, OCR-extracted PDFs, and synthetic translations. Details multi-stage deduplication, script-consistency filtering, and toxicity scrubbing pipelines.",
    tags: ["pretraining-corpus", "ocr-data", "llm"],
    language: "hi-IN",
    original_filename: "sample_sangraha_corpus_2024.pdf",
    file_size_bytes: 3_145_728,
    page_count: 24,
    chunk_count: 58,
    extraction_method: "pypdf (sample)",
    is_scanned: false,
    status: "completed",
    error_message: null,
    created_at: "2026-12-12T14:15:00Z",
    updated_at: "2026-12-12T14:16:40Z",
  },
  {
    id: "demo-paper-ocr-manuscripts",
    title: "Benchmarking Document AI OCR on Historical Devanagari and Dravidian Academic Manuscripts",
    authors: "Dr. Meera Subramanian, Arvind Kulkarni",
    publication_year: 2025,
    venue: "ICDAR Workshop on Indic Documents",
    abstract:
      "Sample Paper: Evaluates modern layout-aware Document AI OCR pipelines on degraded 20th-century archival journals and handwritten marginalia across Hindi, Marathi, Tamil, and Telugu. Analyzes reading-order reconstruction and ligature recognition error modes.",
    tags: ["document-ai", "ocr", "historical-archives"],
    language: "ta-IN",
    original_filename: "sample_indic_ocr_benchmark_2025.pdf",
    file_size_bytes: 1_840_500,
    page_count: 12,
    chunk_count: 28,
    extraction_method: "sarvam_doc_ai (sample)",
    is_scanned: true,
    status: "completed",
    error_message: null,
    created_at: "2026-12-15T11:00:00Z",
    updated_at: "2026-12-15T11:02:10Z",
  },
];

export const DEMO_PAPER_DETAILS: Record<string, PaperDetail> = {
  "demo-paper-indictrans2": {
    ...DEMO_PAPERS[0],
    download_url: null,
    latest_job: {
      id: "demo-job-1",
      paper_id: "demo-paper-indictrans2",
      job_type: "pdf_ingest",
      status: "completed",
      progress_pct: 100,
      pages_processed: 18,
      total_pages: 18,
      external_job_id: null,
      error_message: null,
      created_at: "2026-12-10T09:30:00Z",
      updated_at: "2026-12-10T09:31:15Z",
    },
    chunks_preview: [
      {
        id: "demo-chunk-it2-1",
        paper_id: "demo-paper-indictrans2",
        chunk_index: 0,
        page_number: 1,
        content:
          "IndicTrans2 supports all 22 scheduled Indian languages using a unified Devanagari script-mapping step prior to subword segmentation, enabling cross-lingual lexical sharing across Indo-Aryan and Dravidian language families.",
        token_count: 31,
      },
      {
        id: "demo-chunk-it2-2",
        paper_id: "demo-paper-indictrans2",
        chunk_index: 1,
        page_number: 6,
        content:
          "Experiments on IN22-Gen and FLORES-200 demonstrate +4.8 chrF++ average gains on low-resource pairs (Assamese, Maithili, Santali, Dogri) compared to previous open multilingual baselines.",
        token_count: 27,
      },
    ],
  },
  "demo-paper-sangraha": {
    ...DEMO_PAPERS[1],
    download_url: null,
    latest_job: {
      id: "demo-job-2",
      paper_id: "demo-paper-sangraha",
      job_type: "pdf_ingest",
      status: "completed",
      progress_pct: 100,
      pages_processed: 24,
      total_pages: 24,
      external_job_id: null,
      error_message: null,
      created_at: "2026-12-12T14:15:00Z",
      updated_at: "2026-12-12T14:16:40Z",
    },
    chunks_preview: [
      {
        id: "demo-chunk-san-1",
        paper_id: "demo-paper-sangraha",
        chunk_index: 0,
        page_number: 2,
        content:
          "Sangraha combines 65B verified web tokens, 42B OCR-extracted academic & archival PDF tokens, and high-quality translated technical prose, filtered via MinHash LSH deduplication and perplexity heuristics.",
        token_count: 29,
      },
      {
        id: "demo-chunk-san-2",
        paper_id: "demo-paper-sangraha",
        chunk_index: 1,
        page_number: 11,
        content:
          "OCR post-processing eliminates broken conjunct glyphs and header/footer boilerplate, reducing downstream tokenizer fertility inflation on Devanagari and Tamil documents.",
        token_count: 22,
      },
    ],
  },
  "demo-paper-ocr-manuscripts": {
    ...DEMO_PAPERS[2],
    download_url: null,
    latest_job: {
      id: "demo-job-3",
      paper_id: "demo-paper-ocr-manuscripts",
      job_type: "ocr",
      status: "completed",
      progress_pct: 100,
      pages_processed: 12,
      total_pages: 12,
      external_job_id: "sample-doc-ai-job",
      error_message: null,
      created_at: "2026-12-15T11:00:00Z",
      updated_at: "2026-12-15T11:02:10Z",
    },
    chunks_preview: [
      {
        id: "demo-chunk-ocr-1",
        paper_id: "demo-paper-ocr-manuscripts",
        chunk_index: 0,
        page_number: 4,
        content:
          "Two-column academic PDFs with embedded footnotes exhibit 18.4% higher reading-order errors when processed with naive bounding-box sorters compared to layout-aware Document AI models.",
        token_count: 26,
      },
    ],
  },
};

export const DEMO_SUMMARIES: Summary[] = [
  {
    id: "demo-summary-1",
    paper_id: "demo-paper-indictrans2",
    paper_title: "IndicTrans2: High-Quality and Accessible Machine Translation Models (Sample)",
    detail_level: "detailed",
    concise_summary:
      "Sample Summary: IndicTrans2 delivers an open multilingual Transformer architecture trained across all 22 scheduled Indian languages. By combining script unification with curated parallel bitext and iterative back-translation, it substantially outperforms prior open models on low-resource Indic pairs.",
    detailed_summary:
      "IndicTrans2 addresses the scarcity of high-coverage machine translation models for Indian languages by scaling parallel data curation (BPCC) and unifying Indic scripts into Devanagari prior to subword tokenization. This design allows closely related languages to share lexical representations while preserving script-specific outputs during detokenization.\n\nAcross standard benchmarks (FLORES-200 and IN22), IndicTrans2 achieves consistent chrF++ improvements on both Indic-to-English and Indic-to-Indic directions, demonstrating practical efficiency for research and educational localization.",
    objectives: [
      "Support all 22 scheduled Indian languages in a single open-source NMT suite.",
      "Improve translation fidelity for critically low-resource languages such as Santali, Maithili, and Bodo.",
      "Provide reproducible evaluation benchmarks (IN22-Gen and IN22-Conv).",
    ],
    methodology:
      "Multilingual Transformer encoder-decoder trained on the Bharat Parallel Corpus Collection (BPCC) with script unification, temperature-based data sampling, and iterative back-translation.",
    findings: [
      "Script unification improves zero-shot and low-resource transfer across Indo-Aryan and Dravidian pairs.",
      "Compact distilled variants retain >96% of teacher chrF++ quality at roughly 2.4x faster CPU/GPU inference.",
      "Manual human evaluation confirms higher adequacy on domain-specific academic and civic text.",
    ],
    limitations: [
      "Code-mixed conversational inputs remain harder than formal prose.",
      "Long-document discourse consistency beyond sentence-level context requires document-level adaptation.",
    ],
    conclusions:
      "Script-unified multilingual training combined with community-audited benchmarks makes high-accuracy Indic translation accessible across all 22 scheduled languages.",
    created_at: "2026-12-10T09:35:00Z",
  },
  {
    id: "demo-summary-2",
    paper_id: "demo-paper-sangraha",
    paper_title: "AI4Bharat Sangraha: Cleaned Pretraining Corpus for Indic LLMs (Sample)",
    detail_level: "concise",
    concise_summary:
      "Sample Summary: Sangraha curates 251 billion tokens across 22 Indian languages by unifying web crawls, OCR-extracted PDFs, and translated instructional corpora with rigorous deduplication and quality filtering.",
    detailed_summary:
      "Sangraha introduces a multi-stage corpus curation pipeline tailored to Indic scripts, combining MinHash LSH deduplication, fastText language identification, and OCR artifact cleanup to raise downstream LLM pretraining efficiency.",
    objectives: [
      "Eliminate boilerplate and OCR noise common in multilingual web and PDF scrapes.",
      "Balance high-resource and low-resource Indic language representation.",
    ],
    methodology:
      "Multi-stage ingestion combining web dumps, PDF OCR pipelines, MinHash LSH deduplication, and perplexity-based quality filtering.",
    findings: [
      "Filtering OCR ligature corruption reduces subword fertility spikes across Devanagari and Tamil.",
      "Models pretrained on Sangraha Verified outperform raw web-crawl baselines on IndicQA and ARC-Indic.",
    ],
    limitations: [
      "Historical and handwritten PDFs still experience higher character error rates than born-digital PDFs.",
    ],
    conclusions:
      "High-precision data cleaning and OCR verification are decisive levers for Indic LLM quality.",
    created_at: "2026-12-12T14:20:00Z",
  },
];

export const DEMO_COMPARISONS: Comparison[] = [
  {
    id: "demo-comp-1",
    title: "Sample Comparison: IndicTrans2 vs. Sangraha Corpus",
    paper_ids: ["demo-paper-indictrans2", "demo-paper-sangraha"],
    synthesis:
      "Sample Synthesis: While IndicTrans2 focuses on supervised and back-translated sequence-to-sequence translation across 22 scheduled Indian languages, Sangraha tackles large-scale monolingual and OCR-verified pretraining data curation (251B tokens). Both works converge on the critical role of script normalization and clean subword tokenization to avoid fertility inflation on non-Latin scripts.",
    comparison_matrix: [
      {
        paper_id: "demo-paper-indictrans2",
        paper_title: "IndicTrans2 (Sample)",
        objectives: "High-quality NMT across all 22 scheduled Indian languages",
        methodologies: "Script unification + multilingual Transformer + back-translation",
        datasets: "BPCC (230M+ bitext pairs), IN22, FLORES-200",
        models: "IndicTrans2 (1.1B & distilled 211M)",
        results: "+4.8 chrF++ average gain on low-resource pairs",
        limitations: "Sentence-level context; code-mixing robustness",
        contributions: "Open weights, IN22 benchmark, script-unified tokenization",
      },
      {
        paper_id: "demo-paper-sangraha",
        paper_title: "AI4Bharat Sangraha (Sample)",
        objectives: "Curate clean 251B-token pretraining corpus for Indic LLMs",
        methodologies: "OCR extraction, MinHash deduplication, quality filtering",
        datasets: "Sangraha Verified, Synthetic & Unverified splits",
        models: "Evaluated via 1B–7B Llama-style pretraining runs",
        results: "Consistent gains on IndicQA & multilingual reasoning",
        limitations: "Noisy archival PDF scans remain challenging",
        contributions: "Largest open cleaned Indic corpus with OCR verification",
      },
    ],
    created_at: "2026-12-13T10:00:00Z",
  },
];

export const DEMO_RESEARCH_GAPS: ResearchGapAnalysis[] = [
  {
    id: "demo-gap-1",
    title: "Sample Gap Analysis: Low-Resource Indic Document & RAG Pipelines",
    paper_ids: [
      "demo-paper-indictrans2",
      "demo-paper-sangraha",
      "demo-paper-ocr-manuscripts",
    ],
    overview:
      "Sample Analysis: Across the three sample papers, strong progress has been achieved in clean text translation and web-scale corpus curation. However, end-to-end pipelines that bridge noisy historical PDF OCR with compact semantic retrieval and dialect-robust generation remain under-explored.",
    common_themes: [
      "Script normalization and subword fertility optimization",
      "Need for standardized low-resource Indic benchmarks",
      "Impact of OCR quality on downstream model accuracy",
    ],
    existing_limitations: [
      {
        limitation: "Sentence-level NMT models lose cross-paragraph coreference in long academic papers.",
        paper_title: "IndicTrans2 (Sample)",
        page_reference: "Page 14",
      },
      {
        limitation: "Two-column layouts with footnotes suffer 18.4% higher reading-order errors without layout-aware OCR.",
        paper_title: "Benchmarking Document AI OCR (Sample)",
        page_reference: "Page 4",
      },
    ],
    conflicting_findings: [
      {
        topic: "Script Unification vs. Native Script Tokenizers",
        summary:
          "IndicTrans2 favors Devanagari unification for cross-lingual NMT sharing, whereas Sangraha highlights retaining native script fidelity for generative pretraining.",
        papers_involved: ["IndicTrans2 (Sample)", "AI4Bharat Sangraha (Sample)"],
      },
    ],
    unexplored_directions: [
      "OCR-aware dense embedding retrieval resilient to ligature substitution noise",
      "Document-level multilingual RAG evaluation for regional Indian journals",
    ],
    research_opportunities: [
      {
        title: "Noise-Robust Quantized Embeddings for Scanned Indic PDFs",
        rationale: "Archival PDFs contain residual OCR typos that degrade cosine retrieval scores.",
        proposed_approach: "Contrastive fine-tuning on paired clean and OCR-perturbed academic passages.",
      },
    ],
    source_supported_claims: [
      {
        claim: "Sangraha integrates 42B OCR-extracted tokens alongside 65B verified web tokens.",
        paper_title: "AI4Bharat Sangraha (Sample)",
        page_reference: "Page 2",
      },
      {
        claim: "IndicTrans2 achieves +4.8 chrF++ gains on low-resource pairs via script unification.",
        paper_title: "IndicTrans2 (Sample)",
        page_reference: "Page 6",
      },
    ],
    ai_suggestions: [
      {
        suggestion: "Benchmark end-to-end RAG citation accuracy on dual-column Indic PDFs.",
        rationale: "Current evaluations test OCR and retrieval separately rather than measuring downstream answer grounding.",
        confidence: "High",
      },
    ],
    created_at: "2026-12-15T12:10:00Z",
  },
];

export const DEMO_CONVERSATIONS: Conversation[] = [
  {
    id: "demo-conv-1",
    title: "Sample Session: Indic Tokenization & OCR Trade-offs",
    paper_ids: ["demo-paper-indictrans2", "demo-paper-sangraha"],
    created_at: "2026-12-15T15:00:00Z",
    updated_at: "2026-12-15T15:02:00Z",
  },
];

export const DEMO_CONVERSATION_DETAILS: Record<string, ConversationDetail> = {
  "demo-conv-1": {
    ...DEMO_CONVERSATIONS[0],
    messages: [
      {
        id: "demo-msg-1",
        conversation_id: "demo-conv-1",
        role: "user",
        content:
          "How do IndicTrans2 and Sangraha handle script representation and OCR noise for Indian languages?",
        citations: [],
        follow_up_questions: [],
        created_at: "2026-12-15T15:00:10Z",
      },
      {
        id: "demo-msg-2",
        conversation_id: "demo-conv-1",
        role: "assistant",
        content:
          "Sample Response: IndicTrans2 applies a unified Devanagari script-mapping step prior to subword segmentation so Indo-Aryan and Dravidian languages can share lexical representations [Source 1]. For corpus quality, Sangraha pairs 42B OCR-extracted academic and archival PDF tokens with post-processing that removes broken conjunct glyphs and reduces subword fertility inflation [Source 2].",
        citations: [
          {
            paper_id: "demo-paper-indictrans2",
            paper_title: "IndicTrans2 (Sample)",
            page_number: 1,
            chunk_id: "demo-chunk-it2-1",
            excerpt:
              "IndicTrans2 supports all 22 scheduled Indian languages using a unified Devanagari script-mapping step prior to subword segmentation...",
            score: 0.86,
          },
          {
            paper_id: "demo-paper-sangraha",
            paper_title: "AI4Bharat Sangraha (Sample)",
            page_number: 11,
            chunk_id: "demo-chunk-san-2",
            excerpt:
              "OCR post-processing eliminates broken conjunct glyphs and header/footer boilerplate, reducing downstream tokenizer fertility inflation...",
            score: 0.82,
          },
        ],
        follow_up_questions: [
          "What gains did IndicTrans2 observe on low-resource languages?",
          "How does layout-aware OCR improve two-column PDF extraction?",
        ],
        created_at: "2026-12-15T15:01:05Z",
      },
    ],
  },
};

export const DEMO_AUDIO_FILES: AudioFile[] = [
  {
    id: "demo-audio-1",
    summary_id: "demo-summary-1",
    paper_id: "demo-paper-indictrans2",
    title: "Sample Briefing: IndicTrans2 Overview (English)",
    language_code: "en-IN",
    speaker: "shubh",
    mime_type: "audio/wav",
    file_size_bytes: 245_760,
    status: "completed",
    error_message: null,
    created_at: "2026-12-14T16:00:00Z",
  },
];

export const DEMO_REPORTS: GeneratedReport[] = [
  {
    id: "demo-report-1",
    title: "Sample Report: IndicTrans2 vs. Sangraha Synthesis",
    report_type: "comparison",
    file_format: "pdf",
    source_id: "demo-comp-1",
    file_size_bytes: 94_210,
    created_at: "2026-12-14T16:30:00Z",
  },
];

export const DEMO_DASHBOARD_STATS: DashboardStats = {
  total_papers: DEMO_PAPERS.length,
  processed_papers: DEMO_PAPERS.length,
  pending_papers: 0,
  failed_papers: 0,
  total_chunks: DEMO_PAPERS.reduce((acc, p) => acc + p.chunk_count, 0),
  total_conversations: DEMO_CONVERSATIONS.length,
  total_summaries: DEMO_SUMMARIES.length,
  total_comparisons: DEMO_COMPARISONS.length,
  total_gap_analyses: DEMO_RESEARCH_GAPS.length,
  total_reports: DEMO_REPORTS.length,
  total_audio_files: DEMO_AUDIO_FILES.length,
  recent_uploads: DEMO_PAPERS.map((p) => ({
    id: p.id,
    title: p.title,
    status: p.status,
    page_count: p.page_count,
    chunk_count: p.chunk_count,
    created_at: p.created_at,
  })),
  recent_jobs: [
    {
      id: "demo-job-3",
      paper_id: "demo-paper-ocr-manuscripts",
      paper_title: DEMO_PAPERS[2].title,
      job_type: "ocr",
      status: "completed",
      progress_pct: 100,
      created_at: "2026-12-15T11:02:10Z",
    },
    {
      id: "demo-job-2",
      paper_id: "demo-paper-sangraha",
      paper_title: DEMO_PAPERS[1].title,
      job_type: "pdf_ingest",
      status: "completed",
      progress_pct: 100,
      created_at: "2026-12-12T14:16:40Z",
    },
    {
      id: "demo-job-1",
      paper_id: "demo-paper-indictrans2",
      paper_title: DEMO_PAPERS[0].title,
      job_type: "pdf_ingest",
      status: "completed",
      progress_pct: 100,
      created_at: "2026-12-10T09:31:15Z",
    },
  ],
  papers_by_status: [{ name: "Completed", value: DEMO_PAPERS.length }],
  papers_by_language: [
    { language: "en-IN", count: 1 },
    { language: "hi-IN", count: 1 },
    { language: "ta-IN", count: 1 },
  ],
};

export const DEMO_TRANSLATION_LANGUAGES: LanguageOption[] = [
  { code: "hi-IN", name: "Hindi" },
  { code: "bn-IN", name: "Bengali" },
  { code: "mr-IN", name: "Marathi" },
  { code: "gu-IN", name: "Gujarati" },
  { code: "kn-IN", name: "Kannada" },
  { code: "ml-IN", name: "Malayalam" },
  { code: "od-IN", name: "Odia" },
  { code: "pa-IN", name: "Punjabi" },
  { code: "ta-IN", name: "Tamil" },
  { code: "te-IN", name: "Telugu" },
];

export const DEMO_AUDIO_LANGUAGES: LanguageOption[] = [
  { code: "en-IN", name: "English (India)", default_speaker: "shubh" },
  ...DEMO_TRANSLATION_LANGUAGES,
];

export function searchDemoChunks(query: string, paperIds?: string[]): SearchHit[] {
  const terms = query
    .toLowerCase()
    .split(/\s+/)
    .map((t) => t.trim())
    .filter((t) => t.length >= 2);
  const allowed = paperIds && paperIds.length > 0 ? new Set(paperIds) : null;
  const hits: SearchHit[] = [];

  for (const paper of DEMO_PAPERS) {
    if (allowed && !allowed.has(paper.id)) continue;
    const detail = DEMO_PAPER_DETAILS[paper.id];
    for (const chunk of detail?.chunks_preview || []) {
      const hay = `${paper.title} ${chunk.content}`.toLowerCase();
      const matched = terms.filter((t) => hay.includes(t)).length;
      const score = terms.length > 0 ? Math.min(0.95, 0.35 + (matched / terms.length) * 0.55) : 0.5;
      if (terms.length === 0 || matched > 0) {
        hits.push({
          chunk_id: chunk.id,
          paper_id: paper.id,
          paper_title: paper.title,
          page_number: chunk.page_number,
          chunk_index: chunk.chunk_index,
          content: chunk.content,
          score: Number(score.toFixed(4)),
          tags: paper.tags,
        });
      }
    }
  }

  return hits.sort((a, b) => b.score - a.score);
}
