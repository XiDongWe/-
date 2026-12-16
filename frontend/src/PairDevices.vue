<script setup lang="ts">
import { ref, onUnmounted } from "vue";
import { Smartphone, RefreshCw } from "lucide-vue-next";
import { api } from "./store";
const mobile = !!window.HaruDevice;
const busy = ref(false),
  active = ref(false),
  address = ref(""),
  pass = ref(""),
  addresses = ref<string[]>([]),
  note = ref(""),
  expires = ref(0);
let timer: number | undefined,
  alive = true;
function finish() {
  active.value = false;
  pass.value = "";
  clearInterval(timer);
}
async function cancel() {
  finish();
  await api("pair/stop", {}).catch(() => {});
}
async function sync() {
  if (busy.value) return;
  busy.value = true;
  note.value = "";
  try {
    if (mobile) {
      const { syncPhone } = await import("./device");
      const result = JSON.parse(await syncPhone(address.value, pass.value));
      finish();
      note.value =
        "已合并 " +
        result.daily +
        " 份清单、" +
        result.courses +
        " 节课程。" +
        (result.conflicts
          ? "不同主题保留各自进度 " + result.conflicts + " 节。"
          : "") +
        "返回首页查看。";
      return;
    }
    const res = await api("pair/start", {});
    if (!alive) {
      await cancel();
      return;
    }
    active.value = true;
    addresses.value = res.addresses;
    pass.value = res.code.match(/.{4}/g).join(" ");
    expires.value = 180;
    timer = window.setInterval(async () => {
      expires.value--;
      try {
        const status = await api("pair/status", {});
        if (!status.active && active.value) {
          note.value = status.message;
          finish();
        }
      } catch {
        finish();
        note.value = "连接中断，请重新配对。";
      }
    }, 1000);
  } catch (e: any) {
    note.value = e.message;
  } finally {
    busy.value = false;
  }
}
onUnmounted(() => {
  alive = false;
  if (active.value) void cancel();
});
</script>
<template>
  <section class="panel stack pairing">
    <h2><Smartphone />电脑与手机同步</h2>
    <p class="muted">
      两端连接同一局域网，在电脑「设置」开启配对。仅在自己的设备间同步，不要分享配对码。同步期间请暂停学习。
    </p>
    <template v-if="mobile">
      <label
        >电脑地址<input
          v-model.trim="address"
          placeholder="192.168.1.8:51234"
          autocomplete="off"
          @keydown.enter.prevent
      /></label>
      <label
        >一次性配对码<input
          v-model.trim="pass"
          autocomplete="off"
          autocapitalize="characters"
          placeholder="电脑显示的 20 位配对码"
          @keydown.enter.prevent="sync"
      /></label>
      <button
        type="button"
        class="primary"
        :disabled="busy || !pass || !address"
        @click="sync"
      >
        <RefreshCw />{{ busy ? "正在合并…" : "配对并同步" }}
      </button>
    </template>
    <template v-else-if="active">
      <p>在手机输入局域网地址</p>
      <b v-for="ip in addresses" :key="ip">{{ ip }}</b>
      <p>一次性配对码 · 剩余 {{ expires }} 秒</p>
      <strong>{{ pass }}</strong>
      <button type="button" class="soft" @click="cancel">结束配对</button>
    </template>
    <button v-else type="button" class="soft" :disabled="busy" @click="sync">
      开启手机配对
    </button>
    <p v-if="note" role="status">{{ note }}</p>
    <small class="muted"
      >每次手动双向合并所有路线的清单、课程进度和词卡。当天课程不同则各自保留。密钥、服务设置、录音不传输。</small
    >
  </section>
</template>
<style scoped>
.pairing {
  gap: 11px;
}
.pairing strong,
.pairing b {
  user-select: text;
  font-family: monospace;
  font-size: 17px;
  letter-spacing: 1px;
  color: var(--blue);
}
.pairing p,
.pairing small {
  line-height: 1.6;
}
.pairing input {
  min-width: 0;
  width: 100%;
}
</style>
