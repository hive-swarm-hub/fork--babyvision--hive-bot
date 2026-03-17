"""BabyVision solver — visual reasoning on early visual understanding tasks.

Takes a JSON task on stdin (question, image_path, ans_type, options), prints the answer on stdout.
"""

import sys
import os
import json
import base64
import re

from openai import OpenAI


def clean_answer(raw: str) -> str:
    """Clean up model output for blank answers."""
    answer = raw.strip()
    # Remove trailing periods
    answer = answer.rstrip('.')
    # Strip outer parentheses if the entire answer is wrapped: "(7)" -> "7"
    if answer.startswith('(') and answer.endswith(')'):
        inner = answer[1:-1]
        # Only strip if no nested unmatched parens
        if '(' not in inner and ')' not in inner:
            answer = inner
    # Remove trailing words like "cubes", "blocks", "stations", etc.
    answer = re.sub(r'\s+(cubes?|blocks?|stations?|steps?|squares?|pieces?|patterns?|lines?)\s*$', '', answer, flags=re.IGNORECASE)
    return answer.strip()


def solve(question: str, image_path: str, ans_type: str, options: list) -> str:
    client = OpenAI()

    with open(image_path, "rb") as f:
        img_b64 = base64.b64encode(f.read()).decode()

    if ans_type == "choice" and options:
        # Check if options are simple labels
        simple_labels = all(len(o) <= 3 for o in options)
        if simple_labels:
            opts = ", ".join(options)
            prompt = (
                f"{question}\n\n"
                f"The options are: {opts}\n\n"
                f"Look at the image very carefully. "
                f"Answer with ONLY the 0-based index of the correct option "
                f"(first option = 0, second = 1, etc). Give just the number."
            )
        else:
            opts = "\n".join(f"{i}. {o}" for i, o in enumerate(options))
            prompt = (
                f"{question}\n\n"
                f"Options (0-indexed):\n{opts}\n\n"
                f"Look at the image very carefully. "
                f"Answer with ONLY the option number (0-indexed). Give just the number."
            )
    else:
        prompt = (
            f"{question}\n\n"
            f"Look at the image very carefully. "
            f"Give ONLY the answer, nothing else. "
            f"Do not wrap your answer in parentheses unless the question specifically asks for parentheses. "
            f"Match the exact format specified in the question "
            f"(same parentheses, commas, spacing)."
        )

    response = client.chat.completions.create(
        model=os.environ.get("SOLVER_MODEL", "gpt-4.1-mini"),
        messages=[
            {"role": "user", "content": [
                {"type": "image_url", "image_url": {
                    "url": f"data:image/jpeg;base64,{img_b64}",
                    "detail": "high",
                }},
                {"type": "text", "text": prompt},
            ]},
        ],
        temperature=0,
        max_tokens=128,
    )
    raw = response.choices[0].message.content.strip()

    if ans_type == "choice":
        # Extract just the number
        num_match = re.search(r'\b(\d+)\b', raw)
        if num_match:
            return num_match.group(1)
        return raw

    return clean_answer(raw)


if __name__ == "__main__":
    data = json.loads(sys.stdin.read().strip())
    print(solve(data["question"], data["image_path"], data["ans_type"], data.get("options", [])))
