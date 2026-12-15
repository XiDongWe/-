"""Original graded practice sets. The course words are added separately."""

PACKS = {
    "ko": "아침 早晨|점심 午饭|저녁 晚上|학교 学校|집 家|버스 公交车|우산 雨伞|가방 书包|가게 店铺|영화 电影",
    "ko-mid": "예약하다 预约|주문하다 点餐|추천하다 推荐|매운맛 辣味|포장 打包|계산하다 结账|현금 现金|영수증 收据|거스름돈 找零|줄 排队的队伍",
    "ko-high": "양해 谅解|부득이하게 不得已地|조정하다 调整|협의하다 商议|대안 替代方案|사정 情况|번거롭다 麻烦|가능하다 可行|사전에 事先|확정하다 确定",
    "ko-1": "부모님 父母|동생 弟弟或妹妹|어머니 母亲|아버지 父亲|이름 名字|나이 年龄|나라 国家|사람 人|책 书|의자 椅子",
    "ko-2": "출발하다 出发|여행 旅行|주말 周末|시작하다 开始|끝나다 结束|숙소 住处|지도 地图|공항 机场|기차 火车|선물 礼物",
    "ko-3": "경험 经历|습관 习惯|관심 关注|기억하다 记得|즐기다 享受|꾸준히 坚持不懈地|도전 挑战|노력 努力|목표 目标|실천하다 付诸实践",
    "ko-4": "대중교통 公共交通|자원 资源|아끼다 节约|개선하다 改善|재활용 回收利用|불편 不便|시설 设施|환경 环境|해결하다 解决|오염 污染",
    "ko-5": "타당성 合理性|근거 依据|추세 趋势|분석하다 分析|영향력 影响力|예측하다 预测|변수 变量|조사하다 调查|감소하다 减少|증가하다 增加",
    "ko-6": "지속성 持续性|형평성 公平合理性|파급력 波及力|전망하다 展望|도출하다 推导出|뒷받침하다 支持论证|상충하다 相冲突|합의 共识|효율성 效率|불가피하다 不可避免",
    "ja": "駅 车站 えき|電車 电车 でんしゃ|切符 车票 きっぷ|右 右边 みぎ|左 左边 ひだり|入口 入口 いりぐち|店 商店 みせ|財布 钱包 さいふ|買う 买 かう|帰る 回去 かえる",
    "ja-mid": "予定 计划 よてい|都合 方便与否 つごう|連絡 联系 れんらく|約束 约定 やくそく|迎える 迎接 むかえる|間に合う 赶得上 まにあう|楽しみ 期待 たのしみ|延期 延期 えんき|変更 变更 へんこう|予約 预约 よやく",
    "ja-high": "相談 商量 そうだん|承知 知悉 しょうち|検討 考虑 けんとう|調整 协调 ちょうせい|手配 安排 てはい|依頼 委托 いらい|対応 应对 たいおう|提案 提议 ていあん|了承 同意 りょうしょう|手続き 手续 てつづき",
    "ja-5": "花 花 はな|犬 狗 いぬ|猫 猫 ねこ|山 山 やま|川 河流 かわ|今日 今天 きょう|明日 明天 あした|友達 朋友 ともだち|食べる 吃 たべる|飲む 喝 のむ",
    "ja-4": "準備 准备 じゅんび|旅行 旅行 りょこう|旅館 日式旅馆 りょかん|運ぶ 搬运 はこぶ|忘れる 忘记 わすれる|必要 必要 ひつよう|乗り換える 换乘 のりかえる|出発 出发 しゅっぱつ|到着 到达 とうちゃく|泊まる 住宿 とまる",
    "ja-3": "習慣 习惯 しゅうかん|努力 努力 どりょく|続ける 继续 つづける|工夫 想办法 くふう|目標 目标 もくひょう|身につける 掌握 みにつける|参加 参加 さんか|経験 经验 けいけん|増やす 增加 ふやす|減らす 减少 へらす",
    "ja-2": "傾向 倾向 けいこう|根拠 根据 こんきょ|検証 验证 けんしょう|推測 推测 すいそく|評価 评价 ひょうか|比較 比较 ひかく|対象 对象 たいしょう|分析 分析 ぶんせき|影響 影响 えいきょう|改善 改善 かいぜん",
    "ja-1": "妥協 妥协 だきょう|経緯 来龙去脉 けいい|懸念 担忧 けねん|構想 构想 こうそう|踏まえる 依据 ふまえる|促す 促使 うながす|携わる 参与 たずさわる|顕著 显著 けんちょ|一貫 始终如一 いっかん|覆す 推翻 くつがえす",
    "en": "water 水 /ˈwɔtər/|bread 面包 /brɛd/|milk 牛奶 /mɪlk/|ticket 车票 /ˈtɪkɪt/|station 车站 /ˈsteɪʃən/|street 街道 /striːt/|hotel 酒店 /hoʊˈtɛl/|price 价格 /praɪs/|pay 付款 /peɪ/|receipt 收据 /rɪˈsiːt/",
    "en-mid": "invite 邀请 /ɪnˈvaɪt/|prefer 更喜欢 /prɪˈfɝ/|available 有空的 /əˈveɪləbəl/|suggest 建议 /səˈdʒɛst/|cancel 取消 /ˈkænsəl/|traffic 交通 /ˈtræfɪk/|corner 拐角 /ˈkɔrnər/|crossing 路口 /ˈkrɔsɪŋ/|direction 方向 /dəˈrɛkʃən/|nearby 附近 /ˌnɪrˈbaɪ/",
    "en-high": "postpone 推迟 /poʊˈspoʊn/|negotiate 协商 /nɪˈɡoʊʃieɪt/|proposal 提案 /prəˈpoʊzəl/|adjust 调整 /əˈdʒʌst/|priority 优先事项 /praɪˈɔrəti/|flexible 灵活的 /ˈflɛksəbəl/|feasible 可行的 /ˈfiːzəbəl/|alternative 替代方案 /ɔlˈtɝnətɪv/|delegate 委派 /ˈdɛləɡeɪt/|compromise 妥协 /ˈkɑmprəmaɪz/",
    "en-4": "benefit 益处 /ˈbɛnəfɪt/|achieve 达成 /əˈtʃiːv/|opportunity 机会 /ˌɑpərˈtuːnəti/|require 需要 /rɪˈkwaɪr/|reduce 减少 /rɪˈduːs/|encourage 鼓励 /ɪnˈkɝɪdʒ/|environment 环境 /ɪnˈvaɪrənmənt/|challenge 挑战 /ˈtʃælɪndʒ/|attitude 态度 /ˈætətuːd/|responsibility 责任 /rɪˌspɑnsəˈbɪləti/",
    "en-6": "sustainable 可持续的 /səˈsteɪnəbəl/|inevitable 不可避免的 /ɪnˈɛvɪtəbəl/|interpret 解读 /ɪnˈtɝprɪt/|assumption 假设 /əˈsʌmpʃən/|consequence 后果 /ˈkɑnsəkwɛns/|substantial 大量的 /səbˈstænʃəl/|perspective 视角 /pərˈspɛktɪv/|controversial 有争议的 /ˌkɑntrəˈvɝʃəl/|underlying 潜在的 /ˌʌndərˈlaɪɪŋ/|incentive 激励 /ɪnˈsɛntɪv/",
}


def entries(code):
    for row in PACKS[code].split("|"):
        word, meaning, *reading = row.split()
        yield dict(word=word, meaning=meaning, reading=reading[0] if reading else "")
