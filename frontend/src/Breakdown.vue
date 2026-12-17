<script setup lang="ts">
import { ref } from "vue";
import { ListTree, Volume2, ChevronDown } from "lucide-vue-next";
import { currentTrack } from "./tracks";
import { play } from "./player";
import RubyText from "./RubyText.vue";
const p = defineProps<{ text: string; translation?: string }>();
type Part = [string, [string, string][]];
const mobile = !!window.HaruDevice;
const lang = currentTrack.value.lang;
const roles: Record<string, string> = {
  NNG: "名词",
  NNP: "专名",
  NNB: "依存名词",
  NP: "代词",
  NR: "数词",
  VV: "动词",
  VA: "形容词",
  VX: "辅助谓词",
  VCP: "判断",
  VCN: "否定判断",
  MM: "限定词",
  MAG: "副词",
  MAJ: "连接副词",
  IC: "感叹词",
  JKS: "主语",
  JKC: "补语",
  JKG: "所属",
  JKO: "宾语",
  JKB: "状语助词",
  JKV: "称呼",
  JKQ: "引用",
  JX: "限定或强调",
  JC: "并列",
  EP: "时态或敬语",
  EF: "句尾",
  EC: "连接",
  ETN: "名词化",
  ETM: "修饰名词",
  XPN: "前缀",
  XSN: "名词后缀",
  XSV: "动词后缀",
  XSA: "形容词后缀",
  XR: "词根",
  名詞: "名词",
  動詞: "动词",
  形容詞: "形容词",
  助動詞: "助动词",
  副詞: "副词",
  代名詞: "代词",
  形状詞: "形容动词词干",
  格助詞: "格助词",
  係助詞: "提示助词",
  接続助詞: "连接助词",
  終助詞: "句末助词",
  副助詞: "副助词",
  接続詞: "连接词",
  連体詞: "修饰名词",
  接尾辞: "后缀",
  接頭辞: "前缀",
  感動詞: "感叹词",
  NN: "单数名词",
  NNS: "复数名词",
  NNP_EN: "专名",
  NNPS: "复数专名",
  VB: "动词原形",
  VBZ: "一般现在时 · 第三人称单数",
  VBD: "过去式",
  VBP: "现在时",
  VBG: "动词 ing 形式",
  VBN: "过去分词",
  PRP: "人称代词",
  PRP$: "物主限定词",
  DT: "限定词",
  JJ: "形容词",
  JJR: "形容词比较级",
  JJS: "形容词最高级",
  RB: "副词",
  RBR: "副词比较级",
  RBS: "副词最高级",
  IN: "介词或从属连词",
  CC: "并列连词",
  TO: "to",
  MD: "情态动词",
  RP: "小品词",
  WP: "疑问或关系代词",
  WDT: "疑问或关系限定词",
  WRB: "疑问或关系副词",
  CD: "数词",
  EX: "存在句引导词",
  POS: "所有格",
  UH: "感叹词",
};
const notes: Record<string, string> = {
  "는/JX": "提示话题或对比",
  "은/JX": "提示话题或对比",
  "이/JKS": "指出谁或什么",
  "가/JKS": "指出谁或什么",
  "을/JKO": "指出动作对象",
  "를/JKO": "指出动作对象",
  "도/JX": "也、还",
  "만/JX": "仅限于",
  "에/JKB": "时间点、地点或去向",
  "에서/JKB": "动作场所或起点",
  "으로/JKB": "方向、工具或方式",
  "로/JKB": "方向、工具或方式",
  "에게/JKB": "指向某人",
  "의/JKG": "修饰后面的名词",
  "고/EC": "连接两个动作或状态",
  "아서/EC": "前因或先后",
  "어서/EC": "前因或先后",
  "지만/EC": "后半句转折",
  "면/EC": "假设条件",
  "으면/EC": "假设条件",
  "었/EP": "过去或完成",
  "았/EP": "过去或完成",
  "시/EP": "尊敬主语",
  "어요/EF": "礼貌句尾",
  "아요/EF": "礼貌句尾",
  "は/係助詞": "提示话题或对比",
  "が/格助詞": "指出主语或对象",
  "を/格助詞": "动作对象或经过之处",
  "も/係助詞": "也、同样",
  "へ/格助詞": "方向",
  "に/格助詞": "时间、去向或对象",
  "で/格助詞": "动作地点或手段",
  "から/格助詞": "起点",
  "と/格助詞": "共同参与者或引用",
  "まで/副助詞": "终点或范围",
  "です/助動詞": "礼貌判断",
  "ます/助動詞": "礼貌句尾",
  "た/助動詞": "过去或完成",
  "ない/助動詞": "否定",
  "て/接続助詞": "连接动作或后续补充",
  "か/終助詞": "疑问或确认",
  "because/IN": "引出原因",
  "if/IN": "条件或是否",
  "although/IN": "引出让步",
  "but/CC": "转折",
  "and/CC": "连接同类成分",
  "or/CC": "选择",
  "the/DT": "特指",
  "a/DT": "泛指一个",
  "an/DT": "泛指一个",
  "not/RB": "否定",
  "will/MD": "将来或意愿",
  "can/MD": "能力或许可",
  "should/MD": "建议或推断",
};
const guide = {
  ko: "先找句末谓语，再看助词标出的主语和宾语。语尾可能与词干缩合。",
  ja: "先看句尾的动作或判断，再用助词确定前面各词的作用。",
  en: "先找谓语和它的主语，再看修饰语。遇到连词时分段理解。",
}[lang];
const open = ref(false),
  loading = ref(false),
  fail = ref(false),
  parts = ref<Part[]>([]);
