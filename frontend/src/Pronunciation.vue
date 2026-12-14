<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted } from "vue";
import {
  Volume2,
  X,
  Check,
  RotateCcw,
  BookOpen,
  Square,
} from "lucide-vue-next";
import { guide, chart, splitWord, initials, vowels, finals } from "./hangul";
import { play, playing, stop, notice } from "./player";

const target = guide.value!;
const modal = ref<HTMLDialogElement>();
const word = ref(target.word);
const mode = ref(target.chart ? 1 : 0);
const group = ref(0);
const blocks = computed(() => splitWord(word.value));
const names = ["初声", "元音", "收音"];
const spelling = computed(() =>
  blocks.value
    .flatMap((b, i) => b.parts.map((letter, slot) => ({ letter, slot, i })))
    .filter((x) => x.letter !== "·"),
);
const progress = ref(0),
  wrong = ref(""),
  hint = ref(false);
const question = computed(() => spelling.value[progress.value]);
const options = ref<string[]>([]);
function choices() {
  const q = question.value;
  wrong.value = "";
  hint.value = false;
  if (!q) return;
  const alphabet = [initials, vowels, finals.slice(1)][q.slot];
  const similar =
    [
      "ㄱㄲㅋ",
      "ㅂㅃㅍ",
      "ㄷㄸㅌ",
      "ㅅㅆ",
      "ㅈㅉㅊ",
      "ㅐㅔㅒㅖ",
      "ㅏㅑㅓㅕ",
      "ㅗㅛㅜㅠ",
      "ㅚㅙㅞ",
      "ㅇㄴㅁ",
    ].find((s) => s.includes(q.letter)) || "";
  const pool = [
    ...new Set([
      q.letter,
      ...similar,
      ...[...alphabet].sort(() => Math.random() - 0.5),
    ]),
  ].filter((x) => alphabet.includes(x));
  options.value = pool.slice(0, 5).sort(() => Math.random() - 0.5);
}
function choose(x: string) {
  if (x !== question.value.letter) {
    wrong.value = x;
    return;
  }
  progress.value++;
  choices();
  if (!question.value) play([word.value], 1);
}
function switchMode(n: number) {
  stop();
  mode.value = n;
  if (n === 2) {
    progress.value = 0;
    choices();
    play([word.value], 1);
  }
}
function close() {
  stop();
  guide.value = null;
}
onMounted(() => modal.value?.showModal());
onUnmounted(() => stop());
</script>
<template>
  <dialog
    ref="modal"
    class="phonics"
    aria-label="韩语拼读助手"
    @cancel.prevent="close"
    @click.self="close"
  >
    <div class="guide-body">
      <div class="between">
        <h2><BookOpen class="blue" />韩语拼读助手</h2>
        <button aria-label="关闭拼读助手" @click="close"><X /></button>
      </div>
      <div class="modes">
        <button
          v-for="(label, n) in ['拆字拼读', '发音表', '听音拼字']"
          :class="{ active: mode === n }"
          :disabled="n === 2 && !blocks.length"
          @click="switchMode(n)"
        >
          {{ label }}
        </button>
      </div>
      <template v-if="mode === 0">
        <label v-if="!target.word" class="lookup"
          >输入或粘贴韩语单词
          <input
            lang="ko"
            v-model="word"
            maxlength="32"
            placeholder="例如 약속"
            @input="stop"
          />
        </label>
        <template v-if="blocks.length">
          <div class="word-line">
            <strong lang="ko">{{ word }}</strong>
            <button class="soft" @click="play([word], 1)">
              <Volume2 />整词
            </button>
            <button
              class="soft"
              @click="
                play(
                  blocks.map((b) => b.char),
                  1,
                )
              "
            >
              逐音节
            </button>
          </div>
          <p v-if="word === '약속'" class="note">
            整词读作 <b lang="ko">[약쏙]</b>。前面的 ㄱ 让 ㅅ 读成紧音
            ㅆ，写的时候仍然是 <b lang="ko">속</b>。
          </p>
          <div class="split-table">
            <div class="split-row captions">
              <span>音节</span><span v-for="name in names">{{ name }}</span>
            </div>
            <div class="split-row" v-for="b in blocks">
              <button
                lang="ko"
                :class="{ active: playing === b.char }"
                @click="play([b.char], 1)"
              >
                {{ b.char }} <Volume2 />
              </button>
              <span
                v-for="(letter, k) in b.parts"
                lang="ko"
                :class="'part' + k"
                >{{ letter === "·" ? "—" : letter }}</span
              >
            </div>
          </div>
          <p class="muted">
            点左边的音节试听。横线表示没有收音。按字拆开读和整词连读可能不同。
          </p>
          <button class="primary" @click="switchMode(2)">
            听一遍，试着拼出来
          </button>
        </template>
        <p v-else class="muted">
          输入完整韩文音节即可查看拆分。入门课以外的音频取决于设备韩语语音或
          TTS。
        </p>
      </template>
      <template v-else-if="mode === 1">
        <div class="groups">
          <button
            v-for="(g, i) in chart"
            :class="i === group ? 'primary' : 'soft'"
            @click="
              stop();
              group = i;
            "
          >
            {{ g.name }} {{ g.entries.length }}
          </button>
        </div>
        <p class="muted">{{ chart[group].explanation }}</p>
        <div class="tiles">
          <button
            v-for="entry in chart[group].entries"
            :key="entry.sample"
            :class="{ sounding: playing === entry.sample }"
            @click="play([entry.sample], 1)"
          >
            <strong lang="ko">{{ entry.symbol }}</strong>
            <span>{{
              entry.ipa === "∅" ? "无声" : "[" + entry.ipa + "]"
            }}</span>
            <small lang="ko"><Volume2 />{{ entry.sample }}</small>
          </button>
        </div>
        <p class="muted">
          点击格子听下方的示例音节。方括号里是常见读法的国际音标，实际发音会随语境变化。
        </p>
      </template>
      <template v-else>
        <div class="between">
          <b>{{ target.meaning || "听音拼字" }}</b>
          <button class="soft" @click="play([word], 1)">
            <Volume2 />再听一次
          </button>
        </div>
        <div class="pieces">
          <div v-for="(b, i) in blocks">
            <strong lang="ko">{{
              !question || question.i > i ? b.char : "?"
            }}</strong>
            <div class="letters">
              <span
                v-for="(letter, k) in b.parts"
                v-show="letter !== '·'"
                :class="{ next: question?.i === i && question.slot === k }"
                lang="ko"
                >{{
                  !question ||
                  question.i > i ||
                  (question.i === i && question.slot > k)
                    ? letter
                    : "＿"
                }}</span
              >
            </div>
          </div>
        </div>
        <template v-if="question">
          <p>
            第 {{ question.i + 1 }} 个音节，选择<b class="blue">{{
              names[question.slot]
            }}</b>
          </p>
          <div class="choices">
            <button
              lang="ko"
              v-for="x in options"
              @click="choose(x)"
              :class="{
                miss: wrong === x,
                good: hint && x === question.letter,
              }"
            >
              {{ x }}
            </button>
          </div>
          <p aria-live="polite" class="muted">
            {{
              wrong
                ? "这里不是 " + wrong + "，再听听看。"
                : "按初声、元音、收音的顺序拼写。"
            }}
          </p>
          <button class="quiet" @click="hint = true">给我提示</button>
        </template>
        <template v-else>
          <h2 class="green"><Check />拼对了！{{ word }}</h2>
          <button class="primary" @click="switchMode(2)">
            <RotateCcw />再练一次
          </button>
        </template>
      </template>
      <button class="quiet" v-if="playing" @click="stop">
        <Square />停止播放
      </button>
      <p v-if="notice" role="status" class="note">{{ notice }}</p>
    </div>
  </dialog>
