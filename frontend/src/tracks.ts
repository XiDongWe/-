import { ref } from "vue";
export type Language = "ko" | "ja" | "en";
export type Track = {
  code: string;
  lang: Language;
  language: string;
  track: string;
  level: string;
  title: string;
};
export const desktop = !window.HaruDevice;
export const currentTrack = ref<Track>({
  code: "ko",
  lang: "ko",
  language: "韩语",
  track: "日常",
  level: "入门",
  title: "韩语 · 日常 入门",
});
export const choices = ref<Track[]>([]);
export const locales = { ko: "ko-KR", ja: "ja-JP", en: "en-US" };
export const greetings = {
  ko: "안녕하세요.",
  ja: "こんにちは。",
  en: "Hello.",
};
export function tokens(line: string) {
  if (currentTrack.value.lang !== "ja") return line.split(" ");
  const Segmenter = (Intl as any).Segmenter;
  return Segmenter
    ? Array.from(
        new Segmenter("ja", { granularity: "word" }).segment(line),
        (t: any) => t.segment,
      )
    : [line];
}