async function show() {
  open.value = !open.value;
  if (!open.value || loading.value || parts.value.length) return;
  loading.value = true;
  fail.value = false;
  try {
    const { asset } = await import("./device");
    const data = await asset<Record<string, Part[]>>("parts-" + lang);
    parts.value = data[p.text] || [];
  } catch {
    fail.value = true;
  } finally {
    loading.value = false;
  }
}
function describe(word: string, tag: string) {
  const role = roles[tag] || "词素";
  const hint = notes[word + "/" + tag];
  return word + " · " + role + (hint ? "（" + hint + "）" : "");
}
</script>
<template>
  <div v-if="mobile && text" class="breakdown">
    <button class="toggle" :aria-expanded="open" @click="show">
      <ListTree />拆解句子<ChevronDown />
    </button>
    <template v-if="open">
      <p>{{ guide }}</p>
      <p v-if="loading">正在分析…</p>
      <p v-else-if="!parts.length">
        {{
          fail
            ? "加载失败，请重试。"
            : "这条内容暂时没有离线拆解，可使用 AI 讲解。"
        }}
      </p>
      <button
        class="chunk"
        v-for="([surface, pieces], i) in parts"
        :key="i"
        @click="play([surface], 1)"
      >
        <b><RubyText :text="surface" /><Volume2 /></b>
        <span>{{ pieces.map(([w, t]) => describe(w, t)).join(" ＋ ") }}</span>
      </button>
      <p v-if="translation">{{ translation }}</p>
      <small v-if="parts.length"
        >离线自动分析，词性和用法可能有误。点原文可听发音。</small
      >
    </template>
  </div>
</template>
<style scoped>
.breakdown {
  background: var(--card);
  padding: 12px 14px;
  border-radius: 14px;
  border: 1px solid var(--line);
  text-align: left;
  overflow-wrap: anywhere;
}
.toggle,
.chunk,
.chunk b {
  display: flex;
  align-items: center;
  gap: 8px;
}
.toggle {
  width: 100%;
  font-weight: 650;
  color: var(--blue);
}
.toggle svg:last-child {
  margin-left: auto;
}
.chunk {
  display: grid;
  grid-template-columns: minmax(75px, 32%) 1fr;
  border-bottom: 1px solid var(--line);
  text-align: left;
  width: 100%;
  padding: 11px 0;
  font-size: 14px;
}
.chunk b {
  color: var(--blue);
  flex-wrap: wrap;
}
.chunk svg {
  width: 14px;
}
.breakdown p {
  margin: 10px 0;
  line-height: 1.7;
}
.breakdown small {
  color: var(--sub);
}
</style>
