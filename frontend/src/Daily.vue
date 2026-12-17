<script setup lang="ts">
import { nextTick, ref, computed, onMounted, onUnmounted, watch } from "vue";
import {
  SlidersHorizontal,
  Volume2,
  Play,
  Square,
  Check,
  ChevronRight,
  X,
  Headphones,
} from "lucide-vue-next";
import { api, useStudy } from "./store";
import { play, stop, playing, warn } from "./player";
import { currentTrack } from "./tracks";
import { schedule, when, type Review } from "./memory";
import { openGuide } from "./hangul";
import RubyText from "./RubyText.vue";
import Breakdown from "./Breakdown.vue";
import StudyHub from "./StudyHub.vue";
import StudyCard from "./StudyCard.vue";
import {
  ArrowLeft,
  Languages,
  BookOpenText,
  MessageSquareText,
} from "lucide-vue-next";
import Recorder from "./Recorder.vue";
const p = defineProps<{
  compact?: boolean;
  home?: boolean;
  revision?: number;
  startReview?: boolean;
  section?: number;
  history?: boolean;
}>();
const emit = defineEmits<{
  open: [number];
  review: [number];
  search: [string];
  track: [];
  archive: [];
}>();
const kinds = ["words", "grammar", "sentences"] as const;
type Kind = (typeof kinds)[number];
type Item = {
  uid: string;
  generated?: boolean;
  text: string;
  reading?: string;
  meaning: string;
  rule?: string;
  source: string;
  example?: { ko: string; zh: string };
  done?: boolean;
  repeat?: boolean;
  review?: Review;
};
type Coach = {
  targets: Record<Kind, number>;
  weekly?: { day: string; text: string };
  source: "manual" | "local" | "ai";
  focus: Kind;
  action: string;
  reason: string;
  status: string;
  minutes: number;
  energy: string;
  estimated: number;
  reviews: number;
  queue: Record<Kind, Record<string, string>>;
  stats: {
    days: number;
    completion: number | null;
    due: Record<Kind, number>;
    tests: Record<string, number>;
    mastered: Record<Kind, number | null>;
  };
};
type Plan = Record<Kind, Item[]> & {
  coach?: Coach;
  reviewed?: Partial<Record<Kind, Item[]>>;
  day: string;
  targets: Record<Kind, number>;
};
const due = ref<Record<Kind, Item[]>>({
  words: [],
  grammar: [],
  sentences: [],
});
const reviewing = ref(!!p.startReview),
  reveal = ref(false);
let revision = 0;
async function updateDue() {
  if (p.history) return;
  const id = ++revision;
  const data = await api("daily/due");
  if (alive && id === revision) due.value = data;
}
const s = useStudy();
const names = ["单词", "语法", "句子"],
  ratings = ["不认识", "模糊", "认识", "熟练"];

const index = computed(() => (p.section || 2) - 2);
const kind = computed(() => kinds[index.value]);
const screen = ref(p.startReview ? "review" : "hub");
const inSection = computed(() => !!p.section);
const progress = ref<{
  total: number;
  learned: number;
  alternatives: string[];
}>();
const freeIndex = ref(0);
const free = computed(() => ["listen", "read"].includes(screen.value));
const isCard = computed(
  () =>
    inSection.value &&
    ["learn", "review", "listen", "read"].includes(screen.value),
);
const countAtStart = ref(0);
function choose(i: number, review = false) {
  if (review) emit("review", i + 2);
  else emit("open", i + 2);
}
async function stats() {
  if (!inSection.value) return;
  try {
    progress.value = await api("daily/progress/" + kind.value);
  } catch {
    progress.value = undefined;
  }
}
async function navigate(action: string) {
  if (saving.value) return;
  stop();
  if (action === "adjust") return adjust();
  if (action === "track") return emit("track");
  if (action === "back") return emit("open", 0);
  if (action === "history") return emit("open", 7);
  if (action === "cards") return emit("open", 10);
  if (action === "dictionary") return emit("search", "");
  if (action === "archive") return emit("archive");
  selected.value = date.value = query.value = "";
  weak.value = assignedOnly.value = dictating.value = reveal.value = false;
  picked.value = [];
  reviewing.value = action === "review";
  freeIndex.value = 0;
  countAtStart.value = due.value[kind.value].length;
  lastChoices = { uid: "", values: [] };
  screen.value = action;
  if (action === "hub") void stats();
  await nextTick();
  window.scrollTo(0, 0);
}
async function focusItem(x: Item, listen = false) {
  stop();
  selected.value = x.uid;
  if (listen) play([sound(x)], 1);
  await nextTick();
  document
    .querySelector(".dailyset .studybox")
    ?.scrollIntoView({ block: "nearest" });
}
const plan = ref<Plan>(),
  pastDays = ref<Plan[]>([]),
  date = ref(""),
  saving = ref(false),
  error = ref(""),
  loading = ref(true);
