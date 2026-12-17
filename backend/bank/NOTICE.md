# Haru 离线学习资料来源

## 词条

各语言 words.tsv 的词头、释义和部分音标取自[中文维基词典](https://zh.wiktionary.org/)参与者，经 [Kaikki / Wiktextract](https://kaikki.org/zhwiktionary/) 提取。保留词头，筛选义项、转简体、编辑部分释义并调整顺序。修改后的词条数据以 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 分享。词条作者和修订记录可在 https://zh.wiktionary.org/wiki/词头?action=history 查阅。末列标记分别对应朝鮮語（kr）、日语（ja）、日語（jp）、英語（en）。每个词仅列部分义项，估级不等于考试官方范围。

## 双语例句

各语言 sentences.tsv 来自 [Tatoeba 例句及翻译关系数据](https://tatoeba.org/en/downloads)，按 [CC BY 2.0 FR](https://creativecommons.org/licenses/by/2.0/fr/) 使用。经过筛选、排序、部分中文繁简转换。各行列出原文、译文、原文编号、原作者、译文编号和译者。可用 https://tatoeba.org/en/sentences/show/编号 查看原句和作者。社区译文可能存在语境差异。

grammar.tsv 和 drills.tsv 是另行编写的句型与替换练习。替换练习复用同一语法结构，区别于语料库原句。

## 电脑端每日分级资料

- graded/ko.tsv 依照[韩国国立国语院韩国语基础词典](https://krdict.korean.go.kr/) [2026-06-19 快照](https://github.com/spellcheck-ko/korean-dict-nikl/tree/42c0d01889f34536e9cf94fe57f62bd2055b1bde/krdict)提取词条、读音和中文义项，合并部分义项并按词频和词长细分。末列保留词条 ID。原数据与改编词条采用 [CC BY-SA 2.0 KR](https://creativecommons.org/licenses/by-sa/2.0/kr/)。
- graded/ja.tsv 取 [OpenJLPT](https://github.com/wjdartmouth/JLPT/tree/0d1d3410bec90bd4098a7c72de820543cb4f707c) 的词形、读音、级别与条目编号，匹配上述维基词典中文义项。数据来源与署名详见[上游声明](https://github.com/wjdartmouth/JLPT/blob/0d1d3410bec90bd4098a7c72de820543cb4f707c/NOTICE.md)。改编数据采用 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。
- graded/en.tsv 提取 [ECDICT](https://github.com/skywind3000/ECDICT/tree/39cfb9672c0906b63569e0453c2e6abfb9ab182a) 的词形、音标、中文释义、考试标记和词频。MIT 许可原文随附于 graded/ECDICT-LICENSE.txt。
- graded/grammar.txt 按路线编写和选取句型。方括号后编号从零开始，引用对应语种 grammar.tsv。句子使用句型示例和上述 Tatoeba 例句。分级均供学习参考。
