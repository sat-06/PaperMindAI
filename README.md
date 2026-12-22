# 📄 PaperMindAI
### AI-Powered Academic Research Workspace

PaperMindAI is a full-stack AI-powered research workspace designed to simplify academic literature analysis. It combines document intelligence, Retrieval-Augmented Generation (RAG), OCR, and multilingual AI capabilities to help users extract insights, understand research papers, and explore connections between academic studies.

Instead of manually navigating lengthy research documents, PaperMindAI brings document processing, AI-assisted analysis, semantic retrieval, and research insights together in one platform.

<p align="center">
  <a href="https://papermindai-frontend.vercel.app/"><strong>🌐 Live Application</strong></a> •
  <a href="https://papermindai-backend-sjz6.onrender.com/docs"><strong>📚 API Documentation</strong></a>
</p>

---

## ✨ Key Features

### 📑 Intelligent Document Processing
- Upload and process academic research papers in PDF format.
- Extract document content using PyMuPDF.
- Handle scanned documents through OCR processing.
- Process document content for downstream AI analysis.

### 🧠 Retrieval-Augmented Generation (RAG)
- Generate semantic embeddings from processed document content.
- Perform vector-based similarity retrieval using FAISS.
- Retrieve relevant context to support AI-generated responses.
- Enable conversational interaction with research documents.

### 📝 AI-Powered Research Summarization
- Generate structured summaries of academic papers.
- Extract important findings and research contributions.
- Simplify complex research content into understandable insights.

### ⚖️ Research Paper Comparison
- Analyze multiple research papers.
- Compare methodologies, findings, and research approaches.
- Identify similarities and differences across studies.

### 🔬 Research Gap Analysis
- Explore limitations and potential gaps in existing research.
- Identify opportunities for further investigation.
- Support literature review and research exploration.

### 🌏 Indic Language Support
- Integrate Sarvam AI for Indic-language capabilities.
- Support multilingual AI workflows through configured language services.

### 🎧 Audio Generation
- Convert generated research content into audio using Sarvam AI Bulbul TTS.
- Generate downloadable WAV audio output.

### 📊 Research Workspace
- Centralized dashboard for research activities.
- Dedicated workflows for document management, summaries, comparisons, and AI conversations.
- API-driven frontend and backend architecture.

---

## 🏗️ System Architecture

PaperMindAI follows a modular full-stack architecture that separates the frontend, API layer, document-processing pipeline, retrieval engine, and AI integrations.

```mermaid
flowchart TD
    A["User"] --> B["React + TypeScript Frontend"]
    B --> C["FastAPI Backend"]
    C --> D["Document Processing"]
    D --> E["PDF Extraction"]
    D --> F["OCR Processing"]
    E --> G["Text Chunking & Embeddings"]
    F --> G
    G --> H["FAISS Vector Store"]
    H --> I["Semantic Retrieval"]
    I --> J["RAG Pipeline"]
    J --> K["AI Model Integration"]
    K --> L["Research Insights"]
    L --> B
    C --> M["SQLAlchemy + SQLite"]
    C --> N["Sarvam AI Services"]
```

### RAG Pipeline

The document-question-answering workflow follows these stages:

1. **Document Ingestion:** Accept academic PDF documents.
2. **Text Extraction:** Extract document content using PDF processing and OCR where required.
3. **Chunking:** Prepare extracted content for semantic processing.
4. **Embedding Generation:** Generate vector representations using ONNX-based embedding inference.
5. **Vector Indexing:** Store and search document embeddings using FAISS.
6. **Semantic Retrieval:** Retrieve relevant document context based on user queries.
7. **Response Generation:** Pass retrieved context to the configured AI service to generate responses.

---

## 🛠️ Technology Stack

| Component | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| API Documentation | Swagger UI, OpenAPI |
| Database | SQLite, SQLAlchemy |
| Database Migrations | Alembic |
| Embedding Inference | ONNX Runtime |
| Vector Search | FAISS |
| PDF Processing | PyMuPDF |
| OCR | Tesseract, OpenCV, Pytesseract |
| AI Integration | Sarvam AI |
| Text-to-Speech | Sarvam Bulbul TTS |
| Deployment | Vercel, Render; AWS EC2 deployment in progress |

