<script setup lang="ts">
import {
  nextTick,
  computed,
  ref,
  onMounted,
  defineAsyncComponent,
  watch,
} from "vue";
import {
  Search,
  Layers,
  AudioLines,
  House,
  BookOpen,
  BookOpenText,
  Languages,
  MessageSquareText,
  Star,
  NotebookPen,
  CalendarDays,
  ChartNoAxesColumn,
  Settings2,
  Moon,
  Sun,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  Flame,
  Clock3,
  ArrowRight,
  Check,
  RefreshCw,
  X,
  Volume2,
  Menu,
  Headphones,
  GraduationCap,
  Sparkles,
  CalendarCheck,
} from "lucide-vue-next";
import { homeData, api, useStudy, type Course, type Part } from "./store";
import {
  play,
  playing,
  stop,
  notice,
  voice,
  rate,
  resetClips,
  warn,
  voices,
} from "./player";
import ListeningRoom from "./ListeningRoom.vue";
import type { OfflineCourse } from "./store";
const room = ref(false),
  catalog = ref<OfflineCourse[]>([]);
async function refreshCatalog() {
  catalog.value = await api("offline");
  preview.value =
    catalog.value.find(
      (c) => c.available && c.topic === preview.value?.topic,
    ) || catalog.value.find((c) => c.available);
}
function openRoom() {
  stop();
  run(async () => {
    await flush();
    await refreshCatalog();
    room.value = true;
  });
}
function choosePreview(c: OfflineCourse) {
  room.value = false;
  preview.value = c;
  supplement.value = true;
}
import Training from "./Training.vue";
const training = ref<{
  course?: Course;
  queue: { course: Course; i: number }[];
  mistakes: boolean;
}>();
async function practice(kind: "today" | "review" | "mistakes") {
  stop();
  await run(async () => {
    await flush();
    if (kind === "review") {
      await s.home();
      const library: Course[] = await api("library");
      const queue = s.due.map((x) => ({
        course: library.find((l) => l.day === x.day)!,
        i: x.item,
      }));
      if (!queue.length) {
        warn("当前没有到期单词");
        return;
      }
      training.value = { queue, mistakes: false };
    } else if (kind === "mistakes") {
      const library: Course[] = await api("library");
      const queue = library.flatMap((c) =>
        c.words.flatMap((_, i) =>
          c.state.mistake[i]?.on ? [{ course: c, i }] : [],
        ),
      );
      if (!queue.length) {
        warn("还没有错词");
        return;
      }
      training.value = { queue, mistakes: true };
    } else if (course.value) {
      training.value = {
        course: await enroll(course.value),
        queue: [],
        mistakes: false,
      };
    }
  });
}
function finishPractice() {
  training.value = undefined;
  go(page.value);
}
import TrackPicker from "./TrackPicker.vue";
import { currentTrack, choices, greetings } from "./tracks";
import { update as refreshVoices } from "./player";
const picking = ref(false),
  switching = ref(false);
const scenery = import.meta.glob("./{en,ja,ko}.webp", {
  eager: true,
  import: "default",
  query: "?url",
}) as Record<string, string>;
async function preload(lang: string) {
  const image = new Image();
  image.src = scenery["./" + lang + ".webp"];
  await image.decode().catch(() => {});
}

async function changeTrack(code: string) {
  if (code === currentTrack.value.code) {
    picking.value = false;
    return;
  }
  const target = choices.value.find((t) => t.code === code);
  if (!target || busy.value) return;
  switching.value = true;
  await run(async () => {
    stop();
    await flush();
    const get = (path: string) => api(path, undefined, "GET", code);
    const [home, settings, cards, lessons] = await Promise.all([
      homeData(code),
      get("settings"),
      get("cards"),
      get("offline"),
      preload(target.lang),
    ]);
    await api("tracks/" + code, {}, "PUT");
    notice.value = "";
    picking.value = false;
    await nextTick();

    supplement.value = false;
    page.value = 0;
    detail.value = false;
    menu.value = false;
    key.value = ttsKey.value = topic.value = "";
    clear.value = ttsClear.value = false;
    currentTrack.value = target;
    Object.assign(s, home, { settings, library: [] });
    month.value = s.today.slice(0, 7);
    form.value = { ...settings };
    catalog.value = lessons;
    preview.value = home.course
      ? undefined
      : catalog.value.find((x) => x.available);
    setCards(cards);
    void autoCourse();
    refreshVoices();
    if (
      !["auto", "male", "remote"].includes(voice.value) &&
      !voices.value.some((v) => v.voiceURI === voice.value)
    )
      voice.value = "auto";
    await nextTick();
    top();
  });
  switching.value = false;
}
import Daily from "./Daily.vue";
import Dictionary from "./Dictionary.vue";
const dictionary = ref<InstanceType<typeof Dictionary>>();
const deckVersion = ref(0);
function importedWord() {
  deckVersion.value++;
  void cardSummary();
}
import PairDevices from "./PairDevices.vue";
const archive = ref(false);
import Practice from "./Practice.vue";
import Lesson from "./Lesson.vue";
import { guide, openGuide } from "./hangul";
import Pronunciation from "./Pronunciation.vue";
const Deck = defineAsyncComponent(() => import("./Deck.vue"));
const MemoryWeek = defineAsyncComponent(() => import("./MemoryWeek.vue"));
const Trend = defineAsyncComponent(() => import("./Trend.vue"));
const mobile = !!window.HaruDevice;
const supplement = ref(false);
const dashboard = computed(() => !mobile && !supplement.value);
function showSupplement(on: boolean) {
  stop();
  supplement.value = on;
  top();
}
const s = useStudy();
const nav = [
  ["学习首页", House],
  [mobile ? "今日课程" : "主题练习", BookOpen],
  ["单词库", Languages],
  ["语法库", BookOpenText],
  ["句子库", MessageSquareText],
  ["收藏夹", Star],
  ["错词本", NotebookPen],
  ["学习记录", CalendarDays],
  ["数据统计", ChartNoAxesColumn],
  ["设置", Settings2],
  ["分级词卡", Layers],
] as const;
const labels = { words: "单词学习", grammar: "语法学习", reading: "短文阅读" };
const page = ref(0),
  menu = ref(false),
  dark = ref(localStorage.theme === "dark"),
  busy = ref(false),
  ready = ref(false),
  preview = ref<Course>(),
  topic = ref(""),
  detail = ref(false),
  origin = ref(0),
  part = ref<Part>("words"),
  idx = ref(0),
  month = ref(""),
  key = ref(""),
  ttsKey = ref(""),
  clear = ref(false),
  ttsClear = ref(false);