</template>
<style scoped>
.phonics {
  margin: auto;
  width: min(94vw, 605px);
  max-width: none;
  max-height: 89dvh;
  border: none;
  border-radius: 21px;
  color: var(--ink);
  background: var(--card);
  box-shadow: 0 20px 80px #071c3c42;
  overscroll-behavior: contain;
}
.phonics::backdrop {
  background: #0c233f75;
  backdrop-filter: blur(4px);
}
.guide-body {
  padding: 24px;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
  line-height: 1.7;
  overflow-wrap: anywhere;
}
.guide-body .between:first-child button {
  padding: 6px;
}
.modes,
.groups,
.choices,
.tiles,
.split-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}
.modes {
  background: var(--bg);
  border-radius: 11px;
  padding: 4px;
}
.modes button {
  padding: 8px 0;
  border-radius: 8px;
  color: var(--sub);
}
.modes .active {
  background: var(--card);
  box-shadow: 0 2px 6px #15365213;
  color: var(--blue);
  font-weight: 650;
}
.word-line,
.pieces,
.letters,
.tiles small {
  display: flex;
  align-items: center;
  gap: 9px;
  justify-content: center;
  flex-wrap: wrap;
}
.word-line strong {
  font-size: 30px;
  margin-right: auto;
}
.note {
  border-radius: 12px;
  background: var(--tint);
  padding: 12px 15px;
}
.split-table {
  max-height: 36dvh;
  overflow: auto;
}
.split-row {
  grid-template-columns: 1.25fr 1fr 1fr 1fr;
  align-items: center;
  text-align: center;
  font-size: 24px;
  padding: 9px 0;
  border-bottom: 1px solid var(--line);
}
.split-row button {
  color: var(--blue);
  font-weight: 650;
  border-radius: 10px;
  background: var(--tint);
  padding: 7px 0;
}
.split-row .active,
.tiles .sounding {
  background: #1577bc;
  color: white;
}
.split-row.captions {
  font-size: 13px;
  color: var(--sub);
  padding: 6px 0;
  position: sticky;
  top: 0;
  background: var(--card);
}
.part1 {
  color: var(--blue);
}
.tiles,
.choices {
  grid-template-columns: repeat(5, minmax(0, 1fr));
}
.tiles button,
.choices button,
.pieces > div {
  background: var(--bg);
  border-radius: 11px;
  border: 1px solid var(--line);
  padding: 8px 0;
}
.tiles button {
  flex-direction: column;
  gap: 0;
  line-height: 1.45;
}
.tiles button:hover,
.choices button:hover {
  border-color: var(--blue);
}
.tiles strong,
.choices button {
  font-size: 24px;
}
.tiles span {
  font-family: "Segoe UI", "Lucida Sans Unicode", sans-serif;
}
.tiles small {
  margin-top: 4px;
  gap: 4px;
  color: var(--blue);
  font-size: 14px;
}
.tiles small svg {
  width: 14px;
  height: 14px;
}
.tiles .sounding small {
  color: white;
}
.pieces > div {
  min-width: 100px;
  padding: 10px 14px;
  text-align: center;
}
.pieces strong {
  font-size: 26px;
}
.letters {
  font-size: 20px;
}
.next {
  color: var(--blue);
  font-weight: bold;
}
.miss {
  color: #d74b4b;
  border-color: currentColor !important;
}
.good {
  color: #0d9d7f;
  border-color: currentColor !important;
}
.lookup input {
  display: block;
  border: 1px solid var(--line);
  border-radius: 9px;
  padding: 10px;
  margin-top: 6px;
  width: 100%;
}
@media (max-width: 540px) {
  .guide-body {
    padding: 15px;
    gap: 12px;
    font-size: 13px;
  }
  .groups button,
  .word-line button {
    padding: 8px 4px;
    font-size: 13px;
  }
  .tiles {
    gap: 5px;
  }
  .tiles button {
    padding: 4px 0;
  }
  .tiles strong {
    font-size: 21px;
  }
  .tiles small {
    margin-top: 1px;
  }
  .phonics {
    max-height: 94dvh;
  }
  .split-row {
    font-size: 20px;
  }
  .split-row button {
    gap: 4px;
  }
}
</style>
