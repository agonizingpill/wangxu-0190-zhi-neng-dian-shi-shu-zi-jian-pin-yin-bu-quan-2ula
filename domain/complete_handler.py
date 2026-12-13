"""个性化补全。业务写入与关联状态变更共享一个事务。"""
import collections
from domain.hints import HintsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'hints'
COMMAND = 'complete'
TITLE = '个性化补全'
INPUTS = {
    'hint': 'str',
    'session': 'str',
    'tick': 'int',
}
OUTPUTS = ['picks', 'titles', 'editions', 'session_rev']


def apply(_u, body):
    shape(body, INPUTS)
    hint = check('hint', body['hint'], str)
    session = check('session', body['session'], str)
    tick = check('tick', body['tick'], int)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, hint)
    if old:
        require(old['session'] == session, 'hint_moved')
        require(tick >= old['tick'], 'time_rewind')
    request = one('prefixes', session)
    require(request and tick >= 0, 'invalid_request')
    profile = one('viewers', request['viewer'])
    require(request['profile_rev'] == profile['rev'], 'profile_changed')
    session_rev = request['rev']
    weights = collections.Counter()
    for play in rows('plays'):
        if profile['history'] and play['personalize'] and (play['viewer'] == profile['viewer']) and (play['tick'] <= tick):
            weights[play['show']] += play['completion'] / 100 / (1 + (tick - play['tick']) / 7)
    ranked = []
    for item in rows('shows'):
        if not item['online'] or item['age'] > profile['age'] or item['show'] in profile['hidden']:
            continue
        prefix = request['buffer']
        modes = [x for x in (item['digits'], item['initials']) if x.startswith(prefix)]
        if modes:
            bonus = 1 if prefix in modes else 0
            ranked.append((-bonus - weights[item['show']], min(map(len, modes)), item['show']))
    picks = [it[2] for it in sorted(ranked)[:8]]
    titles = [one('shows', s)['title'] for s in picks]
    editions = {s: one('shows', s)['rev'] for s in picks}
    return _u.save(TABLE, {
        'hint': hint,
        'session': session,
        'tick': tick,
        'picks': picks,
        'titles': titles,
        'editions': editions,
        'session_rev': session_rev,
    })
