<script setup lang="ts">
import RubyText from "./RubyText.vue";
import { ref, onUnmounted, watch } from "vue";
import { Mic, Square, X, Volume2, Play, AudioLines } from "lucide-vue-next";
import { play, stop, notice } from "./player";
import { currentTrack } from "./tracks";
const props = defineProps<{ text: string }>();
const dialog = ref<HTMLDialogElement>(),
  own = ref<HTMLAudioElement>();
const recording = ref(false),
  pending = ref(false),
  error = ref(""),
  clip = ref(""),
  seconds = ref(0),
  level = ref(0),
  peak = ref(0),
  measured = ref(false);
let stream: MediaStream | undefined,
  rec: MediaRecorder | undefined,
  clock: number | undefined,
  ctx: AudioContext | undefined,
  version = 0;
function halt() {
  version++;
  own.value?.pause();
  stop();
}
function release() {
  window.clearInterval(clock);
  if (rec?.state === "recording") rec.stop();
  stream?.getTracks().forEach((t) => t.stop());
  stream = undefined;
  void ctx?.close();
  ctx = undefined;
  level.value = 0;
  recording.value = false;
}
function clear() {
  halt();
  release();
  pending.value = false;
  error.value = "";
  if (clip.value) URL.revokeObjectURL(clip.value);
  clip.value = "";
  seconds.value = 0;
}
function close() {
  clear();
  dialog.value?.close();
}
function open() {
  clear();
  dialog.value?.showModal();
}
async function capture() {
  clear();
  const id = version;
  pending.value = true;
  peak.value = 0;
  measured.value = false;
  try {
    if (
      !navigator.mediaDevices?.getUserMedia ||
      typeof MediaRecorder === "undefined"
    )
      throw Error("unsupported");
    const source = await navigator.mediaDevices.getUserMedia({ audio: true });
    if (id !== version) {
      source.getTracks().forEach((t) => t.stop());
      return;
    }
    stream = source;
    const recorder = new MediaRecorder(source);
    rec = recorder;
    const chunks: Blob[] = [];
    recorder.ondataavailable = (e) => {
      if (e.data.size) chunks.push(e.data);
    };
    recorder.onerror = () => {
      if (id === version) {
        error.value = "录音中断，请检查麦克风后重试。";
        release();
      }
    };
    recorder.onstop = () => {
      if (id !== version) return;
      release();
      if (chunks.length)
        clip.value = URL.createObjectURL(
          new Blob(chunks, { type: recorder.mimeType }),
        );
      else error.value = "没有录到声音，请重新录制。";
    };
    recorder.start();
    recording.value = true;
    const start = performance.now();
    let analyser: AnalyserNode | undefined;
    try {
      ctx = new AudioContext();
      const node = ctx.createMediaStreamSource(source);
      analyser = ctx.createAnalyser();
      node.connect(analyser);
    } catch {}
    const values = new Uint8Array(1024);
    clock = window.setInterval(() => {
      seconds.value = (performance.now() - start) / 1000;
      if (analyser && ctx?.state === "running") {
        measured.value = true;
        analyser.getByteTimeDomainData(values);
        level.value = Math.max(...values.map((v) => Math.abs(v - 128))) / 128;
        peak.value = Math.max(peak.value, level.value);
      }
      if (seconds.value >= 15) release();
    }, 75);
  } catch (e: any) {
    if (id !== version) return;
    release();
    error.value =
      e.name === "NotAllowedError"
        ? "未获得麦克风权限，请在系统和浏览器中允许 Haru 使用麦克风。"
        : e.name === "NotFoundError"
          ? "没有检测到麦克风。"
          : "无法开始录音。请检查麦克风或用本机 Edge 浏览器打开。";
  } finally {
    if (id === version) pending.value = false;
  }
}
async function listen(mode: "model" | "own" | "both") {
  halt();
  const id = version;
  if (mode !== "own") await play([props.text], 1);
  if (mode !== "model" && own.value && id === version) {
    own.value.currentTime = 0;
    try {
      await own.value.play();
    } catch {
      if (id === version) error.value = "回放失败，请重新录制。";
    }
  }
}
watch(
  () => props.text,
  () => {
    if (dialog.value?.open) close();
  },
);
onUnmounted(() => {
  if (dialog.value?.open || stream || pending.value || clip.value) clear();
});
</script>
<template>
  <button class="soft" @click="open"><Mic />录音跟读</button>
  <dialog
    ref="dialog"
    class="rec"
    aria-label="跟读对比"
    @cancel.prevent="close"
    @click.self="close"
  >
    <div class="recbody">
      <div class="between">
        <h2>跟读对比</h2>
        <button aria-label="关闭跟读" @click="close"><X /></button>
      </div>
      <div class="focus">
        <strong :lang="currentTrack.lang"><RubyText :text="text" /></strong>
        <button
          class="soft"
          :disabled="recording || pending"
          @click="listen('model')"
        >
          <Volume2 />听示范
        </button>
      </div>
      <template v-if="recording"
        ><div class="meter">
          <i :style="{ width: Math.min(100, level * 250) + '%' }"></i>
        </div>
        <button class="primary" @click="release">
          <Square />结束录音 · {{ Math.floor(seconds) }} / 15 秒
        </button></template
      >
      <button v-else class="primary" :disabled="pending" @click="capture">
        <Mic />{{
          pending ? "等待麦克风授权…" : clip ? "重新录制" : "开始录音"
        }}
      </button>
      <template v-if="clip">
        <audio
          :src="clip"
          ref="own"
          @error="error = '无法解码录音，请重新录制。'"
        ></audio>
        <div class="flex gap-2 flex-wrap justify-center">
          <button class="soft" @click="listen('own')"><Play />回听录音</button>
          <button class="soft" @click="listen('both')">
            <AudioLines />示范 → 我的录音
          </button>
        </div>
        <p class="muted">
          {{ seconds.toFixed(1) }} 秒 ·
          {{
            measured && peak < 0.025
              ? "录音音量偏低，请靠近麦克风再试"
              : "对照重音、停顿和结尾，听听哪里不同。"
          }}
        </p></template
      >
      <p v-if="error || notice" role="status">{{ error || notice }}</p>
      <small class="muted"
        >每次最长 15 秒。录音仅在此窗口内回放，关闭或重录后丢弃。</small
      >
    </div>
  </dialog>
</template>
<style scoped>
.rec {
  margin: auto;
  width: min(460px, 94vw);
  background: var(--card);
  color: var(--ink);
  border-radius: 20px;
  max-height: 90vh;
}
.rec::backdrop {
  background: #12365188;
  backdrop-filter: blur(4px);
}
.recbody,
.focus {
  display: grid;
  gap: 16px;
  padding: 23px;
  text-align: center;
}
.focus {
  background: var(--tint);
  border-radius: 16px;
  justify-items: center;
  gap: 8px;
}
strong {
  font-size: 24px;
  overflow-wrap: anywhere;
  max-width: 100%;
}
.meter {
  height: 8px;
  background: var(--line);
  border-radius: 8px;
  overflow: hidden;
}
.meter i {
  display: block;
  height: 100%;
  background: var(--blue);
}
small,
p {
  font-size: 13px;
  line-height: 1.6;
}
</style>
