import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "msedge", headless: true });
try {
  const p = await browser.newPage({ viewport: { width: 1366, height: 920 } });
  p.setDefaultTimeout(6500);
  p.on("pageerror", (err) => console.error(err));
  p.on("response", (r) => {
    if (r.status() >= 400) console.error(r.status(), r.url());
  });
  await p.goto("http://127.0.0.1:18031");
  const btn = (text) =>
    p.getByRole("button", { name: text, exact: true }).first();
  const snap = (name) => p.screenshot({ path: "../.temp/" + name + ".png" });
  const supplement = async () => btn("主题听读与听写").click();
  await btn("今日单词").waitFor();
  assert.equal(await p.locator(".dailyset .unit").count(), 0);
  await snap("hub-home");
  await btn("今日单词").click();
  await btn("学习新词").waitFor();
  await p.locator(".bookplan .book-status").waitFor();
  assert.equal(await p.locator(".dailyset .unit").count(), 0);
  await snap("hub-words");
  await btn("学习新词").click();
  await p.locator(".answers button").nth(3).waitFor();
  assert.equal(await p.locator(".feedback").count(), 0);
  await snap("hub-card");
  await p.keyboard.press("2");
  await p.getByText("正确答案").waitFor();
  await snap("hub-reveal");
  await btn("返回").click();
  await btn("查询清单").click();
  await p.locator(".dailyset .unit").nth(19).waitFor();
  assert.equal(await p.locator(".dailyset .unit").count(), 20);
  assert.equal(await p.locator(".practice").count(), 0);
  await snap("daily-home");
  const last = p.locator(".dailyset .unit").nth(19);
  await last.locator(".line").click();
  assert.ok(
    await last.evaluate((el) =>
      el.nextElementSibling?.classList.contains("studybox"),
    ),
  );
  assert.ok(
    await p
      .locator(".studybox")
      .evaluate((el) => el.getBoundingClientRect().top < innerHeight),
  );
  await snap("daily-last");
  await btn("返回单词计划").click();
  await btn("首页").click();
  await btn("今日语法").click();
  await btn("学习语法").waitFor();
  await btn("首页").click();
  await supplement();
  await p.locator(".player").waitFor();
  await snap("desktop");
  await btn("查词").click();
  const dict = p.getByRole("dialog", { name: "查词" });
  const search = dict.getByRole("searchbox");
  await search.fill("약속");
  await dict.locator(".body h2").getByText("약속").waitFor();
  await dict.getByText("加入分级词卡").click();
  await dict.getByText("分级词卡中已有这个词").waitFor();
  await search.fill("学校");
  await dict.locator(".body h2").waitFor();
  await snap("search-korean");
  const indexed = await dict.getByText(/韩国国立国语院/).count();
  if (indexed) {
    await search.fill("샀어요");
    await dict.locator(".body h2").getByText("사다").waitFor();
    await search.fill("xzz_haru_unknown");
    await dict.getByText(/没有找到/).waitFor();
    assert.equal(await dict.locator(".body h2").count(), 0);
  }
  await btn("关闭查词").click();
  await btn("拼读图").click();
  const popup = p.getByRole("dialog");
  await popup.getByText("[약쏙]", { exact: true }).waitFor();
  assert.equal(await popup.locator(".split-row:not(.captions)").count(), 2);
  await snap("split");
  await btn("发音表").click();
  for (const count of [19, 21, 7]) {
    await popup
      .locator(".groups button")
      .nth([19, 21, 7].indexOf(count))
      .click();
    assert.equal(await popup.locator(".tiles button").count(), count);
  }
  await p.keyboard.press("Escape");
  await btn("韩语发音表").click();
  await btn("拆字拼读").click();
  await popup.locator("input").fill("한글 힣 값");
  assert.deepEqual(await popup.locator(".part2").allTextContents(), [
    "ㄴ",
    "ㄹ",
    "ㅎ",
    "ㅄ",
  ]);
  await p.keyboard.press("Escape");
  async function staticScene(lang) {
    const hero = p.locator("main.skyline");
    await hero.waitFor();
    const scene = await hero.evaluate((el) => ({
      bg: getComputedStyle(el, "::before").backgroundImage,
      animations: el
        .getAnimations({ subtree: true })
        .filter((x) => x.effect.getTiming().iterations === Infinity).length,
    }));
    assert.ok(scene.bg.includes("/" + lang + "-"));
    assert.equal(scene.animations, 0);
  }
  await staticScene("ko");
  await p.getByTitle("深色模式").click();
  await p.waitForTimeout(200);
  await snap("night");
  await p.getByTitle("浅色模式").click();
  await p.waitForTimeout(200);
  for (const width of [320, 390, 768, 1024]) {
    await p.setViewportSize({ width, height: 844 });
    assert.equal(
      await p.evaluate(() => document.documentElement.scrollWidth),
      width,
    );
    if (width === 390) await snap("mobile");
    if (width <= 390) {
      await btn("拼读图").click();
      await btn("发音表").click();
      await btn("元音 21").click();
      assert.ok(await popup.evaluate((el) => el.scrollWidth <= el.clientWidth));
      if (width === 390) {
        await p.waitForTimeout(200);
        await snap("chart");
      }
      await p.keyboard.press("Escape");
    }
    if (width <= 390) {
      for (const tab of [1, 2, 0]) {
        await p.locator(".tabs button").nth(tab).click();
        const fits = await p
          .locator(".deck")
          .evaluate(
            (deck) =>
              deck.scrollWidth <= deck.clientWidth &&
              deck.querySelector(".now").getBoundingClientRect().bottom <=
                deck.querySelector(".controls").getBoundingClientRect().top,
          );
        assert.ok(fits, "Playback controls must fit below the study text");
        if (width === 390 && tab === 2) await snap("sentence");
      }
    }
  }
  await p.setViewportSize({ width: 1280, height: 880 });
  await p.evaluate(() => {
    window.heard = 0;
    document.addEventListener("playing", () => window.heard++, true);
    const orig = HTMLAudioElement.prototype.play;
    HTMLAudioElement.prototype.play = function () {
      this.onplaying = () => window.heard++;
      return orig.call(this);
    };
  });
  await btn("拼读图").click();
  await btn("发音表").click();
  await popup.locator(".tiles button").first().click();
  await p.waitForFunction(() => window.heard > 0);
  await btn("听音拼字").click();
  await btn("给我提示").click();
  for (const letter of "ㅇㅑㄱㅅㅗㄱ")
    await popup.getByRole("button", { name: letter, exact: true }).click();
  await popup.getByText("拼对了！약속").waitFor();
  await p.keyboard.press("Escape");
  await p.evaluate(() => (window.heard = 0));
  await p.locator(".entry input").nth(0).check();
  await p.locator(".entry input").nth(2).check();
  await p.getByLabel("发音人").selectOption("male");
  await btn("播放所选").click();
  await p.waitForFunction(() => window.heard >= 2);
  console.log("Audio played");
  await p.locator(".tabs button").nth(1).click();
  await btn("听音选义").click();
  await p.locator(".option").first().click();
  await btn("下一题").click();
  await p.locator(".option").first().click();
  await btn("查看结果").click();
  await btn("保存成绩").click();
  await p.getByText("已保存到学习统计。").waitFor();
  await btn("关闭").click();
  await p.locator(".tabs button").nth(2).click();
  assert.equal(await p.locator(".entry").count(), 30);
  await p.locator(".tabs button").nth(0).click();
  await p.locator(".entrytext").first().click();
  await btn("熟练").click();
  await p.locator(".centerword").getByText("친구").waitFor();
  await btn("返回").click();
  await p.locator(".task").nth(1).click();
  await p.locator(".option").nth(1).click();
  await btn("认识").click();
  await p.locator("h1").filter({ hasText: "要不要" }).waitFor();
  await btn("返回").click();
  await p.locator(".task").nth(2).click();
  await btn("逐句解析").click();
  await p.locator(".lesson .ko button").first().click();
  await btn("查词 ↗").click();
  assert.ok((await search.inputValue()).length > 0);
  await btn("关闭查词").click();
  await p.locator(".option").nth(1).click();
  await p.locator(".option").nth(3).click();
  await btn("提交并完成阅读").click();
  await p.locator(".taskrow").first().waitFor();
  await p.reload();
  await supplement();
  await p.getByText("已完成 13%").waitFor();
  await btn("学习记录").click();
  await p.locator(".cal .saved").first().click();
  await p.locator(".taskrow").first().waitFor();
  await btn("设置").click();
  await btn("保存设置").click();
  await p.getByText("设置已保存").waitFor();
  async function switchTo(language, level, title) {
    await p.evaluate(() => {
      window.haruSceneTest = true;
    });
    await btn("切换语言和等级").click();
    await btn(language).click();
    await btn(level).click();
    if (level === "N1") {
      await p.waitForTimeout(300);
      await snap("routes");
    }
    await btn("进入" + title).click();
    await p.locator(".lang").filter({ hasText: title }).waitFor();
    await p.waitForTimeout(650);
    assert.equal(await p.evaluate(() => window.haruSceneTest), true);
    assert.equal(
      await p.locator(".app").getAttribute("data-scene"),
      { 日语: "ja", 英语: "en", 韩语: "ko" }[language],
    );
    await staticScene({ 日语: "ja", 英语: "en", 韩语: "ko" }[language]);
    if (language === "英语") await snap("english");
  }
  await switchTo("日语", "N1", "日语 · JLPT N1");
  if (indexed) {
    await btn("查词").click();
    await search.fill("食べました");
    await dict.locator(".body h2 rt").filter({ hasText: "た" }).waitFor();
    await dict
      .locator(".body h2")
      .filter({ hasText: /食たべる/ })
      .waitFor();
    await dict
      .getByText(/JMdict/)
      .first()
      .waitFor();
    await snap("win-JMdict");
    await search.fill("観光");
    await dict.locator(".body h2 rt").filter({ hasText: "かんこう" }).waitFor();
    const count = await p.evaluate(() => {
      window.heard = 0;
      const original = HTMLAudioElement.prototype.play;
      HTMLAudioElement.prototype.play = function () {
        this.addEventListener("playing", () => window.heard++, { once: true });
        return original.call(this);
      };
      return 0;
    });
    await btn("单词发音").click();
    await p.waitForFunction((n) => window.heard > n, count, { timeout: 25000 });
    await btn("关闭查词").click();
  }
  await supplement();
  await p.locator(".now strong").getByText("休館").waitFor();
  await p.locator(".now rt").getByText("きゅうかん").waitFor();
  await btn("返回每日清单").click();
  await btn("今天的状态").waitFor();
  await snap("japanese");
  await btn("今天的状态").click();
  await p.getByLabel("今天可用时间", { exact: true }).fill("10");
  await p.locator(".checkin select").selectOption("轻松");
  await btn("重新安排今天").click();
  await p.locator(".coach summary").click();
  await p.getByText(/今天可用 10 分钟/).waitFor();
  await snap("coach");
  await btn("调整数量").click();
  await popup.getByLabel("每日单词").fill("30");
  await popup.getByLabel("每日语法").fill("3");
  await popup.getByLabel("每日句子").fill("8");
  await btn("保存并调整今天").click();
  await btn("今日句子").click();
  await btn("学习句子").click();
  await p.locator(".studycard rt").first().waitFor();
  await btn("看答案").click();
  await p.locator(".grades").getByText("10 分钟").waitFor();
  await btn("熟练").click();
  await p.getByText(/练句子 · 2 \/ 8/).waitFor();
  await btn("语法库").click();
  await btn("学习语法").click();
  await btn("看答案").click();
  await btn("认识").click();
  await p.getByText(/学语法 · 2 \/ 3/).waitFor();
  await btn("单词库").click();
  await btn("查询清单").click();
  await p.getByText("已学 0 / 30").waitFor();
  await btn("学习首页").click();
  await p.reload();
  await btn("今日句子").click();
  await btn("查询清单").click();
  await p.getByText("已学 1 / 8").waitFor();
  await snap("daily-sentences");
  await btn("到期复习 · 0").click();
  await p.getByText("当前没有到期内容。", { exact: false }).waitFor();
  await btn("返回今日清单").click();
  await p.locator(".dailyset").getByLabel("隐藏释义").check();
  await btn("查看释义").click();
  await p.locator(".studybox b").waitFor();
  await btn("收起释义").click();
  await p.getByLabel("学习日期").selectOption("bank");
  await p.locator(".dailyset .unit").nth(24).waitFor();
  await p
    .locator(".dailyset")
    .getByRole("button", { name: "下一页", exact: true })
    .click();
  await p.getByText(/条 · 第 2 页/).waitFor();
  await p.getByLabel("学习日期").selectOption("");
  await btn("学习首页").click();
  await supplement();
  await p.locator(".now strong").getByText("休館").waitFor();
  await p.emulateMedia({ reducedMotion: "reduce" });
  await staticScene("ja");
  await p.emulateMedia({ reducedMotion: "no-preference" });
  await btn("听读练习室").click();
  await popup.locator(".topics button").first().waitFor();
  assert.equal(await popup.locator(".topics button").count(), 16);
  await popup.getByLabel("筛选等级").selectOption({ label: "日语 · JLPT N1" });
  await popup.locator(".topics button").nth(1).click();
  await popup.getByLabel("选中第 1 条").check();
  await popup.getByLabel("选中第 3 条").check();
  await popup.getByRole("button", { name: "播放所选 (2)" }).waitFor();
  await snap("listening-room");
  await btn("清空选择").click();
  await popup.getByLabel("盲听").check();
  assert.equal(await popup.locator(".lines strong").count(), 0);
  await popup.getByLabel("盲听").uncheck();
  await popup.getByLabel("隐藏译文").check();
  assert.equal(await popup.getByText("没有居民共识就无法开工。").count(), 0);
  await p.evaluate(() => {
    window.heard = 0;
    document.addEventListener("play", () => window.heard++, true);
    const original = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function () {
      return original.call(this).then(() => window.heard++);
    };
  });
  await popup.getByLabel("跟读间隔").selectOption("0");
  await btn("从这里连播").click();
  await p.waitForFunction(() => window.heard >= 2);
  await btn("停止").click();
  await btn("选作今日预习").click();
  await p.locator(".now strong").getByText("合意").waitFor();
  await btn("开始今日学习").click();
  await p.locator(".centerword").getByText("合意").waitFor();
  await p.reload();
  await supplement();
  await p.locator(".now strong").getByText("合意").waitFor();
  await btn("听读练习室").click();
  await popup.locator(".topics button").first().waitFor();
  assert.equal(await btn("选作今日预习").count(), 0);
  await p.keyboard.press("Escape");
  await p.locator(".now strong").getByText("合意").waitFor();
  await switchTo("英语", "四级", "英语 · CET 四级");
  if (indexed) {
    await btn("查词").click();
    await search.fill("学校");
    await dict.locator(".body h2").filter({ hasText: "school" }).waitFor();
    await dict
      .getByText(/ECDICT/)
      .first()
      .waitFor();
    await snap("win-ECDICT");
    await btn("关闭查词").click();
  }
  await supplement();
  await btn("听写练习").click();
  await popup.locator("input").fill("improv");
  await btn("检查拼写").click();
  await popup.getByText(/已加入错词本/).waitFor();
  await btn("关闭练习").click();
  await btn("错词本").click();
  await p.locator(".entry").filter({ hasText: "improve" }).waitFor();
  await switchTo("韩语", "入门", "韩语 · 日常 入门");
  await supplement();
  await p.getByText("已完成 13%").waitFor();
  await btn("听写练习").click();
  await p.getByTitle("韩语键盘").click();
  for (const k of "ㅇㅑㄱㅅㅗㄱ")
    await popup.getByRole("button", { name: k, exact: true }).click();
  await btn("检查拼写").click();
  await popup.getByText("正确", { exact: true }).waitFor();
  await btn("关闭练习").click();
  await btn("分级词卡").click();
  await p.getByText("分级词卡 · 33 词").waitFor();
  await snap("deck");
  await btn("导入词表").click();
  await popup.getByLabel("粘贴词表").fill("하늘,天空\n약속,重复");
  await btn("预览导入").click();
  await popup.getByText(/跳过重复 1 个/).waitFor();
  await btn("确认导入").click();
  await p.locator(".rowbody").filter({ hasText: "하늘" }).waitFor();
  const download = p.waitForEvent("download");
  await btn("导出 CSV").click();
  const file = await download;
  const csv = await (
    await import("node:fs/promises")
  ).readFile(await file.path(), "utf8");
  assert.ok(csv.includes("하늘") && !csv.includes("약속"));
  await btn("开始练习").click();
  await btn("翻看答案").click();
  await btn("1 不认识").click();
  await btn("再练薄弱词").click();
  await btn("返回词卡").click();
  await p.getByRole("button", { name: /^全部 34/ }).click();
  await p.locator(".rowbody").first().click();
  await p.keyboard.press("Space");
  await btn("录音跟读").waitFor();
  await p.locator(".toast").waitFor({ state: "hidden" });
  await snap("flashcard");
  await p.evaluate(() => {
    window.haruTestContext = new AudioContext();
    const ac = window.haruTestContext;
    const tone = ac.createOscillator(),
      out = ac.createMediaStreamDestination();
    tone.connect(out);
    tone.start();
    window.testStream = out.stream;
    Object.defineProperty(navigator.mediaDevices, "getUserMedia", {
      value: async () => out.stream,
    });
  });
  await btn("录音跟读").click();
  await btn("开始录音").click();
  await popup.getByText(/结束录音 · 1/).click();
  await btn("示范 → 我的录音").click();
  await p.waitForFunction(
    () => document.querySelector(".rec audio")?.currentTime > 0,
  );
  assert.equal(
    await p.evaluate(() => window.testStream.getTracks()[0].readyState),
    "ended",
  );
  await btn("关闭跟读").click();
  await p.keyboard.press("3");
  await btn("查看词卡").click();
  await p.getByLabel("练习模式").selectOption("听写");
  await p.locator(".rowbody").first().click();
  await p.getByPlaceholder("输入听到的单词").fill("약속");
  await btn("检查拼写").click();
  await p.getByText("回答正确").waitFor();
  await btn("下一张").click();
  await btn("查看词卡").click();
  await p.getByLabel("练习模式").selectOption("选单词");
  await p.locator(".rowbody").first().click();
  await btn("약속").click();
  await p.getByText("回答正确").waitFor();
  await btn("学习首页").click();
  await btn("巩固薄弱词 1").click();
  await p.locator(".rowbody").filter({ hasText: "하늘" }).waitFor();
  assert.equal(await p.locator(".rowbody").count(), 1);
  await btn("数据统计").click();
  await p.locator(".memory-week .forecast").waitFor();
  assert.equal(await p.locator(".memory-week .forecast i").count(), 7);
  await p.setViewportSize({ width: 360, height: 800 });
  await p.locator(".memory-week").scrollIntoViewIfNeeded();
  await snap("memory-mobile");
  await btn("查词").click();
  await search.fill("하늘");
  await dict.locator(".body h2").getByText("하늘").waitFor();
  await snap("dictionary-mobile");
  await btn("关闭查词").click();
  await p.setViewportSize({ width: 1240, height: 800 });
  await btn("单词库").click();
  await btn("调整计划").click();
  await popup.getByLabel("每日单词").fill("1");
  await btn("保存并调整今天").click();
  await p.locator(".bookdata").getByText(/每日 1 词/).waitFor();
  await btn("学习新词").click();
  await p.locator(".answers button").nth(3).waitFor();
  await btn("看答案").click();
  await btn("认识").click();
  await p.getByText("今日学习完成").waitFor();
  await btn("返回单词计划").click();
  await p.locator(".book-status").getByText(/1 \/ 1980/).waitFor();
  await btn("单词听写").click();
  await p.getByLabel("听写单词").fill("학교");
  await btn("核对拼写").click();
  await p.getByText("回答正确").waitFor();
  await btn("结束练习").click();
  await btn("数据统计").click();
  await p.locator(".memory-week .forecast").waitFor();
  const item = {
    text: "약속",
    meaning: "约定",
    uid: "due-fixture",
    review: {
      rating: 1,
      reviews: 1,
      due: new Date().toISOString(),
      interval: 10,
    },
  };
  await p.route("**/api/daily/due", (route) =>
    route.fulfill({ json: { words: [item], grammar: [], sentences: [] } }),
  );
  let grade;
  await p.route("**/api/daily/rate", (route) => {
    grade = route.request().postDataJSON();
    return route.fulfill({ json: { ...item, done: true } });
  });
  await btn("单词库").click();
  await btn("查询清单").click();
  await btn("到期词听写").click();
  assert.equal(await p.locator(".dailyset .unit").count(), 0);
  await p.getByLabel("听写答案").fill("약쏙");
  await btn("核对拼写").click();
  await p.getByText("再巩固一下", { exact: false }).waitFor();
  assert.equal(grade, undefined);
  await p.getByRole("button", { name: /记录为「不认识」/ }).click();
  await p.getByText("当前没有到期内容。", { exact: false }).waitFor();
  assert.equal(grade.rating, 1);
  assert.equal(grade.due_only, true);
  console.log("Browser OK");
} finally {
  await browser.close();
}
