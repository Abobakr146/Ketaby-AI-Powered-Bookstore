# Ketaby Comments Moderation

An AI-powered moderation system for English and Arabic comments.

## Moderation Decisions

- **APPROVE:** Safe comment.
- **REVIEW:** Requires human moderator review.
- **REJECT:** Violates moderation rules.

## Models

- General Toxicity: `Horizon-Labs/multilingual-toxicity-small`
- Hate Speech: `KSvendsen/EA-HS`
- Egyptian Hate Speech: `IbrahimAmin/marbertv2-finetuned-egyptian-hate-speech-detection`
- Context Analysis: Gemini `gemini-3.1-flash-lite`

## Project Structure

- `src/`: Main source code.
- `datasets/`: Evaluation datasets.
- `tests/`: Project tests.
- `experiments/`: Experiments and debugging scripts.
- `main.py`: Command-line entry point.

## Requirements

- Python 3.12
- PyTorch
- Transformers
- Google Gen AI SDK
- python-dotenv

Install dependencies:

```bash
pip install -r requirements.txt
```

## Usage

Standalone (from this directory):

```python
from src.moderation import moderate_comment

result = moderate_comment("Your comment here")
print(result)
```

From the repository root:

```python
from ai_features.comments_moderation.src.moderation import moderate_comment
```

The Django API imports it through `apps/api/apps/reviews/moderation.py` and
maps `APPROVE` → `published`, `REVIEW` → `pending`, `REJECT` → `rejected`.
Models and the Gemini client load lazily on first use; if they are missing or
the call fails, the Django adapter queues the review for human moderation.

Environment: put `GEMINI_API_KEY=...` in `apps/api/.env` (or a local `.env`
here). Set `REVIEW_MODERATION_ENABLED=0` in `apps/api/.env` to turn off
automatic screening without uninstalling the ML dependencies.