const speech = ref({ url: "", voice: "", model: "", configured: false });
const form = ref({ ...s.settings });
const course = computed(() => s.course || preview.value);
const completed = (c: Course, k: Part) => Object.keys(c.state[k]).length;
const size = (c: Course, k: Part) => (k === "reading" ? 1 : c[k].length);
const nextTask = computed(() => {
  const c = course.value;
  return c
    ? (Object.keys(labels) as Part[]).find((k) => completed(c, k) < size(c, k))
    : undefined;
});
const pct = computed(() => {
  const c = course.value;
  if (!c) return 0;
  return Math.round(
    (100 *
      (completed(c, "words") +
        completed(c, "grammar") +
        completed(c, "reading"))) /
      (c.words.length + c.grammar.length + 1),
  );
});
const totals = computed(() =>
  s.days.reduce(
    (a, d) => [
      a[0] + d.words,
      a[1] + d.mastered,
      a[2] + d.grammar,
      a[3] + d.seconds,
    ],
    [0, 0, 0, 0],
  ),
);
function shift(d: string, n: number) {
  return new Date(Date.parse(d) + 86400000 * n).toISOString().slice(0, 10);
}
const studied = computed(
  () =>
    new Set(
      s.days
        .filter((x) => x.words + x.grammar + x.reading + x.seconds > 0)
        .map((x) => x.day),
    ),
);
const streak = computed(() => {
  let n = 0,
    d = studied.value.has(s.today) ? s.today : shift(s.today, -1);
  while (studied.value.has(d)) {
    n++;
    d = shift(d, -1);
  }
  return n;
});
const calendar = computed(() => {
  if (!month.value) return [];
  const first = month.value + "-01";
  const start = (new Date(first).getUTCDay() + 6) % 7;
  return Array.from({ length: 42 }, (_, i) => shift(first, i - start)).filter(
    (d, i) => i < 35 || shift(first, 35 - start).startsWith(month.value),
  );
});
function flip(n: number) {
  const d = new Date(month.value + "-01");
  d.setUTCMonth(d.getUTCMonth() + n);
  month.value = d.toISOString().slice(0, 7);
}
async function run(f: () => Promise<void>) {
  if (busy.value) return;
  busy.value = true;
  try {
    await f();
  } catch (e: any) {
    warn(e.message || "请求失败，请检查服务");
  } finally {
    busy.value = false;
  }
}
async function load() {
  {
    const tracks = await api("tracks");
    choices.value = tracks.options;
    currentTrack.value = tracks.options.find(
      (x: { code: string }) => x.code === tracks.active,
    );
    refreshVoices();
    if (
      !["auto", "male", "remote"].includes(voice.value) &&
      !voices.value.some((v) => v.voiceURI === voice.value)
    )
      voice.value = "auto";
  }
  await s.load();
  await cardSummary();
  speech.value = await api("speech");
  if (!speech.value.configured && voice.value === "remote")
    voice.value = "auto";
  form.value = { ...s.settings };
  if (!s.current) await refreshCatalog();

  month.value = s.today.slice(0, 7);
  ready.value = true;
  void autoCourse();
}
const autoStatus = ref("");
const dailyVersion = ref(0);
let autoSeq = 0;
async function autoCourse() {
  const id = ++autoSeq;
  autoStatus.value = "";
  const prefs = s.settings;

  const code = currentTrack.value.code;
  if (prefs.planning !== "fixed") {
    autoStatus.value = "正在安排今天的学习…";
    try {
      await api("daily/plan", {});
      if (id !== autoSeq || code !== currentTrack.value.code) return;
      dailyVersion.value++;
      autoStatus.value = "";
      const info = await api("settings");
      if (id !== autoSeq || code !== currentTrack.value.code) return;
      prefs.usage = info.usage;
    } catch (e: any) {
      if (id === autoSeq) autoStatus.value = e.message;
      return;
    }
  }
  if (s.current || !prefs.automatic) return;
  if (!prefs.configured) {
    autoStatus.value = "未配置 AI，使用离线清单";
    return;
  }
  if (prefs.usage.attempted) {
    autoStatus.value = "今天已尝试出课，继续离线学习或手动生成";
    return;
  }
  if (prefs.usage.calls >= prefs.call_limit) {
    autoStatus.value = "今日调用已达上限，使用离线清单";
    return;
  }
  autoStatus.value = "正在准备 AI 课程，可先学习离线内容…";
  try {
    const result = await api("auto", {});
    if (id !== autoSeq || code !== currentTrack.value.code) return;
    autoStatus.value = "";
    if (result.generated) {
      const home = await homeData(code);
      if (id !== autoSeq || code !== currentTrack.value.code) return;
      if (page.value === 0 && !detail.value) {
        Object.assign(s, home);
        preview.value = undefined;
      }
      dailyVersion.value++;
      warn("AI 新课已保存，可在主题练习中查看");
    }
  } catch (e: any) {
    if (id === autoSeq)
      autoStatus.value = "自动出课未完成，离线清单可用。" + e.message;
  } finally {
    if (id === autoSeq && code === currentTrack.value.code) {
      const updated = await api("settings").catch(() => null);
      if (updated && id === autoSeq && code === currentTrack.value.code)
        s.settings.usage = updated.usage;
    }
  }
}
onMounted(() => run(load));
setInterval(async () => {
  if (
    !ready.value ||
    document.hidden ||
    page.value ||
    detail.value ||
    busy.value ||
    training.value
  )
    return;
  cardClock.value = Date.now();
  if (s.nextDue && Date.parse(s.nextDue) <= Date.now()) {
    try {
      const data = await api("home");
      s.due = data.due;
      s.nextDue = data.nextDue;
    } catch {}
  }
}, 30000);
if (window.HaruDevice) {
  Object.assign(window, {
    haruPause: () => {
      stop();
      void flush();
    },
    haruBack: () => {
      const dialog = document.querySelector<HTMLDialogElement>("dialog[open]");
      if (dialog) {
        if (dialog.dispatchEvent(new Event("cancel", { cancelable: true })))
          dialog.close();
        return true;
      }
      if (picking.value) {
        picking.value = false;
        return true;
      }
      if (room.value) {
        room.value = false;
        stop();
        return true;
      }
      if (training.value) {
        void finishPractice();
        return true;
      }
      if (guide.value) {
        guide.value = null;
        return true;
      }
      const dismiss = document.querySelector<HTMLButtonElement>(
        ".veil .dialog button",
      );
      if (dismiss) {
        dismiss.click();
        return true;
      }
      if (menu.value) {
        menu.value = false;
        return true;
      }
      if (detail.value) {
        go(origin.value);
        return true;
      }
      if (page.value !== 0) {
        go(0);
        return true;
      }
      return false;
    },
  });
}
watch(dark, (v) => (localStorage.theme = v ? "dark" : "light"));
const isLibrary = computed(() => page.value >= 2 && page.value <= 6);
function top() {
  window.scrollTo(0, 0);
}
const cardFilter = ref("全部"),
  cardDates = ref<string[]>([]),
  cardClock = ref(Date.now());
