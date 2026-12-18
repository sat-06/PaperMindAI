import { Link } from "react-router-dom";
import {
  ArrowRight,
  BookOpen,
  Compass,
  FileSearch,
  FileText,
  GitCompare,
  Headphones,
  Languages,
  Layers,
  MessageSquareQuote,
  ScanText,
  ShieldCheck,
  Sparkles,
  UploadCloud,
} from "lucide-react";
import { BrandLogo } from "../components/BrandLogo";
import { useAuth } from "../hooks/useAuth";

const FEATURES = [
  {
    icon: UploadCloud,
    title: "Digital & Scanned PDF Ingestion",
    desc: "Stream academic PDFs safely, extract text page-by-page, and digitize scanned Indic & English papers via Sarvam Document AI.",
  },
  {
    icon: MessageSquareQuote,
    title: "Citation-Grounded RAG Chat",
    desc: "Ask nuanced research questions and receive answers anchored strictly to retrieved passages with exact paper and page references.",
  },
  {
    icon: FileText,
    title: "Structured Summarization",
    desc: "Generate concise abstracts or deep analyses organized into objectives, methodology, findings, limitations, and conclusions.",
  },
  {
    icon: GitCompare,
    title: "Multi-Paper Comparison Matrix",
    desc: "Compare 2–6 papers side by side across datasets, architectures, metrics, contributions, and methodological trade-offs.",
  },
  {
    icon: Compass,
    title: "Research Gap Discovery",
    desc: "Surface recurring themes, conflicting findings, and unexplored directions while separating source claims from AI suggestions.",
  },
  {
    icon: FileSearch,
    title: "FAISS Semantic Passage Search",
    desc: "Query your entire library in natural language using 384-dimensional ONNX embeddings with per-user isolated FAISS indexes.",
  },
  {
    icon: Languages,
    title: "22+ Indic Language Translation",
    desc: "Translate abstracts, insights, and literature notes across Hindi, Bengali, Tamil, Telugu, Marathi, Kannada, and 16 more Indic languages.",
  },
  {
    icon: Headphones,
    title: "Multilingual Audio Summaries",
    desc: "Convert structured paper summaries into crisp spoken briefings with Sarvam Bulbul TTS for study on the move.",
  },
  {
    icon: Layers,
    title: "Publication-Ready Exports",
    desc: "Export summaries, comparison matrices, and research gap briefs as formatted PDF and DOCX reports persisted in object storage.",
  },
];

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Ingest & Digitise",
    desc: "Upload digital or scanned PDFs. Pages are extracted, OCR-processed when needed, chunked, and indexed with quantized ONNX embeddings.",
  },
  {
    step: "02",
    title: "Interrogate & Search",
    desc: "Run semantic passage search or ask multi-paper questions with verified page citations—zero hallucinated references.",
  },
  {
    step: "03",
    title: "Synthesise & Compare",
    desc: "Generate structured summaries, side-by-side comparison matrices, and evidence-separated research gap analyses.",
  },
  {
    step: "04",
    title: "Localise & Export",
    desc: "Translate findings into Indic languages, synthesize audio briefings, and export polished PDF/DOCX reports.",
  },
];

const INDIC_LANGUAGES = [
  { name: "Hindi", native: "हिन्दी", code: "hi-IN" },
  { name: "Bengali", native: "বাংলা", code: "bn-IN" },
  { name: "Tamil", native: "தமிழ்", code: "ta-IN" },
  { name: "Telugu", native: "తెలుగు", code: "te-IN" },
  { name: "Marathi", native: "मराठी", code: "mr-IN" },
  { name: "Gujarati", native: "ગુજરાતી", code: "gu-IN" },
  { name: "Kannada", native: "ಕನ್ನಡ", code: "kn-IN" },
  { name: "Malayalam", native: "മലയാളം", code: "ml-IN" },
  { name: "Punjabi", native: "ਪੰਜਾਬੀ", code: "pa-IN" },
  { name: "Odia", native: "ଓଡ଼ିଆ", code: "od-IN" },
  { name: "Assamese", native: "অসমীয়া", code: "as-IN" },
  { name: "Urdu", native: "اردو", code: "ur-IN" },
];

