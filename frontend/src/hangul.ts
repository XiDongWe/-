import { ref } from "vue";
import { stop } from "./player";

// Unicode Hangul Syllables: 19 leading × 21 medial × 28 trailing indices.
export const initials = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ";
export const vowels = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ";
export const finals = "·ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ";
export const chart = [
  {
    name: "初声",
    explanation: "听辅音和 ㅏ 拼成的音节。ㅇ 在开头只占位，不发音。",
    entries: [...initials].map((symbol, i) => ({
      symbol,
      ipa: "k k͈ n t t͈ ɾ m p p͈ s s͈ ∅ tɕ tɕ͈ tɕʰ kʰ tʰ pʰ h".split(" ")[i],
      sample: "가까나다따라마바빠사싸아자짜차카타파하"[i],
    })),
  },
  {
    name: "元音",
    explanation:
      "用不发音的 ㅇ 占开头。现代首尔口语里，ㅐ 和 ㅔ 的读音常常很接近。",
    entries: [...vowels].map((symbol, i) => ({
      symbol,
      ipa: "a ɛ ja jɛ ʌ e jʌ je o wa wɛ we jo u wʌ we wi ju ɯ ɰi i".split(" ")[
        i
      ],
      sample: "아애야얘어에여예오와왜외요우워웨위유으의이"[i],
    })),
  },
  {
    name: "收音",
    explanation:
      "听词尾的七种代表音。比如 옷 的 ㅅ 在词尾读作 ㄷ 类收音 [t̚]，收住气流，不加元音。双收音和连读要看前后文。",
    entries: [..."ㄱㄴㄷㄹㅁㅂㅇ"].map((symbol, i) => ({
      symbol,
      ipa: "k̚ n t̚ l m p̚ ŋ".split(" ")[i],
      sample: "국산옷달밤밥강"[i],
    })),
  },
];
export function splitWord(text: string) {
  return [...text.normalize("NFC")]
    .filter((c) => /[가-힣]/.test(c))
    .map((char) => {
      const n = char.charCodeAt(0) - 0xac00;
      return {
        char,
        parts: [
          initials[Math.floor(n / 588)],
          vowels[Math.floor(n / 28) % 21],
          finals[n % 28],
        ],
      };
    });
}
export const guide = ref<{
  word: string;
  meaning: string;
  chart: boolean;
} | null>(null);
export function openGuide(word = "", meaning = "", chart = false) {
  stop();
  guide.value = { word, meaning, chart };
}
