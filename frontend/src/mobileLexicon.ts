import { asset } from "./device";
function key(s: string) {
  return s
    .normalize("NFKC")
    .trim()
    .toLowerCase()
    .replace(/\s+/g, " ")
    .replace(/’/g, "'")
    .replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 96));
}
function forms(lang: string, q: string, params: URLSearchParams) {
  const found = new Set<string>();
  function add(s: string) {
    if (s && s !== q) found.add(s);
  }
  if (lang === "ko") {
    if (q.endsWith("요")) params.append("ending", q.slice(0, -1));
    const stem = q.replace(/(어요|어|습니다|다|고|지만|네요|는데)$/, "");
    const n = stem.charCodeAt(stem.length - 1);
    if (stem !== q && n >= 44032 && n <= 55203 && (n - 44032) % 28 === 20)
      params.append("ending", stem.slice(0, -1) + String.fromCharCode(n - 20));
    for (const suffix of "세요 셨어요 십니다".split(" "))
      if (q.endsWith(suffix)) {
        const base = q.slice(0, -suffix.length);
        add(base + "다");
        add(base.replace(/으$/, "") + "다");
      }
    for (const suffix of "에서는 에서 에게 으로 부터 까지 하고 은 는 이 가 을 를 에 도 와 과 로".split(
      " ",
    ))
      if (q.endsWith(suffix)) add(q.slice(0, -suffix.length));
    for (const suffix of "었습니다 았습니다 었어요 았어요 었어 았어 어요 아요 습니다 고 지 는 은 을 었고 았다 었다".split(
      " ",
    ))
      if (q.endsWith(suffix) && q.length > suffix.length)
        add(q.slice(0, -suffix.length) + "다");
    for (const [end, base] of Object.entries({
      했어요: "하다",
      했어: "하다",
      해요: "하다",
      했습니다: "하다",
      합니다: "하다",
      했다: "하다",
      했는데: "하다",
      갔어요: "가다",
      가요: "가다",
      왔어요: "오다",
      봐요: "보다",
      봤어요: "보다",
      돼요: "되다",
      됐어요: "되다",
    }))
      if (q.endsWith(end)) add(q.slice(0, -end.length) + base);
  }
  if (lang === "ja") {
    const base = q.replace(
      /(ませんでした|ました|ません|ます|たい|なかった|ない|ている|た|て)$/,
      "",
    );
    if (base !== q && base) {
      add(base + "る");
      for (const [end, v] of Object.entries({
        し: "する す",
        き: "く",
        ぎ: "ぐ",
        ち: "つ",
        い: "う く",
        り: "る",
        み: "む",
        に: "ぬ",
        び: "ぶ",
        っ: "う る つ く",
        かっ: "い",
      }))
        if (base.endsWith(end))
          for (const suffix of v.split(" "))
            add(base.slice(0, -end.length) + suffix);
    }
  }
  found.forEach((v) => params.append("form", v));
}
export async function mobileLookup(lang: string, query: string) {
  const q = key(query)
    .replace(/^[。！？!?,，]+|[。！？!?,，]+$/g, "")
    .replace(/\.+$/, "");
  const params = new URLSearchParams({ lang, q });
  forms(lang, q, params);
  const [info, result] = await Promise.all([
    asset("dictionary-info"),
    fetch("/dictionary?" + params).then((r) => r.json()),
  ]);
  result.source = info.names[lang];
  const words =
    lang === "ja" && result.entries.length
      ? await asset<any[]>("ja-words")
      : [];
  for (const entry of result.entries) {
    entry.source = result.source;
    entry.match = info.kinds[entry.kind] || "推测原形";
    if (lang === "ko") {
      entry.pos = info.pos[entry.pos] || entry.pos;
      entry.meaning = entry.senses
        .map((s: any) => s.title || s.definition || s.original)
        .join("；");
      continue;
    }
    if (lang === "ja") {
      entry.senses = entry.senses.map((s: string) =>
        s.replace(
          /^\[([^\]]+)\]/,
          (_, tags: string) =>
            "【" +
            tags
              .split(", ")
              .map((t) => info.tags[t] || (t.startsWith("v5") ? "五段动词" : t))
              .join("、") +
            "】",
        ),
      );
      entry.supplement = words.find(
        (w) =>
          w.text === entry.text &&
          (!w.reading || key(w.reading) === key(entry.reading)),
      )?.meaning;
    }
    entry.meaning = entry.senses.join("；");
  }
  if (lang === "en") {
    const rank = (e: any) =>
      e.kind === 3
        ? 100 +
          Number(!e.senses[0].replace(/^[a-z. /]+\. */, "").startsWith(q)) *
            50 +
          Math.min(49, e.meaning.indexOf(q))
        : e.kind * 2 + Number(e.text !== query.trim());
    result.entries.sort((a: any, b: any) => rank(a) - rank(b));
  }
  return result;
}
