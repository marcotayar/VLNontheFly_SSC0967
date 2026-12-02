#!/usr/bin/env python3
"""Run paired image-grid grounding experiments; manifest and results are JSONL."""
import argparse
import hashlib
import json
import math
import os
import platform
import re
import time
import sys
from pathlib import Path

import torch
import transformers
from transformers import AutoModelForImageTextToText, AutoProcessor, BitsAndBytesConfig
from huggingface_hub import try_to_load_from_cache

SYSTEM = ('Divide the image into a 3x3 grid. Row by row the region names are '
          'TOP-LEFT, TOP-CENTER, TOP-RIGHT, MIDDLE-LEFT, CENTER, MIDDLE-RIGHT, '
          'BOTTOM-LEFT, BOTTOM-CENTER, BOTTOM-RIGHT. Report the one region containing '
          'the requested object. Return only JSON of the form {"region":"CENTER",'
          '"confidence":0.8}. Confidence is between 0 and 1. When the object is not '
          'visible return {"region":"NONE","confidence":0.0}.')
SYSTEM += (' Both keys region and confidence are REQUIRED for every answer, including NONE. Output one single JSON object on one line with no Markdown or explanation. The confidence must be a JSON number between 0.0 and 1.0. Never omit confidence.')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'mira_vln' / 'scripts'))
from projection import decision, parse_region_response


