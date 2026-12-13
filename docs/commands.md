# 智能电视数字键拼音补全接口字段

`POST /login` 接收 role 和 password，取返回的 token 写入 `Authorization: Bearer <token>`。默认会话一小时。`GET /catalog` 列出请求字段。输入不接受多余字段。`list` 是非空字符串的数组，可为空数组。`dict` 是 JSON 对象。时间值由上游提供，示例按同一业务时间基准重放。

`POST /actions/<命令>` 支持可选的 `Idempotency-Key` 与十进制版本头 `If-Match`。同一角色的请求号不可更换内容，重试返回首次提交的回执。读取最新值请查 `GET /records/<表名>?id=<主键>`。省略 id 返回分页结果，支持 limit、after 偏移和 URL 编码的 where 等值过滤 JSON。`GET /history/<表名>?id=<主键>&after=0` 返回版本序列。`GET /changes?after=0` 返回字段差异，后续传入 cursor。viewer 可查当前记录、历史和变更。

### 节目拼音编码

`POST /actions/index_show`

请求字段为 show (str)，title (str)，syllables (list)，age (int)，online (bool)。首字段 `show` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注digits、initials。

常见拒绝代码包括 `invalid_metadata`、`title_reused`、`use_ascii_pinyin`。

```json
{
  "show": "A",
  "title": "山河",
  "syllables": [
    "shan",
    "he"
  ],
  "age": 0,
  "online": true
}
```

### 家庭分级

`POST /actions/configure`

请求字段为 viewer (str)，age (int)，history (bool)，hidden (list)。首字段 `viewer` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `invalid_age`、`unknown_hidden`。

```json
{
  "viewer": "M",
  "age": 9,
  "history": true,
  "hidden": []
}
```

### 遥控器按键编辑

`POST /actions/keypress`

请求字段为 session (str)，viewer (str)，stroke (str)。首字段 `session` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注buffer、profile_rev。

常见拒绝代码包括 `unknown_viewer`、`switch_session`、`no_previous_prefix`、`invalid_key`、`too_many_keys`。

```json
{
  "session": "S",
  "viewer": "M",
  "stroke": "74"
}
```

### 个性化补全

`POST /actions/complete`

请求字段为 hint (str)，session (str)，tick (int)。首字段 `hint` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注picks、titles、editions、session_rev。

常见拒绝代码包括 `hint_moved`、`time_rewind`、`invalid_request`、`profile_changed`。

```json
{
  "hint": "Q",
  "session": "S",
  "tick": 1
}
```

### 点播反馈

`POST /actions/play`

请求字段为 event (str)，hint (str)，show (str)，completion (int)，tick (int)。首字段 `event` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注viewer、personalize。

常见拒绝代码包括 `invalid_feedback`、`not_suggested`、`hint_consumed`、`prefix_changed`、`profile_changed`。

```json
{
  "event": "E",
  "hint": "Q",
  "show": "B",
  "completion": 90,
  "tick": 1
}
```

## 关联写入

`GET /effects/<表名>?id=<主键>&rev=<版本>` 查询同一命令写入的全部行。`before` 为 0 时代表新记录，`superseded` 表示查询时该版本已被后续业务覆盖。
