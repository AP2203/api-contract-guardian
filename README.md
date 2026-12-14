---
title: API Contract Guardian
emoji: 🔥
colorFrom: yellow
colorTo: indigo
sdk: static
pinned: false
---

# API Contract Guardian

**Detect API contract changes before they break your frontend.**

API Contract Guardian validates OpenAPI specifications and compares API versions to identify potentially breaking contract changes. It helps developers understand how backend API modifications can affect frontend integrations.

The project includes a static frontend, a FastAPI validation and comparison backend, and a separate optional Gradio-based AI application.

## Key Features

### OpenAPI Validation
- Validate OpenAPI specifications in JSON, YAML, and YML formats.
- Detect parsing and specification validation errors.
- Return structured validation results.

### API Version Comparison
Compare two validated OpenAPI specifications and identify changes such as:

- Endpoint and HTTP method removal.
- Parameter removal and parameter type changes.
- Newly required parameters.
- Request body removal or newly required request bodies.
- Request and response media type removal.
- Response status code removal.
- Response field removal and type changes.
- Required and optional field changes.
- Enum and nullable changes.
- Reusable component schema changes.
- Authentication requirement and security scheme changes.

### ZIP Bundle Support
- Validate OpenAPI specifications packaged with external reference files.
- Resolve relative external `$ref` references inside ZIP bundles.
- Compare two ZIP bundles, including changes in externally referenced schemas.
- Reject unsafe or invalid ZIP archives.

### Security and Upload Limits
The backend applies upload and archive-processing limits to reduce resource-exhaustion and unsafe archive risks.

| Limit | Maximum |
|---|---:|
| Individual OpenAPI file | 5 MB |
| ZIP bundle upload | 20 MB |
| Extracted bundle size | 15 MB |
| Individual extracted file | 5 MB |
| Files in a bundle | 101 |
| ZIP entries, including directories | 202 |
| External reference file | 1 MB |
| Total external reference data | 10 MB |
| External reference count | 100 |
| External reference depth | 50 |

The bundle loader also checks unsafe paths, duplicate paths, symbolic links, encrypted entries, and archive size inconsistencies.

## Project Architecture

```text
api-contract-guardian/
│
├── index.html
│   └── Static frontend
│
├── backend/
│   ├── app.py
│   ├── routes/
│   │   ├── validation.py
│   │   └── comparison.py
│   │
│   └── services/
│       ├── openapi_validator.py
│       ├── contract_diff.py
│       ├── bundle_loader.py
│       ├── bundle_service.py
│       ├── bundle_comparison_service.py
│       └── external_ref_resolver.py
│
├── tests/
├── app.py
├── requirements.txt
├── requirements-ai.txt
└── README.md
```

## Technology Stack

| Area | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend API | Python, FastAPI |
| API specification validation | openapi-spec-validator |
| YAML parsing | PyYAML |
| API testing | Pytest, HTTPX |
| Optional AI interface | Gradio |
| Optional model inference | llama-cpp-python |
| Model hosting | Hugging Face Hub |

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/AP2203/api-contract-guardian.git

cd api-contract-guardian
```

### 2. Create a virtual environment

```bash
python -m venv .venv

source .venv/bin/activate
```

### 3. Install backend dependencies

```bash
python -m pip install --upgrade pip

pip install -r requirements.txt
```

### 4. Start the FastAPI backend

```bash
uvicorn backend.app:app --reload
```

The backend will be available at:

- API root: `http://127.0.0.1:8000/`
- Health check: `http://127.0.0.1:8000/health`
- Swagger documentation: `http://127.0.0.1:8000/docs`
- ReDoc documentation: `http://127.0.0.1:8000/redoc`

### 5. Run the static frontend

Open another terminal in the project directory:

```bash
python -m http.server 5500
```

Open:

`http://127.0.0.1:5500`

The static frontend and FastAPI backend are separate components. The optional remote inference configuration is also separate; do not assume the frontend automatically uses the FastAPI comparison endpoints.

## API Endpoints

Base URL:

```text
http://127.0.0.1:8000
```

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Service information |
| GET | `/health` | Health check |
| POST | `/api/v1/validate` | Validate one OpenAPI file |
| POST | `/api/v1/validate-bundle` | Validate a ZIP bundle |
| POST | `/api/v1/compare` | Compare two OpenAPI files |
| POST | `/api/v1/compare-bundles` | Compare two ZIP bundles |

### Validate an OpenAPI file

```bash
curl -X POST \
  http://127.0.0.1:8000/api/v1/validate \
  -F "file=@openapi.yaml"
```

Example successful response:

```json
{
  "valid": true,
  "filename": "openapi.yaml",
  "errors": [],
  "message": "OpenAPI specification is valid."
}
```

### Validate a ZIP bundle

The ZIP archive should contain the main OpenAPI document and any referenced external schema files.

```bash
curl -X POST \
  http://127.0.0.1:8000/api/v1/validate-bundle \
  -F "file=@api-bundle.zip" \
  -F "main_file=openapi.yaml"
```

### Compare two OpenAPI specifications

```bash
curl -X POST \
  http://127.0.0.1:8000/api/v1/compare \
  -F "old_file=@openapi-v1.yaml" \
  -F "new_file=@openapi-v2.yaml"
```

### Compare two ZIP bundles

```bash
curl -X POST \
  http://127.0.0.1:8000/api/v1/compare-bundles \
  -F "old_bundle=@api-v1.zip" \
  -F "new_bundle=@api-v2.zip" \
  -F "old_main_file=openapi.yaml" \
  -F "new_main_file=openapi.yaml"
```

## Understanding Comparison Results

A comparison response contains three important fields:

| Field | Description |
|---|---|
| `breaking` | Indicates whether breaking changes were detected |
| `breaking_changes` | List of detected breaking changes |
| `security_changes` | List of authentication-related changes classified separately |
| `summary` | Total number of breaking changes |

Example response structure:

```json
{
  "breaking": true,
  "breaking_changes": [
    {
      "type": "response_type_changed",
      "location": "GET /students response 200 (application/json).id",
      "message": "Response type changed from ['integer'] to ['string']."
    }
  ],
  "security_changes": [],
  "summary": {
    "total_breaking_changes": 1
  }
}
```

The exact findings depend on the specifications being compared. Security changes are reported separately and do not automatically increase the breaking-change count.

## Running Tests

Run the complete test suite:

```bash
python -m pytest -v
```

Check Python syntax:

```bash
python -m py_compile \
  backend/app.py \
  backend/routes/validation.py \
  backend/routes/comparison.py \
  backend/services/*.py
```

## Optional AI Application

The repository also contains a separate Gradio-based AI application.

Install its additional dependencies:

```bash
pip install -r requirements-ai.txt
```

Run:

```bash
python app.py
```

This application uses a Hugging Face-hosted GGUF model through `llama-cpp-python`.

**Note:** The AI application is separate from the FastAPI backend. Its model download, inference environment, and hardware compatibility must be configured and tested independently.

## Current Scope and Limitations

- The FastAPI backend validates OpenAPI documents and compares supported contract structures.
- The comparison engine focuses on detected contract changes; it is not a complete semantic equivalence checker for every OpenAPI feature.
- External references are resolved from files included in ZIP bundles.
- The static frontend's built-in analyzer is pattern-based, not an AI model.
- Optional remote AI inference and the Gradio application are separate from the core FastAPI API.

## Contributing

Contributions, bug reports, and feature suggestions are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Implement and test your changes.
4. Run the test suite.
5. Submit a pull request.

## License

Add the repository's applicable license information here.

---

**API Contract Guardian — Catch contract-breaking changes before they reach production.**
