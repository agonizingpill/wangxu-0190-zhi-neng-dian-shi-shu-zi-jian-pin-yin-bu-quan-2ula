"""点播反馈的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class PlaysRecord:
    event: str
    hint: str
    show: str
    completion: int
    tick: int
    viewer: str
    personalize: bool
    rev: int

    identity = 'event'
    schema = """
CREATE TABLE IF NOT EXISTS "plays" (
    "event" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("event")) > 0),
    "hint" TEXT NOT NULL CHECK(length(trim("hint")) > 0),
    "show" TEXT NOT NULL CHECK(length(trim("show")) > 0),
    "completion" INTEGER NOT NULL,
    "tick" INTEGER NOT NULL,
    "viewer" TEXT NOT NULL CHECK(length(trim("viewer")) > 0),
    "personalize" INTEGER NOT NULL CHECK("personalize" IN (0, 1)),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "plays_hint" ON "plays"("hint", "event");
CREATE INDEX IF NOT EXISTS "plays_show" ON "plays"("show", "event");
"""

    def __post_init__(self):
        self.event = check('event', self.event, str)
        self.hint = check('hint', self.hint, str)
        self.show = check('show', self.show, str)
        self.completion = check('completion', self.completion, int)
        self.tick = check('tick', self.tick, int)
        self.viewer = check('viewer', self.viewer, str)
        self.personalize = check('personalize', self.personalize, bool)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.event, 'different_record')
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
            self.event,
            self.hint,
            self.show,
            self.completion,
            self.tick,
            self.viewer,
            self.personalize,
            self.rev,
        )
        db.execute('''
            INSERT INTO "plays" ("event", "hint", "show", "completion", "tick", "viewer", "personalize", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("event") DO UPDATE SET
                "hint" = excluded."hint",
                "show" = excluded."show",
                "completion" = excluded."completion",
                "tick" = excluded."tick",
                "viewer" = excluded."viewer",
                "personalize" = excluded."personalize",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            event=row['event'],
            hint=row['hint'],
            show=row['show'],
            completion=row['completion'],
            tick=row['tick'],
            viewer=row['viewer'],
            personalize=bool(row['personalize']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "plays" WHERE "event" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "plays" ORDER BY "event"')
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
        source = ' FROM "plays" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "event" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
