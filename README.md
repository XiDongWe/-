# Haru · 韩语听读学习

个人使用的韩语第一阶段应用。Vue 3、TypeScript、Vite、Tailwind CSS、Pinia、ECharts，后端使用 FastAPI、SQLAlchemy、Pydantic 和 SQLite。课程和学习记录保存在运行服务的电脑上。

## 手机和电脑独立应用

本地构建产物在 release 目录，不随源码提交。

- **vivo 安卓**　将 Haru-vivo.apk 传到手机并用系统安装器打开。使用 Android 8.0 或以上版本和更新的 Android System WebView。应用包含本地入门课、拼读图及 250 段音频，无需运行电脑服务。学习数据在应用私有 SQLite 中，卸载会清除。AI 和在线语音需在手机上另行配置可信 HTTPS 服务。密钥由安卓端通过 Android Keystore 保护。
- **Windows**　双击 Haru.exe 打开独立窗口，需要 Microsoft Edge WebView2 运行时。程序在本机回环地址启动服务，关闭窗口后退出。在本项目的 release 文件夹启动时沿用项目数据库。单独复制到其他文件夹使用时，默认数据库位于 %LOCALAPPDATA%\Haru\study.sqlite。移动 EXE 前请留意数据库位置。
- 两个应用独立保存记录，不进行云同步。Windows 包未进行商业代码签名，安卓为本地个人签名。请保留 %LOCALAPPDATA%\Haru\Signing 中的签名文件和口令，后续覆盖安装需要相同的签名。不要将该目录发送给别人。

构建需先完成下方 Python 依赖安装和前端构建。在项目根目录执行以下命令。

```powershell
.venv\Scripts\python -m pip install pyinstaller pywebview
.\apps\windows.ps1
.venv\Scripts\python apps\android.py
```

安卓构建还需要 JDK 17，Android SDK Platform 35 和 Build Tools 35.0.0。可配置 ANDROID_HOME 或单独指定 HARU_TOOLS 和 HARU_ANDROID_JAR。构建脚本会检查签名、对齐和包内音频。Windows 测试可指定独立的 STUDY_DB，并通过 Haru.exe --smoke 验证页面、入门课与本地声音。

## Windows 快速开始

