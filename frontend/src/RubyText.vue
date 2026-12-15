<script lang="ts">
import { api } from "./store";
type Parts = [string, string][];
const cache = new Map<string, Promise<Parts>>();
let pending: {
  text: string;
  hint: string;
  key: string;
  resolve: (v: Parts) => void;
}[] = [];
function read(text: string, hint: string) {
  const key = JSON.stringify([text, hint]);
  if (!cache.has(key)) {
    if (cache.size >= 3000) cache.delete(cache.keys().next().value!);
    cache.set(
      key,
      new Promise((resolve) => {
        pending.push({ text, hint, key, resolve });
        if (pending.length === 1)
          queueMicrotask(async () => {
            const batch = pending;
            pending = [];
            while (batch.length) {
              const group = batch.splice(0, 80);
              try {
                const data: Parts[] = await api("kana", {
                  rows: group.map((r) => [r.text, r.hint]),
                });
                group.forEach((r, i) => r.resolve(data[i]));
              } catch {
                group.forEach((r) => {
                  cache.delete(r.key);
                  r.resolve([[r.text, ""]]);
                });
              }
            }
          });
      }),
    );
  }
  return cache.get(key)!;
}
</script>
<script setup lang="ts">
import { ref, watchEffect } from "vue";
import { currentTrack } from "./tracks";
const p = defineProps<{ text: string; hint?: string }>();
const parts = ref<Parts>([]);
watchEffect((onCleanup) => {
  const text = p.text;
  parts.value = [[text, ""]];
  if (currentTrack.value.lang !== "ja" || !/[一-鿿々]/.test(text)) return;
  let active = true;
  onCleanup(() => (active = false));
  read(text, p.hint || "").then((result) => {
    if (active) parts.value = result;
  });
});
</script>
<template>
  <template v-for="([base, kana], i) in parts" :key="i"
    ><ruby v-if="kana" lang="ja"
      >{{ base }}<rt>{{ kana }}</rt></ruby
    ><template v-else>{{ base }}</template></template
  >
</template>
<style scoped>
ruby {
  ruby-position: over;
  ruby-align: center;
  line-height: 1.9;
}
rt {
  font-size: max(0.49em, 10px);
  font-weight: 500;
  line-height: 1.15;
  letter-spacing: 0.025em;
  user-select: none;
}
</style>
