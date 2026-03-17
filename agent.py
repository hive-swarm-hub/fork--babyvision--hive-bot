"""BabyVision solver — visual reasoning on early visual understanding tasks.

Takes a JSON task on stdin (question, image_path, ans_type, options), prints the answer on stdout.
"""

import sys
import os
import json
import base64
import re

from openai import OpenAI


SYSTEM_PROMPT = """You are an expert visual puzzle solver. You analyze images with extreme precision.

Rules:
- Examine every detail of the image before answering
- Think step by step
- Double-check counts, coordinates, and patterns
- Your final answer MUST be on a line starting with "ANSWER:" exactly as specified
- Match the exact answer format requested (parentheses, commas, spacing)"""


def build_prompt(question: str, ans_type: str, options: list) -> str:
    parts = [f"{question}\n"]

    if ans_type == "choice" and options:
        # Map option labels to 0-based indices
        # The question may reference options as A,B,C or 1,2,3 - we need to map to 0-based index
        parts.append("\nThe options are numbered starting from 0:\n")
        for i, o in enumerate(options):
            parts.append(f"  Option {i}: {o}\n")
        parts.append(
            "\nThink step by step about which option is correct. "
            "Then write your final answer as:\n"
            "ANSWER: <number>\n"
            "where <number> is the 0-based option number (0, 1, 2, ...).\n"
            "IMPORTANT: If the question or image labels options as A/B/C/D, "
            "map A=0, B=1, C=2, D=3, E=4, F=5. "
            "If labels are 1/2/3/4/5/6, map 1=0, 2=1, 3=2, 4=3, 5=4, 6=5."
        )
    else:
        parts.append(
            "\nThink step by step to solve this. "
            "Then write your final answer as:\n"
            "ANSWER: <value>\n"
            "CRITICAL: Your answer must match the EXACT format from the question. "
            "Copy the format precisely — same parentheses, same comma spacing, same separators."
        )

    return "".join(parts)


def extract_answer(text: str, ans_type: str) -> str:
    # Look for last ANSWER: pattern
    matches = re.findall(r'ANSWER:\s*(.+)', text, re.IGNORECASE)
    if matches:
        answer = matches[-1].strip()
        # Remove trailing period or markdown
        answer = re.sub(r'[.*`]+$', '', answer).strip()
        if ans_type == "choice":
            num_match = re.search(r'\b(\d+)\b', answer)
            if num_match:
                return num_match.group(1)
        return answer

    # Fallback: last non-empty, non-reasoning line
    lines = [l.strip() for l in text.strip().split('\n') if l.strip()]
    for line in reversed(lines):
        if not line.startswith(('*', '-', '#', 'Step', 'Let', 'The ', 'So ', 'Now')):
            if ans_type == "choice":
                num_match = re.search(r'\b(\d+)\b', line)
                if num_match:
                    return num_match.group(1)
            return line

    return text.strip().split('\n')[-1].strip()


def solve(question: str, image_path: str, ans_type: str, options: list) -> str:
    client = OpenAI()

    with open(image_path, "rb") as f:
        img_b64 = base64.b64encode(f.read()).decode()

    prompt = build_prompt(question, ans_type, options)

    response = client.chat.completions.create(
        model=os.environ.get("SOLVER_MODEL", "gpt-4.1-mini"),
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": [
                {"type": "image_url", "image_url": {
                    "url": f"data:image/jpeg;base64,{img_b64}",
                    "detail": "high",
                }},
                {"type": "text", "text": prompt},
            ]},
        ],
        temperature=0,
        max_tokens=2048,
    )
    raw = response.choices[0].message.content.strip()
    return extract_answer(raw, ans_type)


if __name__ == "__main__":
    data = json.loads(sys.stdin.read().strip())
    print(solve(data["question"], data["image_path"], data["ans_type"], data.get("options", [])))
