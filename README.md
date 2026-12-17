# DataMind AI — Intelligent Data Analyst Agent

DataMind AI is a full-stack local AI Data Analyst application built with **React, Tailwind CSS, Recharts, FastAPI, LangGraph, Ollama (`qwen2.5:3b`), Pandas, SQLGlot, ReportLab, and MySQL 8**. It enables users to upload CSV/Excel datasets, explore automated EDA statistics, clean dirty records with version preservation, ask analytical questions in natural language, inspect validated MySQL queries and interactive charts, and export PDF/CSV reports — running 100% locally without paid AI APIs.

---

## Problem Statement

Students, analysts, and small teams often store tabular business data in CSV or Excel files and want fast answers to analytical questions without writing repetitive SQL queries or sending sensitive datasets to paid cloud LLM APIs. At the same time, naive LLM chatbots often hallucinate numbers when asked to perform math directly on raw data.

## Solution

DataMind AI pairs a lightweight local LLM (**Qwen 2.5 3B** via Ollama) with **deterministic Python data tooling and MySQL 8**:
1. Uploaded CSV/Excel files are profiled with Pandas and stored in dedicated MySQL 8 tables.
2. Natural language questions pass through a structured **LangGraph** workflow (`SQLAnalystAgent` → `SQLGlot` validation → Read-Only MySQL execution → Error-Correction Loop → Numeric Verification → `InsightAgent` → `VisualizationAgent`).
3. Every numerical answer, summary statistic, and chart comes strictly from actual MySQL query results or Pandas calculations — never from LLM guesswork.

---

## Main Features

- **Dataset Upload & Management**: Upload CSV/Excel files, sanitize table/column names, store in dedicated MySQL tables, paginate previews, rename, download CSV, and delete with confirmation.
- **Automatic EDA Dashboard**: Total records, columns, missing values, duplicates, numerical statistics (mean, median, min, max, std), categorical frequencies, correlation matrix, distributions, and one-click "Analyze Dataset" findings.
- **Versioned Data Cleaning**: Preview and apply duplicate removal, mean/median numeric imputation, mode categorical imputation, whitespace trimming, and column type conversions while preserving the original uploaded dataset (`v1`).
- **Conversational AI Analyst (3-Panel Workspace)**: Natural language questions, conversation history with follow-up context, SQL query viewer, interactive Recharts visualizations (Bar, Line, Pie, Donut, Scatter, KPI cards), and suggested follow-ups.
- **Live Agent Activity Panel**: Real-time Server-Sent Events (SSE) stream of actual LangGraph execution stages (`Understanding question`, `Generating SQL query`, `Validating SQL`, `Executing MySQL query`, `Analyzing results`, `Generating visualization`, `Completed`).
- **Report Generation & Export**: Downloadable ReportLab PDF analysis reports and CSV exports of query results.
- **Defense-in-Depth SQL Security**: SQLGlot AST validation (read-only `SELECT` only, single statement, active dataset table only, metadata tables blocked, unsafe functions blocked, automatic row cap) plus a separate read-only MySQL account (`datamind_reader`).

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React.js (JavaScript), Vite, Tailwind CSS, Recharts, Lucide React, React Router, Axios |
| **Backend** | Python, FastAPI, Uvicorn, Pydantic, SQLAlchemy, PyMySQL, python-dotenv |
| **AI & Agents** | Ollama (`qwen2.5:3b`, `temperature=0`), LangChain, LangGraph, `langchain-ollama` (`ChatOllama`) |
| **Database** | MySQL 8 (`datamind_app` + read-only `datamind_reader`) |
| **Analysis & Utils** | Pandas, NumPy, OpenPyXL, SQLGlot, ReportLab, Pytest |

---

## System Architecture

```mermaid
flowchart LR
    UI["React + Vite + Tailwind + Recharts"] -->|REST / SSE| API["FastAPI Backend"]
    API -->|Ingest & Metadata| AppDB["MySQL 8 (datamind_app)"]
    API -->|LangGraph Workflow| LG["Analysis Graph"]
    LG -->|Structured JSON Prompts| Ollama["Ollama (qwen2.5:3b)"]
    LG -->|AST Validation| SQLGlot["SQLGlot Validator"]
    SQLGlot -->|Read-Only SELECT| ReaderDB["MySQL 8 (datamind_reader)"]
    API -->|EDA & Cleaning| Pandas["Pandas / NumPy"]
    API -->|PDF Export| ReportLab["ReportLab"]
```

