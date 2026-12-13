"""家庭分级的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ViewersRecord:
    viewer: str
    age: int
    history: bool
    hidden: list
    rev: int

    identity = 'viewer'
    schema = """
CREATE TABLE IF NOT EXISTS "viewers" (
    "viewer" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("viewer")) > 0),
    "age" INTEGER NOT NULL,
    "history" INTEGER NOT NULL CHECK("history" IN (0, 1)),
    "hidden" TEXT NOT NULL CHECK(json_valid("hidden") AND json_type("hidden") = 'array'),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);

"""

    def __post_init__(self):
        self.viewer = check('viewer', self.viewer, str)
        self.age = check('age', self.age, int)
        self.history = check('history', self.history, bool)
        self.hidden = check('hidden', self.hidden, list)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.viewer, 'different_record')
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
            self.viewer,
            self.age,
            self.history,
            encode(self.hidden),
            self.rev,
        )
        db.execute('''
            INSERT INTO "viewers" ("viewer", "age", "history", "hidden", "rev")
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT("viewer") DO UPDATE SET
                "age" = excluded."age",
                "history" = excluded."history",
                "hidden" = excluded."hidden",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            viewer=row['viewer'],
            age=row['age'],
            history=bool(row['history']),
            hidden=decode(row['hidden']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "viewers" WHERE "viewer" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "viewers" ORDER BY "viewer"')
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
        source = ' FROM "viewers" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "viewer" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
