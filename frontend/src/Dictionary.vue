<script setup lang="ts">
import { ref, computed, shallowRef, watch, onUnmounted } from "vue";
import { Search, X, Volume2, Plus, Sparkles } from "lucide-vue-next";
import { api, useStudy } from "./store";
import { currentTrack } from "./tracks";
import { play, stop } from "./player";
import RubyText from "./RubyText.vue";
type Word = {
  text: string;
  meaning: string;
  reading?: string;
  source: string;
  example?: { ko: string; zh: string };
};
const emit = defineEmits<{ added: [] }>();
const dialog = ref<HTMLDialogElement>(),
  field = ref<HTMLInputElement>(),
  s = useStudy();
const body = ref<HTMLElement>();
const query = ref(""),
  loading = ref(false),
  error = ref(""),
  answer = ref(""),
  busy = ref(false),
  saving = ref(false),
  extra = ref("");
const words = shallowRef<Word[]>([]),
  selected = ref<Word>(),
  recent = ref<string[]>([]);
let generation = 0;
const normalize = (v: string) =>
  v
    .normalize("NFKC")
    .trim()
    .toLowerCase()
    .replace(/\s+/g, " ")
    .replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 96));
const results = computed(() => {
  const key = normalize(query.value);
  if (!key) return [];
  const groups: Word[][] = Array.from({ length: 5 }, () => []);
  for (const x of words.value) {
    const a = normalize(x.text),
      b = normalize(x.meaning),
      r = normalize(x.reading || "");
    const rank =
      a === key
        ? 0
        : r === key || b === key
          ? 1
          : a.startsWith(key) || r.startsWith(key)
            ? 2
            : a.includes(key) || b.includes(key) || r.includes(key)
              ? 3
              : key.startsWith(a) && a.length > 1
                ? 4
                : -1;
    if (rank >= 0) groups[rank].push(x);
  }
  return groups.flat();
});
const entry = computed(() => selected.value || results.value[0]);
const examples = shallowRef<Word[]>([]);
const scanning = ref(false);
const matched = ref<Word>();
async function findExample(x: Word) {
  const id = generation;
  scanning.value = true;
  try {
    if (!examples.value.length) examples.value = await api("bank/sentences");
    if (id !== generation) return;
    const word = normalize(x.text);
    matched.value = examples.value.find((row) => {
      const text = normalize(row.text);
      if (currentTrack.value.lang !== "en") return text.includes(word);
      return (" " + text.replace(/[^a-z0-9' -]+/g, " ") + " ").includes(
        " " + word + " ",
      );
    });
    if (!matched.value) extra.value = "本地句库暂无匹配例句";
  } catch {
    if (id === generation) extra.value = "例句暂时无法加载";
  } finally {
    scanning.value = false;
  }
}
function remember(word: string) {
  if (word)
    recent.value = [word, ...recent.value.filter((w) => w !== word)].slice(
      0,
      6,
    );
}
function reset() {
  matched.value = undefined;
  answer.value = "";
  extra.value = "";
  busy.value = false;
  generation++;
}
watch(
  query,
  () => {
    if (body.value) body.value.scrollTop = 0;
    selected.value = undefined;
    reset();
  },
  { flush: "sync" },
);
function choose(x: Word) {
  reset();
  selected.value = x;
  remember(x.text);
}
async function open(term = "") {
  stop();
  reset();
  error.value = "";
  examples.value = [];
  selected.value = undefined;
  query.value = term.slice(0, 100);
  dialog.value?.showModal();
  if (body.value) body.value.scrollTop = 0;
  if (!term) field.value?.focus();
  else field.value?.blur();
  loading.value = true;
  try {
    words.value = await api("bank/words");
  } catch {
    error.value = "词库加载失败，请稍后重试。";
  } finally {
    loading.value = false;
  }
}
defineExpose({ open });
function close() {
  reset();
  stop();
}
onUnmounted(close);
async function explain(text: string) {
  if (!text || busy.value) return;
  const id = ++generation;
  busy.value = true;
  answer.value = "";
  remember(text);
  try {
    const res = await api("explain", { kind: "words", text });
    if (id === generation) answer.value = res.answer;
  } catch (e: any) {
    if (id === generation) answer.value = e.message;
  } finally {
    if (id === generation) busy.value = false;
  }
}
async function add(x: Word) {
  const id = generation;
  saving.value = true;
  try {
    const text = [x.text, x.meaning, x.reading || ""]
      .map((t) => t.replace(/[\r\n\t]/g, " "))
      .join("\t");
    const data = await api("cards/import", { text, save: false });
    if (data.skipped) {
      if (id === generation) extra.value = "分级词卡中已有这个词";
      return;
    }
    if (data.errors.length) throw Error(data.errors[0]);
    await api("cards/import", { text, save: true });
    emit("added");
    if (id === generation) extra.value = "已加入分级词卡 · 我的导入";
  } catch (e: any) {
    if (id === generation) extra.value = e.message;
  } finally {
    saving.value = false;
  }
}
</script>
<template>
  <dialog
    ref="dialog"
    class="lookup"
    aria-label="查词"
    @close="close"
    @click.self="dialog?.close()"
  >
    <div class="inside">
      <div class="between">
        <h2>查词 · {{ currentTrack.language }}</h2>
        <button aria-label="关闭查词" @click="dialog?.close()"><X /></button>
      </div>
      <label
        ><Search /><input
          ref="field"
          type="search"
          v-model="query"
          maxlength="100"
          placeholder="输入原文、中文释义或读音"
          @keydown.enter="field?.blur()"
      /></label>
      <div class="body" ref="body">
        <p v-if="error">{{ error }}</p>
        <p v-else-if="loading">正在读取本地词库…</p>
        <template v-else-if="!query.trim()">
          <p>可查本地词库、当前路线的课程和导入词。切换语言后可查其他语种。</p>
          <div class="chips">
            <button
              class="soft"
              v-for="t in recent.length
                ? recent
                : {
                    ko: ['학교', '朋友', '시간'],
                    ja: ['学校', 'がっこう', '友達'],
                    en: ['school', '朋友', 'time'],
                  }[currentTrack.lang]"
              @click="query = t"
            >
              {{ t }}
            </button>
          </div>
        </template>
        <template v-else>
          <template v-if="entry">
            <small
              v-if="
                !selected &&
                ![entry.text, entry.meaning, entry.reading || '']
                  .map(normalize)
                  .includes(normalize(query))
              "
              >相近结果</small
            >
            <div class="between">
              <h2><RubyText :text="entry.text" :hint="entry.reading" /></h2>
              <button
                class="soft"
                aria-label="单词发音"
                @click="
                  play([entry.text], 1);
                  remember(entry.text);
                "
              >
                <Volume2 />
              </button>
            </div>
            <p v-if="entry.reading">{{ entry.reading }}</p>
            <b>{{ entry.meaning }}</b><small>{{ entry.source }}</small>
            <button
              v-if="entry.example"
              class="usage"
              @click="play([entry.example.ko], 1)"
            >
              <Volume2 /><span
                ><RubyText :text="entry.example.ko" /><small>{{
                  entry.example.zh
                }}</small></span
              >
            </button>
            <button
              v-else-if="matched"
              class="usage"
              @click="play([matched.text], 1)"
            >
              <Volume2 /><span
                ><RubyText :text="matched.text" /><small>{{
                  matched.meaning
                }}</small></span
              >
            </button>
            <button
              v-else
              class="soft"
              :disabled="scanning"
              @click="findExample(entry)"
            >
              {{ scanning ? "正在查找…" : "在句库中找例句" }}
            </button>
            <button class="soft" :disabled="saving" @click="add(entry)">
              <Plus />加入分级词卡
            </button>
            <p v-if="extra">{{ extra }}</p>
          </template>
          <p v-else>
            本地未收录「{{ query.trim() }}」。可尝试原形、近义词或其他拼写。
          </p>
          <div v-if="s.settings.configured" class="chips">
            <button
              class="soft"
              :disabled="busy"
              @click="explain(query.trim())"
            >
              <Sparkles />{{ busy ? "查询中…" : "AI 查原词" }}
            </button>
            <button
              v-if="entry && normalize(entry.text) !== normalize(query)"
              class="soft"
              :disabled="busy"
              @click="explain(entry.text)"
            >
              讲解所选词
            </button>
            <small>点击后发送查询词和路线，未缓存时计一次 AI 请求。</small>
          </div>
          <p v-else-if="!entry">配置 AI 服务后可以继续查词。</p>
          <p v-if="answer" class="answer">{{ answer }}</p>
          <template v-if="results.length > 1"
            ><small
              >相关词条 · {{ results.length }} 条{{
                results.length > 30 ? "，显示前 30 条" : ""
              }}</small
            >
            <button
              class="hit"
              v-for="x in results.slice(0, 30)"
              :class="{ chosen: x.text === entry?.text }"
              @click="
                choose(x);
                ($event.currentTarget as HTMLElement).parentElement!.scrollTop =
                  0;
              "
            >
              <b>{{ x.text }}</b><span>{{ x.meaning }}</span>
            </button>
          </template>
        </template>
      </div>
    </div>
  </dialog>
</template>
<style scoped>
.lookup {
  width: min(520px, 94vw);
  margin: auto;
  border: 0;
  border-radius: 22px;
  background: var(--card);
  color: var(--ink);
  box-shadow: 0 24px 80px #10284138;
  overflow: hidden;
  text-align: left;
  padding: 0;
}
.lookup::backdrop {
  background: #0a213963;
}
.inside,
.body {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.inside {
  padding: 20px;
  max-height: 83vh;
  max-height: 83dvh;
}
.body {
  overflow: auto;
  overscroll-behavior: contain;
  overflow-wrap: anywhere;
  padding-bottom: 4px;
  align-items: stretch;
}
.body > * {
  flex-shrink: 0;
}
.lookup h2 {
  font-size: 19px;
  font-weight: 700;
}
.body h2 {
  font-size: 25px;
  line-height: 1.65;
}
label,
.usage,
.chips,
.hit {
  display: flex;
  align-items: center;
  gap: 10px;
}
label,
.usage,
.answer {
  background: var(--tint);
  padding: 11px;
  border-radius: 13px;
}
label input {
  width: 100%;
  min-width: 0;
  outline: none;
  background: transparent;
  color: var(--ink);
  border: none;
  padding: 0;
  font-size: 16px;
}
.chips {
  flex-wrap: wrap;
}
.usage,
.hit {
  text-align: left;
  justify-content: start;
}
.hit {
  padding: 9px;
  border-top: 1px solid var(--line);
}
.hit b {
  width: 38%;
  flex-shrink: 0;
}
.chosen {
  color: var(--blue);
  background: var(--hover);
}
small {
  display: block;
  color: var(--sub);
}
.answer {
  white-space: pre-wrap;
  line-height: 1.8;
}
</style>
