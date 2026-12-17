
# 🧠 DataMind AI — Intelligent Data Analyst Agent

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![React](https://img.shields.io/badge/React-Frontend-61DAFB?logo=react)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi)
![MySQL](https://img.shields.io/badge/MySQL-8.0-4479A1?logo=mysql)
![LangGraph](https://img.shields.io/badge/LangGraph-Agentic_AI-1C3C3C)
![Ollama](https://img.shields.io/badge/Ollama-Qwen2.5_3B-black)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-UI-06B6D4?logo=tailwindcss)

> Transform raw data into meaningful insights using intelligent AI agents, natural language, and automated analytics.

## 📌 Overview

DataMind AI is a full-stack, AI-powered data analytics application that enables users to upload, clean, explore, analyze, and visualize datasets through natural language conversations.

It combines **LangGraph, Ollama, FastAPI, React, and MySQL** to generate analytical insights using actual database results rather than LLM-generated numerical guesses.

The application runs entirely locally without requiring paid AI APIs.

---

## 🎯 Problem Statement

Traditional data analysis requires SQL knowledge, manual data cleaning, repetitive queries, and visualization skills. Conventional AI chatbots may also hallucinate numerical results.

DataMind AI addresses these challenges by combining local LLMs with deterministic data processing, validated SQL execution, and automated visualization.

---

## ✨ Key Features

- **Dataset Management:** Upload, preview, rename, download, and delete CSV/Excel datasets.
- **Automated EDA:** Statistical summaries, missing values, duplicates, correlations, and distributions.
- **Versioned Data Cleaning:** Duplicate removal, missing value imputation, whitespace trimming, and type conversion with original dataset preservation.
- **Conversational AI Analyst:** Ask analytical questions in natural language with follow-up context.
- **Text-to-SQL:** Generate, validate, execute, and automatically correct MySQL queries.
- **Interactive Visualizations:** Bar, line, pie, donut, scatter charts, and KPI cards.
- **Live Agent Activity:** Real-time LangGraph execution updates using Server-Sent Events (SSE).
- **Report Generation:** Export analytical reports as PDF and CSV files.
- **SQL Security:** AST-based validation, restricted table access, and read-only database execution.
- **Local AI:** Privacy-focused processing using Ollama without paid AI APIs.

---

## 🛠 Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React.js, Vite, Tailwind CSS |
| Visualization | Recharts, Lucide React |
| Backend | Python, FastAPI, Uvicorn |
| AI Model | Qwen 2.5 3B |
| LLM Runtime | Ollama |
| Agent Orchestration | LangGraph, LangChain |
| Database | MySQL 8, SQLAlchemy, PyMySQL |
| Data Analysis | Pandas, NumPy, OpenPyXL |
| SQL Validation | SQLGlot |
| Report Generation | ReportLab |
| Testing | Pytest |

---

## 🏗 System Architecture

```mermaid
flowchart LR
    User["User"] --> UI["React Frontend"]
    UI -->|REST / SSE| API["FastAPI Backend"]
    API --> LG["LangGraph"]
    API --> DB["MySQL 8"]
    API --> PD["Pandas / NumPy"]
    API --> PDF["ReportLab"]
    LG --> LLM["Ollama - Qwen 2.5 3B"]
    LG --> SQL["SQLGlot Validator"]
    SQL -->|Read-Only Queries| DB
```

---

## 🤖 AI Agent Workflow

```mermaid
flowchart TD
    A["User Question"] --> B["SQLAnalystAgent"]
    B --> C["SQL Validation"]
    C -->|Valid| D["MySQL Execution"]
    C -->|Invalid| E{"Retries remaining?"}
    D -->|Error| E
    E -->|Yes| B
    E -->|No| F["Handle Failure"]
    D -->|Success| G["Numerical Verification"]
    G --> H["InsightAgent"]
    H --> I["VisualizationAgent"]
    I --> J["Final Response"]
```

| Agent | Responsibility |
|---|---|
| SQLAnalystAgent | Generates and repairs SQL queries |
| SQL Validator | Validates query syntax and security |
| Numerical Verification | Checks numerical results using Python |
| InsightAgent | Generates understandable analytical explanations |
| VisualizationAgent | Generates chart configurations from query results |

---

## 🔐 SQL Security

DataMind AI implements multiple security layers:

- SQLGlot AST-based query validation.
- Only read-only `SELECT` queries permitted.
- Multiple SQL statements blocked.
- Access restricted to the active dataset.
- Unsafe functions and metadata tables blocked.
- Automatic query result limits.
- Separate application and read-only MySQL accounts.

---

## 🚀 Installation and Setup

### Prerequisites

- Python 3.11+
- Node.js 20+
- MySQL Server 8.0
- Ollama
- npm

### 1. Configure Ollama

Download the required model:

```bash
ollama pull qwen2.5:3b
```

Start Ollama if it is not already running:

```bash
ollama serve
```

### 2. Configure MySQL

Update the database passwords in:

```text
scripts/init_mysql.sql
```

Run the initialization script using Windows PowerShell:

```powershell
Get-Content scripts\init_mysql.sql | mysql -u root -p
```

If MySQL is not available in your system PATH:

```powershell
Get-Content scripts\init_mysql.sql | & "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p
```

The script creates:

- Database: `datamind_ai`
- Application account: `datamind_app`
- Read-only account: `datamind_reader`

### 3. Configure Environment Variables

```powershell
Copy-Item .env.example .env
```

Update the `.env` file with your MySQL credentials and Ollama configuration.

> Never commit your `.env` file or database credentials to GitHub.

### 4. Start the Backend

```powershell
cd backend
python -m venv --system-site-packages .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```

### 5. Start the Frontend

Open a new terminal from the project root:

```bash
cd frontend
npm install
npm run dev
```

### Application Endpoints

| Service | URL |
|---|---|
| Frontend | http://localhost:5173 |
| Backend | http://localhost:8000 |
| Swagger API | http://localhost:8000/docs |
| Ollama | http://localhost:11434 |

---

## 📊 Sample Dataset

The repository includes a synthetic retail sales dataset containing 1,000 records, intentional missing values, and 10 duplicate records.

```text
sample_datasets/retail_sales_synthetic.csv
```

Regenerate the dataset:

```bash
python scripts/generate_sample_dataset.py
```

---

## 💬 Example Questions

- What is the total revenue?
- Which product generated the highest sales?
- Show the top five products.
- What is the average order value?
- Which region has the highest revenue?
- Show monthly sales trends.
- How many unique customers are there?
- Compare sales across different regions.
- Generate a chart of monthly revenue.

---

## 🧪 Testing and Evaluation

Run automated tests:

```bash
cd backend
pytest -v
```

Run the 10-question analytical benchmark from the project root:

```bash
python scripts/evaluate_analyst.py
```

The benchmark compares analytical results against Pandas-generated ground truth and uses live MySQL and Ollama services when configured.

---

## ⚠️ Known Limitations

- Designed for single-user local execution.
- Supports one active dataset per question.
- Complex queries may require rephrasing.
- Default dataset upload limit is 20 MB.
- AI inference speed depends on system hardware.

---

## 🔮 Future Enhancements

- [ ] Cross-dataset and multi-table analysis.
- [ ] Predictive analytics and forecasting.
- [ ] Scheduled automated insight reports.
- [ ] PostgreSQL and SQLite support.
- [ ] Multi-user authentication.
- [ ] Docker-based deployment.

---

## 👨‍💻 Author

**Kakumanu Venkata Sri Harsha**

- GitHub: [SriHarsha-17](https://github.com/SriHarsha-17)

---

## ⭐ Support

If you find this project useful, consider giving the repository a star.

---

<p align="center">
  <b>DataMind AI — From Raw Data to Intelligent Insights</b>
</p>
