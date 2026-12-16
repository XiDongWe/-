<script setup lang="ts">
import { ref, watch, onMounted } from "vue";
import { X, Upload } from "lucide-vue-next";
import { api } from "./store";
import { currentTrack } from "./tracks";
const emit = defineEmits<{ close: []; saved: [count: number] }>();
const modal = ref<HTMLDialogElement>(),
  text = ref(""),
  error = ref(""),
  busy = ref(false);
const preview = ref<{
  rows: { word: string; meaning: string; reading: string }[];
  errors: string[];
  skipped: number;
}>();
const examples = {
  ko: "하늘,天空\n구름,云",
  ja: "空,天空,そら\n雲,云,くも",
  en: "sky,天空,/skaɪ/\ncloud,云,/klaʊd/",
};
watch(text, () => {
  preview.value = undefined;
  error.value = "";
});
onMounted(() => modal.value?.showModal());
const mobile = !!window.HaruDevice;
async function file(event: Event) {
  const el = event.target as HTMLInputElement;
  const f = el.files?.[0];
  el.value = "";
  if (!f) return;
  error.value = "";
  preview.value = undefined;
  busy.value = true;
  try {
    if (f.size > 1000000) throw Error("文件超过 1 MB，请分批导入。");
    const value = new TextDecoder("utf-8", { fatal: true }).decode(
      await f.arrayBuffer(),
    );
    if (value.length > 250000) throw Error("文本超过 25 万字符，请分批导入。");
    text.value = value;
  } catch (e: any) {
    error.value =
      e instanceof TypeError ? "无法读取文件，请使用 UTF-8 编码。" : e.message;
  } finally {
    busy.value = false;
  }
}
async function submit() {
  if (busy.value) return;
  busy.value = true;
  error.value = "";
  try {
    const save = !!preview.value;
    const data = await api("cards/import", { text: text.value, save });
    if (save) emit("saved", data.rows.length);
    else preview.value = data;
  } catch (e: any) {
    error.value = e.message;
  } finally {
    busy.value = false;
  }
}
</script>
<template>
  <dialog
    class="imports"
    ref="modal"
    aria-label="导入词表"
    @cancel.prevent="!busy && emit('close')"
  >
    <div class="inside">
      <div class="between">
        <h2>导入词表</h2>
        <button aria-label="关闭导入" :disabled="busy" @click="emit('close')">
          <X />
        </button>
      </div>
      <p>
        导入到 <b class="blue">{{ currentTrack.title }}</b>，每次最多 1000
        个词。原词卡和进度保留。
      </p>
      <p class="muted">
        每行依次填单词、中文释义和可选读音。用英文逗号或制表符分隔，也可以从
        Excel 复制。词表保存在本机。导入词的朗读取决于系统语音，使用自定义 TTS
        时会向该服务发送朗读文本。
      </p>
      <input
        v-if="!mobile"
        type="file"
        aria-label="选择词表文件"
        :disabled="busy"
        accept=".csv,.tsv,.txt"
        @change="file"
      />
      <textarea
        maxlength="250000"
        aria-label="粘贴词表"
        :disabled="busy"
        v-model="text"
        :placeholder="examples[currentTrack.lang]"
        rows="5"
      />
      <template v-if="preview">
        <b
          >可导入 {{ preview.rows.length }} 个 · 跳过重复
          {{ preview.skipped }} 个 · 格式错误 {{ preview.errors.length }} 行</b
        >
        <div class="sample">
          <p class="err" v-for="msg in preview.errors.slice(0, 6)">{{ msg }}</p>
          <p v-for="r in preview.rows.slice(0, 5)">
            {{ r.word }}　{{ r.meaning }}　{{ r.reading }}
          </p>
          <small v-if="preview.rows.length > 5">仅展示前 5 个新词</small>
        </div>
      </template>
      <p class="err" role="alert" v-if="error">{{ error }}</p>
      <button
        class="primary"
        :disabled="
          busy ||
          !text.trim() ||
          !!(preview && (preview.errors.length || !preview.rows.length))
        "
        @click="submit"
      >
        <Upload />{{ preview ? "确认导入" : "预览导入" }}
      </button>
    </div>
  </dialog>
</template>
<style scoped>
.imports {
  margin: auto;
  width: min(550px, 94vw);
  border-radius: 20px;
  background: var(--card);
  color: var(--ink);
  max-height: 90vh;
}
.imports::backdrop {
  background: #10345388;
  backdrop-filter: blur(4px);
}
.inside {
  display: grid;
  gap: 15px;
  padding: 25px;
  font-size: 14px;
}
.inside > * {
  min-width: 0;
  overflow-wrap: anywhere;
}
textarea,
.sample {
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 12px;
  background: var(--hover);
  line-height: 1.7;
}
.err {
  color: #d66a38;
}
</style>