const advice = computed(() => plan.value?.coach);
const testSummary = computed(() => {
  const labels: Record<string, string> = {
    listening: "听力",
    dictation: "听写",
    sentence: "句子拼写",
    reading: "阅读",
    grammar: "语法测验",
  };
  return Object.entries(advice.value?.stats?.tests || {})
    .map(([k, n]) => labels[k] + " " + n + "%")
    .join(" · ");
});
const editing = ref(false),
  minutes = ref(30),
  energy = ref("正常");
const nameOf = (k: Kind) => names[kinds.indexOf(k)];
const assignedOnly = ref(!!p.startReview);
const assigned = (k: Kind) =>
  due.value[k].filter(
    (x) =>
      x.review &&
      (x.review.rating === 1 ||
        advice.value?.queue?.[k]?.[x.uid] === x.review.due),
  );
const reviewList = computed(() =>
  assignedOnly.value ? assigned(kind.value) : due.value[kind.value],
);
const priority = computed(() => {
  const c = advice.value,
    list = plan.value;
  if (!c?.focus || !list) return;
  const order = [c.focus, ...kinds.filter((k) => k !== c.focus)];
  const review = order.find((k) => assigned(k).length > 0);
  if (review)
    return {
      k: review,
      review: true,
      label: "复习" + nameOf(review) + " · " + assigned(review).length + " 条",
    };
  const k = order.find((k) => list[k].some((x) => !x.done));
  if (k) return { k, review: false, label: "继续学" + nameOf(k) };
});
function startNext() {
  const step = priority.value;
  if (!step) return;
  const n = kinds.indexOf(step.k) + 2;
  if (p.home) return choose(n - 2, step.review);
  if (step.review) emit("review", n);
  else emit("open", n);
}
function editTime() {
  minutes.value = advice.value?.minutes || s.settings.minutes;
  energy.value = advice.value?.energy || "正常";
  editing.value = !editing.value;
}
async function rebuild() {
  if (saving.value) return;
  saving.value = true;
  try {
    plan.value = await api("daily/plan", {
      minutes: minutes.value,
      energy: energy.value,
    });
    editing.value = false;
    await updateDue();
    warn("今日安排已更新，已完成内容保留");
  } catch (e: any) {
    warn(e.message);
  } finally {
    saving.value = false;
  }
}
const query = ref(""),
  weak = ref(false),
  hidden = ref(false),
  picked = ref<string[]>([]),
  selected = ref<string>("");
const targets = ref({ words: 20, grammar: 2, sentences: 5 }),
  modal = ref<HTMLDialogElement>();
const active = computed(
  () => pastDays.value.find((h) => h.day === date.value) || plan.value,
);
const done = (a: Item[]) => a.filter((x) => x.done).length;
const bank = ref<Item[]>([]),
  bankLoading = ref(false),
  sheet = ref(0);
const browsing = computed(
  () => date.value === "bank" || date.value === "generated",
);
watch(date, async (d) => {
  if (!browsing.value || bank.value.length || bankLoading.value) return;
  bankLoading.value = true;
  try {
    bank.value = await api("bank/" + kind.value);
  } catch (e: any) {
    warn(e.message);
    date.value = "";
  } finally {
    bankLoading.value = false;
  }
});
const matches = computed(() =>
  (browsing.value
    ? bank.value
    : reviewing.value
      ? reviewList.value
      : active.value?.[kind.value] || []
  ).filter(
    (x) =>
      (date.value !== "generated" || x.generated) &&
      (browsing.value || !weak.value || (x.review?.rating || 5) < 3) &&
      [x.text, x.meaning, x.reading || "", x.source]
        .join(" ")
        .toLowerCase()
        .includes(query.value.trim().toLowerCase()),
  ),
);
const rows = computed(() =>
  browsing.value
    ? matches.value.slice(sheet.value * 25, (sheet.value + 1) * 25)
    : matches.value,
);
watch([date, query], () => {
  sheet.value = 0;
  weak.value = false;
});
const current = computed(
  () =>
    (free.value ? rows.value[freeIndex.value] : undefined) ||
    rows.value.find((x) => x.uid === selected.value) ||
    (!date.value && rows.value.find((x) => !x.done)) ||
    rows.value[0],
);
const cardTotal = computed(() =>
  reviewing.value
    ? Math.max(countAtStart.value, rows.value.length)
    : rows.value.length,
);
const cardPosition = computed(() =>
  free.value
    ? freeIndex.value + 1
    : reviewing.value
      ? cardTotal.value - rows.value.length + 1
      : done(rows.value) + 1,
);
const finished = computed(
  () =>
    !current.value ||
    (!free.value && !reviewing.value && rows.value.every((x) => x.done)),
);
function nextFree() {
  if (freeIndex.value + 1 >= rows.value.length) void navigate("hub");
  else {
    freeIndex.value++;
    window.scrollTo(0, 0);
  }
}
function shuffle<T>(items: T[]) {
  for (let i = items.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [items[i], items[j]] = [items[j], items[i]];
  }
  return items;
}
let lastChoices: { uid: string; values: string[] } = { uid: "", values: [] };
const options = computed(() => {
  const item = current.value;
  if (!item || !isCard.value) return [];
  if (lastChoices.uid === item.uid && lastChoices.values.length)
    return lastChoices.values;
  const candidates = new Set<string>();
  for (const x of [...rows.value, ...(plan.value?.[kind.value] || [])]) {
    if (x.text !== item.text && x.meaning && x.meaning !== item.meaning)
      candidates.add(x.meaning);
  }
  if (candidates.size < 3) {
    for (const v of progress.value?.alternatives || [])
      if (v !== item.meaning) candidates.add(v);
  }
  if (candidates.size < 3) return [];
  lastChoices = {
    uid: item.uid,
    values: shuffle([item.meaning, ...shuffle([...candidates]).slice(0, 3)]),
  };
  return lastChoices.values;
});
const thinking = ref(false),
  note = ref(""),
  noteId = ref("");
