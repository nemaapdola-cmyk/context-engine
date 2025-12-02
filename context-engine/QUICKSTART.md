# Quick Start Guide

## Prerequisites

- Python 3.11+
- Docker & Docker Compose
- 8GB+ RAM recommended

## Installation Steps

### 1. Clone & Setup

```bash
cd context-engine
```

### 2. Create Virtual Environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -e .
pip install -e ".[dev]"
```

### 4. Start Databases

```bash
docker-compose up -d
```

Wait for services to be ready (~30 seconds).

### 5. Configure Environment

```bash
copy .env.example .env
# Edit .env if needed
```

### 6. Test Installation

```bash
# Start API server
uvicorn src.api.main:app --reload

# In another terminal, test
curl http://localhost:8000/health
```

## Usage

### Index a Repository

```python
from src.core.engine import ContextEngine

engine = ContextEngine()

await engine.index_repository(
    repo_path="/path/to/repo",
    languages=["python", "javascript"]
)
```

### Query for Code

```python
context = await engine.query(
    query="Find authentication functions",
    limit=10
)

# Get formatted context for LLM
formatted = engine.context_assembler.format_for_prompt(context)
print(formatted)
```

### Using the API

```bash
# Start server
uvicorn src.api.main:app --host 0.0.0.0 --port 8000

# Index repo
curl -X POST http://localhost:8000/index \
  -H "Content-Type: application/json" \
  -d '{"repo_path": "/path/to/repo"}'

# Query
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "authentication", "limit": 5}'
```

## Next Steps

- Check `examples/` folder for more examples
- Read the full documentation
- Run tests: `pytest`
- Monitor Celery workers: http://localhost:5555 (Flower)
- Explore Neo4j graph: http://localhost:7474
- Qdrant dashboard: http://localhost:6333/dashboard
