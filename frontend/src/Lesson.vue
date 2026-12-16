<script setup lang="ts">
import RubyText from "./RubyText.vue";
import { computed, ref, watch, onMounted, onUnmounted } from "vue";
import {
  Volume2,
  Star,
  BookmarkPlus,
  ArrowLeft,
  ArrowRight,
  Square,
} from "lucide-vue-next";
import { type Course, type Part } from "./store";
import { play, playing, stop, warn } from "./player";
import { currentTrack, tokens } from "./tracks";
import Recorder from "./Recorder.vue";
import { openGuide } from "./hangul";
const p = defineProps<{ c: Course; part: Part; i: number; busy: boolean }>();
const emit = defineEmits<{
  back: [];
  search: [string];
  move: [number];
  record: [string, number, number, number[]];
}>();
const w = computed(() => p.c.words[p.i]),
  g = computed(() => p.c.grammar[p.i]);

const autoRead = ref(localStorage.autoRead === "yes");
function toggleRead() {
  localStorage.autoRead = autoRead.value ? "yes" : "no";
  if (autoRead.value) play([w.value.ko], 1);
  else stop();
}
function shortcut(e: KeyboardEvent) {
  if (
    e.isComposing ||
    e.repeat ||
    document.querySelector("dialog[open],.veil") ||
    e.target instanceof HTMLInputElement ||
    e.target instanceof HTMLSelectElement ||
    e.altKey ||
    e.metaKey
  )
    return;
  if (e.key === "Escape") {
    emit("back");
    return;
  }
  if (p.part === "reading" || p.busy) return;
  if (e.ctrlKey && e.key.toLowerCase() === "d" && p.part === "words") {
    e.preventDefault();
    emit("record", "favorite", p.i, 0, []);
    return;
  }
  if (e.ctrlKey) return;
  if (e.key === "ArrowLeft" && p.i > 0) emit("move", p.i - 1);
  if (e.key === "ArrowRight" && p.i + 1 < count.value) emit("move", p.i + 1);
  if (/^[1-4]$/.test(e.key)) submit(+e.key);
  if (e.code === "Space" && p.part === "words") {
    e.preventDefault();
    play([w.value.ko], 1);
  }
}
onMounted(() => window.addEventListener("keydown", shortcut));
onUnmounted(() => window.removeEventListener("keydown", shortcut));
const mode = ref("原文"),
  term = ref(""),
  hint = ref(""),
  answers = ref<number[]>([]);
