<script setup lang="ts">
import RubyText from "./RubyText.vue";
import { computed, ref, watch, onMounted, onUnmounted, nextTick } from "vue";
import {
  Headphones,
  X,
  Play,
  Square,
  Volume2,
  ArrowRight,
  Check,
} from "lucide-vue-next";
import type { OfflineCourse } from "./store";
import Recorder from "./Recorder.vue";
import { currentTrack, locales } from "./tracks";
import { play, playing, stop, rate, repeat, notice } from "./player";
const props = defineProps<{
  courses: OfflineCourse[];
  topic?: string;
  canChoose: boolean;
}>();
const emit = defineEmits<{ close: []; select: [c: OfflineCourse] }>();
const dialog = ref<HTMLDialogElement>(),
  list = ref<HTMLElement>();
const selected = ref(
  props.courses.find(
    (c) => c.topic === props.topic && c.track === currentTrack.value.code,
  ) || props.courses[0],
);
const scope = ref("全部等级"),
  tab = ref("句子"),
  hide = ref(false),
  blind = ref(false),
  picked = ref<number[]>([]),
  gap = ref(2);
const filter = computed(() =>
  props.courses.filter(
    (c) => scope.value === "全部等级" || c.title === scope.value,
  ),
);
const levels = [...new Set(props.courses.map((c) => c.title))];
const rows = computed(() => {
  const c = selected.value;
  if (tab.value === "单词")
    return c.words.map((w) => ({ ko: w.ko, zh: w.zh, hint: w.hanja }));
  if (tab.value === "语法")
    return c.grammar.flatMap((g) =>
      g.examples.map((x) => ({ ...x, hint: g.name + " · " + g.meaning })),
    );
  return c.reading.lines.map((x) => ({ ko: x.ko, zh: x.zh, hint: "" }));
});
const active = ref(0);
function select(c: OfflineCourse) {
  selected.value = c;
  reset();
}
function reset() {
  stop();
  picked.value = [];
  active.value = 0;
  if (list.value) list.value.scrollTop = 0;
}
watch(scope, () => select(filter.value[0]));
watch(tab, reset);
watch([rate, repeat, gap], stop);
watch(playing, async (text) => {
  const n = rows.value.findIndex((x) => x.ko === text);
  if (n < 0) return;
  active.value = n;
  await nextTick();
  list.value?.children[n]?.scrollIntoView({ block: "nearest" });
});
function listen(start: number, all: boolean) {
  if (all && picked.value.length) {
    play(
      rows.value.filter((_, i) => picked.value.includes(i)).map((r) => r.ko),
      repeat.value,
      gap.value * 1000 + 250,
    );
    return;
  }
  active.value = start;
  play(
    rows.value.slice(start, all ? undefined : start + 1).map((r) => r.ko),
    repeat.value,
    gap.value * 1000 + 250,
  );
}
onMounted(() => dialog.value?.showModal());
onUnmounted(stop);
</script>
<template>
  <dialog
    ref="dialog"
    class="room"
    aria-label="听读练习室"
    @cancel.prevent="emit('close')"
    @click.self="emit('close')"
  >
    <div class="inside">
      <div class="between">
        <h2><Headphones class="blue" />听读练习室</h2>
        <button aria-label="关闭练习室" @click="emit('close')"><X /></button>
      </div>
      <div class="columns">
        <section class="shelf">
          <select aria-label="筛选等级" v-model="scope">
            <option>全部等级</option>
            <option v-for="l in levels">{{ l }}</option>
          </select>
          <div class="topics">
            <button
              v-for="c in filter"
              :key="c.track + c.slot"
              :aria-pressed="
                c.topic === selected.topic && c.track === selected.track
              "
              @click="select(c)"
            >
              <small>{{ c.title.replace(/^.* · /, "") }}</small>{{ c.topic }}
            </button>
          </div>
        </section>
        <section class="studio">
          <div class="between">
            <div>
              <small>{{ selected.title }}</small>
              <h2>{{ selected.topic }}</h2>
            </div>
            <button
              v-if="canChoose && selected.available && topic !== selected.topic"
              class="soft"
              @click="emit('select', selected)"
            >
              选作今日预习<ArrowRight />
            </button>
            <small
              v-else-if="
                topic === selected.topic && selected.track === currentTrack.code
              "
              ><Check />当前主题</small
            >
          </div>
          <div class="between">
            <div class="modes">
              <button
                v-for="name in ['单词', '语法', '句子']"
                :aria-pressed="tab === name"
                @click="tab = name"
              >
                {{ name }}
              </button>
            </div>
            <div class="flex gap-2 flex-wrap">
              <label><input type="checkbox" v-model="blind" /> 盲听</label>
              <label v-if="!blind"
                ><input type="checkbox" v-model="hide" /> 隐藏译文</label
              >
            </div>
          </div>
          <div class="console">
            <button
              class="primary"
              @click="playing ? stop() : listen(active, true)"
            >
              <Square v-if="playing" /><Play v-else />{{
                playing
                  ? "停止"
                  : picked.length
                    ? "播放所选 (" + picked.length + ")"
                    : "从这里连播"
              }}
            </button>
            <select v-model.number="rate" aria-label="语速">
              <option v-for="r in [0.5, 0.75, 1, 1.25, 1.5]" :value="r">
                {{ r }}×
              </option>
            </select>
            <select v-model.number="repeat" aria-label="重复次数">
              <option v-for="r in [1, 2, 3, 5]" :value="r">{{ r }} 遍</option>
            </select>
            <select v-model.number="gap" aria-label="跟读间隔">
              <option v-for="r in [0, 2, 4, 6]" :value="r">
                {{ r ? "留白 " + r + " 秒" : "不留白" }}
              </option>
            </select>
          </div>
          <div class="lines" ref="list">
            <div class="line" v-for="(r, i) in rows" :key="i">
              <input
                type="checkbox"
                v-model="picked"
                :value="i"
                @change="stop()"
                :aria-label="'选中第 ' + (i + 1) + ' 条'"
              />
              <button :aria-pressed="i === active" @click="listen(i, false)">
                <Volume2 /><span v-if="blind">第 {{ i + 1 }} 条 · 点击试听</span
                ><span v-else
                  ><small
                    v-if="
                      r.hint &&
                      !hide &&
                      !(tab === '单词' && currentTrack.lang === 'ja')
                    "
                    >{{ r.hint }}</small
                  ><strong :lang="locales[currentTrack.lang]"
                    ><RubyText
                      :text="r.ko"
                      :hint="tab === '单词' ? r.hint : ''" /></strong
                  ><span v-if="!hide">{{ r.zh }}</span></span
                >
              </button>
            </div>
          </div>
          <div class="between">
            <Recorder v-if="rows[active]" :text="rows[active].ko" />
            <p class="muted">
              {{ notice || "勾选内容可集中跟读。自由练习不计入今日进度。" }}
            </p>
            <button
              class="quiet"
              v-if="picked.length"
              @click="
                stop();
                picked = [];
              "
            >
              清空选择
            </button>
          </div>
        </section>
      </div>
    </div>
  </dialog>
