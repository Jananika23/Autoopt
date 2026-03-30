# AutoOpt

AutoOpt is a Python tool that profiles your script, picks hardware-aware optimizations (NumPy, Numba, parallel, GPU), benchmarks variants, validates output, and can self-heal failed runs with Gemini—then saves the fastest correct version or generates code from a natural-language prompt.

## Quick start

```bash
cd backend
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r ../requirements.txt
```

Set `GEMINI_API_KEY` in `backend/.env` (loaded by `backend/utils/config.py`).

### Optimize a file

```bash
python3 agent.py ../test_codes/data_processing_test.py
```

### Generate from a prompt

If the argument is not an existing file path, it is treated as a prompt:

```bash
python3 agent.py "Write a script that prints the sum of 1 to 1000"
```

## Optional: Docker sandbox

From the repo root:

```bash
docker build -t autoopt-sandbox .
```

## Layout

| Path | Role |
|------|------|
| `backend/agent.py` | Main entry, LangGraph pipeline |
| `backend/executor.py` | Run scripts / optional sandbox |
| `backend/optimizer_*.py` | Vector, Numba, parallel, GPU |
| `backend/agents/` | Creator, profiler, validator, healer, economist |
| `backend/utils/config.py` | Environment / API key |
| `test_codes/` | Sample scripts |
| `temp/` | Prompt-generated code |

## Author

Jananika S
