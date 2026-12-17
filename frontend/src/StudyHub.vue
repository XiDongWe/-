<script setup lang="ts">
import { computed } from "vue";
import {
  ArrowLeft,
  ArrowLeftRight,
  Search,
  ListFilter,
  History,
  Headphones,
  SlidersHorizontal,
  BookOpen,
  Mic,
  Layers,
  Archive,
} from "lucide-vue-next";
import { currentTrack as route } from "./tracks";
const p = defineProps<{
  index: number;
  total: number;
  finished: number;
  due: number;
  target: number;
  busy: boolean;
  progress?: { total: number; learned: number };
}>();
const emit = defineEmits<{ run: [action: string] }>();
const info = computed(
  () =>
    [
      {
        title: "背单词",
        unit: "词",
        learn: "学习新词",
        action: "单词听写",
        cover: { ko: "한", ja: "あ", en: "Aa" }[route.value.lang],
        name: "单词",
      },
      {
        title: "学语法",
        unit: "项",
        learn: "学习语法",
        action: "例句听辨",
        cover: "文",
        name: "语法",
      },
      {
        title: "练句子",
        unit: "句",
        learn: "学习句子",
        action: "听句选义",
        cover: "“ ”",
        name: "句子",
      },
    ][p.index],
);
const percent = computed(() =>
  p.progress?.total
    ? Math.floor((100 * p.progress.learned) / p.progress.total)
    : 0,
);
</script>
<template>
  <div class="hub">
    <div class="heading">
      <button class="quiet" @click="emit('run', 'back')">
        <ArrowLeft />首页
      </button>
      <h2>{{ info.title }}</h2>
      <button
        class="lookup"
        @click="emit('run', index === 0 ? 'dictionary' : 'list')"
      >
        <Search />{{ index === 0 ? "查词" : "查询" + info.name }}
      </button>
    </div>
    <section class="bookplan">
      <div class="cover">
        <span>HARU</span><strong>{{ info.cover }}</strong
        ><b>{{ route.level }}</b>
      </div>
      <div class="bookdata">
        <h2>{{ route.title }} · {{ info.name }}</h2>
        <p>
          每日 {{ target }} {{ info.unit }}
          <template v-if="progress">
            · 预计还需
            {{ Math.ceil((progress.total - progress.learned) / target) }}
            天</template
          >
        </p>
        <div class="actions">
          <button class="soft" @click="emit('run', 'track')">
            <ArrowLeftRight />更换{{ index === 0 ? "词书" : "路线" }}
          </button>
          <button class="soft" @click="emit('run', 'adjust')">
            <SlidersHorizontal />调整计划
          </button>
        </div>
      </div>
      <div v-if="progress" class="book-status">
        <div class="progress"><i :style="{ width: percent + '%' }" /></div>
        <div class="between">
          <span>本级已学 {{ percent }}%</span
          ><span
            >{{ progress.learned }} / {{ progress.total }} {{ info.unit }}</span
          >
        </div>
      </div>
    </section>
    <section class="today">
      <div class="between">
        <h2>今日计划</h2>
        <button class="quiet" @click="emit('run', 'list')">
          <ListFilter />查询清单
        </button>
      </div>
      <p v-if="total < target" class="muted">
        本级新内容不足，今天共 {{ total }} {{ info.unit }}，不跨级补充。
      </p>
      <div class="numbers">
        <div>
          <strong>{{ due }}</strong> {{ info.unit }}
          <p>待复习</p>
          <button
            class="review"
            :disabled="busy || !due"
            @click="emit('run', 'review')"
          >
            {{ due ? "复习" + info.name : "暂无复习" }}
          </button>
        </div>
        <div>
          <strong>{{ total - finished }}</strong> {{ info.unit }}
          <p>待学习</p>
          <button
            class="primary"
            :disabled="busy || finished === total"
            @click="emit('run', 'learn')"
          >
            {{
              total === finished
                ? total
                  ? "今日已完成"
                  : "本级已学完"
                : finished
                  ? "继续学习"
                  : info.learn
            }}
          </button>
        </div>
      </div>
      <div class="shortcuts">
        <button @click="emit('run', 'list')">
          <BookOpen />{{ info.name }}清单
        </button>
        <button :disabled="!total" @click="emit('run', 'listen')">
          <Headphones />{{ info.action }}
        </button>
        <button @click="emit('run', 'history')"><History />学习记录</button>
        <button v-if="index === 0" @click="emit('run', 'cards')">
          <Layers />分级词卡
        </button>
        <button v-else @click="emit('run', 'read')">
          <Mic />{{ index === 1 ? "例句跟读" : "句子跟读" }}
        </button>
        <button @click="emit('run', 'archive')"><Archive />课程归档</button>
      </div>
    </section>
  </div>