async function explain() {
  const item = current.value;
  if (!item || thinking.value) return;
  if (noteId.value === item.uid && note.value) {
    note.value = "";
    return;
  }
  thinking.value = true;
  try {
    const data = await api("explain", { kind: kind.value, text: item.text });
    note.value = data.answer;
    noteId.value = item.uid;
  } catch (e: any) {
    warn(e.message);
  } finally {
    thinking.value = false;
  }
}
const sound = (x: Item) =>
  kind.value === "grammar" && x.example ? x.example.ko : x.text;
const group = computed(() =>
  picked.value.length
    ? rows.value.filter((x) => picked.value.includes(x.uid))
    : rows.value,
);
watch(
  () => current.value?.uid,
  () => {
    reveal.value = false;
  },
);
watch(hidden, () => {
  reveal.value = false;
});
function switchMode() {
  assignedOnly.value = false;
  reviewing.value = !reviewing.value;
  date.value = query.value = "";
  weak.value = reveal.value = false;
}
watch([date, query, weak, reviewing, sheet], () => {
  stop();
  picked.value = [];
  selected.value = "";
});
let alive = true,
  timer: number;
let loadId = 0;
watch(
  () => p.revision,
  () => {
    if (!saving.value) void load();
  },
);
async function load() {
  const id = ++loadId;
  try {
    const result: Plan = await api("daily", {});
    if (!alive || id !== loadId) return;
    plan.value = result;
    await updateDue();
    if (p.startReview && !countAtStart.value)
      countAtStart.value = reviewList.value.length;
    if (inSection.value) await stats();
    if (!p.compact && !p.home)
      pastDays.value = (await api("daily/history")).filter(
        (d: Plan) => d.day !== result.day,
      );
    error.value = "";
  } catch (e: any) {
    error.value = e.message;
  } finally {
    loading.value = false;
  }
}
function adjust() {
  if (!plan.value) return;
  targets.value = {
    words: s.settings.words,
    grammar: s.settings.grammar,
    sentences: s.settings.sentences,
  };
  modal.value?.showModal();
}
async function save() {
  if (saving.value) return;
  saving.value = true;
  try {
    const data: Plan = await api("daily/targets", targets.value, "PUT");
    plan.value = data;
    Object.assign(s.settings, data.targets);
    modal.value?.close();
    reviewing.value = false;
    date.value = "";
    selected.value = "";
    picked.value = [];
    stop();
    warn("今日清单已调整，已学内容已保留");
  } catch (e: any) {
    error.value = e.message;
    modal.value?.close();
  } finally {
    saving.value = false;
  }
}
const dictating = ref(false),
  typed = ref(""),
  checked = ref<number>(0);
