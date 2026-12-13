"""遥控器按键编辑。业务写入与关联状态变更共享一个事务。"""
import re
from domain.prefixes import PrefixesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'prefixes'
COMMAND = 'keypress'
TITLE = '遥控器按键编辑'
INPUTS = {
    'session': 'str',
    'viewer': 'str',
    'stroke': 'str',
}
OUTPUTS = ['buffer', 'profile_rev']


def apply(_u, body):
    shape(body, INPUTS)
    session = check('session', body['session'], str)
    viewer = check('viewer', body['viewer'], str)
    stroke = check('stroke', body['stroke'], str)
    one = _u.one
    old = _u.one(TABLE, session)
    profile = one('viewers', viewer)
    require(profile, 'unknown_viewer')
    profile_rev = profile['rev']
    require(not old or old['viewer'] == viewer, 'switch_session')
    buffer = old['buffer'] if old and old['profile_rev'] == profile_rev else ''
    if stroke == 'back':
        require(len(buffer) >= 2, 'no_previous_prefix')
        buffer = buffer[:-1]
    else:
        require(re.fullmatch('[2-9]+', stroke), 'invalid_key')
        buffer += stroke
    require(len(buffer) <= 48, 'too_many_keys')
    return _u.save(TABLE, {
        'session': session,
        'viewer': viewer,
        'stroke': stroke,
        'buffer': buffer,
        'profile_rev': profile_rev,
    })
