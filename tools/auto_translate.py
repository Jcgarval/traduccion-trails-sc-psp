#!/usr/bin/env python3
"""Batch auto-translate Trails SC corpus to Spanish (castellano).

Backends: argos (offline), google_free, deepl, gemini (gemini-2.5-flash).
Preserves control tags, caches translations, supports resume.
"""
from __future__ import annotations
import argparse, json, os, re, time, hashlib, pathlib, urllib.request, urllib.parse, urllib.error

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKING = ROOT / "translation" / "working"
CACHE_PATH = ROOT / "translation" / "cache" / "mt_cache.json"
TAG_RE = re.compile(r"(<0x[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]+)?>|#[0-9]+[A-Za-z]?|\\x[0-9A-Fa-f]{2}|[\x00-\x1f])")
MAX_LENGTHS = {"UI": 32, "dialogue": 45, "battle": 20, "DIALOGUE": 45, "BATTLE": 20}

LORE_TERMS = [
    "Estelle","Joshua","Scherazard","Olivier","Kloe","Agate","Tita","Zin",
    "Cassius","Renne","Loewe","Ouroboros","Enforcer","Bracer","Bracer Guild",
    "Liberl","Rolent","Bose","Ruan","Zeiss","Grancel","Orbment","Quartz",
    "Arts","Crafts","S-Craft","Septium","Aureole"
]

GEMINI_BATCH_SYSTEM = """Eres un traductor profesional de JRPG al castellano de España.
Traduce líneas del juego "The Legend of Heroes: Trails in the Sky" al castellano de España natural y expresivo.

REGLAS OBLIGATORIAS:
1. Mantén el tono y género de los personajes según el contexto entre líneas. Usa castellano de España natural (no latino).
2. NO modifiques, NO rompas y NO elimines códigos de control, variables, saltos de línea ni etiquetas del motor: cualquier cosa como {0}, {1}, <0x...>, #16C, \\x07, etc. debe quedar EXACTAMENTE igual y en la misma posición relativa.
3. Mantén en inglés/original estos nombres propios y términos de lore, sin traducirlos: """ + ", ".join(LORE_TERMS) + """.
4. Devuelve un objeto JSON con una clave "translations" que sea un array de strings, en el MISMO orden y con el MISMO número de elementos que la entrada.
5. No añadas explicaciones ni texto fuera del JSON.
"""

def load_dotenv():
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip().lstrip("﻿")
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v

def load_cache():
    if CACHE_PATH.exists():
        try: return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except Exception: return {}
    return {}

def save_cache(cache):
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    tmp.replace(CACHE_PATH)

def split_tags(text):
    return TAG_RE.split(text)

def protect_for_translation(text):
    parts = split_tags(text)
    tags=[]; out=[]
    for i,p in enumerate(parts):
        if i%2==1:
            out.append(f"{{{len(tags)}}}"); tags.append(p)
        else:
            out.append(p)
    return "".join(out), tags

def restore_tags(translated, tags):
    def repl(m):
        idx=int(m.group(1))
        return tags[idx] if 0<=idx<len(tags) else m.group(0)
    return re.sub(r"\{\s*(\d+)\s*\}", repl, translated)

def translate_argos(text, translator):
    if not text.strip(): return text
    return translator.translate(text)

def translate_google_free(text):
    q = urllib.parse.quote(text)
    url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=es&dt=t&q={q}"
    req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read().decode("utf-8"))
    return "".join(x[0] for x in data[0] if x[0])

