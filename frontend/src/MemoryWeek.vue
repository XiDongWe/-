<script setup lang="ts">
import { ref, onMounted } from "vue";
import { api, useStudy } from "./store";
import type { Review } from "./memory";
const s = useStudy();
const keys = ["words", "grammar", "sentences"] as const;
type Kind = (typeof keys)[number];
type Item = {
  uid: string;
  text: string;
  review?: Review;
  done?: boolean;
  repeat?: boolean;
};
type Report = { day: string; text: string };
type Plan = Record<Kind, Item[]> & {
  day: string;
  reviewed?: Partial<Record<Kind, Item[]>>;
  coach?: { weekly?: Report };
};
const kinds = ref(
  keys.map((key, i) => ({
    key,
    name: ["单词", "语法", "句子"][i],
    total: 0,
    clear: 0,
    weak: 0,
  })),
);
const loading = ref(true),
  error = ref(""),
  weekly = ref<Report>(),
  examples = ref<string[]>([]),
  trained = ref(0);
const shift = (day: string, n: number) =>
  new Date(Date.parse(day) + n * 86400000).toISOString().slice(0, 10);
const forecast = ref<number[]>(Array(7).fill(0));
const suggestion = ref("");
onMounted(async () => {
  try {
    const history: Plan[] = await api("daily/history");
    const start = shift(s.today, -6);
    const latest = new Map<string, Review>();
    const trouble = new Map<string, { text: string; count: number }>();
    for (const p of history) {
      const report = p.coach?.weekly;
      if (!weekly.value && report && report.day >= start) weekly.value = report;
      for (const k of kinds.value) {
        for (const x of [...p[k.key], ...(p.reviewed?.[k.key] || [])]) {
          if (!x.done || !x.review) continue;
          const r = x.review;
          if (!latest.has(x.uid)) latest.set(x.uid, r);
          if (p.day < start) continue;
          trained.value++;
          const ok = (r.first ?? r.rating) >= 3;
          if (x.repeat) {
            k.total++;
            if (ok) k.clear++;
          }
          if (!ok) {
            k.weak++;
            trouble.set(x.uid, {
              text: x.text,
              count: 1 + (trouble.get(x.uid)?.count || 0),
            });
          }
        }
      }
    }
    for (const r of latest.values()) {
      const day = new Date(Date.parse(r.due) + 28800000)
        .toISOString()
        .slice(0, 10);
      const offset = Math.max(
        0,
        (Date.parse(day) - Date.parse(s.today)) / 86400000,
      );
      if (offset < 7) forecast.value[offset]++;
    }
    examples.value = [...trouble.values()]
      .sort((a, b) => b.count - a.count)
      .slice(0, 4)
      .map((t) => t.text);
    const focus = [...kinds.value].sort((a, b) => b.weak - a.weak)[0];
    const exercise = {
      words: "听音回想词义，再遮住原文拼写",
      grammar: "替换例句里的主语或动词，自己造句",
      sentences: "先盲听跟读，再听写整句",
    }[focus.key];
    suggestion.value = focus.weak
      ? "前两天优先练" +
        focus.name +
        "，" +
        exercise +
        "。第 3–5 天混合新旧内容，第 6–7 天不看提示再测薄弱项，记录独立想起的条数。"
      : "每天先复习到期内容，再学新内容。周末抽查学过的词句，先回想再核对。";
  } catch {
    error.value = "暂时无法读取清单，请重新进入统计页。";
  } finally {
    loading.value = false;
  }
});
</script>
<template>
  <section class="panel stack memory-week">
    <h2>记忆周报 · 每日清单</h2>
    <p v-if="loading">正在整理复习记录…</p>
    <p v-else-if="error">{{ error }}</p>
    <template v-else>
      <p class="muted">
        近 7 天 · 复习时首次选「认识」或「熟练」的条数 / 复习条数
      </p>
      <div class="metrics">
        <div v-for="k in kinds" :key="k.key">
          <small>{{ k.name }}</small
          ><strong>{{
            k.total ? k.clear + " / " + k.total : "暂无记录"
          }}</strong>
        </div>
      </div>
      <p v-if="examples.length" class="examples">
        需要巩固 · {{ examples.join("　/　") }}
      </p>
      <p><b>未来七天复习量</b> · 今天含积压，按当前排期估算</p>
      <div class="forecast">
        <div v-for="(n, i) in forecast" :key="i">
          <b>{{ n }}</b
          ><i
            :style="{
              height: 4 + (46 * n) / Math.max(1, ...forecast) + 'px',
              opacity: n ? 1 : 0.18,
            }"
          /><small>{{
            i ? shift(s.today, i).slice(5).replace("-", "/") : "今天"
          }}</small>
        </div>
      </div>
      <div class="summary" v-if="weekly">
        <b>AI 周诊断 · {{ weekly.day }} 起</b>
        <p>{{ weekly.text }}</p>
      </div>
      <div class="summary" v-else>
        <b>本地建议</b>
        <p>
          {{
            trained
              ? suggestion
              : "先完成一组单词、语法或句子。到期再练后，这里会显示首次回想表现。"
          }}
        </p>
        <small
          >启用 AI 自适应规划后，有学习记录时会随每日计划请求周诊断。</small
        >
      </div>
    </template>
  </section>
</template>
<style scoped>
.memory-week {
  overflow-wrap: anywhere;
}
.metrics,
.forecast {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
}
.metrics div,
.summary {
  border-radius: 14px;
  padding: 12px;
  background: rgba(255, 255, 255, 0.62);
}
.metrics strong {
  display: block;
  font-size: clamp(13px, 2vw, 17px);
}
.forecast {
  grid-template-columns: repeat(7, minmax(0, 1fr));
  text-align: center;
  align-items: end;
}
.forecast i {
  display: block;
  width: 55%;
  background: currentColor;
  border-radius: 6px;
  margin: 6px auto;
  color: var(--brand, #3678ab);
}
.forecast small {
  font-size: 11px;
  white-space: nowrap;
}
.summary p {
  line-height: 1.75;
  margin: 6px 0;
  white-space: pre-line;
}
@media (max-width: 520px) {
  .metrics div {
    padding: 9px 5px;
    text-align: center;
  }
}
</style>