def parse_answer(text):
    return parse_region_response(text)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--manifest', required=True, help='JSONL: id, image, target; optional expected_regions')
    p.add_argument('--output', required=True, help='new JSONL result file')
    p.add_argument('--model', default='Qwen/Qwen3.5-2B')
    p.add_argument('--revision', default='main')
    p.add_argument('--precision', choices=['fp16', 'int8', 'int4'], default='int4')
    p.add_argument('--prune-fraction', type=float, default=0.0, help='per-layer magnitude pruning of language-model linear weights; fp16 only')
    p.add_argument('--warmup', type=int, default=1)
    p.add_argument('--repeats', type=int, default=1)
    p.add_argument('--min-confidence', type=float, default=0.5)
    p.add_argument('--max-result-age-s', type=float, default=3.0)
    p.add_argument('--max-new-tokens', type=int, default=48)
    a = p.parse_args()
    if not 0 < a.max_result_age_s <= 5: p.error('max-result-age-s must be in (0,5]')
    if not 0 <= a.min_confidence <= 1: p.error('min-confidence must be in [0,1]')
    if not 0 <= a.prune_fraction < 1: p.error('prune-fraction must be in [0,1)')
    if a.prune_fraction and a.precision != 'fp16': p.error('pruning requires fp16')
    if a.warmup < 0 or a.repeats < 1: p.error('warmup must be nonnegative and repeats positive')
    if not torch.cuda.is_available(): raise RuntimeError('CUDA GPU required')
    manifest = Path(a.manifest).resolve()
    cases = [json.loads(line) for line in manifest.read_text().splitlines() if line.strip()]
    if not cases: raise ValueError('empty manifest')
    for c in cases:
        if not all(k in c for k in ('id', 'image', 'target')): raise ValueError('each case needs id, image and target')
        c['_image'] = str((manifest.parent / c['image']).resolve())
        if not Path(c['_image']).is_file(): raise FileNotFoundError(c['_image'])
    kwargs = {'torch_dtype': torch.float16, 'device_map': {'': 0}, 'revision': a.revision}
    if a.precision == 'int4':
        kwargs['quantization_config'] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4', bnb_4bit_compute_dtype=torch.float16)
    elif a.precision == 'int8': kwargs['quantization_config'] = BitsAndBytesConfig(load_in_8bit=True)
    start = time.perf_counter()
    processor = AutoProcessor.from_pretrained(a.model, revision=a.revision)
    model = AutoModelForImageTextToText.from_pretrained(a.model, **kwargs).eval()
    prune_stats = {'method': 'none', 'fraction': 0, 'layers': 0, 'total_weights': 0, 'zeroed_weights': 0}
    if a.prune_fraction:
        prune_stats = {'method': 'per-layer-unstructured-magnitude-language-linear', 'fraction': a.prune_fraction,
                       'layers': 0, 'total_weights': 0, 'zeroed_weights': 0}
        with torch.no_grad():
            for name, module in model.named_modules():
                if not isinstance(module, torch.nn.Linear) or 'language_model.layers.' not in name:
                    continue
                w = module.weight
                k = int(w.numel() * a.prune_fraction)
                if not k: continue
                threshold = torch.kthvalue(w.detach().abs().reshape(-1).float(), k).values
                mask = w.abs() <= threshold
                prune_stats['zeroed_weights'] += int(mask.sum().item())
                prune_stats['total_weights'] += w.numel()
                prune_stats['layers'] += 1
                w.masked_fill_(mask, 0)
                del mask, threshold
        if not prune_stats['layers']: raise RuntimeError('No language-model linear layers matched pruning rule')
    torch.cuda.synchronize()
    load_s = time.perf_counter() - start
    cached_config = try_to_load_from_cache(a.model, 'config.json', revision=a.revision)
    cached_revision = Path(cached_config).parent.name if isinstance(cached_config, str) and '/snapshots/' in cached_config else None
    metadata = {'model': a.model, 'requested_revision': a.revision, 'resolved_revision': getattr(model.config, '_commit_hash', None) or cached_revision,
                'manifest_sha256': hashlib.sha256(manifest.read_bytes()).hexdigest(),
                'precision': a.precision, 'pruning': prune_stats, 'torch': torch.__version__, 'transformers': transformers.__version__,
                'gpu': torch.cuda.get_device_name(0), 'cuda': torch.version.cuda, 'platform': platform.platform(),
                'load_seconds': load_s, 'warmup': a.warmup, 'repeats': a.repeats, 'max_new_tokens': a.max_new_tokens,
                'decoding': 'greedy', 'min_confidence': a.min_confidence, 'max_result_age_s': a.max_result_age_s, 'prompt': SYSTEM}
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('x') as f:
        f.write(json.dumps({'type': 'metadata', **metadata})+'\n'); f.flush()
        def infer(c):
            messages = [{'role': 'system', 'content': [{'type': 'text', 'text': SYSTEM}]},
                        {'role': 'user', 'content': [{'type': 'image', 'url': c['_image']},
                         {'type': 'text', 'text': 'Which region contains the '+c['target']+'? Return JSON only.'}]}]
            torch.cuda.synchronize(); torch.cuda.reset_peak_memory_stats(); t = time.perf_counter()
            inputs = processor.apply_chat_template(messages, add_generation_prompt=True, tokenize=True,
                        return_dict=True, return_tensors='pt', enable_thinking=False).to('cuda:0')
            torch.cuda.synchronize(); prepared = time.perf_counter()
            with torch.inference_mode():
                generated = model.generate(**inputs, max_new_tokens=a.max_new_tokens, do_sample=False)
            torch.cuda.synchronize(); finished = time.perf_counter()
            text = processor.decode(generated[0][inputs['input_ids'].shape[-1]:], skip_special_tokens=True)
            payload = json.dumps({'text': text, 'prompt_mode': 'region', 'stamp_sec': 1, 'stamp_nanosec': 0, 'frame_id': 'offline', 'image_width': 1, 'image_height': 1})
            accepted = decision(payload, a.min_confidence) is not None
            return {'text': text, 'answer': parse_answer(text), 'parser_accepted': accepted,
                    'passes_age_lower_bound': finished-t <= a.max_result_age_s,
                    'parser_and_age_lower_bound': accepted and finished-t <= a.max_result_age_s, 'preprocess_seconds': prepared-t,
                    'generation_seconds': finished-prepared, 'total_seconds': finished-t,
                    'peak_gpu_allocated_bytes': torch.cuda.max_memory_allocated(),
                    'output_tokens': int(generated.shape[-1]-inputs['input_ids'].shape[-1])}
        for i in range(a.warmup): infer(cases[i % len(cases)])
        failures = 0
        for repetition in range(a.repeats):
            for case in cases:
                row = {'type': 'prediction', 'id': case['id'], 'image': case['image'], 'target': case['target'], 'repeat': repetition, 'image_sha256': hashlib.sha256(Path(case['_image']).read_bytes()).hexdigest()}
                if 'expected_regions' in case: row['expected_regions'] = case['expected_regions']
                try:
                    row.update(infer(case))
                    if 'expected_regions' in case:
                        row['correct'] = bool(row['answer'] and row['answer']['region'] in case['expected_regions'])
                        row['parser_correct'] = bool(row['parser_accepted'] and row['correct'])
                        row['parser_and_age_correct_lower_bound'] = bool(row['parser_and_age_lower_bound'] and row['correct'])
                except Exception as e:
                    failures += 1
                    row['error'] = str(e)
                f.write(json.dumps(row, ensure_ascii=False)+'\n'); f.flush()
                print(json.dumps(row, ensure_ascii=False), flush=True)
        if failures: sys.exit(1)
if __name__ == '__main__': main()