const blind = computed(
  () =>
    dictating.value &&
    reviewing.value &&
    kind.value === "words" &&
    current.value,
);
watch([() => current.value?.uid, reviewing], () => {
  typed.value = "";
  checked.value = 0;
  if (!reviewing.value || !current.value) dictating.value = false;
});
async function startDictation() {
  date.value = "";
  query.value = "";
  weak.value = false;
  assignedOnly.value = false;
  dictating.value = true;
  await nextTick();
  if (current.value) play([current.value.text], 1);
}
function checkSpelling() {
  if (!current.value) return;
  const norm = (v: string) =>
    v
      .normalize("NFKC")
      .replace(/’/g, "'")
      .trim()
      .toLowerCase()
      .replace(/\s+/g, " ");
  checked.value = norm(typed.value) === norm(current.value.text) ? 3 : 1;
}
async function rate(n: number) {
  const c = current.value;
  if (!c || !plan.value || saving.value || date.value) return;
  const next =
    rows.value.slice(rows.value.indexOf(c) + 1).find((x) => !x.done) ||
    rows.value.find((x) => !x.done && x !== c);
  saving.value = true;
  try {
    const item = await api("daily/rate", {
      day: plan.value.day,
      kind: kind.value,
      uid: c.uid,
      rating: n,
      due_only: reviewing.value,
    });
    stop();
    ++revision;
    const k = kind.value;
    const same = plan.value[k].find((x) => x.uid === c.uid);
    if (same) Object.assign(same, item);
    due.value[k] = due.value[k].filter((x) => x.uid !== c.uid);
    picked.value = picked.value.filter((uid) => uid !== c.uid);
    reveal.value = false;
    if (isCard.value) {
      selected.value = next?.uid || "";
      window.scrollTo(0, 0);
    } else if (next) await focusItem(next);

    warn("下次复习 · " + when(item.review.interval) + "后");
  } catch (e: any) {
    warn(e.message);
    await updateDue().catch(() => {});
  } finally {
    saving.value = false;
  }
}
function dayCheck() {
  if (document.hidden || !plan.value || saving.value || modal.value?.open)
    return;
  const d = new Date(Date.now() + 8 * 3600000).toISOString().slice(0, 10);
  if (d !== plan.value.day) {
    if (!document.querySelector("dialog[open]") && !playing.value)
      location.reload();
  } else updateDue().catch(() => {});
}
onMounted(() => {
  load();
  timer = window.setInterval(dayCheck, 60000);
  document.addEventListener("visibilitychange", dayCheck);
});
onUnmounted(() => {
  alive = false;
  clearInterval(timer);
  document.removeEventListener("visibilitychange", dayCheck);
  if (!p.compact) stop();
});
</script>
<template>
  <section
    class="dailyset"
    :class="{
      panel: !inSection || screen === 'list',
      mini: compact,
      dashboard: home,
    }"
  >
    <div class="between" v-if="!inSection || screen === 'list'">
      <button v-if="inSection" class="quiet" @click="navigate('hub')">
        <ArrowLeft />返回{{ names[index] }}计划
      </button>
      <h2>
        {{
          history
            ? "每日清单记录"
            : compact || home
              ? "今日清单"
              : names[(section || 2) - 2] +
                " · " +
                (browsing
                  ? date === "bank"
                    ? "全部题库"
                    : "AI 课程库"
                  : active?.day || "")
        }}
      </h2>
      <button v-if="!history" class="quiet" :disabled="!plan" @click="adjust">
        <SlidersHorizontal />调整数量
      </button>
    </div>
    <p v-if="error" role="alert">
      {{ error }} <button class="quiet" @click="load">重新加载</button>
    </p>
    <p v-else-if="loading && !plan" class="muted">正在准备清单…</p>
    <template v-if="plan">
      <Teleport defer to="#daily-coach" :disabled="!home">
        <div
          class="coach"
          v-if="(compact || home) && advice && s.settings.planning !== 'fixed'"
        >
          <div class="between">
            <b>{{
              advice.source === "ai"
                ? "AI 今日计划"
                : advice.source === "manual"
                  ? "今天按手动数量学习"
                  : "本地学习计划"
            }}</b>
            <button class="quiet" :disabled="saving" @click="editTime">
              {{ editing ? "取消" : "今天的状态" }}
            </button>
          </div>
          <form class="checkin" v-if="editing" @submit.prevent="rebuild">
            <label
              >今天可用时间（分钟）<input
                aria-label="今天可用时间"
                v-model.number="minutes"
                type="number"
                min="5"
                max="180"
                required
            /></label>
            <label
              >学习节奏<select v-model="energy">
                <option>轻松</option>
                <option>正常</option>
                <option>专注</option>
              </select></label
            >
            <small
              >只调整今天，已学内容保留。{{
                s.settings.planning === "ai" && s.settings.configured
                  ? "将请求 AI 一次。"
                  : "使用本地规划。"
              }}</small
            >
            <button class="primary" :disabled="saving">
              {{ saving ? "正在重排…" : "重新安排今天" }}
            </button>
          </form>
          <template v-else-if="advice.focus">
            <p class="coach-meta">
              <template v-if="home"
                >建议先学 {{ advice.targets.words }} 词 ·
                {{ advice.targets.grammar }} 项语法 ·
                {{ advice.targets.sentences }} 句<br /></template
              >预计 {{ advice.estimated }} 分钟 · 重点{{ nameOf(advice.focus)
              }}<span v-if="advice.reviews">
                · 复习 {{ advice.reviews }} 条</span
              >
            </p>
            <p>{{ advice.action }}</p>
            <details v-if="advice.weekly">
              <summary>AI 周诊断 · 未来七天怎么练</summary>
              <p>{{ advice.weekly.text }}</p>
            </details>
            <details>
              <summary>为什么这样安排</summary>
              <p>{{ advice.reason }}</p>
              <p>
                今天可用 {{ advice.minutes }} 分钟 · {{ advice.energy }}节奏
              </p>
              <p v-if="testSummary">{{ testSummary }}</p>
              <p v-if="advice.stats.days">
                近 7 天有 {{ advice.stats.days }} 天清单 · 完成
                {{ advice.stats.completion }}%
              </p>
              <p v-else>暂无前 7 天清单，先按目标试学。</p>
              <span v-for="(k, i) in kinds"
                ><small v-if="advice.stats.mastered[k] != null"
                  >{{ names[i] }}掌握 {{ advice.stats.mastered[k] }}%　</small
                ></span
              >
              <p v-if="advice.status">
                {{ advice.status }}，已用本地规则安排。
              </p>
            </details>
            <button v-if="priority" class="primary" @click="startNext">
              {{ priority.label }}<ChevronRight />
            </button>
            <strong v-else>今日计划已完成</strong>
          </template>
        </div>
      </Teleport>
      <div v-if="compact || home" class="tiles">
        <button
          v-for="(k, i) in kinds"
          :aria-label="'今日' + names[i]"
          :disabled="saving || bankLoading"
          @click="choose(i)"
        >
          <span class="tile-title"
            ><component
              v-if="home"
              :is="[Languages, BookOpenText, MessageSquareText][i]" />{{
              names[i]
            }}<ChevronRight v-if="home"
          /></span>
          <b class="due" v-if="due[k].length">待复习 {{ due[k].length }}</b>
          <strong
            >{{ done(plan[k]) }}<small> / {{ plan[k].length }}</small></strong
          >
          <div class="progress">
            <i
              :style="{
                width:
                  (100 * done(plan[k])) / Math.max(plan[k].length, 1) + '%',
              }"
            />
          </div>
        </button>
      </div>
      <template v-if="history">
        <div class="past" v-for="d in [plan, ...pastDays]">
          <b>{{ d.day }}</b><span v-for="(k, i) in kinds"
            >{{ names[i] }} {{ done(d[k]) }} / {{ d[k].length }}</span
          >
          <small v-if="d.reviewed"
            >额外复习
            {{
              kinds.reduce((sum, k) => sum + (d.reviewed?.[k]?.length || 0), 0)
            }}
            条</small
          >
        </div>
      </template>
      <StudyHub
        v-else-if="inSection && screen === 'hub'"
        :index="index"
        :progress="progress"
        :total="plan[kind].length"
        :target="plan.targets[kind]"
        :finished="done(plan[kind])"
        :due="due[kind].length"
        :busy="saving"
        @run="navigate"
      />
      <template v-else-if="isCard">
        <div v-if="finished" class="panel finished">
          <Check />
          <h2>{{ reviewing ? "本轮复习完成" : "今日学习完成" }}</h2>
          <button class="primary" @click="navigate('hub')">
            返回{{ names[index] }}计划
          </button>
        </div>
        <StudyCard
          v-else-if="current"
          :key="current.uid"
          :mode="screen"
          :item="current"
          :options="options"
          :index="index"
          :count="cardTotal"
          :position="cardPosition"
          :busy="saving"
          :note="noteId === current.uid ? note : ''"
          :thinking="thinking"
          @next="nextFree"
          @rate="rate"
          @back="navigate('hub')"
          @search="emit('search', current.text)"
          @explain="explain"
        />
      </template>
      <template v-else-if="active && !compact && !home">
        <small
          v-if="!date && !reviewing && plan[kind].length < plan.targets[kind]"
          >本级剩余 {{ plan[kind].length }} 条，目标
          {{ plan.targets[kind] }} 条。不会混入其他等级，可继续到期复习。</small
        >
        <div class="tools">
          <button
            :disabled="saving"
            :class="reviewing ? 'primary' : 'soft'"
            :aria-pressed="reviewing"
            @click="switchMode"
          >
            {{ reviewing ? "返回今日清单" : "到期复习 · " + due[kind].length }}
          </button>
          <button
            v-if="kind === 'words' && due.words.length && !blind"
            class="soft"
            :disabled="saving"
            @click="
              reviewing = true;
              startDictation();
            "
          >
            到期词听写
          </button>
          <button
            v-if="blind"
            class="soft"
            :disabled="saving"
            @click="
              dictating = false;
              checked = 0;
              typed = '';
              stop();
            "
          >
            退出听写
          </button>
          <select v-if="!reviewing" v-model="date" aria-label="学习日期">
            <option value="">今天</option>
            <option value="bank">全部题库</option>
            <option value="generated">AI 课程库</option>
            <option v-for="d in pastDays" :value="d.day">{{ d.day }}</option>
          </select>
          <input
            v-if="!blind"
            type="search"
            placeholder="搜索原文或释义"
            v-model="query"
          />
          <label v-if="!browsing && !blind"
            ><input type="checkbox" v-model="weak" /> 薄弱项</label
          >
          <label><input type="checkbox" v-model="hidden" /> 隐藏释义</label>
          <span v-if="reviewing" class="muted"
            >剩余 {{ reviewList.length }} 条 · 最早到期优先</span
          >
          <template v-else-if="browsing">
            <span class="muted">{{
              bankLoading
                ? "读取中…"
                : matches.length + " 条 · 第 " + (sheet + 1) + " 页"
            }}</span>
            <button class="soft" :disabled="sheet === 0" @click="sheet--">
              上一页
            </button>
            <button
              class="soft"
              :disabled="(sheet + 1) * 25 >= matches.length"
              @click="sheet++"
            >
              下一页
            </button>
          </template>
          <span v-else class="muted"
            >已学 {{ done(active[kind]) }} / {{ active[kind].length }}</span
          >
        </div>
        <div v-if="blind && current" class="studybox">
          <h2>到期词听写 · 剩余 {{ rows.length }} 个</h2>
          <button class="soft" @click="play([current.text], 1)">
            <Volume2 />听发音
          </button>
          <input
            v-model="typed"
            aria-label="听写答案"
            placeholder="写下听到的单词"
            autocomplete="off"
            spellcheck="false"
            :disabled="!!checked"
            @keydown.enter.prevent="!checked && typed.trim() && checkSpelling()"
          />
          <button
            v-if="!checked"
            class="primary"
            :disabled="!typed.trim()"
            @click="checkSpelling"
          >
            核对拼写
          </button>
          <template v-else>
            <p>
              {{ checked === 3 ? "拼写正确" : "再巩固一下" }} ·
              <RubyText :text="current.text" :hint="current.reading" /> ·
              {{ current.meaning }}
            </p>
            <button class="primary" :disabled="saving" @click="rate(checked)">
              记录为「{{ ratings[checked - 1] }}」 ·
              {{ when(schedule(current.review, checked).interval) }}后复习
            </button>
            <small
              >按原词拼写核对。若听到同音词或读音有误，退出听写即可改用自评。</small
            >
          </template>
        </div>
        <template v-else>
          <div class="between">
            <label
              ><input
                type="checkbox"
                :checked="!!rows.length && picked.length === rows.length"
                @change="
                  picked =
                    picked.length === rows.length ? [] : rows.map((x) => x.uid)
                "
              />
              全选 · {{ rows.length }} 条</label
            >
            <button
              class="soft"
              :disabled="!rows.length"
              @click="playing ? stop() : play(group.map(sound))"
            >
              <Square v-if="playing" /><Play v-else />{{
                playing ? "停止播放" : picked.length ? "播放所选" : "全部播放"
              }}
            </button>
          </div>
          <p class="muted" v-if="reviewing && !reviewList.length">
            {{
              assignedOnly ? "计划内的本组复习已完成。" : "当前没有到期内容。"
            }}可以返回今日清单继续学习。
          </p>
          <p class="muted" v-else-if="!rows.length && !bankLoading">
            {{
              !date && !plan[kind].length
                ? "本组新内容已学完。到期后可进入复习，也可以到内容库自由练习。"
                : "当前没有匹配的条目。"
            }}
          </p>
          <template v-for="(x, index) in rows" :key="x.uid">
            <div
              class="unit"
              :class="{ active: current === x || playing === sound(x) }"
            >
              <small class="ordinal">{{ index + 1 }}</small><input
                type="checkbox"
                v-model="picked"
                :value="x.uid"
                :aria-label="'选择 ' + x.text"
              />
              <button :title="'朗读 ' + x.text" @click="focusItem(x, true)">
                <Volume2 />
              </button>
              <button
                class="line"
                :aria-expanded="current === x"
                @click="focusItem(x)"
              >
                <span
                  ><RubyText :text="x.text" :hint="x.reading" /><small
                    v-if="!hidden"
                    >{{ x.meaning }}</small
                  ></span
                ><small>{{
                  browsing
                    ? "浏览"
                    : x.done && x.review
                      ? ratings[x.review.rating - 1]
                      : x.repeat
                        ? "复习"
                        : "未学"
                }}</small
                ><Check v-if="x.done" /><ChevronRight v-else />
              </button>
            </div>
            <div class="studybox" v-if="current && current === x">
              <div class="between">
                <small
                  >{{ current.source }}
                  {{ current.repeat ? " · 复习" : "" }}</small
                >
                <div class="tools">
                  <button
                    class="soft"
                    v-if="kind === 'words'"
                    @click="emit('search', current.text)"
                  >
                    查词
                  </button>
                  <button
                    class="soft"
                    v-if="kind === 'words' && currentTrack.lang === 'ko'"
                    @click="openGuide(current.text, current.reading || '')"
                  >
                    拼读图
                  </button>
                  <button class="soft" :disabled="thinking" @click="explain">
                    {{
                      thinking
                        ? "讲解中…"
                        : note && noteId === current.uid
                          ? "收起讲解"
                          : "AI 讲解"
                    }}
                  </button>
                  <button class="soft" @click="play([sound(current)], 1)">
                    <Volume2 />{{ kind === "grammar" ? "听例句" : "朗读" }}
                  </button>
                </div>
              </div>
              <h2 :lang="currentTrack.lang">
                <RubyText :text="current.text" :hint="current.reading" />
              </h2>
              <p
                v-if="currentTrack.lang !== 'ja' && current.reading"
                class="muted"
              >
                {{ current.reading }}
              </p>
              <p v-if="note && noteId === current.uid" class="ai-note">
                {{ note }}
              </p>
              <button v-if="hidden" class="soft" @click="reveal = !reveal">
                {{ reveal ? "收起释义" : "查看释义" }}
              </button>
              <template v-if="!hidden || reveal"
                ><b>{{ current.meaning }}</b>
                <p v-if="current.rule">{{ current.rule }}</p>
                <Breakdown
                  v-if="kind !== 'words'"
                  :key="current.uid"
                  :text="sound(current)"
                  :translation="
                    kind === 'grammar' ? current.example?.zh : current.meaning
                  "
                />
              </template>
              <button
                v-if="current.example"
                class="example"
                @click="play([current.example.ko], 1)"
              >
                <Volume2 /><span
                  ><RubyText :text="current.example.ko" /><small
                    v-if="!hidden || reveal"
                    >{{ current.example.zh }}</small
                  ></span
                >
              </button>
              <div class="tools">
                <Recorder :text="sound(current)" />
                <template v-if="!date"
                  ><button
                    v-for="(name, i) in ratings"
                    :aria-label="name"
                    class="memory-grade"
                    :class="
                      current.review?.rating === i + 1 ? 'primary' : 'soft'
                    "
                    :disabled="saving"
                    @click="rate(i + 1)"
                  >
                    {{ name
                    }}<small>{{
                      when(schedule(current.review, i + 1).interval)
                    }}</small>
                  </button></template
                >
              </div>
              <small v-if="!date" class="muted"
                >先回想再看答案。完全想不起来选「不认识」，费力想起选「模糊」。</small
              >
              <small v-if="current.review"
                >已评 {{ current.review.reviews }} 次 ·
                {{ ratings[current.review.rating - 1] }} ·
                {{ reviewing ? "原定复习" : "下次复习" }}
                {{
                  new Date(current.review.due).toLocaleString("zh-CN")
                }}</small
              >
            </div>
          </template>
        </template>
      </template>
    </template>
    <dialog
      ref="modal"
      aria-label="调整每日数量"
      @cancel="saving && $event.preventDefault()"
    >
      <form @submit.prevent="save">
        <div class="between">
          <h2>调整每日数量</h2>
          <button
            type="button"
            :disabled="saving"
            aria-label="取消调整"
            @click="modal?.close()"
          >
            <X />
          </button>
        </div>
        <b>{{ currentTrack.title }}</b>
        <label class="between" v-for="(k, i) in kinds"
          >每日{{ names[i]
          }}<input
            v-model.number="targets[k]"
            type="number"
            required
            min="1"
            :max="[40, 10, 30][i]"
        /></label>
        <p class="muted">
          今日按此数量学习，保留已学项目。按当前路线参考分级选材，本级新内容不足时提示剩余数量。
        </p>
        <button class="primary" :disabled="saving">保存并调整今天</button>
      </form>
    </dialog>
  </section>
