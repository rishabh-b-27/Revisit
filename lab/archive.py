"""Retrieve locally, then constrain generated answers to a cited note."""

import json
import subprocess

from lab.local import LAB, generate


def retrieve(question: str) -> list:
    if not question.strip() or len(question) > 300:
        raise ValueError("Enter 1 to 300 characters.")
    result = subprocess.run(
        ["node", str(LAB / "retrieve.cjs")],
        input=json.dumps({"question": question}),
        text=True,
        capture_output=True,
        timeout=5,
        check=True,
    )
    return json.loads(result.stdout)


def ask(question: str) -> dict:
    hits = retrieve(question)
    if not hits:
        return dict(
            answer="No supporting note found.",
            sources=[],
            generated=False,
            usage=dict(seconds=0, prompt_tokens=0, completion_tokens=0, total_tokens=0),
        )
    source = (
        "Question: "
        + question
        + "\n"
        + "\n".join(f"{i}. {d['name']}: {d['quote']}" for i, d in enumerate(hits, 1))
    )
    allowed = [f"{i}|{hit['quote']}" for i, hit in enumerate(hits, 1)]
    run = generate((LAB / "answer.txt").read_text(), source, 80, allowed)
    number, _, draft = run["text"].partition("|")
    # The model may compress a quote, but it cannot add facts or cite a nonexistent line.
    draft = draft.strip().strip('“”"')
    if number in {str(i) for i in range(1, len(hits) + 1)}:
        hit = hits[int(number) - 1]
        if len(draft.split()) >= 4 and draft in hit["quote"]:
            return dict(
                answer=f"{hit['name']} — {draft} [1]",
                sources=[hit],
                generated=True,
                usage=run,
            )
    hit = hits[0]
    return dict(
        answer=f"{hit['name']} — {hit['quote']} [1]",
        sources=[hit],
        generated=False,
        usage=run,
    )


if __name__ == "__main__":
    import sys

    print(json.dumps(ask(" ".join(sys.argv[1:])), indent=2, ensure_ascii=False))
