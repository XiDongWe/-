<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from "vue";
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
import RubyText from "./RubyText.vue";
import Recorder from "./Recorder.vue";
const p = defineProps<{
  compact?: boolean;
  section?: number;
  history?: boolean;
}>();
const emit = defineEmits<{ open: [number] }>();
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
  review?: { rating: number; reviews: number; due: string };
};
type Plan = Record<Kind, Item[]> & {
  reviewed?: Partial<Record<Kind, Item[]>>;
  day: string;
  targets: Record<Kind, number>;
};
const due = ref<Record<Kind, Item[]>>({
  words: [],
  grammar: [],
  sentences: [],
});
const reviewing = ref(false),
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
const kind = computed(() => kinds[(p.section || 2) - 2]);
const plan = ref<Plan>(),
  pastDays = ref<Plan[]>([]),
  date = ref(""),
  saving = ref(false),
  error = ref(""),
  loading = ref(true);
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
      ? due.value[kind.value]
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
    rows.value.find((x) => x.uid === selected.value) ||
    (!date.value && rows.value.find((x) => !x.done)) ||
    rows.value[0],
);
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
async function load() {
  try {
    const result: Plan = await api("daily", {});
    if (!alive) return;
    plan.value = result;
    await updateDue();
    if (!p.compact)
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
  targets.value = { ...plan.value.targets };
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
    if (next) selected.value = next.uid;
    else warn("已保存本条记录");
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
  <section class="panel dailyset" :class="{ mini: compact }">
    <div class="between">
      <h2>
        {{
          history
            ? "每日清单记录"
            : compact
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
      <div v-if="compact" class="tiles">
        <button
          v-for="(k, i) in kinds"
          :aria-label="'今日' + names[i]"
          @click="emit('open', i + 2)"
        >
          {{ names[i] }}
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
      <template v-else-if="history">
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
      <template v-else-if="active">
        <div class="tools">
          <button
            :disabled="saving"
            :class="reviewing ? 'primary' : 'soft'"
            :aria-pressed="reviewing"
            @click="switchMode"
          >
            {{ reviewing ? "返回今日清单" : "到期复习 · " + due[kind].length }}
          </button>
          <select v-if="!reviewing" v-model="date" aria-label="学习日期">
            <option value="">今天</option>
            <option value="bank">全部题库</option>
            <option value="generated">AI 课程库</option>
            <option v-for="d in pastDays" :value="d.day">{{ d.day }}</option>
          </select>
          <input type="search" placeholder="搜索原文或释义" v-model="query" />
          <label v-if="!browsing"
            ><input type="checkbox" v-model="weak" /> 薄弱项</label
          >
          <label><input type="checkbox" v-model="hidden" /> 隐藏释义</label>
          <span v-if="reviewing" class="muted"
            >剩余 {{ due[kind].length }} 条 · 最早到期优先</span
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
        <div class="studybox" v-if="current">
          <div class="between">
            <small
              >{{ current.source }} {{ current.repeat ? " · 复习" : "" }}</small
            >
            <div class="tools">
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
          <p v-if="currentTrack.lang !== 'ja' && current.reading" class="muted">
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
            <p v-if="current.rule">{{ current.rule }}</p></template
          >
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
                :class="current.review?.rating === i + 1 ? 'primary' : 'soft'"
                :disabled="saving"
                @click="rate(i + 1)"
              >
                {{ name }}
              </button></template
            >
          </div>
          <small v-if="current.review"
            >已评 {{ current.review.reviews }} 次 ·
            {{ ratings[current.review.rating - 1] }} ·
            {{ reviewing ? "原定复习" : "下次复习" }}
            {{ new Date(current.review.due).toLocaleString("zh-CN") }}</small
          >
        </div>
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
        <p class="muted" v-if="reviewing && !due[kind].length">
          当前没有到期内容。可以返回今日清单继续学习。
        </p>
        <p class="muted" v-else-if="!rows.length && !bankLoading">
          当前没有匹配的条目。
        </p>
        <div
          class="unit"
          v-for="x in rows"
          :key="x.uid"
          :class="{ active: current === x || playing === sound(x) }"
        >
          <input
            type="checkbox"
            v-model="picked"
            :value="x.uid"
            :aria-label="'选择 ' + x.text"
          />
          <button
            :title="'朗读 ' + x.text"
            @click="
              selected = x.uid;
              play([sound(x)], 1);
            "
          >
            <Volume2 />
          </button>
          <button
            class="line"
            @click="
              stop();
              selected = x.uid;
            "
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
          从今天起生效，已学项目会保留。优先使用当前路线，数量不足时从同语种其他等级补充，用完后安排复习。已保存的主题课保持原样。
        </p>
        <button class="primary" :disabled="saving">保存并调整今天</button>
      </form>
    </dialog>
  </section>
</template>
<style scoped>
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
