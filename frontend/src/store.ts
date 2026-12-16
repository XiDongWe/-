import { currentTrack } from "./tracks";
import { defineStore } from "pinia";
export interface Quiz {
  question: string;
  options: string[];
  answer: number;
  why: string;
}
interface Example {
  ko: string;
  zh: string;
}
interface Word extends Example {
  pos: string;
  level: string;
  hanja: string;
  note: string;
  pairs: string[];
  example: Example;
}
interface Grammar {
  name: string;
  meaning: string;
  rule: string;
  scene: string;
  detail: string;
  change: string;
  error: string;
  compare: string;
  examples: Example[];
  quiz: Quiz;
}
export type Part = "words" | "grammar" | "reading";
export interface OfflineCourse extends Course {
  track: string;
  slot: number;
  title: string;
  available: boolean;
}
export interface Course {
  slot?: number;
  day: string;
  id: number;
  topic: string;
  source: string;
  version: number;
  seconds: number;
  words: Word[];
  grammar: Grammar[];
  reading: {
    title: string;
    lines: (Example & {
      chunks: string;
      analysis: string;
      glossary: Record<string, string>;
    })[];
    quiz: Quiz[];
  };
  state: Record<
    Part | "favorite" | "mistake",
    Record<
      number,
      {
        rating: number;
        due?: string;
        reviews?: number;
        score: number;
        answers: number[];
        on: boolean;
      }
    >
  >;
}
interface Day {
  day: string;
  topic: string;
  seconds: number;
  words: number;
  grammar: number;
  reading: number;
  mastered: number;
  total: number;
  attempts: number;
  correct: number;
}
export async function api(
  path: string,
  data?: object,
  method = "POST",
  track = currentTrack.value.code,
) {
  if (window.HaruDevice) {
    const { deviceApi } = await import("./device");
    return deviceApi(path, data, method, track);
  }
  const res = await fetch(
    "/api/" + path,
    data
      ? {
          method,
          body: JSON.stringify(data),
          headers: {
            "Content-Type": "application/json",
            "X-Study": "1",
            "X-Track": track,
          },
          keepalive: path.endsWith("actions"),
        }
      : { headers: { "X-Track": track } },
  );
  if (!res.ok)
    throw Error(
      (await res.json().catch(() => null))?.detail ||
        "服务暂时不可用，请稍后重试",
    );
  return res.json();
}
export async function homeData(code = currentTrack.value.code) {
  const get = (path: string) => api(path, undefined, "GET", code);
  const home = await get("home");
  const course =
    home.days.at(-1)?.day === home.today
      ? await get("lessons/" + home.today)
      : null;
  return {
    today: home.today,
    days: home.days,
    due: home.due || [],
    nextDue: home.nextDue || "",
    writing: home.writing || [0, 0],
    course,
  };
}
export const useStudy = defineStore("study", {
  state: () => ({
    today: "",
    days: [] as Day[],
    due: [] as { day: string; item: number; due: string }[],
    writing: [0, 0],
    nextDue: "",
    course: null as Course | null,
    library: [] as Course[],
    settings: {
      configured: false,
      planning: "ai",
      automatic: false,
      call_limit: 10,
      usage: { calls: 0, tokens: 0, unreported: 0, attempted: false },
      words: 20,
      grammar: 2,
      sentences: 5,
      minutes: 50,
      goal: "",
      model: "",
      url: "",
      level: "初级",
    },
  }),
  getters: { current: (s) => (s.course?.day === s.today ? s.course : null) },
  actions: {
    async home() {
      Object.assign(this, await homeData());
    },
    async load() {
      this.settings = await api("settings");
      await this.home();
    },
    async action(
      kind: string,
      item: number,
      rating = 0,
      answers: number[] = [],
    ) {
      const l = this.course!;
      this.course = await api("lessons/" + l.day + "/actions", {
        kind,
        item,
        rating,
        answers,
        version: l.version,
      });
    },
  },
});
