"""Local, stateless subscription checks. JSON on stdin, no I/O beyond stdin/stdout."""
from datetime import datetime, timezone
import json
import math
import sys

def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field")
    return result


def number(x, top=100):
    return type(x) in (int, float) and math.isfinite(x) and 0 <= x <= top

def stamp(x):
    if type(x) in (int, float) and math.isfinite(x):
        return datetime.fromtimestamp(x, timezone.utc)
    if not isinstance(x, str):
        raise ValueError()
    t = datetime.fromisoformat(x.replace('Z', '+00:00'))
    if t.utcoffset() is None:
        raise ValueError()
    return t.astimezone(timezone.utc)

def maybe_stamp(x):
    try:
        return stamp(x)
    except (ValueError, OSError, OverflowError, TypeError):
        return None

def window(value, when, now, base=100, used=False):
    if not number(value, base):
        return None
    deadline = maybe_stamp(when)
    if not deadline or deadline <= now:
        return None
    remaining = 100 - value if used else value * (100 / base)
    return dict(remaining_pct=round(remaining, 8), reset_at=deadline.isoformat())

def snapshot(source, data, now):
    windows = {'5h': None, 'weekly': None}
    result = {'source':source, 'windows':windows, 'freshness':'unverified'}
    if source not in ('codex', 'agy', 'claude', 'statusline'):
        raise ValueError()
    # Live provider streams can omit this field. Never re-date a cached snapshot.
    if 'observed_at' in data:
        observed = stamp(data['observed_at'])
        result['observed_at'] = observed.isoformat()
        age = (now - observed).total_seconds()
        result['freshness'] = 'current' if 0 <= age <= 900 else 'unverified'
        if not 0 <= age <= 900:
            result['reason'] = 'future' if age < 0 else 'stale'
            if source == 'codex':
                result['resets'] = None
            return result
    if source == 'codex':
        pool = data['rateLimitsByLimitId']['codex']
        counts = data.get('rateLimitResetCredits') or {}
        n = counts.get('availableCount')
        result['resets'] = n if type(n) is int and n >= 0 else None
        seen = set()
        for field in ('primary','secondary'):
            row = pool.get(field) or {}
            if not row:
                continue
            k = {300:'5h',10080:'weekly'}.get(row.get('windowDurationMins'))
            if not k or k in seen:
                raise ValueError()
            seen.add(k)
            windows[k] = window(row.get('usedPercent'),row.get('resetsAt'),now,used=True)
    elif source == 'agy':
        if data.get('status') != 'SUCCESS':
            raise ValueError()
        group, = [g for g in data['command']['data']['groups'] if g['name']=='Gemini Models']
        seen = set()
        for b in group['buckets']:
            k = b['window']
            if k not in windows:
                result['unsupported_windows'] = result.get('unsupported_windows', 0) + 1
                continue
            if k in seen:
                raise ValueError()
            seen.add(k)
            if b.get('disabled',False) is False:
                windows[k] = window(b.get('remaining_fraction'),b.get('reset_time'),now,base=1)
    elif source in ('claude','statusline'):
        if not isinstance(data.get('rate_limits'), dict) or data.get('error'):
            raise ValueError()
        for code,k in [('five_hour','5h'),('seven_day','weekly')]:
            item = (data.get('rate_limits') or {}).get(code) or {}
            windows[k] = window(item.get('used_percentage'),item.get('resets_at'),now,used=True)
    else:
        raise ValueError()
    return result

def review(data, now):
    """One product/account per call. Give only verified live cards and prior notice stages."""
    out = {'alerts':[], 'unknown_availability':[], 'unknown_expiry':[], 'rebase':[], 'unknown':[]}
    seen = set()
    for card in data.get('cards',[]):
        key = card.get('key')
        if isinstance(key, str) and key.strip():
            if key in seen:
                raise ValueError()
            seen.add(key)
        else:
            raise ValueError()
        if type(card.get('available')) is not bool:
            out['unknown_availability'].append(key)
            continue
        if not card['available']:
            continue
        expiry = maybe_stamp(card.get('expires_at'))
        if not expiry:
            out['unknown_expiry'].append(key)
            continue
        left = (expiry - now).total_seconds()
        stage = 24 if 0 < left <= 86400 else 72 if 86400 < left <= 259200 else None
        sent = card.get('sent', [])
        if stage and stage not in sent and 24 not in sent:
            out['alerts'].append([key,stage])
    prev, curr = data.get('previous',{}), data.get('current',{})
    for k in sorted(prev.keys() | curr.keys()):
        x,y = prev.get(k),curr.get(k)
        end = maybe_stamp(y.get('reset_at')) if isinstance(y,dict) else None
        observed = maybe_stamp(y.get('observed_at')) if isinstance(y,dict) else None
        older = maybe_stamp(x.get('observed_at')) if isinstance(x,dict) else None
        if (not observed or not 0 <= (now - observed).total_seconds() <= 900 or
                not end or end <= now or not number(y.get('remaining_pct'))):
            out['unknown'].append(k)
        elif (not older or older >= observed or not number(x.get('remaining_pct')) or
              maybe_stamp(x.get('reset_at')) != end or
              y['remaining_pct'] > x['remaining_pct'] or
              x.get('multiplier') != y.get('multiplier') or y.get('reset_confirmed') is True):
            out['rebase'].append(k)
    return out

if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv)==2 else ''
    try:
        data = json.load(sys.stdin, object_pairs_hook=unique_fields)
        now = datetime.now(timezone.utc)
        if mode=='review':
            print(json.dumps(review(data,now),ensure_ascii=False))
        else:
            answer = snapshot(mode,data,now)
            if mode=='statusline':
                def label(key):
                    v=answer['windows'][key]
                    return '—' if not v else ('%g%%' % v['remaining_pct'])
                print('Claude 5h '+label('5h')+' left | week '+label('weekly')+' left | '+answer.get('reason',answer['freshness']))
            else:
                print(json.dumps(answer))
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError,OSError):
        if mode=='statusline':
            print('Claude usage unavailable')
        else:
            print('{"error":"usage_unverified"}')
            sys.exit(2)
