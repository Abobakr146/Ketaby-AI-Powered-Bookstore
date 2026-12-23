"""Compare MiniLM vs mpnet retrieval against the same book in Postgres."""  # no LLM needed

import argparse  # CLI
import sys  # sys.path fix
import time  # latency
from dataclasses import replace  # derive configs
from pathlib import Path  # repo root

REPO_ROOT = Path(__file__).resolve().parents[2]  # repo root (this file is ai_features/book_assistant_chatbot/)
if str(REPO_ROOT) not in sys.path:  # script mode
    sys.path.insert(0, str(REPO_ROOT))  # importable

from ai_features.book_assistant_chatbot.retrieval.database import RetrievalError  # DB errors
from ai_features.book_assistant_chatbot.retrieval.retrieval_config import RetrievalConfig  # config
from ai_features.book_assistant_chatbot.retrieval.retriever import BookNotFound, BookRetriever  # retrieval

MODELS = ("all-MiniLM-L6-v2", "all-mpnet-base-v2")  # both stored columns
DEFAULT_QUESTIONS = [  # book-agnostic probes
    "What is this book about?",
    "What are the main topics covered?",
    "Summarize the key ideas.",
    "Who is the author?",
    "What will I learn from this book?",
    "Which chapter discusses the main methods?",
]


def run_comparison(*, book: str, questions=None, top_k=None) -> None:  # main routine
    base = RetrievalConfig.from_env()  # env defaults
    questions = list(questions or DEFAULT_QUESTIONS)  # question list
    runs = {}  # model -> (config, retriever, results)

    for model in MODELS:  # one run per model
        config = replace(base, embedding_model=model, vector_column=None)  # switch model+column
        if top_k:  # CLI override
            config = replace(config, top_k=top_k, candidate_k=max(config.candidate_k, top_k))
        retriever = BookRetriever(config)  # DB-backed
        retriever.get_book(book)  # fail fast if the book is missing
        results = []  # per-question results
        for question in questions:  # run each question
            started = time.perf_counter()  # timer
            scored = retriever.retrieve(book, question)  # retrieval
            elapsed = time.perf_counter() - started  # latency
            real = [item for item in scored if not item.chunk.is_metadata]  # drop overview
            results.append((real, elapsed))  # record
        runs[model] = (config, retriever, results)  # store

    for model, (config, retriever, _) in runs.items():  # header
        ready = "yes" if retriever.embedding_ready else "NO (keyword only)"  # status
        print(f"\n{model}: dim={config.dimension}, column={config.vector_column}, embedding_ready={ready}")

    for index, question in enumerate(questions, start=1):  # per question
        print("\n" + "=" * 78)  # separator
        print(f"Q{index}: {question}")  # question
        top_sets = {}  # model -> ids
        for model, (_, _, results) in runs.items():  # each model
            real, elapsed = results[index - 1]  # result
            top_sets[model] = {item.chunk.chunk_id for item in real}  # id set
            print(f"\n  {model}  ({elapsed * 1000:.0f} ms)")  # latency
            if not real:  # nothing passed
                print("    (no passage above min_score)")
            for rank, item in enumerate(real, start=1):  # ranked
                chapter = item.chunk.chapter_path or "(no chunk title)"  # label
                print(f"    {rank}. [{item.score:.3f}] {chapter} ({item.chunk.chunk_id})")
        if len(top_sets) == 2:  # both ran
            first, second = (top_sets[model] for model in MODELS)  # sets
            union = first | second  # union
            overlap = len(first & second) / len(union) if union else 0.0  # Jaccard
            print(f"\n  top-k overlap (Jaccard): {overlap:.2f}")  # agreement


def main() -> None:  # CLI entry
    parser = argparse.ArgumentParser(description=__doc__)  # parser
    parser.add_argument("--book", required=True)  # book id
    parser.add_argument("--question", action="append", default=None)  # repeatable
    parser.add_argument("--top-k", type=int, default=None)  # k
    args = parser.parse_args()  # parse
    try:
        run_comparison(book=args.book, questions=args.question, top_k=args.top_k)  # run
    except (BookNotFound, RetrievalError, ValueError) as exc:  # known errors
        raise SystemExit(str(exc))  # clean exit


if __name__ == "__main__":  # script mode
    main()  # go