const questions = computed(() =>
  p.part === "grammar"
    ? [g.value.quiz]
    : p.part === "reading"
      ? p.c.reading.quiz
      : [],
);
const ix = computed(() => (p.part === "reading" ? 0 : p.i));
const last = computed(() => p.c.state[p.part][ix.value]);
const count = computed(() =>
  p.part === "words" ? p.c.words.length : p.c.grammar.length,
);
watch(
  () => [p.i, p.part],
  () => {
    answers.value = [];
    stop();
    if (autoRead.value && p.part === "words") play([w.value.ko], 1);
  },
  { immediate: true },
);
function submit(n: number) {
  if (questions.value.some((_, i) => answers.value[i] == null))
    return warn("请先完成练习题");
  emit("record", p.part, ix.value, n, answers.value);
}
function lookup(t: string, d: Record<string, string>) {
  const k = t.replace(/[^\p{L}\p{M}]/gu, "");
  term.value = t.replace(/^[^\p{L}\p{M}]+|[^\p{L}\p{M}]+$/gu, "");
  hint.value =
    t +
    " · " +
    (d[t] ||
      d[k] ||
      Object.entries(d).find(([key]) =>
        k.toLowerCase().startsWith(key.toLowerCase()),
      )?.[1] ||
      p.c.words.find((x) => k.toLowerCase().startsWith(x.ko.toLowerCase()))
        ?.zh ||
      "本句未提供这个词的注释");
}
</script>
<template>
  <section class="panel lesson">
    <div class="flex items-center justify-between">
      <button @click="emit('back')"><ArrowLeft />返回</button
      ><span class="muted">{{ c.topic }} · {{ c.day }}</span>
    </div>
    <template v-if="part === 'words'">
      <div class="centerword">
        <h1 :lang="currentTrack.lang">
          <RubyText :text="w.ko" :hint="w.hanja" />
        </h1>
        <button class="round" @click="play([w.ko])"><Volume2 /></button>
      </div>
      <h2>
        {{ w.zh }}
        <small
          >{{ w.pos }} · {{ w.level }}
          {{ currentTrack.lang === "ja" ? "" : w.hanja }}</small
        >
      </h2>
      <p>{{ w.note }}</p>
      <div class="between flex-wrap muted text-sm">
        <label
          ><input type="checkbox" v-model="autoRead" @change="toggleRead" />
          自动朗读</label
        >
        <span>空格播放 · ← → 切换 · 1–4 评分</span>
      </div>
      <p class="muted text-sm" v-if="last?.due">
        已评 {{ last.reviews }} 次 · 下次复习
        {{ new Date(last.due).toLocaleString("zh-CN") }}
      </p>
      <div class="flex flex-wrap gap-3">
        <button
          v-if="currentTrack.lang === 'ko'"
          class="soft"
          @click="openGuide(w.ko, w.zh)"
        >
          拼读图
        </button>
        <button class="soft" @click="emit('record', 'favorite', i, 0, [])">
          <Star :class="{ gold: c.state.favorite[i]?.on }" />{{
            c.state.favorite[i]?.on ? "已收藏" : "收藏"
          }}
        </button>
        <button class="soft" @click="emit('record', 'mistake', i, 0, [])">
          <BookmarkPlus />{{
            c.state.mistake[i]?.on ? "移出错词本" : "加入错词本"
          }}
        </button>
        <button class="soft" @click="play([w.ko, w.example.ko])">
          单词 + 例句
        </button>
        <Recorder :text="w.ko" />
      </div>
      <h3>常用搭配</h3>
      <p v-for="x in w.pairs">{{ x }}</p>
      <h3>例句</h3>
      <button class="ko" @click="play([w.example.ko])">
        <RubyText :text="w.example.ko" /> <Volume2 />
      </button>
      <p>{{ w.example.zh }}</p>
    </template>
    <template v-else-if="part === 'grammar'">
      <h1><RubyText :text="g.name" />　{{ g.meaning }}</h1>
      <p
        v-for="(text, label) in {
          接续规则: g.rule,
          使用场景: g.scene,
          详细解释: g.detail,
          词形变化: g.change,
          常见错误: g.error,
          相似语法: g.compare,
        }"
      >
        <b>{{ label }}　</b>{{ text }}
      </p>
      <h3>
        例句
        <button class="soft" @click="play(g.examples.map((x) => x.ko))">
          全部播放
        </button>
      </h3>
      <div v-for="x in g.examples">
        <button class="ko" @click="play([x.ko])">
          <RubyText :text="x.ko" /> <Volume2 />
        </button>
        <p>{{ x.zh }}</p>
      </div>
    </template>
    <template v-else>
      <h1>{{ c.reading.title }}</h1>
      <div class="flex gap-2 flex-wrap">
        <button
          v-for="m in ['原文', '双语', '逐句解析']"
          :class="mode === m ? 'primary' : 'soft'"
          @click="mode = m"
        >
          {{ m }}
        </button>
        <button
          class="soft"
          @click="playing ? stop() : play(c.reading.lines.map((x) => x.ko))"
        >
          <Square v-if="playing" /><Volume2 v-else />{{
            playing ? "停止" : "全文朗读"
          }}
        </button>
      </div>
      <p class="hint">
        {{ hint || "点击原文查义，点击喇叭听句子。" }}
        <button
          v-if="term"
          class="blue inline-flex"
          @click="emit('search', term)"
        >
          查词 ↗
        </button>
      </p>
      <div v-for="(line, n) in c.reading.lines" :class="{ highlight: n === i }">
        <div
          class="ko flex-wrap"
          :style="{ gap: currentTrack.lang === 'ja' ? '1px' : '7px' }"
        >
          <button
            v-for="t in tokens(line.ko)"
            @click="lookup(t, line.glossary)"
          >
            <RubyText :text="t" />
          </button>
          <button @click="play([line.ko])"><Volume2 /></button>
        </div>
        <p v-if="mode !== '原文'">{{ line.zh }}</p>
        <p class="muted" v-if="mode === '逐句解析'">
          <RubyText :text="line.chunks" /><br />{{ line.analysis }}
        </p>
      </div>
    </template>
    <h3 v-if="questions.length">
      随堂练习 <span v-if="last" class="blue">上次 {{ last.score }} 分</span>
    </h3>
    <div v-for="(q, n) in questions">
      <b>{{ q.question }}</b>
      <button
        class="option"
        v-for="(opt, j) in q.options"
        :class="{
          right: answers[n] != null && j === q.answer,
          wrong: answers[n] === j && j !== q.answer,
        }"
        @click="answers[n] = j"
      >
        <RubyText
          v-if="currentTrack.lang === 'ja' && /[ぁ-ヿ]/.test(opt)"
          :text="opt"
        /><template v-else>{{ opt }}</template>
      </button>
      <p v-if="answers[n] != null">{{ q.why }}</p>
    </div>
    <button
      v-if="part === 'reading'"
      class="primary"
      :disabled="busy"
      @click="submit(0)"
    >
      提交并完成阅读
    </button>
    <template v-else>
      <h3>掌握程度 · {{ i + 1 }} / {{ count }}</h3>
      <div class="ratings">
        <button
          v-for="(r, n) in ['不认识', '模糊', '认识', '熟练']"
          :disabled="busy"
          :class="last?.rating === n + 1 ? 'primary' : 'soft'"
          @click="submit(n + 1)"
        >
          {{ r }}
        </button>
      </div>
      <div class="flex justify-between">
        <button :disabled="!i" @click="emit('move', i - 1)">
          <ArrowLeft />上一项</button
        ><button :disabled="i >= count - 1" @click="emit('move', i + 1)">
          下一项<ArrowRight />
        </button>
      </div>
    </template>
  </section>
</template>
