import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'api'))

from app.schemas import (  # noqa: E402
    AnalyzeRequest,
    CheckResult,
    Finding,
    JobResult,
    JobStatus,
    NormalizedReport,
    Report,
)

MODELS = [AnalyzeRequest, JobStatus, Finding, CheckResult, NormalizedReport, Report, JobResult]

defs = {}
for model in MODELS:
    schema = model.model_json_schema(ref_template='#/$defs/{model}')
    defs.update(schema.pop('$defs', {}))
    defs[model.__name__] = schema

names = [m.__name__ for m in MODELS]
root = {
    'title': 'ApiModels',
    'type': 'object',
    'additionalProperties': False,
    'properties': {n: {'$ref': f'#/$defs/{n}'} for n in names},
    'required': names,
    '$defs': defs,
}

out = ROOT / 'frontend' / 'src' / 'api' / 'schema.json'
out.parent.mkdir(parents=True, exist_ok=True)
with out.open('w', newline='\n') as f:
    json.dump(root, f, indent=2, sort_keys=True)
    f.write('\n')