1. 在源码目录双击 **start.cmd**。新环境建议先安装 Python 3.12（含 py 启动器）和 Node.js 22.12+。首次安装依赖需要联网。保留命令窗口。
2. 打开 [本机首页](http://127.0.0.1:8030)。用 Ctrl+C 停止。再次运行脚本会继续读取原数据库。
3. 先点「单词」「语法」「句子」，勾选条目，再点「播放所选」。不勾选时可全部播放。单击喇叭试听，点击文字进入详情。「带例句」和「全部例句」可扩展播放内容。语速 0.5 至 1.5 倍，每条可播 1、2、3 或 5 遍。语法用实际例句发音。
4. 「听音选义」以勾选范围出题，干扰项来自当前列表的其他释义。完成后点「保存成绩」，错词进入错词本，统计页显示累计正确题数。关闭未保存的测试会丢弃本次作答。
5. 首页可预览固定入门课「和朋友相约」。预览播放不创建课程。打开详情、开始学习、收藏或保存测试成绩会把入门课保存为今日课程。入门课仅可使用一次。如需首日直接生成 AI 课，请先到「设置」配置，然后到「今日课程」生成。
6. 单词自评、语法答题并自评、阅读提交都会保存。重复提交保留历次记录。进度按已完成条目计算，阅读计一项。熟练数来自自评。日历按课程日期归档，历史课程重学时间也计入原课。前台详情页在有近期交互时计时，已保存课程的播放也计时，每 15 秒同步一次，异常退出可能少计最后一段。

## 韩语拼读助手

在首页的单词播放器或单词详情中点「拼读图」。先听整词，再点每个音节，按初声、元音、收音查看拼写。比如 [약속](https://krdict.korean.go.kr/kor/dicSearch/SearchView?ParaWordNo=36695) 的第二个音节写作 속，整词发音中听到的是紧音。拆字按书写形式展示，不会自动推断任意单词的音变。

「发音表」提供 19 个初声、21 个元音和 7 种代表收音的常见宽式音标及点读示例。入口也在侧栏「韩语发音表」，手机点「更多」可找到。在这里切换到「拆字拼读」可以输入或粘贴单词。入门课单词的每个音节和发音表的例音都附带男声与女声。额外输入的音节没有内置录音时需要系统韩语语音或独立 TTS。

「听音拼字」会隐藏答案，按顺序点选字母即可，不需要安装韩语键盘。空格和标点不参与练习，复合元音和双收音按完整字母选取。此练习仅即时反馈，不写入学习成绩。

## 语音与课程

- 入门课有 20 个单词、2 个语法、31 个可选句子。附带普通韩语女声和男声两套 MP3，含试听句。音频由 gTTS 和 edge-tts（ko-KR-InJoonNeural）为本项目固定教学文本预生成，运行时无需安装这两个工具。可选的 prepare_audio.py 只用于重建入门课音频，会向对应服务发送其中的教学文本。
- 自定义课程没有预制语音时会使用设备韩语声音，系统音色取决于浏览器。也可在设置里填写独立的 OpenAI 兼容 TTS 地址、密钥、模型和发音人 ID，保存并选择自定义 TTS。该模式会将播放的文本发送给配置的服务，返回的 MP3 按地址、模型、声音和文本缓存到 data/cache。
- 配置 AI 时 Base URL 填到版本目录，例如 https://api.openai.com/v1 。只填写可信服务。课程内容、目标、历史词汇、薄弱点和成绩会作为生成上下文送到该服务。可留空主题自动安排。输出会校验，失败时最多再请求一次。建议从较小的每日数量开始。需要支持较长的 JSON 输出。
- 每天按上海时间手动生成一课，刷新只读数据库。更改数量对下一次生成生效。在今日课程可单独重新生成未满意的模块，替换后重置该模块进度，旧版和历史事件保留在数据库。不同模块独立替换后，文章与新词的对应程度可能变化。
- 未配置 AI 时仅能使用入门课及已保存内容。未接入 STT、口语对话、间隔复习、整句听写、周月测、PWA、多语言和应用内导入导出。这些属于后续阶段。

## 数据、安全与部署

仅供可信个人环境使用。无登录或多用户权限控制，默认仅监听本机。不要直接暴露到公网。手机可通过带身份验证的 HTTPS 反向代理或可信私有隧道访问同一主机。浏览器响应式布局已用 Edge 模拟手机宽度测试。

第一次可以复制 .env.example 为 .env，或直接在设置页配置。保存后数据库配置优先。密钥只保存于后端本地文件，接口不会返回已存密钥。变更地址需重新填密钥。数据库及 .env 未加密，请限制访问权限，勿公开备份。停服后复制整个 data 目录和 .env 即可备份；恢复时先另存现有数据，再换回备份并启动。

运行 `python -m backend.db` 可初始化或迁移数据库，应用启动时也会执行。默认路径 data/study.sqlite。采用 SQLite user_version，v1 建立语言档案、每日课程、学习事件，v2 添加独立语音配置。用户及语言通过档案 ID 关联，日期与档案联合唯一，课程 JSON 结构由 Pydantic 校验。旧版本请先备份。

Docker 环境在项目根目录执行 `docker compose up -d --build`，访问同一本机地址。数据目录挂载到宿主机 ./data。停止用 `docker compose down`。避免两个服务同时操作同一份数据文件。

## 开发和验证

从项目根目录运行 PowerShell 命令。

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
Set-Location frontend
npm.cmd ci
npm.cmd run build
Set-Location ..
.venv\Scripts\python -m pytest -q
.venv\Scripts\python browser_test.py
.venv\Scripts\python -m uvicorn backend.main:app --port 8030
```

浏览器测试需要本机 Edge，使用临时数据库和 18031 端口。测试中 AI 与远程 TTS 使用隔离的测试响应。实际接入需要自己的服务。开发时另开窗口在 frontend 目录运行 `npm.cmd run dev`，代理指向 8030。改过前端源码请重新构建，start.cmd 会复用已有 dist。

详见 [接口文档](API.md) 及运行时 [OpenAPI 文档](http://127.0.0.1:8030/docs)。