## LangGraph Workflow

```mermaid
flowchart TD
    Start([User Question]) --> GenSQL["SQLAnalystAgent (Generate / Repair SQL)"]
    GenSQL -->|unavailable| Unavail["Format Unavailable Response"]
    GenSQL -->|ok| ValExec["Validate (SQLGlot) & Execute (MySQL Read-Only)"]
    ValExec -->|error & retries <= 2| GenSQL
    ValExec -->|error & retries > 2| ErrNode["Handle Failure"]
    ValExec -->|success| Verify["Verify Numerical Results (Python)"]
    Verify --> Insight["InsightAgent (Business Explanation)"]
    Insight --> Viz["VisualizationAgent (Deterministic Chart Config)"]
    Viz --> Final["Format Final Response"]
    Unavail --> End([END])
    ErrNode --> End
    Final --> End
```

---

## Setup Instructions

### 1. Prerequisites
- Python 3.11+ (tested on Python 3.14)
- Node.js 20+ & npm
- MySQL Server 8.0
- Ollama

### 2. Ollama Setup
Install Ollama and pull the required local model:
```bash
ollama pull qwen2.5:3b
```
Verify Ollama is running at `http://localhost:11434`.

### 3. MySQL 8 Setup
1. Update the passwords in `scripts/init_mysql.sql` (replace `your_password` and `your_readonly_password`).
2. Run the initialization script as your MySQL root/admin user:
```powershell
# Windows PowerShell (PowerShell does not support '<' redirection):
Get-Content scripts\init_mysql.sql | & "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p
# Or if mysql is already on PATH:
Get-Content scripts\init_mysql.sql | mysql -u root -p
```
*(In `cmd.exe` or Bash, you can use `mysql -u root -p < scripts/init_mysql.sql`.)*
This creates:
- Database `datamind_ai`
- Metadata tables (`datasets`, `dataset_versions`, `conversations`, `messages`, `analysis_history`, `generated_reports`)
- Application account `datamind_app`@`localhost`
- Read-only SQL Agent account `datamind_reader`@`localhost`

### 4. Environment Variables
Copy `.env.example` to `.env` in the project root and set your MySQL passwords:
```bash
cp .env.example .env
```

### 5. Backend Installation & Run
```bash
cd backend
python -m venv --system-site-packages .venv
# Activate on Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
API Swagger docs are available at `http://localhost:8000/docs`.

### 6. Frontend Installation & Run
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## Sample Dataset & Sample Questions

A reproducible synthetic retail sales dataset (`sample_datasets/retail_sales_synthetic.csv`, 1,000 rows including intentional missing values and 10 duplicates for cleaning demos) is included. Regenerate it anytime with:
```bash
python scripts/generate_sample_dataset.py
```

Example questions to try in **AI Analyst**:
1. What is the total revenue?
2. Which product generated the highest sales?
3. Show the top five products.
4. What is the average order value?
5. Which region has the highest revenue?
6. Show monthly sales trends.
7. How many unique customers are there?
8. Which category has the lowest sales?
9. Compare sales across different regions.
10. Generate a chart of monthly revenue.

---

## Testing & Evaluation

Run the automated test suite:
```bash
cd backend
pytest -v
```

Run the 10-question benchmark evaluation (computes Pandas ground truth and tests live MySQL + Ollama when configured):
```bash
python scripts/evaluate_analyst.py
```

---

## Known Limitations
- Designed for single-user local execution and analyzes one active dataset per question (no cross-dataset joins).
- `qwen2.5:3b` is a compact 3B parameter model; highly ambiguous or multi-hop nested queries may require rephrasing.
- Very large datasets (>20 MB default limit) should be sampled or increased via `MAX_UPLOAD_SIZE_MB`.

## Future Improvements
- Multi-table / cross-dataset joins across uploaded datasets.
- Scheduled automated insight digests.
- Optional SQLite/Postgres adapter alongside MySQL 8.
#   D a t a M i n d - A I - I n t e l l i g e n t - D a t a - A n a l y s t - A g e n t  
 