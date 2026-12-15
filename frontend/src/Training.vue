<script setup lang="ts">
import RubyText from "./RubyText.vue";
import { computed, ref, onMounted, onUnmounted, nextTick } from "vue";
import {
  Volume2,
  X,
  Keyboard,
  Delete,
  ArrowRight,
  CheckCircle,
  Headphones,
} from "lucide-vue-next";
import Hangul from "hangul-js";
import { api, type Course } from "./store";
import { currentTrack } from "./tracks";
import { play, stop, notice } from "./player";
import { splitWord } from "./hangul";
const p = defineProps<{
  course?: Course;
  queue: { course: Course; i: number }[];
  mistakes: boolean;
}>();
const emit = defineEmits<{ close: [] }>();
const modal = ref<HTMLDialogElement>(),
  field = ref<HTMLInputElement>();
const mode = ref(p.queue.length && !p.mistakes ? "到期复习" : "单词听写");
const pos = ref(0),
  answer = ref(""),
  shown = ref(false),
  keyboard = ref(false),
  count = ref(0),
  busy = ref(false),
  feedback = ref(""),
  error = ref("");
const queue = computed(() => {
  if (p.queue.length) return p.queue;
  const c = p.course!;
  if (mode.value === "句子听写")
    return c.reading.lines.map((_, i) => ({ course: c, i }));
  return c.words
    .map((_, i) => ({ course: c, i }))
    .filter((x) => !p.mistakes || c.state.mistake[x.i]?.on);
});
const item = computed(() => queue.value[pos.value]);
const target = computed(() =>
  mode.value === "句子听写"
    ? item.value.course.reading.lines[item.value.i]
    : item.value.course.words[item.value.i],
);
const isReview = computed(() => mode.value === "到期复习");
const completed = computed(() => pos.value >= queue.value.length);
const word = computed(() => item.value?.course.words[item.value.i]);
const keys = [
  "ㅃㅉㄸㄲㅆㅒㅖ",
  "ㅂㅈㄷㄱㅅㅛㅕㅑㅐㅔ",
  "ㅁㄴㅇㄹㅎㅗㅓㅏㅣ",
  "ㅋㅌㅊㅍㅠㅜㅡ",
];
function key(k: string) {
  const letters = Hangul.disassemble(answer.value);
  if (k === "delete") letters.pop();
  else letters.push(k);
  answer.value = Hangul.assemble(letters);
  field.value?.focus();
}
function clean(t: string) {
  return t
    .normalize("NFKC")
    .trim()
    .toLowerCase()
    .replace(/’/g, "'")
    .replace(/\s+/g, " ")
    .replace(/[。！？.!?]+$/u, "");
}
function explain() {
  const a = [...clean(answer.value)],
    b = [...clean(target.value.ko)];
  let i = 0;
  while (i < a.length && a[i] === b[i]) i++;
  if (i === a.length && i === b.length) return "正确";
  let msg = "第 " + (i + 1) + " 个字符";
  const wrong = a[i] || "",
    right = b[i] || "";
  if (!wrong || a[i] === b[i + 1]) return msg + "漏写了「" + right + "」";
  if (!right || a[i + 1] === b[i]) return msg + "多写了「" + wrong + "」";
  const x = splitWord(wrong)[0],
    y = splitWord(right)[0];
  if (x && y) {
    const slots = x.parts
      .map((v, j) =>
        v === y.parts[j]
          ? ""
          : ["初声", "元音", "收音"][j] +
            " " +
            (v === "·" ? "无" : v) +
            " → " +
            (y.parts[j] === "·" ? "无" : y.parts[j]),
      )
      .filter(Boolean);
    return msg + "的" + slots.join("，");
  }
  return msg + "应写「" + right + "」，你写的是「" + wrong + "」";
}
function reset() {
  stop();
  answer.value = "";
  error.value = "";
  feedback.value = "";
  shown.value = false;
  if (completed.value) return;
  if (mode.value !== "看义拼写") play([target.value.ko], 1);
  nextTick(() => field.value?.focus());
}
function change(name: string) {
  if (busy.value) return;
  mode.value = name;
  pos.value = 0;
  count.value = 0;
  reset();
}
function next() {
  pos.value++;
  reset();
}
async function submit(rating = 0) {
  if (busy.value || completed.value) return;
  if (isReview.value && !rating) {
    shown.value = true;
    return;
  }
  if (!isReview.value && shown.value) {
    next();
    return;
  }
  if (!isReview.value && !answer.value.trim()) {
    error.value = "先写下听到的内容。";
    return;
  }
  busy.value = true;
  error.value = "";
  try {
    const { course, i } = item.value;
    const kind = isReview.value
      ? "words"
      : mode.value === "句子听写"
        ? "sentence"
        : "dictation";
    await api("lessons/" + course.day + "/actions", {
      kind,
      item: i,
      rating,
      version: course.version,
      typed: answer.value,
    });
    if (isReview.value) {
      if (rating >= 3) count.value++;
      next();
      return;
    }
    feedback.value = explain();
    if (feedback.value === "正确") count.value++;
    shown.value = true;
  } catch (e: any) {
    error.value = e.message;
  } finally {
    busy.value = false;
  }
}
function close() {
  if (!busy.value) {
    stop();
    emit("close");
  }
}
function shortcut(e: KeyboardEvent) {
  if (e.isComposing || e.ctrlKey || e.altKey || e.metaKey) return;
  if (isReview.value && shown.value && /^[1-4]$/.test(e.key)) {
    e.preventDefault();
    submit(+e.key);
  }
  if (e.key === "Enter" && !(e.target instanceof HTMLButtonElement)) {
    e.preventDefault();
    submit();
  }
}
onMounted(() => {
  modal.value?.showModal();
  reset();
});
onUnmounted(stop);
</script>
<template>
  <dialog
    ref="modal"
    aria-label="听写与复习"
    @cancel.prevent="close"
    @keydown="shortcut"
  >
    <div class="work">
      <div class="between">
        <h2>
          <Headphones class="blue" />{{
            isReview ? "到期复习" : mistakes ? "错词专项" : "听写与拼写"
          }}
        </h2>
        <button aria-label="关闭练习" @click="close"><X /></button>
      </div>
      <div v-if="!isReview && !mistakes" class="switches">
        <button
          v-for="name in ['单词听写', '看义拼写', '句子听写']"
          :class="{ active: name === mode }"
          @click="change(name)"
        >
          {{ name }}
        </button>
      </div>
      <div class="between muted">
        <span>{{ currentTrack.title }}</span><span
          >{{ Math.min(pos + 1, queue.length) }} / {{ queue.length }}</span
        >
      </div>
      <template v-if="!completed">
        <div class="focus">
          <button
            class="round"
            v-if="mode !== '看义拼写' || shown"
            @click="play([target.ko], 1)"
            title="再听一次"
          >
            <Volume2 />
          </button>
          <strong :lang="currentTrack.lang" v-if="isReview || shown"
            ><RubyText :text="target.ko"
          /></strong>
          <p v-if="shown || mode === '看义拼写'">{{ target.zh }}</p>
          <p v-if="isReview && shown">
            <RubyText :text="word.example.ko" /><br />{{ word.example.zh }}
          </p>
          <span v-if="!shown && !isReview && mode !== '看义拼写'"
            >听一遍，写下{{ currentTrack.language }}原文</span
          >
        </div>
        <template v-if="isReview">
          <button v-if="!shown" class="primary" @click="submit()">
            查看释义
          </button>
          <div v-else class="ratings">
            <button
              v-for="(r, i) in ['不认识', '模糊', '认识', '熟练']"
              class="soft"
              @click="submit(i + 1)"
            >
              {{ i + 1 }} {{ r }}
            </button>
          </div>
        </template>
        <template v-else>
          <div class="inputrow">
            <input
              ref="field"
              v-model="answer"
              :readonly="shown"
              autocomplete="off"
              spellcheck="false"
              maxlength="2000"
              :placeholder="'输入' + currentTrack.language + '原文'"
            />
            <button
              v-if="currentTrack.lang === 'ko' && !shown"
              class="soft"
              title="韩语键盘"
              @click="keyboard = !keyboard"
            >
              <Keyboard />
            </button>
          </div>
          <div v-if="keyboard && !shown" class="keys">
            <div v-for="row in keys">
              <button v-for="k in row" lang="ko" @click="key(k)">
                {{ k }}
              </button>
            </div>
            <div>
              <button @click="key(' ')">空格</button
              ><button title="退格" @click="key('delete')"><Delete /></button>
            </div>
          </div>
          <p v-if="shown" :class="feedback === '正确' ? 'green' : 'feedback'">
            {{ feedback
            }}<span v-if="feedback !== '正确' && mode !== '句子听写'">
              · 已加入错词本</span
            >
          </p>
          <button class="primary" :disabled="busy" @click="submit()">
            {{ shown ? "下一题" : "检查拼写" }}<ArrowRight />
          </button>
        </template>
      </template>
      <template v-else
        ><div class="focus">
          <CheckCircle class="green" />
          <h2>
            {{ isReview ? "认识或熟练" : "答对" }} {{ count }} /
            {{ queue.length }}
          </h2>
          <p>学习记录已保存</p>
        </div>
        <button class="primary" @click="close">完成</button></template
      >
      <p class="feedback" v-if="error || notice">{{ error || notice }}</p>
    </div>
  </dialog>
