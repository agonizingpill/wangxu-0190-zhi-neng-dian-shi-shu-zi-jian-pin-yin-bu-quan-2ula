"""个性化补全的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class HintsRecord:
    hint: str
    session: str
    tick: int
    picks: list
    titles: list
    editions: dict
    session_rev: int
    rev: int

    identity = 'hint'
    schema = """
CREATE TABLE IF NOT EXISTS "hints" (
    "hint" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("hint")) > 0),
    "session" TEXT NOT NULL CHECK(length(trim("session")) > 0),
    "tick" INTEGER NOT NULL,
    "picks" TEXT NOT NULL CHECK(json_valid("picks") AND json_type("picks") = 'array'),
    "titles" TEXT NOT NULL CHECK(json_valid("titles") AND json_type("titles") = 'array'),
    "editions" TEXT NOT NULL CHECK(json_valid("editions") AND json_type("editions") = 'object'),
    "session_rev" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "hints_session" ON "hints"("session", "hint");
"""

    def __post_init__(self):
        self.hint = check('hint', self.hint, str)
        self.session = check('session', self.session, str)
        self.tick = check('tick', self.tick, int)
        self.picks = check('picks', self.picks, list)
        self.titles = check('titles', self.titles, list)
        self.editions = check('editions', self.editions, dict)
        self.session_rev = check('session_rev', self.session_rev, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.hint, 'different_record')
            require(previous['rev'] + 1 == self.rev, 'revision_gap')
        else:
            require(self.rev == 1, 'no_predecessor')
        before = previous or {}
        changes = {}
        for field, value in self.as_record().items():
            if field in ('rev', self.identity):
                continue
            if field not in before or before[field] != value:
                changes[field] = {'from': before.get(field), 'to': value}
        return changes

    def write(self, db):
        parameters = (
            self.hint,
            self.session,
            self.tick,
            encode(self.picks),
            encode(self.titles),
            encode(self.editions),
            self.session_rev,
            self.rev,
        )
        db.execute('''
            INSERT INTO "hints" ("hint", "session", "tick", "picks", "titles", "editions", "session_rev", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("hint") DO UPDATE SET
                "session" = excluded."session",
                "tick" = excluded."tick",
                "picks" = excluded."picks",
                "titles" = excluded."titles",
                "editions" = excluded."editions",
                "session_rev" = excluded."session_rev",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            hint=row['hint'],
            session=row['session'],
            tick=row['tick'],
            picks=decode(row['picks']),
            titles=decode(row['titles']),
            editions=decode(row['editions']),
            session_rev=row['session_rev'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "hints" WHERE "hint" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "hints" ORDER BY "hint"')
        return [cls.unpack(item) for item in cursor]

    @classmethod
    def select(cls, db, criteria, limit, offset):
        kinds = {column.name: column.type for column in fields(cls)}
        clauses = []
        parameters = []
        require(type(criteria) is dict, 'invalid_filter')
        for name, raw in criteria.items():
            require(name in kinds, 'unknown_filter', name)
            kind = kinds[name]
            value = check(name, raw, kind)
            if kind in (dict, list):
                value = encode(value)
            clauses.append(f'"{name}" = ?')
            parameters.append(value)
        condition = ' AND '.join(clauses) or '1'
        source = ' FROM "hints" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "hint" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
