// Android only. The embedded origin serves packaged assets; credentials stay native.
import type { Course, Quiz } from "./store";
type Lesson = Course & { attempts: number; correct: number };
type Service = "settings" | "speech";
interface Native {
  read(key: string): string;
  write(key: string, value: string, event: string): boolean;
  config(name: Service, changes: string): string;
  request(id: number, name: Service, params: string): void;
}
declare global {
  interface Window {
    HaruDevice?: Native;
    haruReply?: (id: number, result: string, error: string) => void;
  }
}
const device = window.HaruDevice!;
let sequence = 0;
const pending = new Map<
  number,
  { resolve: (s: string) => void; reject: (e: Error) => void }
>();
window.haruReply = (id, value, error) => {
  const call = pending.get(id);
  pending.delete(id);
  if (error) call?.reject(Error(error));
  else call?.resolve(value);
};
function request(service: Service, body: object) {
  return new Promise<string>((resolve, reject) => {
    const id = ++sequence;
    pending.set(id, { resolve, reject });
    device.request(id, service, JSON.stringify(body));
  });
}
async function digest(text: string) {
  const bytes = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(text),
  );
  return Array.from(new Uint8Array(bytes), (n) =>
    n.toString(16).padStart(2, "0"),
  ).join("");
}
export async function deviceAudio(
  text: string,
  remote: boolean,
  male: boolean,
) {
  if (!remote)
    return fetch(
      "/audio/" + (male ? "male/" : "") + (await digest(text)) + ".mp3",
    );
  const data = await request("speech", { input: text });
  return new Response(
    Uint8Array.from(atob(data), (x) => x.charCodeAt(0)),
    { headers: { "Content-Type": "audio/mpeg" } },
  );
}
function settings(name: Service, data?: object) {
  const result = JSON.parse(
    device.config(name, data ? JSON.stringify(data) : ""),
  );
  if (result.error) throw Error(result.error);
  return result;
}
function read(day: string): Lesson | null {
  return JSON.parse(device.read(day) || "null");
}
function all(): Lesson[] {
  return JSON.parse(device.read("*") || "[]");
}
function write(l: Lesson, event: object) {
  if (!device.write(l.day, JSON.stringify(l), JSON.stringify(event)))
    throw Error("设备保存失败，请检查存储空间");
  return l;
}
function today() {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 10);
}
function summary(l: Lesson) {
  const count = (key: "words" | "grammar" | "reading") =>
    Object.keys(l.state[key]).length;
  return {
    day: l.day,
    topic: l.topic,
    seconds: l.seconds,
    words: count("words"),
    grammar: count("grammar"),
    reading: count("reading"),
    mastered: Object.values(l.state.words).filter((v) => v.rating === 4).length,
    attempts: l.attempts,
    correct: l.correct,
    total: l.words.length + l.grammar.length + 1,
  };
}
async function preview() {
  const starter = await (await fetch("/starter.json")).json();
  return { ...starter, day: today(), attempts: 0, correct: 0 } as Lesson;
}
function validQuiz(q: Quiz) {
  return (
    q?.question &&
    q.why &&
    Array.isArray(q.options) &&
    q.options.length >= 2 &&
    q.options.every((x) => typeof x === "string" && x.trim()) &&
    Number.isInteger(q.answer) &&
    q.answer >= 0 &&
    q.answer < q.options.length
  );
}
function validCourse(c: Lesson, avoid: Set<string>) {
  const example = (e: { ko: string; zh: string }) =>
    /[가-힣]/.test(e.ko) && typeof e.zh === "string" && e.zh.trim();
  return (
    typeof c.topic === "string" &&
    c.topic.trim() &&
    Array.isArray(c.words) &&
    c.words.length &&
    new Set(c.words.map((w) => w.ko)).size === c.words.length &&
    c.words.every(
      (w) =>
        !avoid.has(w.ko) &&
        example(w) &&
        w.pos &&
        w.level &&
        w.note &&
        w.pairs?.length &&
        Array.isArray(w.pairs) &&
        example(w.example),
    ) &&
    Array.isArray(c.grammar) &&
    c.grammar.length &&
    c.grammar.every(
      (g) =>
        g.name &&
        g.meaning &&
        g.rule &&
        g.scene &&
        g.detail &&
        g.change &&
        g.error &&
        g.compare &&
        g.examples.length >= 3 &&
        g.examples.every(example) &&
        validQuiz(g.quiz),
    ) &&
    c.reading.title &&
    c.reading.lines.length >= 2 &&
    c.reading.lines.every(
      (x) => example(x) && x.chunks && x.analysis && x.glossary,
    ) &&
    c.reading.quiz.length &&
    c.reading.quiz.every(validQuiz)
  );
}
async function generate(input: {
  topic: string;
  module: "all" | "words" | "grammar" | "reading";
  version: number;
}) {
  const day = today(),
    old = read(day),
    key = input.module;
  if (old && key === "all") return old;
  if ((!old && key !== "all") || (old && old.version !== input.version))
    throw Error("课程已改变，请重新打开");
  const conf = settings("settings");
  if (!conf.configured) throw Error("请先设置 AI 服务");
  const history = all(),
    avoid = history.flatMap((c) => c.words.map((w) => w.ko));
  const template = await preview();
  const schema = await (await fetch("/course-schema.json")).json();
  const context = {
    theme: old?.topic || input.topic || "日常生活新主题",
    level: conf.level,
    goal: conf.goal,
    words: conf.words,
    grammar: conf.grammar,
    avoid,
    history: history.slice(-10).map(summary),
    module: key,
    related: old
      ? { words: old.words, grammar: old.grammar, reading: old.reading }
      : null,
    schema,
  };
  for (let i = 0; i < 2; i++) {
    const raw = await request("settings", {
      messages: [
        {
          role: "system",
          content:
            "按 schema 返回完整韩语日课 JSON 对象。若 module 不是 all，仅返回该模块同名字段的对象。使用韩国标准语、中文解释、自然例句，严格满足 words 单词数及 grammar 语法数，避免 avoid 中的词。练习答案从 0 起算。不要代码围栏。阅读关联当日词汇和语法。",
        },
        { role: "user", content: JSON.stringify(context) },
      ],
    });
    try {
      const data = JSON.parse(
        raw.trim().replace(/^\x60\x60\x60json|\x60\x60\x60$/g, ""),
      );
      const latest = read(day);
      if (day !== today() || latest?.version !== old?.version) break;
      const c = latest || template;
      if (key === "all")
        Object.assign(c, {
          topic: data.topic,
          words: data.words,
          grammar: data.grammar,
          reading: data.reading,
        });
      else {
        Object.assign(c, { [key]: data[key] });
        c.state[key] = {};
        if (key === "words") {
          c.state.favorite = {};
          c.state.mistake = {};
        }
      }
      if (
        ((key === "all" || key === "words") && c.words.length !== conf.words) ||
        ((key === "all" || key === "grammar") &&
          c.grammar.length !== conf.grammar)
      )
        continue;
      if (
        !validCourse(c, new Set(key === "all" || key === "words" ? avoid : []))
      )
        continue;
      c.id = c.id || Date.now();
      c.version++;
      c.source = old?.source.startsWith("内置")
        ? "内置课 · AI 更新"
        : "AI 生成";
      return write(c, { kind: "generate", previous: old });
    } catch {
      continue;
    }
  }
  throw Error("课程格式或数量有误，未覆盖原课程。");
}
export async function deviceApi(
  path: string,
  data?: any,
  method = "POST",
): Promise<any> {
  if (path === "settings" || path === "speech")
    return settings(path, method === "PUT" ? data : undefined);
  if (path === "home") return { today: today(), days: all().map(summary) };
  if (path === "library") return all().reverse();
  if (path === "generate") return generate(data);
  if (path === "starter") {
    const l = await preview();
    if (!data) return l;
    if (read(l.day) || all().some((x) => x.source.startsWith("内置")))
      throw Error("入门课已保存");
    l.id = Date.now();
    l.version = 1;
    return write(l, { kind: "starter" });
  }
  if (path === "listening") {
    const updated = new Map<string, Lesson>();
    let correct = 0;
    for (const a of data) {
      const l = updated.get(a.day) || read(a.day);
      if (!l || l.version !== a.version) throw Error("课程已经更新");
      const matches =
        a.section === "words"
          ? l.words[a.item].zh
          : a.section === "grammar"
            ? l.grammar[a.item].meaning
            : [
                ...l.reading.lines,
                ...l.words.map((x) => x.example),
                ...l.grammar.flatMap((g) => g.examples),
              ][a.item].zh;
      l.attempts++;
      if (matches === a.choice) {
        l.correct++;
        correct++;
      } else if (a.section === "words")
        Object.assign(l.state.mistake, { [a.item]: { on: true } });
      updated.set(l.day, l);
    }
    for (const l of updated.values())
      write(l, {
        kind: "listening",
        answers: data.filter((a: { day: string }) => a.day === l.day),
      });
    return { correct, total: data.length };
  }
  const l = read(path.split("/")[1]);
  if (!l) throw Error("没有该课程");
  if (!data) return l;
  if (l.version !== data.version) throw Error("请重新打开课程");
  const { kind, item, rating, answers } = data;
  if (kind === "time") l.seconds += data.seconds;
  else if (kind === "favorite" || kind === "mistake") {
    const flags = l.state[kind as "favorite" | "mistake"];
    Object.assign(flags, { [item]: { on: !flags[item]?.on } });
  } else {
    const quiz =
      kind === "reading"
        ? l.reading.quiz
        : kind === "grammar"
          ? [l.grammar[item].quiz]
          : [];
    const score = quiz.length
      ? Math.round(
          (100 * quiz.filter((q, i) => q.answer === answers[i]).length) /
            quiz.length,
        )
      : 0;
    Object.assign(l.state[kind as "words" | "grammar" | "reading"], {
      [item]: { rating, answers, score },
    });
  }
  return write(l, data);
}
