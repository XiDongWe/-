<script setup lang="ts">
import RubyText from "./RubyText.vue";
import { computed, ref, watch } from "vue";
import {
  Volume2,
  Play,
  Square,
  SkipBack,
  SkipForward,
  Check,
  ChevronRight,
  Headphones,
  Eye,
  EyeOff,
  Repeat,
  Mic2,
  AudioLines,
  Star,
  Search,
  Shuffle,
  BookOpen,
} from "lucide-vue-next";
import { api, useStudy, type Course, type Part } from "./store";
import { currentTrack } from "./tracks";
import { guide, openGuide } from "./hangul";
import {
  voice,
  voices,
  play,
  stop,
  playing,
  rate,
  repeat,
  warn,
} from "./player";
const props = defineProps<{
  courses: Course[];
  initial: Part;
  home: boolean;
  mode: string;
  remote: boolean;
}>();
const emit = defineEmits<{
  open: [Course, Part, number];
  mark: [Course, number];
  setup: [];
}>();
const tab = ref<Part>(props.initial),
  query = ref(""),
  hidden = ref(false),
  withExample = ref(false);
const labels = { words: "单词", grammar: "语法", reading: "句子" };
function items(c: Course, key: Part) {
  if (key === "words")
    return c.words.map((w, i) => ({
      c,
      i,
      title: w.ko,
      sub: w.zh,
      meta: w.pos,
      text: w.ko,
      extra: w.example.ko,
    }));
  if (key === "grammar")
    return c.grammar.map((g, i) => ({
      c,
      i,
      title: g.name,
      sub: g.meaning,
      meta: "语法",
      text: g.examples[0].ko,
      extra: g.examples
        .slice(1)
        .map((x) => x.ko)
        .join(" "),
    }));
  const sentences = [
    ...c.reading.lines,
    ...c.words.map((w) => w.example),
    ...c.grammar.flatMap((g) => g.examples),
  ];
  return sentences
    .map((x, i) => ({
      c,
      i,
      title: x.ko,
      sub: x.zh,
      meta: i < c.reading.lines.length ? "短文" : "例句",
      text: x.ko,
      extra: "",
    }))
    .filter(
      (row, i, list) => list.findIndex((r) => r.title === row.title) === i,
    );
}
type Row = ReturnType<typeof items>[number];
const all = computed(() =>
  props.courses
    .flatMap((c) => items(c, tab.value))
    .filter((r) =>
      props.mode === "收藏夹"
        ? r.c.state.favorite[r.i]?.on
        : props.mode === "错词本"
          ? r.c.state.mistake[r.i]?.on
          : true,
    ),
);
const rows = computed(() =>
  all.value.filter((r) =>
    (r.title + r.sub + r.c.topic).includes(query.value.trim()),
  ),
);
const counts = computed(() =>
  Object.keys(labels).map((k) =>
    props.courses.reduce((t, c) => t + items(c, k as Part).length, 0),
  ),
);
const key = (r: Row) => r.c.id + "-" + r.i;
const selection = ref<string[]>([]),
  index = ref(0);
const chosen = computed(() =>
  rows.value.filter((x) => selection.value.includes(key(x))),
);
const current = computed(() => rows.value[index.value] || rows.value[0]);
const list = ref<HTMLElement>();
watch(
  [
    tab,
    query,
    () => props.courses.map((c) => c.id + "-" + c.version).join(","),
  ],
  () => {
    stop();
    index.value = 0;
    selection.value = [];
    list.value?.scrollTo(0, 0);
  },
);
watch(tab, () => {
  query.value = "";
  withExample.value = false;
});
watch(playing, (t) => {
  if (guide.value) return;
  const i = rows.value.findIndex((x) => x.text === t || x.extra === t);
  if (t && i >= 0) {
    index.value = i;
    const el = list.value?.children[i] as HTMLElement;
    if (el && list.value) {
      const y = el.offsetTop;
      if (
        y < list.value.scrollTop ||
        y + el.offsetHeight > list.value.scrollTop + list.value.clientHeight
      )
        list.value.scrollTop = y;
    }
  }
});
function listen(rs: Row[]) {
  if (!rs.length) return warn("请先选择学习内容");
  play(
    rs.flatMap((r) =>
      withExample.value && r.extra
        ? [
            r.text,
            ...(tab.value === "grammar"
              ? r.c.grammar[r.i].examples.slice(1).map((x) => x.ko)
              : [r.extra]),
          ]
        : [r.text],
    ),
  );
}
function step(n: number) {
  index.value = (index.value + n + rows.value.length) % rows.value.length;
  listen([current.value]);
}
function selectAll() {
  selection.value =
    chosen.value.length === rows.value.length ? [] : rows.value.map(key);
}
function open(r: Row) {
  if (tab.value === "reading" && r.i >= r.c.reading.lines.length) {
    const offset = r.i - r.c.reading.lines.length;
    if (offset < r.c.words.length) return emit("open", r.c, "words", offset);
    let j = offset - r.c.words.length;
    for (let i = 0; i < r.c.grammar.length; i++) {
      j -= r.c.grammar[i].examples.length;
      if (j < 0) return emit("open", r.c, "grammar", i);
    }
  }
  emit("open", r.c, tab.value, r.i);
}
const test = ref(false),
  questions = ref<Row[]>([]),
  qindex = ref(0),
  choice = ref(""),
  options = ref<string[]>([]),
  score = ref(0);