export function LandingPage() {
  const { user } = useAuth();

  return (
    <div className="min-h-screen bg-canvas text-ink flex flex-col">
      {/* Navbar */}
      <header className="sticky top-0 z-30 bg-canvas/90 backdrop-blur-md border-b border-zinc-200/70">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <BrandLogo />
          <nav className="hidden md:flex items-center gap-7 text-sm font-medium text-ink-secondary">
            <a href="#features" className="hover:text-ink transition-colors">
              Features
            </a>
            <a href="#workflow" className="hover:text-ink transition-colors">
              Workflow
            </a>
            <a href="#indic-support" className="hover:text-ink transition-colors">
              Indic Languages
            </a>
          </nav>
          <div className="flex items-center gap-3">
            {user ? (
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 h-9 px-4 rounded-lg bg-brand-700 text-white text-sm font-medium hover:bg-brand-800 transition-colors"
              >
                Open Workspace <ArrowRight className="w-4 h-4" />
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="text-sm font-medium text-ink-secondary hover:text-ink px-3 py-1.5"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  className="inline-flex items-center gap-1.5 h-9 px-4 rounded-lg bg-brand-700 text-white text-sm font-medium hover:bg-brand-800 transition-colors shadow-soft"
                >
                  Get Started <ArrowRight className="w-4 h-4" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="pt-14 pb-16 sm:pt-20 sm:pb-24 px-4 sm:px-6 lg:px-8">
        <div className="max-w-7xl mx-auto">
          <div className="max-w-3xl mx-auto text-center">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-brand-50 border border-brand-200 text-brand-800 text-xs font-medium mb-6">
              <Sparkles className="w-3.5 h-3.5" />
              Built for Multilingual Academic Literature Synthesis
            </div>
            <h1 className="font-serif text-4xl sm:text-5xl lg:text-[3.4rem] font-semibold tracking-tight text-ink leading-[1.12]">
              From raw research PDFs to cited synthesis,{" "}
              <span className="text-brand-700">across Indic languages.</span>
            </h1>
            <p className="mt-5 text-base sm:text-lg text-ink-secondary leading-relaxed max-w-2xl mx-auto">
              IndicResearchMind unifies paper ingestion, Sarvam Document AI OCR,
              citation-grounded RAG chat, cross-paper comparison, research gap
              analysis, Indic translation, audio briefings, and PDF/DOCX export
              in one calm academic workspace.
            </p>
            <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
              <Link
                to={user ? "/dashboard" : "/register"}
                className="inline-flex items-center gap-2 h-11 px-6 rounded-xl bg-brand-700 text-white text-sm font-semibold hover:bg-brand-800 transition-colors shadow-card"
              >
                {user ? "Go to Dashboard" : "Get Started Free"}
                <ArrowRight className="w-4 h-4" />
              </Link>
              <a
                href="#features"
                className="inline-flex items-center gap-2 h-11 px-6 rounded-xl bg-white border border-zinc-200 text-ink text-sm font-semibold hover:bg-zinc-50 transition-colors shadow-soft"
              >
                Explore Features
              </a>
            </div>
          </div>

          {/* Dashboard Preview Mockup (Illustrative Workspace Preview) */}
          <div className="mt-14 max-w-5xl mx-auto">
            <div className="rounded-2xl border border-zinc-200/90 bg-white shadow-card overflow-hidden">
              <div className="flex items-center justify-between px-4 py-3 border-b border-zinc-100 bg-zinc-50/70">
                <div className="flex items-center gap-2">
                  <span className="w-2.5 h-2.5 rounded-full bg-zinc-300" />
                  <span className="w-2.5 h-2.5 rounded-full bg-zinc-300" />
                  <span className="w-2.5 h-2.5 rounded-full bg-zinc-300" />
                  <span className="ml-2 text-xs font-mono text-ink-muted">
                    indicresearchmind / workspace / assistant
                  </span>
                </div>
                <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-brand-50 text-brand-800 border border-brand-200">
                  Page-Cited RAG Active
                </span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-12">
                <div className="md:col-span-4 border-b md:border-b-0 md:border-r border-zinc-100 p-5 bg-zinc-50/40 space-y-4">
                  <div className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                    Active Corpus
                  </div>
                  <div className="space-y-2.5">
                    {[
                      {
                        t: "IndicTrans2: High-Quality NMT for All 22 Scheduled Indian Languages",
                        meta: "18 pages • 42 chunks • Indexed",
                      },
                      {
                        t: "AI4Bharat Sangraha: Pretraining Data for Indic LLMs",
                        meta: "24 pages • 58 chunks • Indexed",
                      },
                      {
                        t: "Sarvam Vision OCR Benchmarks on Historical Manuscripts",
                        meta: "10 pages • OCR Verified",
                      },
                    ].map((item) => (
                      <div
                        key={item.t}
                        className="p-3 rounded-xl bg-white border border-zinc-200/80 shadow-soft"
                      >
                        <div className="flex items-start gap-2">
                          <BookOpen className="w-4 h-4 text-brand-700 shrink-0 mt-0.5" />
                          <div>
                            <p className="text-xs font-semibold text-ink leading-snug">
                              {item.t}
                            </p>
                            <p className="text-[11px] text-ink-muted mt-1">{item.meta}</p>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="md:col-span-8 p-6 space-y-5">
                  <div className="flex items-start justify-end">
                    <div className="max-w-md rounded-xl bg-brand-700 text-white px-4 py-3 text-xs sm:text-sm leading-relaxed">
                      How do the selected papers evaluate low-resource Indic tokenization
                      trade-offs, and what evaluation gaps remain?
                    </div>
                  </div>

                  <div className="rounded-xl border border-zinc-200 bg-canvas/70 p-4 space-y-3">
                    <p className="text-xs sm:text-sm text-ink leading-relaxed">
                      Both studies highlight that shared subword vocabularies reduce fertility
                      inflation across Devanagari and Dravidian scripts when script-unified
                      tokenization is applied <span className="font-mono text-brand-700 font-medium">[Source 1]</span>.
                      However, domain-specific OCR noise in historical manuscripts remains an
                      under-benchmarked failure mode <span className="font-mono text-brand-700 font-medium">[Source 3]</span>.
                    </p>
                    <div className="flex flex-wrap gap-2 pt-1">
                      <span className="inline-flex items-center gap-1.5 text-[11px] font-mono px-2.5 py-1 rounded-md bg-white border border-zinc-200 text-ink-secondary">
                        [Source 1] IndicTrans2 • p. 6 • 0.84
                      </span>
                      <span className="inline-flex items-center gap-1.5 text-[11px] font-mono px-2.5 py-1 rounded-md bg-white border border-zinc-200 text-ink-secondary">
                        [Source 3] Sarvam Vision • p. 4 • 0.79
                      </span>
                    </div>
                  </div>

                  <div className="grid grid-cols-3 gap-3 pt-1">
                    <div className="p-3 rounded-lg border border-zinc-100 bg-zinc-50/70">
                      <p className="text-[11px] text-ink-muted">Vector Retrieval</p>
                      <p className="text-xs font-semibold text-ink mt-0.5">
                        ONNX 384-d + FAISS
                      </p>
                    </div>
                    <div className="p-3 rounded-lg border border-zinc-100 bg-zinc-50/70">
                      <p className="text-[11px] text-ink-muted">Indic Translation</p>
                      <p className="text-xs font-semibold text-ink mt-0.5">
                        22+ Languages
                      </p>
                    </div>
                    <div className="p-3 rounded-lg border border-zinc-100 bg-zinc-50/70">
                      <p className="text-[11px] text-ink-muted">Export Ready</p>
                      <p className="text-xs font-semibold text-ink mt-0.5">
                        PDF & DOCX Reports
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Feature Highlights */}
      <section id="features" className="py-16 sm:py-20 bg-white border-y border-zinc-200/70 px-4 sm:px-6 lg:px-8">
        <div className="max-w-7xl mx-auto">
          <div className="max-w-2xl mb-12">
            <p className="text-xs font-semibold uppercase tracking-widest text-brand-700">
              Complete Research Suite
            </p>
            <h2 className="font-serif text-3xl sm:text-4xl font-semibold text-ink mt-2">
              Every stage of academic inquiry, connected.
            </h2>
            <p className="text-sm sm:text-base text-ink-secondary mt-3 leading-relaxed">
              Designed specifically for students, scholars, and research labs working
              across English and Indian regional literature.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {FEATURES.map((f) => {
              const Icon = f.icon;
              return (
                <div
                  key={f.title}
                  className="p-6 rounded-xl border border-zinc-200/80 bg-canvas/50 hover:bg-white hover:shadow-card transition-all"
                >
                  <div className="w-10 h-10 rounded-lg bg-brand-50 border border-brand-100 text-brand-700 flex items-center justify-center mb-4">
                    <Icon className="w-5 h-5" />
                  </div>
                  <h3 className="text-base font-semibold text-ink">{f.title}</h3>
                  <p className="text-sm text-ink-secondary mt-2 leading-relaxed">{f.desc}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="workflow" className="py-16 sm:py-20 px-4 sm:px-6 lg:px-8">
        <div className="max-w-7xl mx-auto">
          <div className="text-center max-w-2xl mx-auto mb-12">
            <p className="text-xs font-semibold uppercase tracking-widest text-brand-700">
              How It Works
            </p>
            <h2 className="font-serif text-3xl sm:text-4xl font-semibold text-ink mt-2">
              A disciplined, verifiable workflow.
            </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-4 gap-5">
            {WORKFLOW_STEPS.map((item) => (
              <div
                key={item.step}
                className="p-6 rounded-xl bg-white border border-zinc-200/80 shadow-soft flex flex-col"
              >
                <span className="font-mono text-xs font-semibold text-brand-700 bg-brand-50 border border-brand-200 px-2.5 py-1 rounded-md w-fit">
                  STEP {item.step}
                </span>
                <h3 className="text-base font-semibold text-ink mt-4">{item.title}</h3>
                <p className="text-sm text-ink-secondary mt-2 leading-relaxed flex-1">
                  {item.desc}
                </p>
              </div>
            ))}
          </div>

          {/* Architecture & Verifiability Bar */}
          <div className="mt-10 grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-5 rounded-xl bg-white border border-zinc-200/80 flex items-start gap-3">
              <ShieldCheck className="w-5 h-5 text-brand-700 shrink-0 mt-0.5" />
              <div>
                <h4 className="text-sm font-semibold text-ink">Strict User Isolation</h4>
                <p className="text-xs text-ink-secondary mt-1">
                  Every uploaded paper, FAISS index, conversation, and generated artifact is
                  strictly scoped to your authenticated account.
                </p>
              </div>
            </div>
            <div className="p-5 rounded-xl bg-white border border-zinc-200/80 flex items-start gap-3">
              <ScanText className="w-5 h-5 text-brand-700 shrink-0 mt-0.5" />
              <div>
                <h4 className="text-sm font-semibold text-ink">
                  Source Claims vs. AI Suggestions
                </h4>
                <p className="text-xs text-ink-secondary mt-1">
                  Gap analyses explicitly separate paper-backed evidence from AI-proposed
                  research opportunities.
                </p>
              </div>
            </div>
            <div className="p-5 rounded-xl bg-white border border-zinc-200/80 flex items-start gap-3">
              <Layers className="w-5 h-5 text-brand-700 shrink-0 mt-0.5" />
              <div>
                <h4 className="text-sm font-semibold text-ink">
                  Quantized ONNX Efficiency
                </h4>
                <p className="text-xs text-ink-secondary mt-1">
                  Engineered for lean cloud deployment with quantized 384-d embeddings,
                  bounded batching, and recoverable FAISS indexes.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Indic Language Support */}
      <section
        id="indic-support"
        className="py-16 sm:py-20 bg-white border-t border-zinc-200/70 px-4 sm:px-6 lg:px-8"
      >
        <div className="max-w-7xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-5">
            <p className="text-xs font-semibold uppercase tracking-widest text-brand-700">
              Indic Language Support
            </p>
            <h2 className="font-serif text-3xl font-semibold text-ink mt-2">
              Research without language barriers.
            </h2>
            <p className="text-sm sm:text-base text-ink-secondary mt-3 leading-relaxed">
              Powered by Sarvam AI’s Document Intelligence, Mayura Translation, and
              Bulbul Text-to-Speech models, IndicResearchMind bridges global academic
              literature with India’s linguistic diversity.
            </p>
            <div className="mt-6">
              <Link
                to="/register"
                className="inline-flex items-center gap-2 text-sm font-semibold text-brand-700 hover:text-brand-800"
              >
                Start translating & listening <ArrowRight className="w-4 h-4" />
              </Link>
            </div>
          </div>

          <div className="lg:col-span-7 grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3">
            {INDIC_LANGUAGES.map((lang) => (
              <div
                key={lang.code}
                className="p-3.5 rounded-xl border border-zinc-200/80 bg-canvas/60 hover:border-brand-300 transition-colors"
              >
                <p className="text-base font-semibold text-ink">{lang.native}</p>
                <div className="flex items-center justify-between mt-1">
                  <span className="text-xs text-ink-secondary">{lang.name}</span>
                  <span className="text-[10px] font-mono text-ink-muted">{lang.code}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="mt-auto border-t border-zinc-200 bg-canvas py-10 px-4 sm:px-6 lg:px-8">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4">
          <BrandLogo />
          <p className="text-xs text-ink-muted text-center">
            IndicResearchMind — Built with FastAPI, React, Quantized ONNX, FAISS CPU & Sarvam AI.
          </p>
          <div className="flex items-center gap-5 text-xs font-medium text-ink-secondary">
            <Link to="/login" className="hover:text-ink">
              Sign In
            </Link>
            <Link to="/register" className="hover:text-ink">
              Create Account
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
