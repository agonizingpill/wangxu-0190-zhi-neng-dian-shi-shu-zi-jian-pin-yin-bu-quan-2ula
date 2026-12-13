"""遥控器按键编辑的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class PrefixesRecord:
    session: str
    viewer: str
    stroke: str
    buffer: str
    profile_rev: int
    rev: int

    identity = 'session'
    schema = """
CREATE TABLE IF NOT EXISTS "prefixes" (
    "session" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("session")) > 0),
    "viewer" TEXT NOT NULL CHECK(length(trim("viewer")) > 0),
    "stroke" TEXT NOT NULL CHECK(length(trim("stroke")) > 0),
    "buffer" TEXT NOT NULL CHECK(length(trim("buffer")) > 0),
    "profile_rev" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "prefixes_viewer" ON "prefixes"("viewer", "session");
CREATE INDEX IF NOT EXISTS "prefixes_stroke" ON "prefixes"("stroke", "session");
"""

    def __post_init__(self):
        self.session = check('session', self.session, str)
        self.viewer = check('viewer', self.viewer, str)
        self.stroke = check('stroke', self.stroke, str)
        self.buffer = check('buffer', self.buffer, str)
        self.profile_rev = check('profile_rev', self.profile_rev, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.session, 'different_record')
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
            self.session,
            self.viewer,
            self.stroke,
            self.buffer,
            self.profile_rev,
            self.rev,
        )
        db.execute('''
            INSERT INTO "prefixes" ("session", "viewer", "stroke", "buffer", "profile_rev", "rev")
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT("session") DO UPDATE SET
                "viewer" = excluded."viewer",
                "stroke" = excluded."stroke",
                "buffer" = excluded."buffer",
                "profile_rev" = excluded."profile_rev",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            session=row['session'],
            viewer=row['viewer'],
            stroke=row['stroke'],
            buffer=row['buffer'],
            profile_rev=row['profile_rev'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "prefixes" WHERE "session" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "prefixes" ORDER BY "session"')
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
        source = ' FROM "prefixes" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "session" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
