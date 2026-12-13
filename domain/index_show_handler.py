"""节目拼音编码。业务写入与关联状态变更共享一个事务。"""
import re
from domain.shows import ShowsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'shows'
COMMAND = 'index_show'
TITLE = '节目拼音编码'
INPUTS = {
    'show': 'str',
    'title': 'str',
    'syllables': 'list',
    'age': 'int',
    'online': 'bool',
}
OUTPUTS = ['digits', 'initials']


def apply(_u, body):
    shape(body, INPUTS)
    show = check('show', body['show'], str)
    title = check('title', body['title'], str)
    syllables = check('syllables', body['syllables'], list)
    age = check('age', body['age'], int)
    online = check('online', body['online'], bool)

    old = _u.one(TABLE, show)
    require(0 <= age <= 18 and syllables, 'invalid_metadata')
    if old:
        require(old['title'] == title, 'title_reused')
    syllables = [p.lower() for p in syllables]
    require(all((re.fullmatch('[a-z]{1,8}', p) for p in syllables)), 'use_ascii_pinyin')
    keyboard = str.maketrans('abcdefghijklmnopqrstuvwxyz', '22233344455566677778889999')
    digits = ''.join(syllables).translate(keyboard)
    initials = ''.join((p[0] for p in syllables)).translate(keyboard)
    return _u.save(TABLE, {
        'show': show,
        'title': title,
        'syllables': syllables,
        'age': age,
        'online': online,
        'digits': digits,
        'initials': initials,
    })