---

## 🔄 Application Workflow

```mermaid
flowchart LR
    A["Upload Research Paper"] --> B["PDF / OCR Processing"]
    B --> C["Text Extraction"]
    C --> D["Chunking"]
    D --> E["ONNX Embeddings"]
    E --> F["FAISS Indexing"]
    F --> G["User Query"]
    G --> H["Semantic Retrieval"]
    H --> I["RAG Context"]
    I --> J["AI Response"]
    J --> K["Research Workspace"]
```

---

## 🚀 Getting Started

### Prerequisites

Make sure you have the following installed:

- Python 3.11+
- Node.js and npm
- Git
- Tesseract OCR
- Required API credentials for configured AI services

### 1. Clone the Repository

```bash
git clone https://github.com/sat-06/PaperMindAI.git
cd PaperMindAI
```

### 2. Backend Setup

Navigate to the backend directory:

```bash
cd backend
```

Create and activate a virtual environment:

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### 3. Environment Configuration

Create a `.env` file using the provided `.env.example` as a reference.

Configure the required credentials and application settings, including the Sarvam AI API key and database configuration.

> Keep API keys and other credentials inside environment variables. Never commit your actual `.env` file to GitHub.

### 4. Database Setup

Initialize the database using the project's Alembic migrations:

```bash
alembic upgrade head
```

Run this from the backend directory where the Alembic configuration is located.

### 5. Start the Backend

```bash
uvicorn app.main:app --reload
```

Backend:

```text
http://localhost:8000
```

Interactive API documentation:

```text
http://localhost:8000/docs
```

### 6. Frontend Setup

Open another terminal and navigate to the frontend directory:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Configure the frontend API base URL in the frontend environment file, following the variable name specified in the project's environment example.

Start the development server:

```bash
npm run dev
```

Open the local frontend URL displayed in the terminal.

---

## 📁 Project Architecture

The repository is organized into separate frontend and backend applications.

```text
PaperMindAI/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── routes/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── database/
│   │   └── main.py
│   │
│   ├── alembic/
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   └── .env.example
│
└── README.md
```

*Note: Directory names are illustrative; refer to the actual repository structure for the exact module locations.*

---

## ☁️ Deployment

PaperMindAI uses a decoupled deployment architecture:

| Layer | Platform |
|---|---|
| Frontend | Vercel |
| Backend API | Render |
| Backend API documentation | FastAPI Swagger UI |
| Cloud infrastructure | AWS EC2 deployment in progress |

**Live Links**

- Frontend: https://papermindai-frontend.vercel.app/
- Backend: https://papermindai-backend-sjz6.onrender.com/
- API Documentation: https://papermindai-backend-sjz6.onrender.com/docs

---

## 🎯 Engineering Highlights

- Developed an end-to-end AI-powered research application using a modular full-stack architecture.
- Implemented a document intelligence workflow combining PDF extraction, OCR, embeddings, and vector retrieval.
- Integrated Retrieval-Augmented Generation to support context-based research interactions.
- Used ONNX Runtime for embedding inference and FAISS for semantic vector search.
- Integrated external AI services for multilingual capabilities and text-to-speech generation.
- Built RESTful API endpoints using FastAPI to connect frontend workflows with backend services.
- Designed the backend with database models and migration support using SQLAlchemy and Alembic.

---

## 🔮 Future Scope

- Strengthen persistent multi-user research history and authentication workflows.
- Improve retrieval quality and response grounding.
- Expand support for additional document formats.
- Introduce automated evaluation of RAG response quality.
- Optimize processing performance for larger research collections.
- Complete and validate AWS-based backend deployment.

---

## 👨‍💻 Author

**Satyam Kulkarni**

AI & Data Science | Machine Learning | Generative AI

- GitHub: [@sat-06](https://github.com/sat-06)
- LinkedIn: [Connect with me](https://www.linkedin.com/in/satyam-kulkarni-a0a977340/)
- Portfolio: [AI & Data Science Portfolio](https://www.satyamkulkarni.cv/)

---

<p align="center">
  <strong>PaperMindAI — Making Academic Research More Accessible Through AI.</strong>
</p>