<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from "vue";
import { ArrowLeft, Volume2, Search, ArrowRight } from "lucide-vue-next";
import { currentTrack } from "./tracks";
import { play, stop } from "./player";
import { schedule, when, type Review } from "./memory";
import RubyText from "./RubyText.vue";
import Breakdown from "./Breakdown.vue";
import Recorder from "./Recorder.vue";
import { openGuide } from "./hangul";
type Item = {
  uid: string;
  text: string;
  meaning: string;
  reading?: string;
  example?: { ko: string; zh: string };
  rule?: string;
  review?: Review;
};
const p = defineProps<{
  item: Item;
  options: string[];
  mode: string;
  index: number;
  count: number;
  position: number;
  busy: boolean;
  note: string;
  thinking: boolean;
}>();
const emit = defineEmits<{
  back: [];
  rate: [n: number];
  search: [];
  explain: [];
  next: [];
}>();
const answer = ref<string | null>(null),
  typed = ref("");
const reveal = computed(() => answer.value !== null || p.mode === "read");
const dictation = p.mode === "listen" && p.index === 0;
const free = p.mode === "listen" || p.mode === "read";
const source =
  p.index === 1 && p.item.example ? p.item.example.ko : p.item.text;
const heard = () => play([source], 1);
const norm = (s: string) =>
  s.normalize("NFKC").toLowerCase().trim().replace(/\s+/g, " ");
const correct = computed(() =>
  dictation
    ? norm(answer.value || "") === norm(p.item.text)
    : answer.value === p.item.meaning,
);
function offer(v: string) {
  if (!reveal.value) answer.value = v;
}
function keys(e: KeyboardEvent) {
  if (
    e.repeat ||
    e.ctrlKey ||
    e.altKey ||
    e.metaKey ||
    p.busy ||
    document.querySelector("dialog[open]") ||
    e.target instanceof HTMLInputElement
  )
    return;
  if (e.key === "Escape") {
    emit("back");
    return;
  }
  if (
    !reveal.value &&
    !dictation &&
    /^[1-4]$/.test(e.key) &&
    p.options[Number(e.key) - 1]
  )
    offer(p.options[Number(e.key) - 1]);
}
onMounted(() => {
  window.addEventListener("keydown", keys);
  if (p.mode === "listen") heard();
});
onUnmounted(() => {
  window.removeEventListener("keydown", keys);
  stop();
});
</script>
<template>
  <section class="studycard" :class="{ answered: reveal }">
    <div class="between">
      <button class="quiet" :disabled="busy" @click="emit('back')">
        <ArrowLeft />返回
      </button>
      <b
        >{{
          mode === "review"
            ? "复习"
            : mode === "listen"
              ? "听力训练"
              : mode === "read"
                ? "跟读练习"
                : ["背单词", "学语法", "练句子"][index]
        }}
        · {{ position }} / {{ count }}</b
      >
      <button class="quiet" @click="heard"><Volume2 />重听</button>
    </div>
    <div class="progress">
      <i :style="{ width: (100 * position) / Math.max(count, 1) + '%' }" />
    </div>
    <div class="prompt">
      <template v-if="mode !== 'listen' || reveal">
        <h1 :lang="currentTrack.lang" :class="{ long: item.text.length > 18 }">
          <RubyText :text="item.text" :hint="item.reading" />
        </h1>
        <div class="audio">
          <button @click="heard">
            <Volume2 />{{
              index === 1 ? "听例句" : currentTrack.language
            }}</button
          ><span v-if="currentTrack.lang !== 'ja'">{{ item.reading }}</span>
        </div>
      </template>
      <button v-else class="listen" @click="heard"><Volume2 />点击播放</button>
      <p v-if="!reveal">
        {{
          dictation
            ? "听发音，写出单词"
            : options.length
              ? "先回想含义，再选择答案。想不起来可以点「看答案」。"
              : "先回想含义，再点「看答案」。"
        }}
      </p>
    </div>
    <form
      v-if="dictation && !reveal"
      class="spell"
      @submit.prevent="offer(typed.trim())"
    >
      <input
        aria-label="听写单词"
        placeholder="输入听到的单词"
        v-model="typed"
      /><button class="primary" :disabled="!typed.trim()">核对拼写</button>
    </form>
    <div v-if="!dictation && mode !== 'read' && options.length" class="answers">
      <button
        v-for="(value, i) in options"
        :key="value"
        :class="{
          right: reveal && value === item.meaning,
          wrong: answer === value && !correct,
        }"
        :aria-disabled="reveal"
        @click="offer(value)"
      >
        <span>{{ i + 1 }}</span><b>{{ value }}</b
        ><small v-if="reveal && value === item.meaning">正确答案</small
        ><small v-else-if="answer === value">你的选择</small>
      </button>
    </div>
    <button v-if="!reveal" class="peek" @click="offer('')">看答案</button>
    <div v-else class="feedback" aria-live="polite">
      <b v-if="mode !== 'read'">{{
        answer ? (correct ? "回答正确" : "再巩固一下") : "答案"
      }}</b>
      <p v-if="dictation && answer">你的拼写 · {{ answer }}</p>
      <p v-if="dictation || mode === 'read' || !options.length">
        {{ item.meaning }}
      </p>
      <p v-if="item.rule">{{ item.rule }}</p>
      <button
        v-if="item.example"
        class="example"
        @click="play([item.example.ko], 1)"
      >
        <Volume2 /><span
          ><RubyText :text="item.example.ko" />　{{ item.example.zh }}</span
        >
      </button>
      <Breakdown
        v-if="index !== 0"
        :text="source"
        :translation="index === 1 ? item.example?.zh : item.meaning"
      />
      <div class="utilities">
        <Recorder :text="source" /><button
          v-if="index === 0"
          class="soft"
          @click="emit('search')"
        >
          <Search />查词
        </button>
        <button
          v-if="index === 0 && currentTrack.lang === 'ko'"
          class="soft"
          @click="openGuide(item.text, item.reading || '')"
        >
          拼读图
        </button>
        <button class="soft" :disabled="thinking" @click="emit('explain')">
          {{ thinking ? "讲解中…" : note ? "收起讲解" : "AI 讲解" }}
        </button>
      </div>
      <p v-if="note">{{ note }}</p>
      <button v-if="free" class="primary" @click="emit('next')">
        {{ position === count ? "结束练习" : "下一题" }}<ArrowRight />
      </button>
      <template v-else>
        <p class="muted">选择掌握程度，保存并进入下一题</p>
        <div class="grades">
          <button
            v-for="(label, i) in ['不认识', '模糊', '认识', '熟练']"
            :key="label"
            :aria-label="label"
            :class="(correct ? 2 : 0) === i ? 'primary' : 'soft'"
            :disabled="busy"
            @click="emit('rate', i + 1)"
          >
            {{ label
            }}<small>{{ when(schedule(item.review, i + 1).interval) }}</small>
          </button>
        </div>
      </template>
    </div>
  </section>
