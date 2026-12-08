import json, os, math
from pathlib import Path
from datetime import datetime, timezone

def usage_fields(usage):
    usage=usage or {}
    def count(value):
        return value if isinstance(value,int) and not isinstance(value,bool) and value>=0 else None
    return dict(input_tokens=count(usage.get('prompt_tokens')),output_tokens=count(usage.get('completion_tokens')),
                reasoning_tokens=count((usage.get('completion_tokens_details') or {}).get('reasoning_tokens',usage.get('reasoning_tokens'))),
                cache_hit_tokens=count(usage.get('prompt_cache_hit_tokens',(usage.get('prompt_tokens_details') or {}).get('cached_tokens'))))

def estimate_cost(model,fields,path=None):
    # No implicit prices; only an explicitly verified, dated model-specific tariff.
    result={'estimated_cost':None,'currency':None,'price_source':None}
    path=Path(path or Path(__file__).with_name('pricing.json'))
    if not path.exists(): return result
    try:
        config=json.loads(path.read_text(encoding='utf-8'))[model]
        today=datetime.now(timezone.utc).date().isoformat()
        if config.get('verified') is not True or not config.get('source') or not config.get('currency') or not config['valid_from']<=today<=config['valid_until']: return result
        inp,out,cache=(fields.get(k) for k in ('input_tokens','output_tokens','cache_hit_tokens'))
        if inp is None or out is None: return result
        hit,miss,output=(float(config[k]) for k in ('input_cached_per_million','input_uncached_per_million','output_per_million'))
        if not all(math.isfinite(x) and x>=0 for x in (hit,miss,output)): return result
        if cache is None:
            if hit!=miss: return result
            cache=0
        if cache>inp: return result
        result.update(estimated_cost=(cache*hit+(inp-cache)*miss+out*output)/1e6,currency=config['currency'],price_source=config['source'])
    except (KeyError,ValueError,TypeError,OSError): pass
    return result

def redact(value):
    key=os.getenv('DEEPSEEK_API_KEY','').strip()
    if isinstance(value,str): return value.replace(key,'[密钥已隐藏]') if key else value
    if isinstance(value,list): return [redact(x) for x in value]
    if isinstance(value,dict): return {redact(k):redact(v) for k,v in value.items()}
    return value

def record(task,result,retrieval_seconds,total_seconds,status='success'):
    fields=usage_fields(result.get('usage'))
    model=result.get('model')
    return redact(dict(timestamp=datetime.now(timezone.utc).isoformat(),status=status,question=task['q'],answer=result.get('text'),
        requested_model=task['model'],actual_model=model,reasoning_mode='enabled' if task['reasoning'] else 'disabled',
        retrieval_strategy=task['mode'],top_k=task['k'],document_scope=task['scope'],retrieval_seconds=retrieval_seconds,
        generation_seconds=result.get('seconds'),total_response_seconds=total_seconds,first_token_seconds=result.get('first_token_seconds'),
        **fields,**estimate_cost(model,fields)))
