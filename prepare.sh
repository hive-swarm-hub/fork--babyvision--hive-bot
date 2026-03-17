#!/usr/bin/env bash
set -euo pipefail
mkdir -p data/images
echo "Downloading BabyVision..."
python3 << 'PY'
from datasets import load_dataset
import json, pathlib

ds = load_dataset('UnipatAI/BabyVision', split='train')

out = pathlib.Path('data/test.jsonl')
with out.open('w') as f:
    for i, row in enumerate(ds):
        img_path = f'data/images/{i:04d}.jpg'
        img = row['image'].convert('RGB') if row['image'].mode != 'RGB' else row['image']
        img.save(img_path)

        answer = str(row['choiceAns']) if row['ansType'] == 'choice' else str(row['blankAns'] or '')

        f.write(json.dumps({
            'question': row['question'],
            'ans_type': row['ansType'],
            'options': row['options'] if row['options'] else [],
            'answer': answer,
            'image_path': img_path,
            'subtype': row['subtype'],
        }) + '\n')

print(f'Wrote {len(ds)} problems to {out}')
PY
echo "Done. $(wc -l < data/test.jsonl) problems in data/test.jsonl"