</template>
<style scoped>
.studycard {
  width: 100%;
  max-width: 800px;
  margin: auto;
  padding: clamp(20px, 3vw, 36px);
  border-radius: 25px;
  box-shadow: 0 12px 40px #23384c10;
  background: linear-gradient(
    160deg,
    var(--tint),
    var(--card) 48%,
    color-mix(in srgb, var(--card), #e29952 16%)
  );
  border: 1px solid var(--line);
}
.studycard .progress {
  height: 5px;
  margin: 15px 0 25px;
}
.prompt {
  min-height: 155px;
  display: grid;
  align-content: center;
  gap: 14px;
  margin-bottom: 20px;
}
.prompt h1 {
  font-size: clamp(32px, 4vw, 52px);
  line-height: 1.35;
  font-weight: 760;
  overflow-wrap: anywhere;
  margin: 0;
}
.prompt .long {
  font-size: clamp(22px, 2.8vw, 32px);
}
.prompt p,
.audio {
  color: var(--sub);
}
.audio,
.audio button,
.example,
.listen,
.utilities {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.audio button,
.listen {
  background: var(--tint);
  color: var(--blue);
  border-radius: 20px;
  padding: 8px 15px;
  justify-self: start;
  font-weight: 600;
}
.answers,
.feedback {
  display: grid;
  gap: 12px;
}
.answers button {
  display: flex;
  align-items: center;
  gap: 16px;
  background: color-mix(in srgb, var(--card), transparent 12%);
  border: 1px solid var(--line);
  border-radius: 15px;
  padding: 16px 20px;
  font-size: 17px;
  min-height: 68px;
  text-align: left;
}
.answers span {
  font-size: 13px;
  color: var(--sub);
  font-weight: 600;
}
.answers b {
  font-weight: 500;
  flex: 1;
  overflow-wrap: anywhere;
}
.answers button[aria-disabled="false"]:hover {
  border-color: var(--blue);
  background: var(--tint);
}
.answers button.right {
  border-color: #179467;
  background: color-mix(in srgb, var(--card), #31bf88 17%);
}
.answers button.wrong {
  border-color: #d36464;
  background: color-mix(in srgb, var(--card), #ec7474 16%);
}
.peek {
  display: block;
  margin: 24px auto 2px;
  font-size: 16px;
  font-weight: 650;
  border-bottom: 3px solid var(--blue);
  padding: 7px;
}
.feedback {
  margin-top: 18px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}
.feedback p {
  margin: 0;
  white-space: pre-line;
}
.grades {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10px;
}
.grades button {
  flex-direction: column;
  gap: 2px;
  padding: 10px 4px;
}
.example {
  text-align: left;
}
.spell {
  display: flex;
  gap: 12px;
  flex-direction: row;
  margin: 0;
}
.spell input {
  flex: 1;
  min-width: 0;
}
@media (max-width: 530px) {
  .grades {
    grid-template-columns: repeat(2, 1fr);
  }
  .answers button {
    font-size: 15px;
    padding: 12px;
    gap: 8px;
  }
}
.grades button small {
  color: inherit;
}
.answered .prompt {
  min-height: 0;
}
.answered .answers {
  gap: 7px;
}
.answered .answers button {
  min-height: 48px;
  padding: 10px 16px;
}
@supports not (color: color-mix(in srgb, red, blue)) {
  .studycard { background: linear-gradient(160deg, var(--tint), var(--card) 65%); }
  .answers button { background: var(--card); }
  .answers button.right { background: #31bf882a; }
  .answers button.wrong { background: #ec74742a; }
}
</style>