</template>
<style scoped>
.studybox > .between {
  flex-wrap: wrap;
  gap: 10px;
}
.studybox > .between .tools {
  flex-shrink: 0;
  gap: 6px;
  max-width: 100%;
}
.studybox > .between small {
  flex: 1 1 175px;
}
.tile-title {
  display: flex;
  align-items: center;
  gap: 8px;
}
.tile-title svg:last-child {
  margin-left: auto;
  width: 16px;
}
.dashboard .tiles button {
  min-width: 0;
}
.dashboard .tiles .due {
  display: block;
  margin-top: 7px;
}
.finished {
  display: grid;
  place-items: center;
  gap: 18px;
  padding: 60px;
}
.finished > svg {
  color: var(--blue);
  width: 55px;
  height: 55px;
}
@media (max-width: 540px) {
  .tile-title svg {
    display: none;
  }
}
.dashboard .tiles {
  gap: 12px;
}
.dashboard .tiles button {
  padding: 14px;
  font-size: 16px;
  font-weight: 600;
  text-align: left;
}
.dashboard .tiles button:hover {
  border-color: var(--blue);
  background: var(--tint);
  color: var(--blue);
}
.dashboard .tiles strong {
  font-size: 25px;
}
.dashboard .tiles .progress {
  margin: 8px 0 0;
}
.ordinal {
  min-width: 18px;
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.dailyset .studybox {
  margin-top: -12px;
  scroll-margin: 90px 0 65px;
  border-color: var(--blue);
}
:global(#daily-coach:empty) {
  display: none;
}
@media (max-width: 600px) {
  .studybox > .between {
    flex-wrap: wrap;
    gap: 10px;
  }
  .studybox > .between .tools {
    flex-shrink: 0;
    gap: 6px;
    max-width: 100%;
  }
  .studybox > .between small {
    flex: 1 1 175px;
  }
  .dashboard .tiles {
    gap: 6px;
  }
  .dashboard .tiles button {
    padding: 9px;
    font-size: 14px;
  }
  .unit {
    gap: 7px;
  }
}

.memory-grade {
  flex-direction: column;
  gap: 2px;
  min-width: 62px;
  padding: 8px;
}
.memory-grade small {
  font-size: 11px;
  color: inherit;
  opacity: 0.88;
}
.coach {
  display: grid;
  gap: 8px;
  border-radius: 14px;
  background: var(--tint);
  padding: 12px 15px;
  font-size: 14px;
  line-height: 1.55;
}
.coach p {
  margin: 0;
  overflow-wrap: anywhere;
}
.coach summary {
  cursor: pointer;
  font-size: 13px;
  color: var(--sub);
}
.coach-meta,
.coach b {
  color: var(--blue);
  font-weight: 650;
}
.coach .quiet {
  padding: 3px 0;
  font-size: 13px;
}
.coach .primary {
  justify-content: center;
  padding: 8px;
}
.checkin {
  display: grid;
  grid-template-columns: 1.65fr 1fr;
  gap: 10px;
}
.checkin input,
.checkin select {
  width: 100%;
  margin-top: 4px;
  min-width: 0;
}
.checkin small,
.checkin button {
  grid-column: 1/-1;
}

.ai-note {
  white-space: pre-wrap;
  line-height: 1.8;
  overflow-wrap: anywhere;
  background: var(--tint);
  padding: 14px;
  border-radius: 12px;
}
.dailyset {
  display: grid;
  gap: 14px;
  grid-template-columns: minmax(0, 1fr);
}
.tiles {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}
.tiles button {
  display: block;
  background: var(--hover);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 10px 5px;
  font-size: 13px;
}
.tiles button:hover,
.unit.active {
  background: var(--tint);
}
.due {
  color: var(--blue);
  font-size: 12px;
}
.tiles strong {
  display: block;
  font-size: 20px;
  margin: 5px 0;
  color: var(--blue);
}
.tiles .progress {
  height: 4px;
  margin: 0 5px;
}
small {
  color: var(--sub);
  font-size: 12px;
}
.past,
.tools,
.unit,
.line,
.example {
  display: flex;
  align-items: center;
  gap: 12px;
}
.tools,
.past {
  flex-wrap: wrap;
}
.past,
.line {
  justify-content: space-between;
}
.studybox {
  display: grid;
  gap: 12px;
  background: var(--hover);
  border: 1px solid var(--line);
  border-radius: 16px;
  padding: 20px;
}
.studybox h2 {
  font-size: 24px;
  overflow-wrap: anywhere;
}
.example,
.line {
  text-align: left;
  justify-content: flex-start;
}
.example small,
.line small {
  display: block;
}
.line > span {
  flex: 1;
  overflow-wrap: anywhere;
}
.unit {
  padding: 8px;
  border-radius: 10px;
}
.line {
  flex: 1;
  min-width: 0;
}
.unit svg,
.example svg {
  width: 17px;
  color: var(--blue);
  flex-shrink: 0;
}
.tools input[type="search"],
select,
dialog input {
  border: 1px solid var(--line);
  border-radius: 9px;
  padding: 8px;
  color: var(--ink);
  background: var(--card);
  max-width: 100%;
}
dialog {
  background: var(--card);
  color: var(--ink);
  width: min(430px, 94vw);
  padding: 24px;
  border-radius: 18px;
  margin: auto;
}
dialog input {
  width: 105px;
}
dialog::backdrop {
  background: #13294277;
}
</style>
