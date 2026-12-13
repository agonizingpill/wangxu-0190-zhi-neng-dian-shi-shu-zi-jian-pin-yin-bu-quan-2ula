"""家庭分级。业务写入与关联状态变更共享一个事务。"""

from domain.viewers import ViewersRecord as Model
from runtime.validation import require, shape, check

TABLE = 'viewers'
COMMAND = 'configure'
TITLE = '家庭分级'
INPUTS = {
    'viewer': 'str',
    'age': 'int',
    'history': 'bool',
    'hidden': 'list',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    viewer = check('viewer', body['viewer'], str)
    age = check('age', body['age'], int)
    history = check('history', body['history'], bool)
    hidden = check('hidden', body['hidden'], list)
    one = _u.one
    rows = _u.rows
    save = _u.save
    old = _u.one(TABLE, viewer)
    require(0 <= age <= 120, 'invalid_age')
    hidden = sorted(set(hidden))
    require(all((one('shows', item) for item in hidden)), 'unknown_hidden')
    if old and (not history):
        for view in rows('plays'):
            if view['viewer'] == viewer and view['personalize']:
                view['personalize'] = False
                save('plays', view)
    return _u.save(TABLE, {
        'viewer': viewer,
        'age': age,
        'history': history,
        'hidden': hidden,
    })