const picks = ref<string[]>([]),
  saved = ref(false),
  saving = ref(false);
const store = useStudy();
async function saveTest() {
  saving.value = true;
  try {
    let starter: Course | undefined;
    if (!questions.value[0].c.id)
      starter =
        store.course ||
        (await api(
          questions.value[0].c.slot ? "starter?slot=1" : "starter",
          {},
        ));
    if (starter) store.course = starter;
    const result = await api(
      "listening",
      questions.value.map((r, n) => ({
        day: r.c.day,
        version: r.c.version || starter?.version,
        section: tab.value,
        item: r.i,
        choice: picks.value[n],
      })),
    );
    score.value = result.correct;
    saved.value = true;
    await store.home();
    if (!props.home) store.library = await api("library");
  } catch (e: any) {
    warn(e.message);
  } finally {
    saving.value = false;
  }
}
function next() {
  choice.value = "";
  const correct = questions.value[qindex.value];
  options.value = [
    correct.sub,
    ...Array.from(new Set(all.value.map((r) => r.sub)))
      .filter((x) => x !== correct.sub)
      .sort(() => Math.random() - 0.5)
      .slice(0, 3),
  ].sort(() => Math.random() - 0.5);
  play([correct.text]);
}
function startTest() {
  const pool = chosen.value.length ? chosen.value : rows.value;
  if (!pool.length || new Set(all.value.map((x) => x.sub)).size < 2)
    return warn("至少需要两种不同释义才能出题");
  questions.value = [...pool].sort(() => Math.random() - 0.5);
  test.value = true;
  saved.value = false;
  picks.value = [];
  qindex.value = score.value = 0;
  next();
}
</script>
<template>
  <section class="panel practice">
    <div class="practice-heading">
      <div v-if="home" class="tabs">
        <button
          v-for="(label, k, i) in labels"
          :class="{ active: tab === k }"
          @click="tab = k"
        >
          {{ label }} <small>{{ counts[i] }}</small>
        </button>
      </div>
      <h2 v-else><Headphones class="blue" />听读练习</h2>
      <button class="quiet" @click="hidden = !hidden">
        <Eye v-if="hidden" /><EyeOff v-else />{{ hidden ? "显示" : "隐藏" }}释义
      </button>
    </div>
    <label v-if="!home" class="search"
      ><Search /><input v-model="query" placeholder="搜索原文、中文或课程主题"
    /></label>
    <div v-if="current" class="deck">
      <div class="player">
        <div class="now">
          <div class="position">
            <span
              >{{ String(index + 1).padStart(2, "0") }} /
              {{ rows.length }}</span
            >
            {{ current.meta }}
            <button
              v-if="tab === 'words' && currentTrack.lang === 'ko'"
              class="phonetic-link"
              @click="openGuide(current.title, current.sub)"
            >
              <BookOpen />拼读图
            </button>
          </div>
          <strong
            :lang="currentTrack.lang"
            :class="{ phrase: current.title.length > 7 }"
            ><RubyText
              :text="current.title"
              :hint="tab === 'words' ? current.c.words[current.i].hanja : ''"
          /></strong>
          <p v-if="!hidden">
            {{ current.sub }}
            <small
              style="color: inherit"
              v-if="currentTrack.lang === 'en' && tab === 'words'"
              >　{{ current.c.words[current.i].hanja }}</small
            >
          </p>
          <p v-if="tab === 'grammar'" :lang="currentTrack.lang">
            <RubyText :text="current.text" />
          </p>
        </div>
        <div class="transport">
          <button title="上一条" @click="step(-1)">
            <SkipBack fill="currentColor" />
          </button>
          <button
            class="round"
            :title="playing ? '停止' : '播放当前条目'"
            @click="playing ? stop() : listen([current])"
          >
            <Square v-if="playing" fill="currentColor" /><Play
              v-else
              fill="currentColor"
            />
          </button>
          <button title="下一条" @click="step(1)">
            <SkipForward fill="currentColor" />
          </button>
        </div>
      </div>
      <div class="controls">
        <label
          ><Mic2 /><select v-model="voice" aria-label="发音人" @change="stop()">
            <option value="auto">{{ currentTrack.language }}女声</option>
            <option value="male">{{ currentTrack.language }}男声</option>
            <option v-if="remote" value="remote">TTS 发音人</option>
            <option v-for="v in voices" :value="v.voiceURI">
              {{ v.name }}
            </option>
          </select></label
        >
        <label
          ><AudioLines /><select
            v-model="rate"
            aria-label="语速"
            @change="stop()"
          >
            <option v-for="n in [0.5, 0.75, 1, 1.25, 1.5]" :value="n">
              {{ n }}×
            </option>
          </select></label
        >
        <label
          ><Repeat /><select
            v-model="repeat"
            aria-label="重复次数"
            @change="stop()"
          >
            <option v-for="n in [1, 2, 3, 5]" :value="n">{{ n }} 遍</option>
          </select></label
        >
        <label v-if="tab !== 'reading'"
          ><input type="checkbox" v-model="withExample" />{{
            tab === "words" ? "带例句" : "全部例句"
          }}</label
        >
      </div>
    </div>
    <div class="listhead" v-if="rows.length">
      <label
        ><input
          type="checkbox"
          aria-label="全选"
          :checked="chosen.length === rows.length"
          :indeterminate="chosen.length > 0 && chosen.length < rows.length"
          @change="selectAll"
        />全选
        <span v-if="chosen.length">· 已选 {{ chosen.length }}</span></label
      >
      <div class="flex gap-2">
        <button class="soft" @click="startTest"><Shuffle />听音选义</button>
        <button
          :class="chosen.length ? 'primary' : 'soft'"
          @click="playing ? stop() : listen(chosen.length ? chosen : rows)"
        >
          <Square v-if="playing" fill="currentColor" /><Play
            v-else
            fill="currentColor"
          />{{ playing ? "停止播放" : chosen.length ? "播放所选" : "全部播放" }}
        </button>
      </div>
    </div>
    <div class="rows" ref="list">
      <div
        class="entry"
        v-for="(r, i) in rows"
        :key="key(r)"
        :class="{ selected: index === i, checked: selection.includes(key(r)) }"
      >
        <input
          type="checkbox"
          v-model="selection"
          :value="key(r)"
          :aria-label="'选择 ' + r.title"
        />
        <button
          class="speak"
          :class="{ blue: index === i }"
          @click="
            index = i;
            listen([r]);
          "
          :title="'播放 ' + r.title"
        >
          <AudioLines v-if="playing === r.text" /><Volume2 v-else />
        </button>
        <button class="entrytext" @click="open(r)">
          <span :lang="currentTrack.lang"
            ><RubyText
              :text="r.title"
              :hint="tab === 'words' ? r.c.words[r.i].hanja : ''"
            />
            <small v-if="tab === 'words'">{{ r.meta }}</small></span
          ><span v-if="!hidden">{{ r.sub }}</span>
        </button>
        <Check
          class="green"
          v-if="
            r.c.state[tab][tab === 'reading' ? 0 : r.i] && tab !== 'reading'
          "
        />
        <button
          v-if="tab === 'words'"
          title="收藏单词"
          @click="emit('mark', r.c, r.i)"
        >
          <Star :class="r.c.state.favorite[r.i]?.on ? 'gold' : 'light'" />
        </button>
        <button title="查看详情" @click="open(r)">
          <ChevronRight class="light" />
        </button>
      </div>
    </div>
    <p v-if="!rows.length" class="empty">
      {{ query ? "没有匹配的内容" : "暂无学习内容" }}
    </p>
  </section>
  <Teleport to="body"
    ><div
      v-if="test"
      class="veil"
      @click.self="
        test = false;
        stop();
      "
    >
      <section class="panel dialog">
        <div class="flex justify-between">
          <h2>听音选义</h2>
          <button
            @click="
              test = false;
              stop();
            "
          >
            关闭
          </button>
        </div>
        <template v-if="qindex < questions.length">
          <p class="muted">
            第 {{ qindex + 1 }} / {{ questions.length }} 题 ·
            {{
              tab === "grammar"
                ? "听例句，选择语法含义"
                : "听原文，选择对应释义"
            }}
          </p>
          <button class="round mx-auto" @click="play([questions[qindex].text])">
            <Volume2 />
          </button>
          <button
            class="option"
            v-for="o in options"
            :class="{
              right: choice && o === questions[qindex].sub,
              wrong: o === choice && choice !== questions[qindex].sub,
            }"
            @click="
              if (!choice) {
                choice = o;
                if (o === questions[qindex].sub) score++;
              }
            "
          >
            {{ o }}
          </button>
          <p v-if="choice">
            <RubyText :text="questions[qindex].text" /> ·
            {{ questions[qindex].sub }}
          </p>
          <button
            class="primary"
            :disabled="!choice"
            @click="
              picks.push(choice);
              qindex++;
              if (qindex < questions.length) next();
              else stop();
            "
          >
            {{ qindex === questions.length - 1 ? "查看结果" : "下一题" }}
          </button> </template
        ><template v-else
          ><h2>答对 {{ score }} / {{ questions.length }} 题</h2>
          <p v-if="saved">已保存到学习统计。</p>
          <template v-else
            ><p v-if="!questions[0].c.id">保存成绩会将内置课设为今日课程。</p>
            <p v-if="tab === 'words'">保存后，答错的单词将加入错词本。</p>
            <button class="primary" :disabled="saving" @click="saveTest">
              保存成绩
            </button></template
          ></template
        >
      </section>
    </div></Teleport
  >
</template>
