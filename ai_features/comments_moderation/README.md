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

```python
from src.moderation import moderate_comment

result = moderate_comment("Your comment here")
print(result)
```