const dueCards = computed(
  () => cardDates.value.filter((d) => Date.parse(d) <= cardClock.value).length,
);
const cardWeak = ref(0),
  cardNew = ref(0);
function setCards(all: { review: { due?: string; rating?: number } }[]) {
  cardDates.value = all.flatMap((c) => (c.review.due ? [c.review.due] : []));
  cardNew.value = all.filter((c) => !c.review.rating).length;
  cardWeak.value = all.filter((c) => (c.review.rating || 4) < 3).length;
  cardClock.value = Date.now();
}
async function cardSummary() {
  try {
    setCards(await api("cards"));
  } catch {
    cardDates.value = [];
    cardWeak.value = 0;
  }
}
const dueStart = ref(false);
function go(n: number, group = "全部") {
  if (n === 10) cardFilter.value = group;
  menu.value = false;
  if (!detail.value || n !== 0) supplement.value = false;
  stop();
  run(async () => {
    await flush();
    await s.home();
    if (!s.current && (n === 0 || n === 1)) await refreshCatalog();
    if (n === 0) await cardSummary();
    if (n >= 2 && n <= 6) s.library = await api("library");
    if (n === 9) {
      s.settings = await api("settings");
      form.value = { ...s.settings };
      speech.value = await api("speech");
      key.value = ttsKey.value = "";
      clear.value = ttsClear.value = false;
    }
    archive.value = false;
    dueStart.value = group === "due";
    page.value = n;
    detail.value = false;
    top();
  });
}
function historyDay(day: string) {
  if (!s.days.some((x) => x.day === day)) return warn("这一天没有保存的课程");
  run(async () => {
    await flush();
    s.course = await api("lessons/" + day);
    page.value = 1;
    detail.value = false;
    top();
  });
}
async function enroll(c: Course): Promise<Course> {
  if (c.id) return c;
  const l = await api(c.slot ? "starter?slot=1" : "starter", {});
  s.course = l;
  preview.value = undefined;
  return l;
}
function open(c: Course, k: Part, i = 0) {
  stop();
  run(async () => {
    s.course = await enroll(c);
    part.value = k;
    idx.value = i;
    origin.value = page.value;
    detail.value = true;
    top();
  });
}
function begin(c: Course, k?: Part) {
  for (const p of Object.keys(labels) as Part[]) {
    if (k && k !== p) continue;
    for (let i = 0; i < size(c, p); i++)
      if (!c.state[p][i]) return open(c, p, i);
  }
  open(c, k || "words");
}
function mark(c: Course, i: number) {
  run(async () => {
    s.course = await enroll(c);
    await s.action("favorite", i);
    if (isLibrary.value) s.library = await api("library");
  });
}
function record(kind: string, i: number, rating: number, answers: number[]) {
  run(async () => {
    await s.action(kind, i, rating, answers);
    if (kind === "favorite" || kind === "mistake") return;
    if (kind !== "reading" && i + 1 < size(s.course!, part.value)) {
      idx.value++;
      top();
      return;
    }
    await flush();
    detail.value = false;
    page.value = 1;
    top();
    warn("已保存学习进度");
  });
}
function generate(module = "all") {
  if (!s.settings.configured) return go(9);
  if (
    module !== "all" &&
    !confirm(
      "更新后会重置该模块当前进度。旧内容和作答仍保存在数据库中。继续吗？",
    )
  )
    return;
  run(async () => {
    s.course = await api("generate", {
      module,
      topic: topic.value,
      version: s.current?.version || 0,
    });
    preview.value = undefined;
    await s.home();
    page.value = 1;
    warn("课程已保存");
  });
}
function save() {
  run(async () => {
    s.settings = await api(
      "settings",
      { ...form.value, key: key.value, clear: clear.value },
      "PUT",
    );
    key.value = "";
    clear.value = false;
    speech.value = await api(
      "speech",
      { ...speech.value, key: ttsKey.value, clear: ttsClear.value },
      "PUT",
    );
    ttsKey.value = "";
    ttsClear.value = false;
    resetClips();
    if (!speech.value.configured && voice.value === "remote")
      voice.value = "auto";
    localStorage.voice = voice.value;
    localStorage.speed = rate.value;
    await api("daily", {});
    warn("设置已保存");
    void autoCourse();
  });
}
let seconds = 0,
  last = Date.now();
