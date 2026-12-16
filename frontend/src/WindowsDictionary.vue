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
type Sense = {
  title: string;
  definition: string;
  original: string;
  example: string;
};
type Hit = Word & {
  id?: number;
  pos?: string;
  origin?: string;
  ref?: string;
  forms?: string[];
  match: string;
  senses?: (string | Sense)[];
  supplement?: string;
};
type Report = {
  available: boolean;
  source: string;
  count: number;
  entries: Hit[];
  near: string[];
  license?: string;
};
const report = shallowRef<Report>(),
  words = shallowRef<Word[]>([]);
const selected = ref<Hit>(),
  recent = ref<string[]>([]),
  context = ref("");
let generation = 0,
  timer: number,
  lookupId = 0;
const normalize = (v: string) =>
  v
    .normalize("NFKC")
    .trim()
    .toLowerCase()
    .replace(/\s+/g, " ")
    .replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 96));
const local = computed(() => {
  const k = normalize(query.value);
  if (!k) return [];
  const exact: Hit[] = [],
    near: Hit[] = [];
  for (const w of words.value) {
    const a = normalize(w.text),
      r = normalize(w.reading || ""),
      b = normalize(w.meaning);
    if (a === k || r === k || b === k) exact.push({ ...w, match: "学习库" });
    else if (
      near.length < 20 &&
      (a.includes(k) || r.includes(k) || b.includes(k))
    )
      near.push({ ...w, match: "相近词" });
  }
  return [...exact, ...near];
});
const entry = computed(
  () =>
    selected.value ||
    report.value?.entries[0] ||
    local.value.find((x) => x.match === "学习库"),
);
const candidates = computed(() =>
  (report.value?.entries || []).filter((x) => x.id !== entry.value?.id),
);
const courseLines = computed(
  () =>
    s.course?.reading.lines
      .filter(
        (l) =>
          query.value.trim() &&
          normalize(l.ko).includes(normalize(query.value)),
      )
      .slice(0, 3) || [],
);
function refresh() {
  const id = ++lookupId;
  clearTimeout(timer);
  const q = query.value.trim();
  selected.value = undefined;
  reset();
  context.value = "";
  error.value = "";
  if (body.value) body.value.scrollTop = 0;
  if (!q) {
    loading.value = false;
    return;
  }
  loading.value = true;
  timer = window.setTimeout(async () => {
    try {
      const data = await api("lexicon?q=" + encodeURIComponent(q));
      if (id === lookupId) report.value = data;
    } catch {
      if (id === lookupId) {
        report.value = undefined;
        error.value = "词典暂时不可用，以下仅为学习库内容。";
      }
    } finally {
      if (id === lookupId) loading.value = false;
    }
  }, 140);
}
watch(query, refresh, { flush: "sync" });
function remember(w: string) {
  recent.value = [w, ...recent.value.filter((x) => x !== w)].slice(0, 6);
}
function choose(w: Hit) {
  reset();
  selected.value = w;
  remember(w.text);
  if (body.value) body.value.scrollTop = 0;
}
function reset() {
  answer.value = "";
  extra.value = "";
  busy.value = false;
  generation++;
  matched.value = undefined;
}
async function open(term = "") {
  stop();
  words.value = [];
  examples.value = [];
  query.value = term.slice(0, 100);
  refresh();
  dialog.value?.showModal();
  if (term) field.value?.blur();
  else field.value?.focus();
  const id = lookupId;
  if (!term)
    api("lexicon")
      .then((v) => {
        if (id === lookupId) report.value = v;
      })
      .catch(() => {});
  try {
    words.value = await api("bank/words");
  } catch {
    error.value = "学习库加载失败。";
  }
}
defineExpose({ open });
function close() {
  clearTimeout(timer);
  lookupId++;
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
    const res = await api("explain", {
      kind: "words",
      text,
      context: context.value.trim() || undefined,
    });
    if (id === generation) answer.value = res.answer;
  } catch (e: any) {
    if (id === generation) answer.value = e.message;
  } finally {
    if (id === generation) busy.value = false;
  }
}
function card(w: Hit) {
  const text = w.supplement || w.meaning;
  const gloss =
    text.length > 248 ? text.split(/[；\n]/)[0].slice(0, 248) : text;
  return add({ ...w, meaning: gloss });
}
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
        <p v-if="loading">正在查询…</p>
        <template v-else>
          <small v-if="report && !report.available"
            >未找到可用的 lexicon.sqlite，请将词典文件放在 Haru.exe
            旁。仍可使用学习库。</small
          >
          <template v-if="!query.trim()">
            <b v-if="report?.available"
              >{{ report.source }} ·
              {{ report.count.toLocaleString() }} 条索引记录</b
            >
            <p>
              输入单词或词形，点击候选词打开对应义项。中文反查还会检索本地学习库。
            </p>
            <div class="chips">
              <button
                class="soft"
                v-for="t in recent.length
                  ? recent
                  : {
                      ko: ['학교', '먹었어요', '눈', '朋友'],
                      ja: ['食べました', 'がっこう', '橋', '友達'],
                      en: ['school', 'went', 'bank', '朋友'],
                    }[currentTrack.lang]"
                @click="query = t"
              >
                {{ t }}
              </button>
            </div>
          </template>
          <template v-else>
            <template v-if="entry">
              <div class="between">
                <small
                  >{{ entry.match }} · {{ entry.source }}
                  {{ entry.ref ? "#" + entry.ref : "" }}</small
                >
                <button
                  class="soft"
                  aria-label="单词发音"
                  @click="
                    play(
                      [
                        currentTrack.lang === 'ja' && entry.reading
                          ? entry.reading
                          : entry.text,
                      ],
                      1,
                    );
                    remember(entry.text);
                  "
                >
                  <Volume2 />
                </button>
              </div>
              <div class="chips">
                <h2><RubyText :text="entry.text" :hint="entry.reading" /></h2>
                <b>{{ entry.pos }}</b
                ><span>{{ entry.reading }}</span
                ><small>{{ entry.origin }}</small>
              </div>
              <small v-if="entry.match === '推测原形'"
                >根据词形推测，需结合原句确认。</small
              >
              <div v-if="candidates.length" class="chips other-senses">
                <small>其他词条</small>
                <button
                  class="soft alt"
                  v-for="x in candidates"
                  :key="x.id"
                  @click="choose(x)"
                >
                  {{ x.text }} · {{ x.reading || x.match }} ·
                  {{ x.meaning.slice(0, 20) }}
                </button>
              </div>
              <small v-if="entry.supplement"
                >中文维基词典 · 同词头参考　{{ entry.supplement }}</small
              >
              <ol v-if="entry.senses">
                <li v-for="(sense, i) in entry.senses" :key="i">
                  <template v-if="typeof sense === 'string'">{{
                    sense
                  }}</template>
                  <template v-else>
                    <b>{{ sense.title }}</b> {{ sense.definition }}
                    <small>{{ sense.original }}</small>
                    <button
                      class="sample"
                      v-if="sense.example"
                      @click="play([sense.example], 1)"
                    >
                      <Volume2 />{{ sense.example }}
                    </button>
                  </template>
                </li>
              </ol>
              <b v-else>{{ entry.meaning }}</b>
              <small v-if="entry.forms?.length"
                >词形　{{ entry.forms.join(" · ") }}</small
              >
              <div class="chips">
                <button class="soft" :disabled="saving" @click="card(entry)">
                  <Plus />加入分级词卡
                </button>
                <button
                  class="soft"
                  v-if="!entry.example && !matched"
                  :disabled="scanning"
                  @click="findExample(entry)"
                >
                  {{ scanning ? "查找中…" : "在句库中找例句" }}
                </button>
              </div>
              <small v-if="extra">{{ extra }}</small>
              <button
                v-if="entry.example"
                class="usage"
                @click="play([entry.example.ko], 1)"
              >
                <Volume2 /><span
                  >{{ entry.example.ko
                  }}<small>{{ entry.example.zh }}</small></span
                >
              </button>
              <button
                v-if="matched"
                class="usage"
                @click="play([matched.text], 1)"
              >
                <Volume2 /><span
                  >{{ matched.text
                  }}<small
                    >{{ matched.meaning }} · {{ matched.source }}</small
                  ></span
                >
              </button>
            </template>
            <p v-else>
              没有找到「{{ query.trim() }}」的准确匹配。请检查拼写或选择候选词。
            </p>
            <div v-if="report?.near.length" class="chips">
              <small>词典前缀</small
              ><button class="soft" v-for="t in report.near" @click="query = t">
                {{ t }}
              </button>
            </div>
            <div class="coach-box" v-if="s.settings.configured">
              <b>AI 语境分析</b>
              <textarea
                v-model="context"
                maxlength="500"
                :disabled="busy"
                placeholder="可粘贴原句，结合上下文辨析词义"
                @input="answer = ''"
              />
              <button
                v-for="l in courseLines"
                class="sample"
                @click="
                  context = l.ko;
                  answer = '';
                "
              >
                使用课文 · {{ l.ko }}
              </button>
              <div class="chips">
                <button
                  class="soft"
                  :disabled="busy"
                  @click="explain(query.trim())"
                >
                  <Sparkles />{{ busy ? "分析中…" : "AI 查原词" }}</button
                ><button
                  class="soft"
                  v-if="entry && entry.text !== query.trim()"
                  :disabled="busy"
                  @click="explain(entry.text)"
                >
                  讲解所选词
                </button>
              </div>
              <small
                >点击后发送查询词、路线和填写的原句。未缓存时计一次请求。AI
                解释可能有误。</small
              >
              <p v-if="answer" class="answer">{{ answer }}</p>
            </div>
            <small v-else>配置 AI 后，可输入原句做语境分析。</small>
            <details v-if="local.length" :open="!entry">
              <summary>学习库与导入词 · {{ local.length }} 个候选</summary>
              <button v-for="x in local" class="hit" @click="choose(x)">
                <b>{{ x.text }}</b
                ><span>{{ x.meaning }}</span>
              </button>
            </details>
          </template>
          <details class="sources">
            <summary>词典来源与许可</summary>
            <small v-if="currentTrack.lang === 'ko'"
              >국립국어원 한국어기초사전 · 2026-06-19 · CC BY-SA 2.0
              KR。提取韩中义项、词形及例句，词性标签已翻译。<br />https://krdict.korean.go.kr/
              <br />https://creativecommons.org/licenses/by-sa/2.0/kr/</small
            >
            <small v-if="currentTrack.lang === 'ja'"
              >JMdict © Electronic Dictionary Research and Development Group ·
              2026-12-15 · CC BY-SA 4.0。由 scriptin/jmdict-simplified
              转换，按写法和读音拆分，部分标签汉化。词义为英文，中文参考另取自中文维基词典。<br />https://www.edrdg.org/edrdg/licence.html<br />https://creativecommons.org/licenses/by-sa/4.0/</small
            >
            <small v-if="currentTrack.lang === 'en'"
              >ECDICT · github.com/skywind3000/ECDICT · MIT<br />{{
                report?.license
              }}</small
            >
          </details>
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

.lookup {
  width: min(665px, 94vw);
}
.body ol {
  list-style: decimal;
  padding-inline-start: 24px;
}
.body li {
  padding: 8px 4px;
  line-height: 1.75;
  border-bottom: 1px solid var(--line);
}
.body li::marker {
  color: var(--blue);
  font-weight: 600;
}
.body li b {
  margin-right: 8px;
}
.body .sample {
  color: var(--blue);
  text-align: left;
  justify-content: flex-start;
  gap: 6px;
  margin-top: 5px;
}
.sample svg {
  flex: none;
  width: 16px;
}
.body .alt {
  font-size: 13px;
  text-align: left;
}
.body summary {
  color: var(--sub);
  font-size: 13px;
  cursor: pointer;
}
.body .sources small {
  white-space: pre-wrap;
  line-height: 1.6;
  margin-top: 8px;
}
.coach-box {
  display: grid;
  gap: 9px;
  padding: 14px;
  border: 1px solid var(--line);
  border-radius: 14px;
}
.coach-box textarea {
  resize: vertical;
  width: 100%;
  padding: 8px;
  background: var(--hover);
  border-radius: 8px;
}
.hit {
  width: 100%;
}
.other-senses { max-height: 116px; overflow:auto; padding:3px; }
</style>