</template>
<style scoped>
dialog {
  margin: auto;
  width: min(96vw, 570px);
  max-height: 92dvh;
  background: var(--card);
  color: var(--ink);
  border-radius: 19px;
}
dialog::backdrop {
  background: #152d47a6;
  backdrop-filter: blur(6px);
}
.work {
  padding: 24px;
  display: grid;
  gap: 16px;
  grid-template-columns: minmax(0, 1fr);
}
.focus {
  display: grid;
  justify-items: center;
  text-align: center;
  gap: 14px;
  background: var(--hover);
  padding: 27px 14px;
  border-radius: 15px;
  overflow-wrap: anywhere;
}
.focus strong {
  font-size: 24px;
}
.focus p {
  line-height: 1.8;
}
.switches,
.keys div,
.inputrow {
  display: flex;
  gap: 6px;
  justify-content: center;
}
.switches {
  border-radius: 9px;
  background: var(--bg);
  padding: 4px;
}
.switches button,
.keys button {
  flex: 1;
  padding: 9px 0;
  border-radius: 8px;
}
.switches .active,
.keys button {
  background: var(--card);
  box-shadow: 0 1px 5px #19345315;
  color: var(--blue);
  font-weight: 600;
}
.keys div {
  margin-bottom: 6px;
}
.keys button {
  font-size: 17px;
  border: 1px solid var(--line);
}
.keys button:hover {
  background: var(--tint);
}
input {
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 12px 14px;
  flex: 1;
  min-width: 0;
  font-size: 17px;
  outline-color: var(--blue);
}
.feedback {
  color: #c7672b;
}
.primary {
  padding: 12px;
}
</style>
