<script setup lang="ts">
import RubyText from "./RubyText.vue";
import { ref, computed, onMounted, onUnmounted, nextTick, watch } from "vue";
import {
  Trash2,
  Volume2,
  Download,
  Upload,
  ChevronRight,
  ArrowLeft,
  Search,
  Shuffle,
  Layers,
  Square,
} from "lucide-vue-next";
import { api } from "./store";
import { currentTrack } from "./tracks";
import { play, stop, playing, warn } from "./player";
import { splitWord } from "./hangul";
import Recorder from "./Recorder.vue";
import ImportDeck from "./ImportDeck.vue";
type Card = {
  word: string;
  meaning: string;
  reading: string;
  source: string;
  custom?: boolean;
  example?: { ko: string; zh: string };
  review: { rating?: number; due?: string };
};
const props = defineProps<{ initial: string }>();
const cards = ref<Card[]>([]),
  queue = ref<Card[]>([]),
  missed = ref<Card[]>([]);
const busy = ref(false),
  importing = ref(false),
  query = ref(""),
  filter = ref(props.initial),
  limit = ref(50),
  clock = ref(Date.now());
const mode = ref("翻卡"),
  pos = ref(0),
  shown = ref(false),
  answer = ref(""),
  correct = ref(false),
  options = ref<string[]>([]),
  field = ref<HTMLInputElement>();
const practicing = ref(false),
  current = computed(() => queue.value[pos.value]);
const due = (c: Card) =>
  !!c.review.due && Date.parse(c.review.due) <= clock.value;
const weak = (c: Card) => (c.review.rating || 4) < 3;
const groups = computed(() => ({
  全部: cards.value,
  待复习: cards.value.filter(due),
  未学: cards.value.filter((c) => !c.review.rating),
  薄弱词: cards.value.filter(weak),
  我的导入: cards.value.filter((c) => c.custom),
}));
const rows = computed(() =>
  groups.value[filter.value as keyof typeof groups.value].filter((c) =>
    [c.word, c.meaning, c.reading, c.source].some((s) =>
      s.toLowerCase().includes(query.value.trim().toLowerCase()),
    ),
  ),
);
watch([filter, query], () => {
  limit.value = 50;
  stop();
});
async function load() {
  busy.value = true;
  try {
    cards.value = await api("cards");
  } catch (e: any) {
    warn(e.message);
  } finally {
    busy.value = false;
  }
}
async function imported(n: number) {
  importing.value = false;
  await load();
  query.value = "";
  filter.value = "我的导入";
  warn("已导入 " + n + " 个新词");
}
async function remove(c: Card) {
  if (
    busy.value ||
    !c.custom ||
    !confirm("移除「" + c.word + "」及其词卡复习进度？此操作无法撤销。")
  )
    return;
  stop();
  busy.value = true;
  try {
    await api("cards/remove", { word: c.word });
    cards.value = cards.value.filter((x) => x.word !== c.word);
  } catch (e: any) {
    warn(e.message);
  } finally {
    busy.value = false;
  }
}
function mix<T>(values: T[]) {
  const result = [...values];
  for (let i = result.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [result[i], result[j]] = [result[j], result[i]];
  }
  return result;
}
function start(pool: Card[]) {
  if (!pool.length || busy.value) return;
  queue.value = [...pool];
  missed.value = [];
  pos.value = 0;
  practicing.value = true;
  reset();
  window.scrollTo(0, 0);
}
function reset() {
  stop();
  answer.value = "";
  shown.value = false;
  correct.value = false;
  const c = current.value;
  if (!c) return;
  if (mode.value === "听写") {
    play([c.word], 1);
    nextTick(() => field.value?.focus());
  }
  if (mode.value === "选单词") {
    const alts = mix(cards.value.filter((x) => x.meaning !== c.meaning)).slice(
      0,
      3,
    );
    options.value = mix([c, ...alts].map((x) => x.word));
  }
}
function exit() {
  stop();
  practicing.value = false;
  clock.value = Date.now();
}
async function rate(n: number) {
  if (busy.value || !current.value) return;
  busy.value = true;
  const c = current.value;
  try {
    c.review = await api("cards/rate", { word: c.word, rating: n });
    if (n < 3) missed.value.push(c);
    if (mode.value === "翻卡") next();
    else {
      correct.value = n >= 3;
      shown.value = true;
      stop();
    }
  } catch (e: any) {
    warn(e.message);
  } finally {
    busy.value = false;
  }
}
function next() {
  pos.value++;
  reset();
}
const normalize = (s: string) =>
  s
    .normalize("NFKC")
    .trim()
    .replace(/\s+/g, " ")
    .replace(/’/g, "'")
    .toLowerCase();
