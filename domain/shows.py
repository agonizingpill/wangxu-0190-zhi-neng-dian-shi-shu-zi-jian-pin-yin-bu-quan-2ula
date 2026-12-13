"""节目拼音编码的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ShowsRecord:
    show: str
    title: str
    syllables: list
    age: int
    online: bool
    digits: str
    initials: str
    rev: int

    identity = 'show'
    schema = """
CREATE TABLE IF NOT EXISTS "shows" (
    "show" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("show")) > 0),
    "title" TEXT NOT NULL CHECK(length(trim("title")) > 0),
    "syllables" TEXT NOT NULL CHECK(json_valid("syllables") AND json_type("syllables") = 'array'),
    "age" INTEGER NOT NULL,
    "online" INTEGER NOT NULL CHECK("online" IN (0, 1)),
    "digits" TEXT NOT NULL CHECK(length(trim("digits")) > 0),
    "initials" TEXT NOT NULL CHECK(length(trim("initials")) > 0),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "shows_title" ON "shows"("title", "show");
"""

    def __post_init__(self):
        self.show = check('show', self.show, str)
        self.title = check('title', self.title, str)
        self.syllables = check('syllables', self.syllables, list)
        self.age = check('age', self.age, int)
        self.online = check('online', self.online, bool)
        self.digits = check('digits', self.digits, str)
        self.initials = check('initials', self.initials, str)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.show, 'different_record')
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
            self.show,
            self.title,
            encode(self.syllables),
            self.age,
            self.online,
            self.digits,
            self.initials,
            self.rev,
        )
        db.execute('''
            INSERT INTO "shows" ("show", "title", "syllables", "age", "online", "digits", "initials", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("show") DO UPDATE SET
                "title" = excluded."title",
                "syllables" = excluded."syllables",
                "age" = excluded."age",
                "online" = excluded."online",
                "digits" = excluded."digits",
                "initials" = excluded."initials",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            show=row['show'],
            title=row['title'],
            syllables=decode(row['syllables']),
            age=row['age'],
            online=bool(row['online']),
            digits=row['digits'],
            initials=row['initials'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "shows" WHERE "show" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "shows" ORDER BY "show"')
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
        source = ' FROM "shows" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "show" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
