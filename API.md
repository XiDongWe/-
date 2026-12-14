# Haru API

默认服务地址 http://127.0.0.1:8030 。读请求用 GET，写请求必须携带 X-Study 值 1 和 application/json。拒绝浏览器跨站调用。请求头检查不具备用户认证能力。字段类型及约束详见 /openapi.json。

| 方法与路径 | 参数与行为 |
|---|---|
| GET /api/home | 返回服务器日期 today 和课程摘要 days，含题数、进度和秒数 |
| GET /api/settings | 返回模型、目标、难度、每日数量、时长及 configured |
| PUT /api/settings | 保存 url、model、goal、level、words、grammar、minutes、key、clear |
| GET /api/speech | 返回独立语音设置，密钥仅显示配置状态 |
| PUT /api/speech | 保存 url、model、voice、key、clear |
| POST /api/sound | text 为含韩文的文本。remote=true 使用外部 TTS；否则在本地按文本匹配，male=true 使用男声。返回 MP3，本地没有音频时 404 |
| GET /api/starter | 只读入门课预览，id 与 version 均为零 |
| POST /api/starter | 用空对象保存入门课。重复使用返回 409 |
| POST /api/generate | module 为 all、words、grammar 或 reading。整课支持可选 topic，重复调用返回当天课程。模块替换需当前 version |
| GET /api/library | 按日期倒序返回全部课程及进度 |
| GET /api/lessons/{day} | day 用 YYYY-MM-DD，返回指定日期课程 |
| POST /api/lessons/{day}/actions | 提交 version、kind、item、rating、answers 或 seconds |
| POST /api/listening | 传入作答数组，每项含 day、version、section、item、choice，服务端判分并收集错误单词 |

设置 PUT 使用完整配置。密钥留空且服务地址不变时保留旧值，clear 为 true 时清空。日期及版本冲突为 409，数据无效为 422，外部请求或生成校验失败为 502。

## 学习事件

item 和答案编号均从 0 起算。words 和 grammar 的 rating 为 1 至 4，依次代表不认识、模糊、认识和熟练。grammar 传一项答案，reading 的 item 固定为 0，按题序提供全部答案。favorite 和 mistake 切换单词标记。time 每次传 0 至 60 秒。listening 的 section 使用 words、grammar 或 reading，句子索引按短文句子、单词例句、语法例句顺序拼接，choice 为实际选择的释义文本。

```powershell
$headers = @{'X-Study'='1'}
$day = (Invoke-RestMethod http://127.0.0.1:8030/api/home).today
$lesson = Invoke-RestMethod "http://127.0.0.1:8030/api/lessons/$day"
$answer = @{version=$lesson.version;kind='words';item=0;rating=3} | ConvertTo-Json
Invoke-RestMethod "http://127.0.0.1:8030/api/lessons/$day/actions" -Method Post -Headers $headers -ContentType application/json -Body $answer
```

上述示例会对已保存的今日课程第一词记录一次「认识」。
