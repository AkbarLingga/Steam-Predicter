"""Helper HTTP bersama: satu session, jeda antar-request, dan retry saat dibatasi (rate limit)."""
import time

import requests

USER_AGENT = "Mozilla/5.0 (PjBL Machine Learning - academic research, non-commercial)"

_session = requests.Session()
_session.headers.update({"User-Agent": USER_AGENT})
_last_call = 0.0


def get(url, params=None, delay=1.6, max_retries=6, timeout=40):
    """GET dengan jeda minimum `delay` detik antar-request dan backoff saat 429/5xx."""
    global _last_call
    for attempt in range(max_retries):
        wait = delay - (time.time() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.time()
        try:
            r = _session.get(url, params=params, timeout=timeout)
        except requests.RequestException as e:
            backoff = 10 * (attempt + 1)
            print(f"  [!] koneksi gagal ({e.__class__.__name__}), coba lagi dalam {backoff}s")
            time.sleep(backoff)
            continue
        if r.status_code == 200:
            return r
        if r.status_code in (429, 403) or r.status_code >= 500:
            backoff = 60 * (attempt + 1)
            print(f"  [!] HTTP {r.status_code}, kemungkinan rate limit. Tunggu {backoff}s")
            time.sleep(backoff)
            continue
        r.raise_for_status()
    raise RuntimeError(f"Gagal mengambil {url} setelah {max_retries} percobaan")
