import json
from wave_call import wave_call

URLS_TEST = [
    "https://example.com",
]

for url in URLS_TEST:
    data = wave_call(url, reporttype=3)
    print(json.dumps(data, indent=2, ensure_ascii=False))
    print(f"\nOK {url} | crédits restants : {data['statistics']['creditsremaining']}")