def translate_deepl(text, api_key):
    base = "https://api-free.deepl.com/v2/translate" if api_key.endswith(":fx") else "https://api.deepl.com/v2/translate"
    body = urllib.parse.urlencode({"text": text, "source_lang":"EN", "target_lang":"ES"}).encode()
    req = urllib.request.Request(base, data=body, headers={"Authorization": f"DeepL-Auth-Key {api_key}"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data["translations"][0]["text"]

DEFAULT_GEMINI_MODELS = [
    "gemini-flash-lite-latest",
    "gemini-flash-latest",
]

def gemini_request(prompt, api_key, model="gemini-flash-latest", max_retries=6):
    models = model if isinstance(model, (list, tuple)) else [model]
    body = json.dumps({
        "systemInstruction": {"parts": [{"text": GEMINI_BATCH_SYSTEM}]},
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}
    }).encode("utf-8")
    last_err = None
    for mi, m in enumerate(models):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
        delay = 2.0
        for attempt in range(max_retries):
            req = urllib.request.Request(url, data=body, headers={"Content-Type":"application/json"})
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    data = json.loads(r.read().decode("utf-8"))
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return text
            except urllib.error.HTTPError as e:
                err_body = e.read().decode("utf-8", errors="ignore")
                last_err = RuntimeError(f"Gemini HTTP {e.code} ({m}): {err_body[:300]}")
                if e.code in (429, 503):
                    wait = delay * (2 ** attempt)
                    print(f"[gemini] {e.code} on {m}, waiting {wait:.1f}s (attempt {attempt+1}/{max_retries})", flush=True)
                    time.sleep(wait)
                    continue
                if e.code == 404:
                    print(f"[gemini] 404 on {m}, rotating to next model", flush=True)
                    break  # try next model
                raise last_err
            except Exception as e:
                last_err = e
                if attempt == max_retries - 1:
                    break
                wait = delay * (2 ** attempt)
                print(f"[gemini] error {e} on {m}, retrying in {wait:.1f}s", flush=True)
                time.sleep(wait)
        # exhausted retries for this model - if 503/429, rotate to next; else raise
        if mi < len(models) - 1:
            print(f"[gemini] rotating from {m} to {models[mi+1]}", flush=True)
            continue
    raise last_err or RuntimeError("Gemini: max retries exceeded")

def translate_batch_gemini(texts, api_key, model=None):
    batch_texts = list(texts)
    prompt = (
        "Traduce las siguientes líneas al castellano de España. "
        "Mantén el contexto entre líneas (mismo personaje/escena). "
        "Devuelve JSON: {\"translations\": [ ... ]} con el mismo número de elementos y en el mismo orden.\n\n"
        "INPUT:\n" + json.dumps(batch_texts, ensure_ascii=False)
    )
    raw = gemini_request(prompt, api_key, model=model or DEFAULT_GEMINI_MODELS)
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict) and "translations" in parsed:
            out = parsed["translations"]
        elif isinstance(parsed, list):
            out = parsed
        else:
            out = list(parsed.values())[0]
    except Exception:
        m = re.search(r"\[.*\]", raw, re.DOTALL)
        if not m:
            raise RuntimeError(f"Gemini returned non-JSON: {raw[:200]}")
        out = json.loads(m.group(0))
    if len(out) != len(batch_texts):
        print(f"[gemini] batch size mismatch got {len(out)} expected {len(batch_texts)}, padding/trimming", flush=True)
        if len(out) < len(batch_texts):
            out = out + batch_texts[len(out):]
        out = out[:len(batch_texts)]
    return [str(x) if not isinstance(x, str) else x for x in out]

def get_translator(backend, api_key=None):
    if backend == "argos":
        import argostranslate.translate
        langs = argostranslate.translate.get_installed_languages()
        en = next((l for l in langs if l.code=="en"), None)
        es = next((l for l in langs if l.code=="es"), None)
        if not en or not es: raise RuntimeError("Argos en/es not installed")
        return en.get_translation(es)
    return None

def translate_text(text, backend, translator, cache, api_key=None):
    if not text or not text.strip(): return text
    ck = hashlib.sha1((backend+"|"+text).encode("utf-8")).hexdigest()
    if ck in cache: return cache[ck]
    protected, tags = protect_for_translation(text)
    if not re.sub(r"\{\d+\}|\s","",protected):
        cache[ck] = text; return text
    try:
        if backend=="argos": translated = translate_argos(protected, translator)
        elif backend=="google_free": translated = translate_google_free(protected); time.sleep(0.2)
        elif backend=="deepl": translated = translate_deepl(protected, api_key)
        elif backend=="gemini": translated = translate_batch_gemini([protected], api_key)[0]
        else: raise ValueError(backend)
    except Exception:
        return text
    result = restore_tags(translated, tags)
    cache[ck] = result
    return result

def category_for(s, key):
    cat = s.get("category")
    if cat: return cat
    if key=="battle_strings": return "battle"
    if key=="text_table_strings": return "UI"
    return "dialogue"

def spanish_len(text):
    return len(TAG_RE.sub("", text))

def needs_translation(s, src):
    cur_es = s.get("spanish","")
    return (not cur_es) or cur_es==src or re.search(r"<TAG_\d+>", cur_es)

def apply_translation(s, es, key):
    s["spanish"]=es; s["language"]="es"; s["spanish_length"]=spanish_len(es)
    cat=category_for(s,key); maxl=MAX_LENGTHS.get(cat,45)
    s["length_violation"]=s["spanish_length"]>maxl
    s["status"]="length_violation" if s["length_violation"] else "translated"