function check() {
  if (!answer.value.trim() || shown.value || busy.value) return;
  rate(normalize(answer.value) === normalize(current.value.word) ? 3 : 1);
}
function key(e: KeyboardEvent) {
  if (
    !practicing.value ||
    busy.value ||
    e.repeat ||
    e.isComposing ||
    document.querySelector("dialog[open]") ||
    e.altKey ||
    e.ctrlKey ||
    e.metaKey
  )
    return;
  if (e.key === "Escape") {
    exit();
    return;
  }
  if (!current.value || e.target instanceof HTMLInputElement) return;
  if (mode.value === "翻卡") {
    if (e.code === "Space") {
      e.preventDefault();
      shown.value = !shown.value;
    }
    if (shown.value && /^[1-4]$/.test(e.key)) rate(Number(e.key));
  }
}
const mobile = !!window.HaruDevice;
function exportRows() {
  const quote = (v: string) => {
    const safe = /^[=+@\-]/.test(v.trimStart()) ? "'" + v : v;
    return '"' + safe.replaceAll('"', '""') + '"';
  };
  const data = [
    ["单词", "释义", "读音"],
    ...rows.value.map((c) => [c.word, c.meaning, c.reading]),
  ];
  const url = URL.createObjectURL(
    new Blob(["\ufeff", data.map((r) => r.map(quote).join(",")).join("\r\n")], {
      type: "text/csv;charset=utf-8",
    }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = "Haru-" + currentTrack.value.code + "-" + filter.value + ".csv";
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 30000);
}
let timer: number;
onMounted(() => {
  load();
  window.addEventListener("keydown", key);
  timer = window.setInterval(() => (clock.value = Date.now()), 15000);
});
onUnmounted(() => {
  stop();
  window.removeEventListener("keydown", key);
  clearInterval(timer);
});
</script>
<template>
  <section class="panel deckpage">
    <ImportDeck v-if="importing" @close="importing = false" @saved="imported" />
    <template v-if="!practicing">
      <div class="between flex-wrap gap-3">
        <div>
          <small>{{ currentTrack.title }}</small>
          <h2>分级词卡 · {{ cards.length }} 词</h2>
        </div>
        <div class="wrapline">
          <button
            class="soft"
            :disabled="busy || !rows.length"
            v-if="!mobile"
            @click="exportRows"
            title="导出当前筛选出的单词、释义及读音"
          >
            <Download />导出 CSV
          </button>
          <button
            class="soft"
            :disabled="busy"
            @click="
              stop();
              importing = true;
            "
          >
            <Upload />导入词表
          </button>
        </div>
      </div>
      <div class="items wrapline">
        <button
          v-for="(v, k) in groups"
          :aria-pressed="filter === k"
          @click="filter = k"
        >
          {{ k }} <b>{{ v.length }}</b>
        </button>
        <label class="find"
          ><Search /><input placeholder="搜索单词、释义或读音" v-model="query"
        /></label>
      </div>
      <div class="tools wrapline">
        <select aria-label="练习模式" v-model="mode">
          <option>翻卡</option>
          <option>听写</option>
          <option>选单词</option>
        </select>
        <button
          class="primary"
          :disabled="!rows.length || busy"
          @click="start(rows)"
        >
          <Layers />开始练习
        </button>
        <button
          class="soft"
          :disabled="!rows.length || busy"
          @click="start(mix(rows).slice(0, 10))"
        >
          <Shuffle />随机 {{ Math.min(10, rows.length) }} 词
        </button>
        <button
          class="soft"
          :disabled="!rows.length"
          @click="playing ? stop() : play(rows.map((c) => c.word))"
        >
          <Square v-if="playing" /><Volume2 v-else />{{
            playing ? "停止连播" : "连播筛选结果"
          }}
        </button>
      </div>
      <p class="muted text-sm">
        词卡独立记录熟练度。答错后约 10
        分钟可在「待复习」再练，也可随时打开「薄弱词」。
      </p>
      <div>
        <div
          v-for="(c, i) in rows.slice(0, limit)"
          :key="c.word"
          class="vrow"
          :class="{ active: playing === c.word }"
        >
          <button
            class="pronounce"
            :aria-label="'朗读 ' + c.word"
            @click="play([c.word], 1)"
          >
            <Volume2 />
          </button>
          <button class="rowbody" @click="start([c])">
            <span
              ><strong :lang="currentTrack.lang"
                ><RubyText :text="c.word" :hint="c.reading" /></strong
              ><small v-if="currentTrack.lang !== 'ja'">{{
                c.reading
              }}</small></span
            >
            <span
              >{{ c.meaning }}<small>{{ c.source }}</small></span
            >
            <small :class="{ blue: due(c) }"
              >{{
                due(c)
                  ? "待复习"
                  : ["未学", "不认识", "模糊", "认识", "熟练"][
                      c.review.rating || 0
                    ]
              }}<br v-if="c.review.due" />{{
                c.review.due && !due(c)
                  ? new Date(c.review.due).toLocaleString("zh-CN", {
                      month: "numeric",
                      day: "numeric",
                      hour: "2-digit",
                      minute: "2-digit",
                    })
                  : ""
              }}</small
            ><ChevronRight /></button
          ><button
            v-if="c.custom"
            :disabled="busy"
            class="quiet"
            :aria-label="'移除 ' + c.word"
            @click="remove(c)"
          >
            <Trash2 />
          </button>
        </div>
      </div>
      <button class="soft" v-if="limit < rows.length" @click="limit += 50">
        显示更多
      </button>
      <p class="empty" v-if="!rows.length">
        {{
          busy
            ? "正在读取…"
            : query
              ? "没有匹配的词卡"
              : filter === "我的导入"
                ? "导入 CSV 文件或粘贴自己的词表开始练习。"
                : "这一组暂时没有词卡。"
        }}
      </p>
    </template>
    <template v-else>
      <div class="between">
        <button class="quiet" :disabled="busy" @click="exit">
          <ArrowLeft />返回词卡</button
        ><small
          >{{ mode }} · {{ Math.min(pos + 1, queue.length) }} /
          {{ queue.length }}</small
        >
      </div>
      <div class="progress">
        <i :style="{ width: (pos / queue.length) * 100 + '%' }"></i>
      </div>
      <div class="study" v-if="current">
        <small>{{ currentTrack.title }} · {{ current.source }}</small>
        <h1 v-if="shown || mode === '翻卡'" :lang="currentTrack.lang">
          <RubyText :text="current.word" :hint="current.reading" />
        </h1>
        <h2 v-else>
          {{ mode === "听写" ? "听发音，写出单词" : current.meaning }}
        </h2>
        <button
          v-if="mode !== '选单词' || shown"
          class="round"
          aria-label="朗读词卡"
          @click="play([current.word], 1)"
        >
          <Volume2 />
        </button>
        <template v-if="!shown">
          <button v-if="mode === '翻卡'" class="primary" @click="shown = true">
            翻看答案
          </button>
          <div v-else-if="mode === '选单词'" class="answers">
            <button
              v-for="v in options"
              :disabled="busy"
              class="soft"
              @click="
                answer = v;
                check();
              "
            >
              <RubyText :text="v" />
            </button>
          </div>
          <form v-else @submit.prevent="check" class="wrapline">
            <input
              ref="field"
              v-model="answer"
              placeholder="输入听到的单词"
              autocomplete="off"
              spellcheck="false"
            /><button class="primary" :disabled="busy || !answer.trim()">
              检查拼写
            </button>
          </form>
          <button
            v-if="mode !== '翻卡'"
            class="quiet"
            :disabled="busy"
            @click="
              answer = '';
              rate(1);
            "
          >
            想不起来
          </button>
        </template>
        <template v-else>
          <h2>{{ current.meaning }}</h2>
          <p v-if="current.reading && currentTrack.lang !== 'ja'" class="blue">
            {{ current.reading }}
          </p>
          <div v-if="currentTrack.lang === 'ko'" class="wrapline">
            <span class="parts" v-for="x in splitWord(current.word)"
              >{{ x.char }} ·
              {{ x.parts.filter((p) => p !== "·").join(" + ") }}</span
            >
          </div>
          <button
            class="sentence"
            v-if="current.example"
            @click="play([current.example.ko], 1)"
          >
            <RubyText :text="current.example.ko" /><Volume2 /><small>{{
              current.example.zh
            }}</small>
          </button>
          <Recorder :key="current.word" :text="current.word" />
          <div v-if="mode === '翻卡'" class="wrapline">
            <button
              class="soft"
              v-for="(v, i) in ['不认识', '模糊', '认识', '熟练']"
              :disabled="busy"
              @click="rate(i + 1)"
            >
              {{ i + 1 }} {{ v }}
            </button>
          </div>
          <template v-else
            ><p role="status">
              {{
                correct
                  ? "回答正确"
                  : (answer ? "你的答案是「" + answer + "」。" : "") +
                    "已加入薄弱词"
              }}
            </p>
            <button class="primary" @click="next">下一张</button></template
          >
        </template>
        <small v-if="mode === '翻卡'"
          >空格翻面 · 数字 1–4 评分 · Esc 返回</small
        >
      </div>
      <div v-else class="study">
        <h2>本轮练习完成</h2>
        <p>共 {{ queue.length }} 个词 · {{ missed.length }} 个需要巩固</p>
        <button class="primary" v-if="missed.length" @click="start(missed)">
          再练薄弱词</button
        ><button class="soft" @click="exit">查看词卡</button>
      </div>
    </template>
  </section>
</template>
<style scoped>
.deckpage {
  display: grid;
  gap: 18px;
  grid-template-columns: minmax(0, 1fr);
  max-width: 1100px;
  margin: auto;
  overflow-wrap: anywhere;
}
.wrapline,
.find,
.vrow {
  display: flex;
  align-items: center;
  gap: 9px;
}
.wrapline {
  flex-wrap: wrap;
}
.items button,
.parts,
select {
  padding: 8px 12px;
  border-radius: 10px;
  font-size: 14px;
}
.items button[aria-pressed="true"],
.parts,
.vrow:hover,
.vrow.active {
  background: var(--tint);
  color: var(--blue);
}
.find {
  margin-left: auto;
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 7px 12px;
  max-width: 100%;
}
.find input {
  background: none;
  width: 180px;
  min-width: 0;
  border: none;
  padding: 0;
  font-size: 14px;
}
.tools {
  padding: 14px;
  border-radius: 14px;
  background: var(--hover);
}
select {
  color: var(--ink);
  background: var(--card);
  border: 1px solid var(--line);
}
.vrow {
  border-top: 1px solid var(--line);
  padding: 8px 0;
}
.rowbody {
  flex: 1;
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) auto 20px;
  text-align: left;
  gap: 9px;
  min-width: 0;
}
.pronounce {
  color: var(--blue);
  padding: 10px;
}
small {
  display: block;
  color: var(--sub);
  font-size: 13px;
}
strong {
  font-size: 18px;
}
.study {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 20px;
  padding: 36px 0;
  min-height: 410px;
}
.study > * {
  max-width: 100%;
}
.study .wrapline {
  justify-content: center;
}
.study h1 {
  font-size: clamp(30px, 4vw, 54px);
  line-height: 1.2;
}
.answers {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  width: min(430px, 100%);
}
.sentence {
  display: block;
  line-height: 1.8;
}
.sentence svg {
  display: inline;
  margin-left: 5px;
  color: var(--blue);
}
.study input {
  padding: 11px;
  border-radius: 10px;
  border: 1px solid var(--line);
  max-width: 100%;
}
@media (max-width: 700px) {
  .rowbody {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) 58px;
  }
  .rowbody svg {
    display: none;
  }
  .find {
    margin: 0;
  }
  .pronounce {
    padding: 4px;
  }
  .study {
    gap: 14px;
  }
}
</style>