</template>
<style scoped>
.line {
  display: flex;
  align-items: center;
  gap: 9px;
  padding-left: 2px;
}
.line button {
  flex: 1;
  min-width: 0;
}
.line button > span {
  min-width: 0;
}
.studio .between {
  flex-wrap: wrap;
  gap: 6px;
}
.room {
  display: block;
  margin: auto;
  width: min(930px, 96vw);
  background: var(--card);
  color: var(--ink);
  border-radius: 22px;
  max-height: 94vh;
}
.room::backdrop {
  background: #14395377;
  backdrop-filter: blur(5px);
}
.inside {
  padding: 24px;
}
.columns {
  display: grid;
  grid-template-columns: 215px minmax(0, 1fr);
  gap: 24px;
  margin-top: 19px;
  height: min(550px, 72vh);
}
.studio,
.shelf,
.topics,
.lines {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-height: 0;
}
.topics,
.lines {
  overflow: auto;
  padding-right: 4px;
  overscroll-behavior: contain;
}
.lines {
  flex: 1;
}
.studio {
  gap: 15px;
}
small,
label,
.muted {
  font-size: 13px;
  color: var(--sub);
}
small {
  display: flex;
  align-items: center;
  gap: 3px;
}
svg {
  width: 18px;
  flex-shrink: 0;
}
.topics button,
.lines button {
  text-align: left;
  align-items: flex-start;
  justify-content: start;
  gap: 3px;
  flex-direction: column;
  padding: 11px 14px;
  border-radius: 12px;
  font-size: 15px;
}
button:hover {
  color: var(--blue);
}
button[aria-pressed="true"] {
  background: var(--tint);
  color: var(--blue);
}
.lines button {
  flex-direction: row;
  gap: 12px;
  border: 1px solid var(--line);
  line-height: 1.6;
}
strong {
  display: block;
  font-size: 18px;
  overflow-wrap: anywhere;
}
.lines span span {
  color: var(--sub);
  font-size: 14px;
}
.console,
.modes {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}
.modes button,
select {
  padding: 6px 10px;
  border-radius: 9px;
  font-size: 14px;
}
select {
  background: var(--card);
  color: var(--ink);
  border: 1px solid var(--line);
}
@media (max-width: 740px) {
  .inside {
    padding: 15px;
  }
  .columns {
    height: 76vh;
    grid-template-columns: 1fr;
    grid-template-rows: auto minmax(0, 1fr);
    gap: 12px;
  }
  .topics {
    flex-direction: row;
    white-space: nowrap;
  }
  .topics button {
    flex-shrink: 0;
    padding: 5px 9px;
  }
  .studio {
    gap: 8px;
  }
  .console > * {
    font-size: 12px;
    padding: 6px;
  }
  .muted {
    font-size: 12px;
  }
}
</style>