async function flush() {
  if (!s.course || !seconds) return;
  const l = s.course,
    t = seconds;
  seconds = 0;
  try {
    await api("lessons/" + l.day + "/actions", {
      kind: "time",
      version: l.version,
      seconds: t,
    });
    l.seconds += t;
  } catch {
    warn("学习时长同步失败");
  }
}
for (const name of ["pointerdown", "keydown", "scroll"])
  window.addEventListener(name, () => (last = Date.now()));
setInterval(() => {
  if (
    !document.hidden &&
    !room.value &&
    s.course &&
    (detail.value || playing.value) &&
    (playing.value || Date.now() - last < 90000)
  ) {
    seconds++;
    if (seconds >= 15) void flush();
  }
}, 1000);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) void flush();
});
window.addEventListener("pagehide", () => void flush());
const initial = computed<Part>(() =>
  page.value === 3 ? "grammar" : page.value === 4 ? "reading" : "words",
);
const time = (t: number) => (t < 60 ? t + " 秒" : Math.floor(t / 60) + " 分钟");
</script>
<template>
  <div
    class="app"
    :class="{ dark, android: mobile }"
    :data-scene="currentTrack.lang"
  >
    <Dictionary
      ref="dictionary"
      :key="currentTrack.code"
      @added="importedWord"
    />
    <ListeningRoom
      v-if="room"
      :courses="catalog"
      :topic="course?.topic"
      :canChoose="!s.current"
      @close="room = false"
      @select="choosePreview"
    />
    <Training v-if="training" v-bind="training" @close="finishPractice" />
    <TrackPicker
      v-if="picking"
      @close="picking = false"
      @select="changeTrack"
    />
    <Pronunciation v-if="guide" />
    <div v-if="menu" class="backdrop" @click="menu = false"></div>
    <aside :class="{ shown: menu }">
      <div class="brand">
        <i><AudioLines /></i>Haru
      </div>
      <nav :aria-disabled="busy">
        <template v-for="([name, icon], n) in nav">
          <div v-if="n === 2 || n === 7" class="groupname">
            {{ n === 2 ? "学习资料" : "学习管理" }}
          </div>
          <button
            v-if="n !== 10 && (mobile || n !== 1)"
            :disabled="busy"
            @click="go(n)"
            :class="{ active: page === n }"
          >
            <component :is="icon" />{{ name }}
          </button>
          <button
            v-if="n === 2"
            :disabled="busy"
            @click="go(10)"
            :class="{ active: page === 10 }"
          >
            <Layers />分级词卡
          </button>
          <button
            v-if="n === 4 && currentTrack.lang === 'ko'"
            @click="
              menu = false;
              openGuide('', '', true);
            "
          >
            <GraduationCap />韩语发音表
          </button>
        </template>
      </nav>
      <div class="status">
        <span :class="{ online: s.settings.configured }"></span>AI
        {{ s.settings.configured ? "已配置" : "未配置"
        }}<button title="服务设置" @click="go(9)"><Settings2 /></button>
      </div>
    </aside>
    <main :key="currentTrack.code" :class="{ skyline: page === 0 && !detail }">
      <header>
        <button class="hamb" @click="menu = true"><Menu /></button>
        <div v-if="page === 0 && !detail && ready" class="date-line">
          <CalendarDays />{{
            s.today.replace("-", " 年 ").replace("-", " 月 ")
          }}
          日　星期{{ "日一二三四五六"[new Date(s.today).getUTCDay()] }}
        </div>
        <h1 v-else>
          {{
            detail
              ? labels[part]
              : page === 1 && s.course && s.course.day !== s.today
                ? "历史课程"
                : nav[page][0]
          }}
        </h1>
        <div class="headright">
          <button
            class="open-dictionary"
            title="查词"
            aria-label="查词"
            @click="dictionary?.open()"
          >
            <Search /><span>查词</span>
          </button>
          <button
            class="lang"
            :disabled="busy"
            aria-label="切换语言和等级"
            @click="picking = true"
          >
            <Languages />{{ currentTrack.title }}<ChevronDown />
          </button>
          <button :title="dark ? '浅色模式' : '深色模式'" @click="dark = !dark">
            <Sun v-if="dark" /><Moon v-else />
          </button>
          <span class="avatar">H</span>
        </div>
      </header>
      <div class="wrap" v-if="ready">
        <Lesson
          @search="dictionary?.open($event)"
          v-if="detail && s.course"
          :c="s.course"
          :part="part"
          :i="idx"
          :busy="busy"
          @back="go(origin)"
          @move="
            (n) => {
              idx = n;
              top();
            }
          "
          @record="record"
        />
        <div
          v-else-if="page === 0"
          class="homegrid"
          :class="{ landing: dashboard }"
        >
          <div v-if="dashboard" class="intro">
            <p class="course-meta">
              {{ currentTrack.title }}
            </p>
            <h1>今天想学什么？</h1>
            <button class="course-start" @click="openRoom">
              <Headphones />听读练习室
            </button>
          </div>
          <Daily
            v-if="dashboard"
            :key="currentTrack.code"
            home
            :revision="dailyVersion"
            @open="go($event)"
            @review="go($event, 'due')"
            @search="dictionary?.open($event)"
          />
          <template v-else>
            <div class="intro">
              <button
                v-if="!mobile"
                class="course-start"
                @click="showSupplement(false)"
              >
                返回每日清单
              </button>
              <p class="course-meta">
                Day
                {{
                  String(
                    studied.size + (studied.has(s.today) ? 0 : 1),
                  ).padStart(2, "0")
                }}
                <span>{{ course?.source || "主题练习" }}</span>
              </p>
              <h1>{{ course?.topic || "今天想学什么？" }}</h1>
              <div class="flex gap-2 flex-wrap">
                <button
                  class="course-start"
                  @click="course ? begin(course) : go(1)"
                >
                  {{
                    !course
                      ? "选择主题"
                      : course.id
                        ? pct === 100
                          ? "复习主题练习"
                          : "继续今日学习"
                        : "开始今日学习"
                  }}<ArrowRight />
                </button>
                <button class="course-start" @click="openRoom">
                  <Headphones />听读练习室
                </button>
              </div>
            </div>
            <Practice
              :key="course?.topic"
              v-if="course"
              :courses="[course]"
              initial="words"
              home
              mode=""
              :remote="speech.configured"
              @open="open"
              @mark="mark"
            />
            <section v-else class="panel">
              <h2>主题练习</h2>
              <p class="empty">
                {{
                  "本路线的内置主题课已学完。今日清单已更新，可继续练习单词、语法和句子。"
                }}
              </p>
              <div class="flex gap-2 flex-wrap mb-4">
                <button class="soft" @click="historyDay(s.days.at(-1)!.day)">
                  回顾上一课</button
                ><button class="soft" @click="go(2)">打开单词库</button>
              </div>
              <button class="primary" @click="go(1)">选择主题并生成</button>
            </section>
          </template>
          <div class="rail">
            <div v-if="dashboard" id="daily-coach"></div>
            <p v-if="autoStatus" class="muted" role="status">
              {{ autoStatus }}
            </p>
            <section v-if="dashboard" class="panel supplemental-links">
              <h2>更多练习</h2>
              <button
                class="link blue"
                @click="
                  go(
                    10,
                    dueCards
                      ? '待复习'
                      : cardWeak
                        ? '薄弱词'
                        : cardNew
                          ? '未学'
                          : '全部',
                  )
                "
              >
                <Layers />{{
                  dueCards
                    ? "到期词卡 " + dueCards
                    : cardWeak
                      ? "巩固薄弱词 " + cardWeak
                      : cardNew
                        ? "练习新词卡 " + cardNew
                        : "查看全部词卡"
                }}<ChevronRight />
              </button>

              <button class="link" @click="showSupplement(true)">
                <BookOpenText />主题听读与听写<ChevronRight />
              </button>
              <button class="link" @click="go(1)">
                <Sparkles />AI 主题练习<ChevronRight />
              </button>
              <button class="link" @click="go(7)">
                <CalendarCheck />学习记录<ChevronRight />
              </button>
            </section>
            <Daily
              v-if="mobile"
              :key="currentTrack.code"
              :revision="dailyVersion"
              @review="go($event, 'due')"
              compact
              @open="go($event)"
              @plan="go(9)"
            />
            <section v-if="!dashboard" class="panel daily">
              <div class="between">
                <h2>主题课进度</h2>
                <button class="quiet" @click="go(1)">
                  课程详情<ChevronRight />
                </button>
              </div>
              <div class="progress"><i :style="{ width: pct + '%' }"></i></div>
              <div class="between muted">
                <span>已完成 {{ pct }}%</span
                ><span
                  >{{ time(course?.seconds || 0) }} /
                  {{ s.settings.minutes }} 分钟</span
                >
              </div>
              <button
                class="task"
                :class="{
                  recommended: nextTask === k,
                  done: course && completed(course, k) === size(course, k),
                }"
                v-for="(name, k) in labels"
                @click="course ? begin(course, k) : go(1)"
              >
                <i :class="k"
                  ><Languages v-if="k === 'words'" /><BookOpenText
                    v-else-if="k === 'grammar'" /><BookOpen v-else /></i
                >{{ name }}<small v-if="nextTask === k">下一项</small
                ><span
                  >{{ course ? completed(course, k) : 0 }} /
                  {{
                    course
                      ? size(course, k)
                      : k === "reading"
                        ? 1
                        : s.settings[k]
                  }}</span
                ><Check
                  v-if="course && completed(course, k) === size(course, k)"
                /><ChevronRight v-else />
              </button>
              <div class="quick-practice">
                <button v-if="course" class="soft" @click="practice('today')">
                  <Headphones />听写练习
                </button>
                <button class="soft" @click="practice('review')">
                  <RefreshCw />复习 {{ s.due.length }}
                </button>
              </div>
              <p v-if="!s.due.length && s.nextDue" class="muted schedule">
                下次复习
                {{
                  new Date(s.nextDue).toLocaleString("zh-CN", {
                    month: "numeric",
                    day: "numeric",
                    hour: "2-digit",
                    minute: "2-digit",
                  })
                }}
              </p>
              <button
                class="link blue"
                @click="
                  go(
                    10,
                    dueCards
                      ? '待复习'
                      : cardWeak
                        ? '薄弱词'
                        : cardNew
                          ? '未学'
                          : '全部',
                  )
                "
              >
                <Layers />{{
                  dueCards
                    ? "到期词卡 " + dueCards
                    : cardWeak
                      ? "巩固薄弱词 " + cardWeak
                      : cardNew
                        ? "练习新词卡 " + cardNew
                        : "查看全部词卡"
                }}<ChevronRight />
              </button>
              <p v-if="course && !course.id" class="muted schedule">
                进入练习将保存此课。也可先<button @click="go(1)">
                  生成 AI 课
                </button>
              </p>
            </section>
            <section v-if="!dashboard" class="panel stats">
              <div class="between">
                <h2>学习概览</h2>
                <button class="quiet" @click="go(8)">
                  全部统计<ChevronRight />
                </button>
              </div>
              <div class="statgrid">
                <div
                  v-for="[name, v, icon, color] in [
                    ['连续学习', streak + ' 天', Flame, 'orange'],
                    ['累计时长', time(totals[3]), Clock3, 'blue'],
                    ['已学单词', totals[0] + ' 个', Languages, 'purple'],
                    ['已学语法', totals[2] + ' 个', BookOpenText, 'green'],
                  ] as const"
                >
                  <p><component :class="color" :is="icon" />{{ name }}</p>
                  <b>{{ v }}</b>
                </div>
              </div>
              <button class="link" @click="go(7)">
                <CalendarCheck class="blue" />学习日历与记录<ChevronRight />
              </button>
            </section>
          </div>
        </div>
        <Deck
          v-else-if="page === 10"
          :key="cardFilter + deckVersion"
          :initial="cardFilter"
        />
        <div v-else-if="isLibrary">
          <div class="flex gap-2 mb-4" v-if="page <= 4 && (mobile || archive)">
            <button
              :class="archive ? 'soft' : 'primary'"
              @click="archive = false"
            >
              每日清单</button
            ><button
              :class="archive ? 'primary' : 'soft'"
              @click="archive = true"
            >
              课程归档
            </button>
          </div>
          <button v-if="mobile && page === 2" class="soft mb-4" @click="go(10)">
            <Layers />分级词卡与导入
          </button>
          <button
            v-if="page === 6"
            class="soft mb-4"
            @click="practice('mistakes')"
          >
            错词专项听写
          </button>
          <Daily
            v-if="page <= 4 && !archive"
            :key="page + String(dueStart)"
            @track="picking = true"
            @archive="archive = true"
            :section="page"
            :start-review="dueStart"
            @search="dictionary?.open($event)"
            :revision="dailyVersion"
            @open="go($event)"
            @plan="go(9)"
          />
          <Practice
            v-else
            :key="page"
            :courses="s.library.length ? s.library : preview ? [preview] : []"
            :initial="initial"
            :home="false"
            :mode="nav[page][0]"
            :remote="speech.configured"
            @open="open"
            @mark="mark"
          />
        </div>
        <template v-else-if="page === 1">
          <section class="panel stack" v-if="!s.course">
            <h2><Sparkles class="blue" />生成主题练习</h2>
            <p>
              {{
                s.settings.configured
                  ? "按当前路线生成课程。可指定主题，或留空让 AI 安排。"
                  : "AI 未配置。保存模型和密钥后即可生成个性化课程。"
              }}
            </p>
            <input
              v-model="topic"
              placeholder="例如：在餐厅点餐"
              maxlength="80"
            />
            <button class="primary" :disabled="busy" @click="generate()">
              {{ s.settings.configured ? "生成并保存" : "配置 AI" }}
            </button>
          </section>
          <section class="panel stack" v-if="course">
            <div class="between">
              <h1>{{ course.topic }}</h1>
              <span class="tag">{{ course.source }}</span>
            </div>
            <p class="muted">
              {{ course.day }} ·
              {{
                course.id
                  ? "课程 #" + course.id
                  : "开始学习或收藏后将保存到课程归档"
              }}
              · {{ time(course.seconds) }}
            </p>
            <div class="taskrow" v-for="(name, k) in labels">
              <button @click="begin(course, k)">
                {{ name }}　{{ completed(course, k) }} / {{ size(course, k) }}
                <ChevronRight /></button
              ><button class="quiet" v-if="s.current" @click="generate(k)">
                <RefreshCw />重新生成
              </button>
            </div>
            <button class="primary" @click="begin(course)">
              开始学习<ArrowRight />
            </button>
          </section>
        </template>
        <template v-else-if="page === 7">
          <Daily history @open="go($event)" @plan="go(9)" />
          <section class="panel stack calendar">
            <div class="between">
              <button @click="flip(-1)"><ChevronLeft /></button>
              <h2>{{ month.replace("-", " 年 ") }} 月</h2>
              <button @click="flip(1)"><ChevronRight /></button>
            </div>
            <div class="cal">
              <span v-for="d in '一二三四五六日'">{{ d }}</span><button
                v-for="d in calendar"
                :class="{
                  muted: !d.startsWith(month),
                  today: d === s.today,
                  learned: studied.has(d),
                  saved: s.days.some((x) => x.day === d),
                }"
                @click="historyDay(d)"
              >
                {{ Number(d.slice(-2)) }}
              </button>
            </div>
            <p class="muted">圆点表示有课程，蓝色底表示有学习记录。</p>
          </section>
          <section class="panel stack">
            <h2>课程时间线</h2>
            <p v-if="!s.days.length">暂无历史课程</p>
            <button
              class="between"
              v-for="d in [...s.days].reverse()"
              @click="historyDay(d.day)"
            >
              {{ d.day }}　{{ d.topic }}
              <span
                >{{ d.words + d.grammar + d.reading }} / {{ d.total }}　{{
                  time(d.seconds)
                }}</span
              >
            </button>
          </section>
        </template>
        <template v-else-if="page === 8">
          <section class="panel stack">
            <h2>学习统计 · {{ currentTrack.title }}</h2>
            <p>听写与拼写 · 答对 {{ s.writing[0] }} / {{ s.writing[1] }} 题</p>
            <p>
              学习 {{ studied.size }} 天 · 连续 {{ streak }} 天 · 共
              {{ time(totals[3]) }}
            </p>
            <p>
              已学 {{ totals[0] }} 个单词，其中 {{ totals[1] }} 个自评熟练 ·
              {{ totals[2] }} 个语法
            </p>
            <p>
              听音选义 · 答对 {{ s.days.reduce((t, d) => t + d.correct, 0) }} /
              {{ s.days.reduce((t, d) => t + d.attempts, 0) }} 题
            </p>
          </section>
          <MemoryWeek :key="currentTrack.code" />
          <Trend />
        </template>
        <form v-else-if="page === 9" @submit.prevent="save">
          <PairDevices />
          <section class="panel stack">
            <h2><Headphones />语音设置</h2>
            <div class="fields">
              <label
                >发音人<select v-model="voice">
                  <option value="auto">
                    {{ currentTrack.language }}女声 · 内置课
                  </option>
                  <option value="male">
                    {{ currentTrack.language }}男声 · 内置课
                  </option>
                  <option v-for="v in voices" :value="v.voiceURI">
                    {{ v.name }}
                  </option>
                  <option value="remote">自定义 TTS</option>
                </select></label
              >
              <label
                >语速<select v-model="rate">
                  <option v-for="n in [0.5, 0.75, 1, 1.25, 1.5]" :value="n">
                    {{ n }}×
                  </option>
                </select></label
              >
            </div>
            <p class="muted">
              内置课程优先播放录音。其他日语内容可离线合成（Open JTalk ·
              Mei，名古屋工业大学，CC BY 3.0），其他语种默认使用系统语音。
              <span v-if="mobile"
                >如果没有声音，请在手机的文字转语音设置中安装{{
                  currentTrack.language
                }}语音包，或选用自定义 TTS。</span
              >
              <span v-else
                >当前检测到 {{ voices.length }} 个{{
                  currentTrack.language
                }}声音。</span
              >
            </p>
            <button
              type="button"
              class="soft"
              @click="play([greetings[currentTrack.lang]])"
            >
              <Volume2 />试听
            </button>
            <details>
              <summary>
                独立 TTS 服务 · {{ speech.configured ? "已配置" : "未配置" }}
              </summary>
              <div class="fields">
                <label
                  >Base URL<input
                    type="url"
                    required
                    v-model="speech.url" /></label
                ><label
                  >API Key<input
                    type="password"
                    autocomplete="new-password"
                    v-model="ttsKey"
                    placeholder="留空保留原密钥" /></label
                ><label>语音模型<input required v-model="speech.model" /></label
                ><label
                  >发音人 ID<input required v-model="speech.voice"
                /></label>
              </div>
              <label
                ><input type="checkbox" v-model="ttsClear" /> 清除 TTS
                密钥</label
              >
            </details>
          </section>
          <section class="panel stack">
            <h2>学习计划 · {{ currentTrack.title }}</h2>
            <label
              >每日安排
              <select v-model="form.planning">
                <option value="ai">AI 自适应规划</option>
                <option value="local">本地自适应规划</option>
                <option value="fixed">固定学习量</option>
              </select>
            </label>
            <p class="muted" v-if="form.planning !== 'fixed'">
              电脑端按下方数量展示每日清单。自适应规划根据时间、掌握情况和到期复习建议优先学习量。
            </p>
            <p class="muted" v-if="form.planning === 'ai'">
              配置密钥后，每条路线每天首次进入时自动请求一次规划，发送学习目标、时间、各项统计和最多
              10
              条薄弱内容。有记录时每七天随规划生成一次周诊断，后续规划会参考该诊断。手动重排另计一次。未配置或服务不可用时使用本地规划。自动生成主题课是独立开关。
            </p>
            <button class="soft" type="button" @click="picking = true">
              切换语言和等级
            </button>
            <div class="fields">
              <label
                >每日单词<input
                  type="number"
                  required
                  min="1"
                  max="40"
                  v-model.number="form.words" /></label
              ><label
                >每日语法<input
                  type="number"
                  required
                  min="1"
                  max="10"
                  v-model.number="form.grammar" /></label
              ><label
                >每日句子<input
                  type="number"
                  required
                  min="1"
                  max="30"
                  v-model.number="form.sentences" /></label
              ><label
                >目标时长（分钟）<input
                  type="number"
                  required
                  min="5"
                  max="180"
                  v-model.number="form.minutes"
              /></label>
            </div>
            <p class="muted">
              已完成项目会保留。每日单词 1–40 个、语法 1–10 个、句子 1–30
              句。已保存的主题课不变，新 AI 课按今日计划生成。
            </p>
            <label>学习目标<input required v-model="form.goal" /></label>
          </section>
          <section class="panel stack">
            <h2>
              AI 课程服务 · {{ s.settings.configured ? "已配置" : "未配置" }}
            </h2>
            <label
              >Base URL<input type="url" required v-model="form.url"
            /></label>
            <div class="fields">
              <label
                >API Key<input
                  type="password"
                  autocomplete="new-password"
                  v-model="key"
                  placeholder="留空保留原密钥" /></label
              ><label>模型名称<input required v-model="form.model" /></label>
            </div>
            <label
              ><input type="checkbox" v-model="clear" /> 清除 AI 密钥</label
            >
            <div class="stack">
              <label
                ><input type="checkbox" v-model="form.automatic" />
                此路线每天自动生成一课</label
              >
              <label
                >每日 AI 请求上限（所有路线合计）<input
                  type="number"
                  min="0"
                  max="100"
                  required
                  v-model.number="form.call_limit"
              /></label>
              <p class="muted">
                今日已请求 {{ s.settings.usage.calls }} 次 · 已报告
                {{ s.settings.usage.tokens }} tokens，{{
                  s.settings.usage.unreported
                }}
                次未报告。失败与重试也计次。设为 0
                暂停新请求。上限不包含独立语音服务，实际费用以服务商账单为准。
              </p>
              <p class="muted">
                开启并保存后，当天没有课程时立即尝试一次。以后进入此路线自动出课，失败可继续离线学习。出课会向服务商发送学习目标、历史内容、薄弱项、到期词汇和语法及近期成绩。单条讲解仅发送路线和选中原文，结果保存在本机。
              </p>
            </div>
            <p class="muted">
              各路线共用 AI
              和语音服务，仅填写可信服务地址。修改服务地址后需重新输入对应密钥。保存后可生成主题练习。
            </p>
          </section>
          <button class="primary big" :disabled="busy">保存设置</button>
        </form>
      </div>
      <div class="empty" v-else>
        <button v-if="!busy" @click="run(load)">重新连接</button>
      </div>
    </main>
    <footer>
      <button
        v-for="n in [0, 2, 3, 4, 9]"
        @click="n === 9 ? (menu = true) : go(n)"
        :class="{ blue: page === n }"
      >
        <component :is="n === 9 ? Menu : nav[n][1]" />{{
          n === 9 ? "更多" : n === 0 ? "首页" : nav[n][0].slice(0, 2)
        }}
      </button>
    </footer>
    <div class="toast" v-if="notice || (busy && !switching)">
      {{ notice || "正在处理，请稍候…" }}
    </div>
    <button
      v-if="playing && (detail || page === 9)"
      class="stop primary"
      @click="stop()"
    >
      <X />停止播放
    </button>
  </div>
</template>

<style scoped>
@media (min-width: 826px) {
  .homegrid.landing {
    grid-template-columns: minmax(0, 1fr);
  }
  .landing .rail {
    display: grid;
    grid-template-columns: 1.2fr 1fr;
    align-items: start;
  }
  .landing .rail:has(#daily-coach:empty) {
    grid-template-columns: 1fr;
  }
  .landing .rail > [role="status"] {
    grid-column: 1/-1;
  }
  .landing .supplemental-links {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }
  .landing .supplemental-links h2 {
    grid-column: 1/-1;
  }
  .landing .supplemental-links button {
    margin-top: 0;
    padding: 12px 0;
    gap: 4px;
  }
}
</style>
