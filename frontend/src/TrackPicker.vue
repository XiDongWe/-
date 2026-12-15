<script setup lang="ts">
import { computed, ref, onMounted } from "vue";
import {
  X,
  Check,
  GraduationCap,
  MessagesSquare,
  ArrowRight,
} from "lucide-vue-next";
import { choices, currentTrack, type Language } from "./tracks";
const emit = defineEmits<{ select: [string]; close: [] }>();
const modal = ref<HTMLDialogElement>();
const selected = ref(currentTrack.value);
const names = { ko: "韩语", ja: "日语", en: "英语" };
const icons = { ko: "한", ja: "あ", en: "Aa" };
const available = computed(() =>
  choices.value.filter((x) => x.lang === selected.value.lang),
);
function language(lang: Language) {
  selected.value =
    lang === currentTrack.value.lang
      ? currentTrack.value
      : choices.value.find((x) => x.lang === lang)!;
}
onMounted(() => modal.value?.showModal());
</script>
<template>
  <dialog
    class="picker"
    :data-scene="selected.lang"
    ref="modal"
    aria-label="选择学习路线"
    @click.self="emit('close')"
    @cancel.prevent="emit('close')"
  >
    <div class="sheet">
      <div class="between">
        <h2>选择学习路线</h2>
        <button aria-label="关闭" @click="emit('close')"><X /></button>
      </div>
      <div class="languages">
        <button
          v-for="(name, k) in names"
          :data-scene="k"
          :aria-label="name"
          :aria-pressed="selected.lang === k"
          @click="language(k)"
        >
          <strong>{{ icons[k] }}</strong>{{ name }}
        </button>
      </div>
      <section v-for="exam in [false, true]">
        <h3>
          <GraduationCap v-if="exam" /><MessagesSquare v-else />{{
            exam ? available.at(-1)?.track + " 备考" : "日常交流"
          }}
        </h3>
        <div class="levels">
          <button
            v-for="track in available.filter(
              (x) => (x.track !== '日常') === exam,
            )"
            :aria-pressed="selected.code === track.code"
            @click="selected = track"
          >
            {{ track.level }}<Check v-if="selected.code === track.code" />
          </button>
        </div>
      </section>
      <p class="muted">
        每条路线独立保存课程、错词和复习进度。内置课为原创示例，备考等级用于指导选材。
      </p>
      <button class="primary" @click="emit('select', selected.code)">
        进入{{ selected.title }}<ArrowRight />
      </button>
    </div>
  </dialog>
</template>
<style scoped>
.picker {
  margin: auto;
  width: min(510px, 94vw);
  border-radius: 20px;
  background: var(--card);
  color: var(--ink);
  max-height: 90vh;
}
.picker::backdrop {
  background: #152b4270;
  backdrop-filter: blur(5px);
}
.sheet {
  padding: 26px;
  display: grid;
  gap: 21px;
}
.languages,
.levels {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 9px;
}
.languages button,
.levels button {
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 11px 0;
  font-size: 15px;
}
.languages strong {
  font-size: 22px;
}
.languages button {
  flex-direction: column;
  gap: 2px;
}
button[aria-pressed="true"] {
  background: var(--tint);
  color: var(--blue);
  border-color: var(--blue);
  font-weight: 600;
}
h3 {
  font-size: 14px;
  margin-bottom: 10px;
}
h3 svg {
  color: var(--blue);
}
.muted {
  font-size: 13px;
  line-height: 1.7;
}
.primary {
  padding: 13px;
}
</style>
