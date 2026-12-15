"""Desktop study tracks. 'ko' stays the original Korean profile."""

from .extra import EXTRA

LANGS = {"ko": "韩语", "ja": "日语", "en": "英语"}
TRACKS = {}
for lang in LANGS:
    for code, label in zip(["", "-mid", "-high"], ["入门", "进阶", "高阶"]):
        TRACKS[lang + code] = (lang, "日常", label)
for n in range(1, 7):
    TRACKS[f"ko-{n}"] = ("ko", "TOPIK", f"{n}级")
for n in range(5, 0, -1):
    TRACKS[f"ja-{n}"] = ("ja", "JLPT", f"N{n}")
for n in (4, 6):
    TRACKS[f"en-{n}"] = ("en", "CET", "四级" if n == 4 else "六级")


def label(code):
    lang, track, level = TRACKS[code]
    return f"{LANGS[lang]} · {track} {level}"


# Topic, target construction, usage, alternative, comprehension (sentence index).
# Each line supplies a focus word, gloss, part of speech, reading, example and translation.
LESSONS = {
    "ja": """便利店购物|ください|请给我|名词后接 をください，礼貌地索取物品。|お願いします 也可用于请求服务。|哪句在要袋子？|1
水|水|名词|みず|水をください。|请给我水。
袋|袋子|名词|ふくろ|袋を一つください。|请给我一个袋子。
レシート|小票|名词|レシート|レシートもください。|也请给我小票。""",
    "ja-mid": """安排周末|つもりです|打算|动词基本形接 つもりです，说明自己的明确打算。|予定です 更侧重已经安排的日程。|哪句提到看展？|1
美術館|美术馆|名词|びじゅつかん|土曜日は美術館に行くつもりです。|周六我打算去美术馆。
展覧会|展览会|名词|てんらんかい|写真の展覧会を見るつもりです。|我打算看摄影展。
誘う|邀请|动词|さそう|友達も誘うつもりです。|我还打算邀请朋友。""",
    "ja-high": """给邻居提建议|てはいかがでしょうか|不妨试试|动词て形加 はいかがでしょうか，委婉地提出建议。|べきです 语气更强，表示应该。|哪句建议先征求意见？|0
意見|意见|名词|いけん|まず住民の意見を聞いてはいかがでしょうか。|不妨先听听居民的意见。
掲示板|公告栏|名词|けいじばん|案内を掲示板に貼ってはいかがでしょうか。|不妨把通知贴在公告栏里。
設ける|设立、安排|动词|もうける|話し合いの場を設けてはいかがでしょうか。|不妨安排一次讨论。""",
    "ja-5": """我的房间|あります|有，存在|地点后用 に，物品后用 が，再接 あります。|人或动物的存在通常用 います。|哪句说明了书的位置？|1
机|书桌|名词|つくえ|部屋に机があります。|房间里有一张书桌。
本|书|名词|ほん|机の上に本があります。|书桌上有书。
時計|钟表|名词|とけい|窓のそばに時計があります。|窗边有一座钟。""",
    "ja-4": """出行准备|ておきます|预先做好|动词て形接 おきます，说明为之后的事情提前准备。|ています 可以描述正在进行的动作。|哪句在确认路线？|2
切符|车票|名词|きっぷ|旅行の前に切符を買っておきます。|旅行前我会提前买好车票。
荷物|行李|名词|にもつ|今夜、荷物をまとめておきます。|今晚先收拾好行李。
調べる|查找|动词|しらべる|駅までの道も調べておきます。|也会提前查好去车站的路。""",
    "ja-3": """培养阅读习惯|ようにしています|坚持做到|动词原形或ない形接 ようにしています，强调持续的努力。|ことにしました 侧重已作出的决定。|哪句讲控制手机使用？|1
毎朝|每天早晨|副词|まいあさ|毎朝、新聞を読むようにしています。|每天早晨我都坚持读报。
途中|中途|名词|とちゅう|途中でスマホを見ないようにしています。|我尽量不在中途看手机。
要点|要点|名词|ようてん|最後に要点をメモするようにしています。|最后我会坚持记下要点。""",
    "ja-2": """评价调查结果|とは限らない|未必|普通形接 とは限らない，用于否定一概而论的判断。|わけがない 表示断定不可能。|哪句讨论因果关系？|2
割合|比例|名词|わりあい|回答者の割合が高いほど正確だとは限らない。|回答者比例越高，结果未必越准确。
反映|反映|名词|はんえい|結果が全員の意見を反映しているとは限らない。|结果未必反映所有人的意见。
因果関係|因果关系|名词|いんがかんけい|相関があっても因果関係があるとは限らない。|即使有相关性，也未必有因果关系。""",
    "ja-1": """文化遗产保护|を余儀なくされた|被迫|名词接 を余儀なくされた，书面地表达因外部压力不得不采取某种行动。|ざるを得ない 接动词未然形，强调别无选择。|哪句提到更改原有方案？|1
休館|闭馆|名词|きゅうかん|老朽化に伴い、資料館は長期休館を余儀なくされた。|由于设施老化，资料馆被迫长期闭馆。
見直し|重新审视|名词|みなおし|予算の削減で、市は修復計画の見直しを余儀なくされた。|预算削减迫使市政府重新审视修复计划。
移転|迁移|名词|いてん|工事が長引き、研究室も移転を余儀なくされた。|工程拖延，研究室也被迫搬迁。""",
    "en": """咖啡馆点单|I'd like|我想要|I'd like 后接名词或 to 加动词，礼貌地表达需求。|I like 表示平时喜欢。|哪句要求打包？|2
sandwich|三明治|名词|/ˈsænwɪtʃ/|I'd like a sandwich, please.|我想要一份三明治。
juice|果汁|名词|/dʒuːs/|I'd like some apple juice too.|我还想要一些苹果汁。
bag|袋子|名词|/bæɡ/|I'd like a bag to take this home.|我想要个袋子把这些带回家。""",
    "en-mid": """周末邀约|How about|……怎么样|How about 后接名词或动名词，用于提出建议。|Why not 后面用动词原形。|哪句提到下雨的备选计划？|2
meet|见面|动词|/miːt/|How about meeting at noon?|中午见面怎么样？
picnic|野餐|名词|/ˈpɪknɪk/|How about a picnic by the lake?|去湖边野餐怎么样？
instead|代替，反而|副词|/ɪnˈsted/|How about going to a museum instead if it rains?|如果下雨，改去博物馆怎么样？""",
    "en-high": """协调小组计划|Would you mind|介意……吗|Would you mind 后接动名词，礼貌地请求对方做事。|Would you like to 更侧重询问意愿。|哪句希望延后截止日期？|1
clarify|澄清|动词|/ˈklærəfaɪ/|Would you mind clarifying the main goal?|方便说清楚主要目标吗？
deadline|截止日期|名词|/ˈdedlaɪn/|Would you mind extending the deadline by a day?|可以把截止日期延后一天吗？
revised|修订过的|形容词|/rɪˈvaɪzd/|Would you mind sharing the revised schedule?|可以分享一下修订后的日程吗？""",
    "en-4": """校园学习与效率|by doing|通过做某事|介词 by 后接动名词，说明达到目标的方式。|in order to 加动词原形，强调目的。|哪句提到减少干扰？|1
improve|改善|动词|/ɪmˈpruːv/|Students can improve their memory by reviewing notes.|学生可以通过复习笔记改善记忆。
distraction|干扰|名词|/dɪˈstrækʃən/|They can reduce distractions by turning off notifications.|他们可以通过关闭通知来减少干扰。
progress|进步|名词|/ˈprɑːɡres/|By keeping a journal, they can track their progress.|通过写日志，他们可以跟踪自己的进步。""",
    "en-6": """解读研究证据|whereas|然而，相比之下|用 whereas 连接两个有对比关系的完整分句。|although 引出让步，强调出乎预期。|哪句比较了两种研究方法？|0
qualitative|定性的|形容词|/ˈkwɑːləteɪtɪv/|Interviews yield qualitative insights, whereas surveys often reveal broader patterns.|访谈带来定性见解，而调查往往揭示更广泛的规律。
bias|偏差|名词|/ˈbaɪəs/|A large sample improves precision, whereas selection bias can still distort the results.|大样本提高精度，而选择偏差仍可能扭曲结果。
tentative|暂定的|形容词|/ˈtentətɪv/|The initial findings were tentative, whereas later trials provided robust evidence.|初步发现尚不确定，而后续试验提供了有力证据。""",
    "ko-mid": """商量晚饭|-(으)ㄹ래요?|想要……吗|动词词干有收音接 을래요，无收音接 ㄹ래요，询问对方意愿。|-(으)ㄹ까요? 更侧重共同提议。|哪句提到饭后散步？|2
저녁|晚饭|名词||오늘 저녁에 같이 밥 먹을래요?|今晚要一起吃饭吗？
식당|餐馆|名词|食堂|새로 생긴 식당에 갈래요?|想去新开的餐馆吗？
산책|散步|名词|散策|밥 먹고 산책할래요?|吃完饭想散步吗？""",
    "ko-high": """协商变更安排|-아/어도 될까요?|可以……吗|动词接 아도 或 어도，再接 될까요，委婉地请求许可。|-(으)세요 常用于请对方行动。|哪句在询问能否改地点？|1
미루다|推迟|动词||회의를 오후로 미뤄도 될까요?|会议可以推迟到下午吗？
장소|地点|名词|場所|장소를 바꿔도 될까요?|可以换个地点吗？
안내|通知、指引|名词|案內|제가 직접 안내해도 될까요?|可以由我亲自通知吗？""",
    "ko-1": """介绍家人|이에요/예요|是……|名词有收音接 이에요，无收音接 예요。|입니다 更正式。|哪句说明了职业？|1
가족|家人|名词|家族|우리 가족이에요.|这是我的家人。
선생님|老师|名词||어머니는 선생님이에요.|妈妈是老师。
학생|学生|名词|學生|저는 학생이에요.|我是学生。""",
    "ko-2": """明天的行程|-(으)ㄹ 거예요|打算……|动词有收音接 을 거예요，无收音接 ㄹ 거예요，陈述计划。|-았/었어요 表达过去。|哪句讲出行方式？|1
도서관|图书馆|名词|圖書館|내일 도서관에 갈 거예요.|明天我要去图书馆。
버스|公交车|名词||버스를 탈 거예요.|我要坐公交车。
빌리다|借入|动词||책을 두 권 빌릴 거예요.|我要借两本书。""",
    "ko-3": """同时做两件事|-(으)면서|一边……一边……|动词有收音接 으면서，无收音接 면서，表示同一主体同时做两件事。|-고 나서 强调动作先后。|哪句提到听音乐？|0
음악|音乐|名词|音樂|음악을 들으면서 아침을 준비해요.|我边听音乐边准备早餐。
뉴스|新闻|名词||밥을 먹으면서 뉴스를 봐요.|我边吃饭边看新闻。
정리하다|整理|动词||차를 마시면서 일정을 정리해요.|我边喝茶边整理日程。""",
    "ko-4": """社区环境改善|-기 위해서|为了……|动词词干加 기 위해서，说明后续行动的目的。|-기 때문에 接原因。|哪句提到减少垃圾？|1
참여|参与|名词|參與|주민 참여를 늘리기 위해서 모임을 열었다.|为了增加居民参与，举办了聚会。
쓰레기|垃圾|名词||쓰레기를 줄이기 위해서 개인 컵을 사용했다.|为了减少垃圾，使用了自带的杯子。
공유하다|共享|动词||성과를 공유하기 위해서 소식지를 만들었다.|为了分享成果，制作了简报。""",
    "ko-5": """远程学习的变化|-(으)ㅁ에 따라|随着……|动词名词化后接 에 따라，书面表达一项变化带来的另一项变化。|-에 따르면 用于引用来源。|哪句谈到地区差距？|2
확산되다|扩散、普及|动词||온라인 수업이 확산됨에 따라 학습 방식도 달라졌다.|随着线上课普及，学习方式也发生了变化。
수요|需求|名词|需要|수요가 늘어남에 따라 강좌가 다양해졌다.|随着需求增加，课程变得更多样。
격차|差距|名词|隔差|접근성이 개선됨에 따라 지역 간 격차가 줄었다.|随着可及性改善，地区间差距缩小了。""",
    "ko-6": """技术发展与社会责任|-다고 해서|不能仅凭……就……|陈述引用形式加 고 해서，后接否定判断，反驳简单推论。|-기 때문에 直接说明原因。|哪句讨论公平问题？|1
보장되다|得到保障|动词||기술이 발전한다고 해서 안전이 보장되는 것은 아니다.|技术发展并不意味着安全就有保障。
공정성|公平性|名词|公正性|절차가 빠르다고 해서 공정성이 높아지는 것은 아니다.|流程快并不意味着更公平。
간과하다|忽视|动词||효율이 높다고 해서 위험을 간과해서는 안 된다.|不能因效率高就忽视风险。""",
}


