<script setup lang="ts">
import { onMounted, onUnmounted, ref } from "vue";
import { init, use } from "echarts/core";
import { BarChart } from "echarts/charts";
import { TooltipComponent, GridComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { useStudy } from "./store";
use([BarChart, TooltipComponent, GridComponent, CanvasRenderer]);
const s = useStudy(),
  box = ref<HTMLElement>();
let cleanup = () => {};
onMounted(() => {
  const chart = init(box.value!);
  const days = Array.from({ length: 7 }, (_, i) =>
    new Date(Date.parse(s.today) + (i - 6) * 86400000)
      .toISOString()
      .slice(0, 10),
  );
  chart.setOption({
    grid: { top: 30, bottom: 32, left: 35, right: 12 },
    tooltip: { trigger: "axis" },
    xAxis: {
      type: "category",
      data: days.map((x) => x.slice(5)),
      axisLabel: { color: "#8994ab" },
    },
    yAxis: { type: "value", minInterval: 1, axisLabel: { color: "#8994ab" } },
    series: [
      {
        name: "分钟",
        type: "bar",
        barMaxWidth: 36,
        itemStyle: { color: "#496af3", borderRadius: [6, 6, 0, 0] },
        data: days.map(
          (d) =>
            +((s.days.find((x) => x.day === d)?.seconds || 0) / 60).toFixed(1),
        ),
      },
    ],
  });
  const ro = new ResizeObserver(() => chart.resize());
  ro.observe(box.value!);
  cleanup = () => {
    ro.disconnect();
    chart.dispose();
  };
});
onUnmounted(() => cleanup());
</script>
<template>
  <section class="panel">
    <h2>近七天学习时长 · 分钟</h2>
    <div ref="box" style="height: 260px"></div>
  </section>
</template>