def process_gemini(data, disc, cache, api_key, limit, total_done_ref, batch_size=50, pause=4.5, model=None):
    changed = 0
    for key in ["event_strings","battle_strings","text_table_strings"]:
        items = data.get(key, [])
        pending = []
        for idx, s in enumerate(items):
            if limit and total_done_ref[0] >= limit: break
            src = s.get("text","")
            if not needs_translation(s, src): continue
            protected, tags = protect_for_translation(src)
            ck = hashlib.sha1(("gemini|"+src).encode("utf-8")).hexdigest()
            if ck in cache:
                apply_translation(s, cache[ck], key)
                changed += 1; total_done_ref[0] += 1
                continue
            if not src.strip() or not re.sub(r"\{\d+\}|\s","",protected):
                cache[ck] = src; apply_translation(s, src, key)
                changed += 1; total_done_ref[0] += 1
                continue
            pending.append((idx, src, protected, tags, ck))
        i = 0
        while i < len(pending):
            if limit and total_done_ref[0] >= limit: break
            batch = pending[i:i+batch_size]
            batch_protected = [p for _,_,p,_,_ in batch]
            try:
                translated_protected = translate_batch_gemini(batch_protected, api_key, model=model)
            except Exception as e:
                print(f"[gemini] batch error: {e} - skipping batch (will retry on --resume)", flush=True)
                i += batch_size
                time.sleep(pause)
                continue
            for (idx_item, src, protected, tags, ck), tr_prot in zip(batch, translated_protected):
                es = restore_tags(tr_prot, tags)
                cache[ck] = es
                apply_translation(items[idx_item], es, key)
                changed += 1; total_done_ref[0] += 1
            i += batch_size
            if total_done_ref[0] % 200 < batch_size:
                save_cache(cache)
                print(f"[{disc}] {total_done_ref[0]} translated, cache={len(cache)}", flush=True)
            time.sleep(pause)
        save_cache(cache)
    return changed

def main():
    global CACHE_PATH
    load_dotenv()
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["argos","google_free","deepl","gemini"], default="argos")
    ap.add_argument("--disc", default="all", choices=["1","2","all"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--api-key", default=None)
    ap.add_argument("--out-dir", default=str(WORKING))
    ap.add_argument("--cache", default=str(CACHE_PATH))
    ap.add_argument("--batch-size", type=int, default=50)
    ap.add_argument("--pause", type=float, default=4.5)
    ap.add_argument("--model", default=os.environ.get("GEMINI_MODEL","gemini-flash-lite-latest,gemini-flash-latest"))
    ap.add_argument("--resume", action="store_true", default=True)
    args = ap.parse_args()
    CACHE_PATH = pathlib.Path(args.cache)
    cache = load_cache()
    api_key = args.api_key
    if args.backend == "deepl":
        api_key = api_key or os.environ.get("DEEPL_API_KEY")
    if args.backend == "gemini":
        api_key = api_key or os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise SystemExit("GEMINI_API_KEY not found in .env or environment")
    translator = get_translator(args.backend, api_key) if args.backend=="argos" else None
    discs = [1,2] if args.disc=="all" else [int(args.disc)]
    out_dir = pathlib.Path(args.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    total_done_ref = [0]
    for disc in discs:
        path = out_dir / f"disc{disc}.json"
        if not path.exists(): path = ROOT/"translation"/"corpus"/f"disc{disc}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        if args.backend == "gemini":
            model_list = [m.strip() for m in args.model.split(",") if m.strip()]
            changed = process_gemini(data, disc, cache, api_key, args.limit, total_done_ref, args.batch_size, args.pause, model_list)
        else:
            changed = 0
            for key in ["event_strings","battle_strings","text_table_strings"]:
                for s in data.get(key,[]):
                    if args.limit and total_done_ref[0]>=args.limit: break
                    src=s.get("text","")
                    if not needs_translation(s, src): continue
                    es = translate_text(src, args.backend, translator, cache, api_key)
                    apply_translation(s, es, key)
                    changed+=1; total_done_ref[0]+=1
                    if total_done_ref[0]%200==0:
                        save_cache(cache); print(f"[{disc}] {total_done_ref[0]} translated, cache={len(cache)}", flush=True)
                if args.limit and total_done_ref[0]>=args.limit: break
        save_cache(cache)
        if not args.dry_run:
            outp = out_dir / f"disc{disc}.json"
            outp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Wrote {outp} ({changed} changed)", flush=True)
        else:
            print(f"Dry-run disc{disc}: {changed} would change", flush=True)
    save_cache(cache); print(f"DONE total={total_done_ref[0]} cache={len(cache)}", flush=True)

if __name__=="__main__":
    main()