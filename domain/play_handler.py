"""点播反馈。业务写入与关联状态变更共享一个事务。"""

from domain.plays import PlaysRecord as Model
from runtime.validation import require, shape, check

TABLE = 'plays'
COMMAND = 'play'
TITLE = '点播反馈'
INPUTS = {
    'event': 'str',
    'hint': 'str',
    'show': 'str',
    'completion': 'int',
    'tick': 'int',
}
OUTPUTS = ['viewer', 'personalize']


def apply(_u, body):
    shape(body, INPUTS)
    event = check('event', body['event'], str)
    hint = check('hint', body['hint'], str)
    show = check('show', body['show'], str)
    completion = check('completion', body['completion'], int)
    tick = check('tick', body['tick'], int)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, event)
    require(not old and 0 <= completion <= 100, 'invalid_feedback')
    suggestion = one('hints', hint)
    require(suggestion and show in suggestion['picks'] and (tick >= suggestion['tick']), 'not_suggested')
    require(not any((p['hint'] == hint for p in rows('plays'))), 'hint_consumed')
    request = one('prefixes', suggestion['session'])
    require(request['rev'] == suggestion['session_rev'], 'prefix_changed')
    viewer = request['viewer']
    profile = one('viewers', viewer)
    require(profile['rev'] == request['profile_rev'], 'profile_changed')
    require(one('shows', show)['rev'] == suggestion['editions'][show], 'catalog_changed')
    personalize = profile['history']
    return _u.save(TABLE, {
        'event': event,
        'hint': hint,
        'show': show,
        'completion': completion,
        'tick': tick,
        'viewer': viewer,
        'personalize': personalize,
    })
