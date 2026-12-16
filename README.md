# 🛡️ API Contract Guardian

<p align="center">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=25&pause=1000&color=6366F1&center=true&vCenter=true&width=700&lines=Detect+API+Breaking+Changes;Validate+OpenAPI+Specifications;Analyze+TypeScript+Compatibility;Protect+Frontend+%26+Backend+Contracts" alt="Typing SVG" />
</p>

<p align="center">
  **Find API contract problems before they reach production.**
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" />
  <img src="https://img.shields.io/badge/JavaScript-Frontend-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black" />
  <img src="https://img.shields.io/badge/AI-Groq-6366F1?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Status-Active%20Development-orange?style=for-the-badge" />
</p>

---

## 🚀 About the Project

**API Contract Guardian** is a developer tool designed to identify API contract mismatches and compatibility issues between backend and frontend applications.

It helps developers validate API specifications, compare API versions, detect TypeScript compatibility issues, and use AI-assisted analysis to understand potential breaking changes.

## ✨ Features

- **Git Diff Analysis** — Identify changes between backend versions.
- **OpenAPI Validation** — Validate OpenAPI specifications and detect errors.
- **ZIP Bundle Validation** — Work with bundled API specification files.
- **API Comparison** — Compare two OpenAPI specifications.
- **Bundle Comparison** — Compare API specification bundles.
- **TypeScript AST Analysis** — Inspect TypeScript declarations and compatibility.
- **AI Impact Analysis** — Generate explanations and suggested fixes using Groq.
- **Input Protection** — Enforce upload-size and AI input limits.

## 🧰 Tech Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Frontend | HTML, CSS, JavaScript |
| API Documentation | OpenAPI |
| Code Analysis | TypeScript AST |
| AI Integration | Groq API |
| Testing | Pytest |
| Deployment | Render |

## 🏗️ Architecture

```text
             API Contract Guardian
                      |
          +-----------+-----------+
          |                       |
      Frontend                 Backend
   HTML/CSS/JS                 FastAPI
          |                       |
          +-----------+-----------+
                      |
        +-------------+-------------+
        |             |             |
    Git Diff      OpenAPI       TypeScript
    Analysis     Validation      Analysis
                      |
                AI Analysis
                   Groq
```

## ⚙️ Local Installation

### 1. Clone the repository

```bash
git clone https://github.com/AP2203/api-contract-guardian.git
cd api-contract-guardian
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it:

**Linux / Fedora**
```bash
source .venv/bin/activate
```

**Windows**
```bash
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```env
GROQ_API_KEY=your_groq_api_key
```

Keep your API key private. Never commit `.env` to GitHub.

### 5. Start the backend

```bash
uvicorn backend.main:app --reload
```

The API will be available at:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

### 6. Open the frontend

Open `index.html` in your browser and configure the backend API URL if required.

## 🧪 Run Tests

```bash
pytest -q
```

## 🌐 Live Deployment

- **Frontend:** https://api-contract-guardian-1-t8na.onrender.com/
- **Backend:** https://api-contract-guardian-h28i.onrender.com/
- **Health Check:** https://api-contract-guardian-h28i.onrender.com/health
- **OpenAPI Schema:** https://api-contract-guardian-h28i.onrender.com/openapi.json

## 🎯 Project Goal

The goal of API Contract Guardian is to make API integration safer and easier by detecting compatibility problems early, explaining potential impacts, and helping developers make informed corrections.

## ⚠️ Development Status

This project is under active development. Features and validation behavior are still being tested. AI-generated suggestions should always be reviewed before applying them to production code.

## 🤝 Contributing

Contributions, bug reports, and suggestions are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Make your changes.
4. Run the test suite.
5. Submit a pull request.

## 📄 License

Add the project's chosen license here before publishing.

---

<p align="center">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=500&size=18&pause=1200&color=6366F1&center=true&vCenter=true&width=550&lines=Build+Reliable+APIs.;Detect+Breaking+Changes.;Ship+With+Confidence." alt="Footer animation" />
</p>

<p align="center">
  **API Contract Guardian — Protecting the connection between frontend and backend.**
</p>
