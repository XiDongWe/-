import { currentTrack, locales } from "./tracks";
import { ref } from "vue";
export const voices = ref<SpeechSynthesisVoice[]>([]);
export const voice = ref(localStorage.voice || "auto");
export const rate = ref(Number(localStorage.speed) || 1);
export const repeat = ref(1);
export const playing = ref("");
export const notice = ref("");
let timer: number;
export function warn(message: string) {
  notice.value = message;
  clearTimeout(timer);
  timer = window.setTimeout(() => (notice.value = ""), 5000);
}
const synth = window.speechSynthesis;
export function update() {
  voices.value =
    synth
      ?.getVoices()
      .filter((v) =>
        v.lang.toLowerCase().startsWith(currentTrack.value.lang),
      ) || [];
}
update();
synth?.addEventListener("voiceschanged", update);
let speechId = 0;
let seq = 0,
  release = () => {};
const audio = new Audio();
export function stop() {
  seq++;
  release();
  audio.pause();
  synth?.cancel();
  window.HaruDevice?.silence();
  playing.value = "";
}
function speak(text: string, id: number) {
  const v =
    voices.value.find((x) => x.voiceURI === voice.value) || voices.value[0];
  if (!v && window.HaruDevice) {
    return new Promise<void>((resolve, reject) => {
      if (id !== seq) return resolve();
      const tag = String(++speechId);
      const finish = (ok: boolean) => {
        clearTimeout(timer);
        window.haruSpeechDone = undefined;
        if (ok || id !== seq) resolve();
        else reject(Error("请在系统语音引擎安装对应语音包，或配置在线语音"));
      };
      const timer = window.setTimeout(() => finish(false), 60000);
      release = () => finish(true);
      window.haruSpeechDone = (value, ok) => {
        if (value === tag) finish(ok);
      };
      if (
        !window.HaruDevice!.speak(
          tag,
          locales[currentTrack.value.lang],
          text,
          rate.value,
        )
      )
        finish(false);
    });
  }
  if (!v)
    throw Error("未找到当前语言声音，请安装对应语音包或在设置中配置 TTS。");
  return new Promise<void>((resolve, reject) => {
    if (id !== seq) return resolve();
    const u = new SpeechSynthesisUtterance(text);
    u.voice = v;
    u.rate = rate.value;
    u.lang = v.lang || locales[currentTrack.value.lang];
    u.onend = () => resolve();
    u.onerror = () => reject(Error("浏览器朗读失败，请更换声音。"));
    release = resolve;
    synth.speak(u);
  });
}
const clips = new Map<string, Blob>();
export function resetClips() {
  clips.clear();
}
async function one(text: string, id: number) {
  if (
    currentTrack.value.lang === "ja" &&
    text.length > 140 &&
    ["auto", "male"].includes(voice.value)
  ) {
    for (const chunk of text.match(/[^。！？\n]{1,130}[。！？]?/gu) || []) {
      if (id !== seq) return;
      await one(chunk, id);
    }
    return;
  }
  if (
    !["auto", "male", "remote"].includes(voice.value) &&
    (voices.value.length || currentTrack.value.lang !== "ja")
  )
    return speak(text, id);
  const remote = voice.value === "remote",
    key = currentTrack.value.lang + voice.value + text;
  if (!clips.has(key)) {
    const res = window.HaruDevice
      ? await (
          await import("./device")
        ).deviceAudio(text, remote, voice.value === "male")
      : await fetch("/api/sound", {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Study": "1" },
          body: JSON.stringify({ text, remote, male: voice.value === "male" }),
        });
    if (id !== seq) return;
    let clip: Blob;
    if (res.status === 404 && !remote) {
      if (currentTrack.value.lang !== "ja") return speak(text, id);
      const { japaneseVoice } = await import("./japaneseVoice");
      try {
        const speech = await japaneseVoice(text, () => id === seq);
        if (!speech || id !== seq) return;
        clip = speech;
      } catch (e) {
        if (id !== seq) return;
        if (voices.value.length || window.HaruDevice) return speak(text, id);
        throw e;
      }
    } else {
      if (!res.ok) throw Error((await res.json()).detail);
      clip = await res.blob();
    }
    if (clips.size >= 40) clips.clear();
    clips.set(key, clip);
  }
  if (id !== seq) return;
  const src = URL.createObjectURL(clips.get(key)!);
  try {
    await new Promise<void>((resolve, reject) => {
      release = resolve;
      audio.src = src;
      audio.playbackRate = rate.value;
      audio.onended = () => resolve();
      audio.onerror = () => reject(Error("音频无法播放"));
      audio
        .play()
        .catch(() => reject(Error("浏览器限制播放，请点击单句重试。")));
    });
  } finally {
    URL.revokeObjectURL(src);
  }
}
export async function play(texts: string[], times = repeat.value, gap = 330) {
  stop();
  const id = seq;
  localStorage.voice = voice.value;
  localStorage.speed = rate.value;
  try {
    for (const text of texts)
      for (let i = 0; i < times; i++) {
        if (id !== seq) return;
        playing.value = text;
        await one(text, id);
        if (id !== seq) return;
        await new Promise((r) => setTimeout(r, gap));
      }
  } catch (e: any) {
    if (id === seq) warn(e.message);
  } finally {
    if (id === seq) playing.value = "";
  }
}