def sample(code, slot=0):
    if code == "ko" and slot == 0:
        from .starter import starter

        return starter()
    from .models import Course

    head, *rows = (EXTRA if slot else LESSONS)[code].splitlines()
    topic, name, meaning, rule, compare, question, answer = head.split("|")
    words, lines, examples = [], [], []
    for row in rows:
        term, zh, pos, reading, x, y = row.split("|")
        ex = dict(ko=x, zh=y)
        examples.append(ex)
        words.append(
            dict(
                ko=term,
                zh=zh,
                pos=pos,
                level=label(code),
                hanja=reading,
                note=f"在「{topic}」中使用，注意例句里的词形和搭配。",
                pairs=[x + " · " + y],
                example=ex,
            )
        )
        lines.append(
            dict(
                **ex,
                chunks=x.replace("，", " / ").replace("、", " / ").replace(", ", " / "),
                analysis=f"{name} · {meaning}。{rule}",
                glossary={term: zh},
            )
        )
    # Choose distinct alternatives from grammatical points in the same language.
    alternatives = list(
        dict.fromkeys(
            lesson.split("|")[2]
            for bank in (LESSONS, EXTRA)
            for k, lesson in bank.items()
            if k[:2] == code[:2] and lesson.split("|")[2] != meaning
        )
    )
    from random import Random

    rng = Random(topic)
    options = rng.sample(alternatives, 2) + [meaning]
    rng.shuffle(options)
    g = dict(
        name=name,
        meaning=meaning,
        rule=rule,
        scene=topic,
        detail=f"对照三个例句，注意「{name}」的位置。",
        change=examples[0]["ko"],
        error="不要和下列结构混用。" + compare,
        compare=compare,
        examples=examples,
        quiz=dict(
            question=f"「{name}」在这里表示什么？",
            options=options,
            answer=options.index(meaning),
            why=rule,
        ),
    )
    quiz = dict(
        question=question,
        options=[e["ko"] for e in examples],
        answer=int(answer),
        why=examples[int(answer)]["zh"],
    )
    return Course(
        topic=topic,
        words=words,
        grammar=[g],
        reading=dict(title=topic, lines=lines, quiz=[quiz]),
    ).model_dump()