</template>
<style scoped>
.hub {
  max-width: 860px;
  width: 100%;
  margin: auto;
  display: grid;
  gap: 20px;
}
.heading,
.actions,
.lookup,
.shortcuts button {
  display: flex;
  align-items: center;
  gap: 12px;
}
.heading h2 {
  font-size: 23px;
  margin: 0;
}
.lookup {
  margin-left: auto;
  color: var(--sub);
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 30px;
  padding: 11px 22px;
  min-width: clamp(130px, 32%, 270px);
}
.hub section {
  background: var(--card);
  border: 1px solid var(--line);
  box-shadow: 0 10px 36px #193d6710;
  border-radius: 24px;
  padding: clamp(18px, 3vw, 34px);
}
.hub .bookplan {
  display: grid;
  grid-template-columns: auto 1fr;
  align-items: center;
  gap: 20px 26px;
  background: linear-gradient(108deg, var(--card) 46%, var(--hover));
}
.cover {
  width: 100px;
  height: 132px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  border-radius: 5px 12px 12px 5px;
  background: linear-gradient(
    155deg,
    var(--blue),
    color-mix(in srgb, var(--blue), #183952 45%)
  );
  box-shadow:
    inset 7px 0 #0001,
    inset 0 -5px #fff9,
    0 7px 15px #15466820;
  color: white;
  padding: 12px 15px 16px;
}
.cover span {
  letter-spacing: 3px;
  font-size: 10px;
}
.cover strong {
  font: 700 36px Georgia;
}
.cover b {
  font-size: 12px;
}
.bookdata h2,
.today h2 {
  font-size: 20px;
  margin: 0;
}
.bookdata p,
.numbers p,
.book-status {
  color: var(--sub);
}
.bookdata p {
  margin: 10px 0 18px;
}
.actions {
  flex-wrap: wrap;
  gap: 8px;
}
.actions button {
  font-size: 13px;
}
.book-status {
  grid-column: 1/-1;
  font-size: 13px;
}
.book-status .progress {
  margin: 0 0 10px;
  height: 6px;
}
.numbers {
  display: grid;
  grid-template-columns: 1fr 1fr;
  text-align: center;
  gap: 20px;
  margin: 22px 0 28px;
}
.numbers strong {
  font-size: clamp(38px, 4vw, 60px);
  line-height: 1.15;
  font-weight: 750;
}
.numbers p {
  margin: 5px 0 18px;
}
.numbers button {
  border-radius: 30px;
  padding: 13px 18px;
  width: min(100%, 265px);
  font-size: 16px;
  font-weight: 600;
}
.review {
  background: #b65a10;
  color: white;
}
.shortcuts {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  border-top: 1px dashed var(--line);
  padding-top: 18px;
  gap: 5px;
}
.shortcuts button {
  flex-direction: column;
  padding: 10px 0;
  border-radius: 14px;
  font-size: 13px;
  gap: 8px;
}
.shortcuts button:hover,
.lookup:hover {
  background: var(--tint);
}
.shortcuts svg {
  width: 24px;
  height: 24px;
  color: var(--blue);
}
@media (max-width: 560px) {
  .cover {
    display: none;
  }
  .hub .bookplan {
    grid-template-columns: 1fr;
  }
  .shortcuts {
    grid-template-columns: repeat(3, 1fr);
  }
  .heading h2 {
    font-size: 18px;
  }
  .numbers {
    gap: 8px;
  }
  .numbers button {
    padding: 12px 4px;
    font-size: 14px;
  }
  .lookup {
    padding: 9px 12px;
    min-width: 0;
  }
}
@supports not (color: color-mix(in srgb, red, blue)) {
  .cover { background: linear-gradient(155deg, var(--blue), #183952); }
}
</style>
