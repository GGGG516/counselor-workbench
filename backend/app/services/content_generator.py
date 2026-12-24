import html
import json
import re
import uuid
from datetime import date, datetime
from typing import Dict, List

import feedparser
import httpx

from app.database import db_session
from app.services.ai_client import chat_completion, extract_json_block, has_ai_key

# 实测分钟级实时更新的权威公开 RSS 源
PUBLIC_RSS_FEEDS = [
    ("中新网·国内时政", "https://www.chinanews.com.cn/rss/china.xml"),
    ("中新网·文化教育", "https://www.chinanews.com.cn/rss/culture.xml"),
    ("中新网·社会民生", "https://www.chinanews.com.cn/rss/society.xml"),
]

# 2 套完整内置高质量辅导员素能大赛题库（无 AI Key 时立即可用且支持轮换；有 AI Key 时由 AI 每日原创命题）
BUILTIN_QUIZ_BANKS = [
    {
        "bank_id": 1,
        "single_choice": [
            {
                "question": "《普通高等学校辅导员队伍建设规定》（教育部令第43号）明确高校辅导员具有（ ）双重身份。",
                "options": ["A. 教师和干部", "B. 管理者和服务者", "C. 教授和行政人员", "D. 党务工作者和科研人员"],
                "answer": "A",
                "analysis": "教育部令第43号规定：辅导员是开展大学生思想政治教育的骨干力量，具有教师和干部的双重身份。",
            },
            {
                "question": "高校应当按总体上师生比不低于（ ）的比例设置专职辅导员岗位。",
                "options": ["A. 1:150", "B. 1:200", "C. 1:250", "D. 1:300"],
                "answer": "B",
                "analysis": "《普通高等学校辅导员队伍建设规定》要求高校按总体上师生比不低于 1:200 的比例设置专职辅导员岗位。",
            },
            {
                "question": "新时代高校思想政治工作的根本任务是（ ）。",
                "options": ["A. 提升就业率", "B. 科研创新", "C. 立德树人", "D. 学科评估"],
                "answer": "C",
                "analysis": "高校立身之本在于立德树人，要把立德树人作为中心环节贯穿教育教学全过程。",
            },
            {
                "question": "学生对学校的处理或者处分决定有异议的，可以在接到决定书之日起（ ）日内，向学校学生申诉处理委员会提出书面申诉。",
                "options": ["A. 5", "B. 7", "C. 10", "D. 15"],
                "answer": "C",
                "analysis": "根据《普通高等学校学生管理规定》（教育部令第41号），学生申诉期限为接到决定书之日起 10 日内。",
            },
            {
                "question": "本专科生国家奖学金的奖励标准目前为每人每年（ ）元。",
                "options": ["A. 6000", "B. 8000", "C. 10000", "D. 12000"],
                "answer": "C",
                "analysis": "自 2024 年起，本专科生国家奖学金奖励标准由每生每年 8000 元提高到 10000 元。",
            },
            {
                "question": "预备党员的预备期为（ ），从支部大会通过他为预备党员之日算起。",
                "options": ["A. 半年", "B. 一年", "C. 一年半", "D. 两年"],
                "answer": "B",
                "analysis": "《中国共产党章程》规定，预备党员的预备期为一年。",
            },
            {
                "question": "以下哪项不属于高校辅导员九大主要工作职责之一？（ ）",
                "options": ["A. 思想理论教育和价值引领", "B. 党团和班级建设", "C. 校园后勤基建采购", "D. 心理健康教育与咨询工作"],
                "answer": "C",
                "analysis": "辅导员九大职责涵盖思政引领、党团班级、学风、日常事务、心理健康、网络思政、危机应对、职业规划就业指导、理论实践研究。",
            },
            {
                "question": "在高校危机事件应急处置中，辅导员第一时间应当坚持的首要原则是（ ）。",
                "options": ["A. 追究责任", "B. 生命至上、快速响应", "C. 封锁一切消息", "D. 等待家长到校再处理"],
                "answer": "B",
                "analysis": "校园突发危机事件处置应坚持生命至上、安全第一、快速响应、依法依规、分级上报的原则。",
            },
            {
                "question": "“三全育人”综合改革中的“三全”指的是（ ）。",
                "options": [
                    "A. 全员育人、全过程育人、全方位育人",
                    "B. 全天候育人、全学科育人、全媒体育人",
                    "C. 全面育人、全心育人、全力育人",
                    "D. 全员育人、全程育人、全校育人",
                ],
                "answer": "A",
                "analysis": "“三全育人”即全员育人、全过程育人、全方位育人。",
            },
            {
                "question": "高校学生心理危机干预“四级预警防控体系”中，最贴近学生日常的一线触角是（ ）。",
                "options": ["A. 校心理中心", "B. 学院心理工作站", "C. 班级心理委员与宿舍信息员", "D. 医院精神科"],
                "answer": "C",
                "analysis": "宿舍信息员和班级心理委员最贴近学生生活，是敏锐发现心理异常信号的一线哨兵。",
            },
        ],
        "fill_blank": [
            {"question": "高校辅导员是开展大学生思想政治教育的______力量。", "answer": "骨干", "analysis": "出自教育部令第43号总则。"},
            {"question": "“大思政课”我们要善用之，一定要跟______结合起来。", "answer": "现实", "analysis": "习近平总书记关于“大思政课”的重要指示。"},
            {"question": "全国高校思想政治工作会议强调，要坚持把______作为中心环节。", "answer": "立德树人", "analysis": "立德树人是高校思想政治工作的中心环节。"},
            {"question": "发展党员工作必须坚持把______放在首位。", "answer": "政治标准", "analysis": "《中国共产党发展党员工作细则》明确规定必须把政治标准放在首位。"},
            {"question": "高校学生资助工作坚持精准资助与______相结合。", "answer": "资助育人", "analysis": "构建物质帮助、道德浸润、能力拓展、精神激励有效融合的资助育人机制。"},
            {"question": "“一站式”学生社区综合管理模式建设旨在推动育人力量______到学生一线。", "answer": "下沉", "analysis": "推动校院领导、思政力量、专业教师、管理服务力量下沉学生社区。"},
            {"question": "大学生入伍服义务兵役享受国家学费补偿和国家助学贷款______政策。", "answer": "代偿", "analysis": "应征入伍享受学费补偿、国家助学贷款代偿及退役复学学费减免。"},
            {"question": "对学生作出开除学籍处分决定，应当由______会议研究决定。", "answer": "校长办公", "analysis": "教育部令第41号规定，开除学籍处分应提交校长办公会或专门会议研究决定。"},
            {"question": "辅导员开展谈心谈话工作，核心技巧之一是先______、再共理，建立信任关系。", "answer": "共情", "analysis": "有效谈心谈话需尊重接纳、先处理情绪再处理事情。"},
            {"question": "高校就业统计工作严禁任何形式的“______就业”和就业数据造假。", "answer": "被", "analysis": "教育部严格落实就业统计“四不准”“三不得”底线要求。"},
        ],
        "case_analysis": {
            "question": "【案例分析】大三学生小周近期连续缺勤多门专业课，同宿舍同学反映他整晚在宿舍打游戏、白天昏睡，对班委提醒态度冷漠甚至发生口角。辅导员联系后发现，小周因上学期挂科 3 门导致保研无望、加上家庭近期突发变故，陷入自我否定和逃避状态。如果你是他的辅导员，你会如何研判并开展系统帮扶？",
            "analysis": (
                "【破题思路与答题要点】\n"
                "1. 问题定性：表面是学风违纪与宿舍矛盾，深层是“学业受挫+家庭变故”叠加引发的价值迷茫、习得性无助与情绪逃避。\n"
                "2. 短期处置（稳定情绪、守住底线）：\n"
                "   - 一对一私密谈心：先共情接纳其家庭变故与学业失落，避免一开始就批评挂科或游戏；\n"
                "   - 风险排查：评估睡眠、饮食及心理状态，必要时联动心理中心开展专业评估；\n"
                "   - 宿舍关系缓冲：分别与室友沟通，减少语言刺激，协调作息规则。\n"
                "3. 中期帮扶（精准施策、重建目标）：\n"
                "   - 家庭困难核实：如确有经济困难，及时启动临时困难补助或绿色通道；\n"
                "   - 学业重塑计划：联合班主任/学业导师制定补考与重修清单，拆解小目标（先恢复按时出勤）；\n"
                "   - 生涯转向引导：分析保研之外的考研、考公、高质量就业等多元路径。\n"
                "4. 长效机制与育人反思：\n"
                "   - 建立“辅导员+家校+学业朋辈”协同跟踪台账，落实定期复谈；\n"
                "   - 在年级推广学业预警前置机制与抗挫力教育主题班会。"
            ),
        },
        "talk_simulation": {
            "question": "【谈心谈话】大四毕业生小林已经参加了十余场面试均未拿到理想 Offer，同寝室其他 3 名同学分别已保研、签约国企和考公进面。小林情绪极度焦虑，来到办公室表示“觉得自己很没用，想直接在家躺平一年不找工作了”。请围绕谈心谈话目标、沟通步骤与关键话术作答。",
            "analysis": (
                "【谈心谈话核心框架】\n"
                "1. 情绪安抚与共情破冰：\n"
                "   - 肯定付出：“跑了十多场面试其实非常不容易，换作任何人连续被拒都会委屈和疲惫，你愿意来找我聊聊已经很有勇气了。”\n"
                "   - 剥离自我否定：区分“面试暂未匹配”与“个人没有价值”，淡化同辈对比带来的羞耻感。\n"
                "2. 归因重构与精准复盘：\n"
                "   - 将抽象焦虑拆解为具体问题：是投递岗位定位过高、简历亮点没突出，还是面试表达紧张？\n"
                "   - 现场约定一次 20 分钟简历诊断或模拟面试，挖掘在校实践与个人优势。\n"
                "3. 行动赋能与策略调整：\n"
                "   - 理性讨论“慢就业/脱产”的利弊，建议采用“先就业再择业”或“分级投递（冲刺/稳妥/保底）”策略；\n"
                "   - 主动提供学院合作企业内推岗位与招聘专场信息。\n"
                "4. 陪伴承诺与后续跟踪：\n"
                "   - 约定下周复盘新投递进展，并将其纳入“重点就业帮扶一人一策”台账。"
            ),
        },
    },
    {
        "bank_id": 2,
        "single_choice": [
            {
                "question": "根据《普通高等学校学生管理规定》（教育部令第41号），学生纪律处分的种类共有（ ）种。",
                "options": ["A. 4种", "B. 5种", "C. 6种", "D. 7种"],
                "answer": "B",
                "analysis": "纪律处分共 5 种：警告、严重警告、记过、留校察看、开除学籍。",
            },
            {
                "question": "申请入党的人，要填写入党志愿书，要有（ ）名正式党员作介绍人。",
                "options": ["A. 1", "B. 2", "C. 3", "D. 4"],
                "answer": "B",
                "analysis": "《中国共产党章程》规定，申请入党的人须有两名正式党员作介绍人。",
            },
            {
                "question": "本专科生国家励志奖学金的奖励标准目前为每人每年（ ）元。",
                "options": ["A. 3000", "B. 5000", "C. 6000", "D. 8000"],
                "answer": "C",
                "analysis": "自 2024 年起，本专科生国家励志奖学金奖励标准由每生每年 5000 元提高到 6000 元。",
            },
            {
                "question": "高校开展家庭经济困难学生认定工作，应当坚持实事求是、客观公平，并切实注意保护学生的（ ）。",
                "options": ["A. 成绩排名", "B. 隐私和尊严", "C. 消费自由", "D. 社团任职"],
                "answer": "B",
                "analysis": "认定与公示过程严禁让学生当众诉苦、互相比困，公示不得泄露身份证号、家庭住址、电话等敏感隐私。",
            },
            {
                "question": "发生高校网络舆情苗头事件时，辅导员第一时间的核心职责是（ ）。",
                "options": [
                    "A. 立即在评论区与网友争吵",
                    "B. 核实事实、安抚当事学生并按程序及时上报",
                    "C. 放任不管等待热度自然消退",
                    "D. 要求全班同学删除全部社交账号",
                ],
                "answer": "B",
                "analysis": "网络舆情应对需做到快速核查事实、做好线下学生疏导、及时上报学院与宣传/学工部门协同处置。",
            },
            {
                "question": "入党积极分子一般需要经过（ ）以上的培养教育和考察，方可列为发展对象。",
                "options": ["A. 3个月", "B. 6个月", "C. 一年", "D. 两年"],
                "answer": "C",
                "analysis": "《中国共产党发展党员工作细则》规定，对经过一年以上培养教育和考察、基本具备党员条件的入党积极分子，方可列为发展对象。",
            },
            {
                "question": "高校辅导员开展职业生涯规划指导时，大一年级的重点通常在于（ ）。",
                "options": ["A. 冲刺三方签约", "B. 角色适应、自我探索与专业认知", "C. 密集模拟面试", "D. 办理档案派遣"],
                "answer": "B",
                "analysis": "生涯教育分阶段推进：大一重适应与探索、大二重能力积累、大三重实践定向、大四重求职冲刺。",
            },
            {
                "question": "中国共产主义青年团团员年龄范围一般是（ ）周岁。",
                "options": ["A. 12至25", "B. 14至28", "C. 16至30", "D. 18至28"],
                "answer": "B",
                "analysis": "《中国共产主义青年团章程》规定，年龄在十四周岁以上、二十八周岁以下的中国青年可申请入团。",
            },
            {
                "question": "在学生宿舍安全管理中，以下哪项属于严令禁止的典型消防隐患？（ ）",
                "options": ["A. 使用合规台灯", "B. 床上拉接插线板或使用违规大功率热得快", "C. 定期通风开窗", "D. 整理桌面书籍"],
                "answer": "B",
                "analysis": "私拉乱接电线、床铺布线及违规大功率发热电器是高校宿舍火灾首要诱因。",
            },
            {
                "question": "教育部对高校毕业生就业统计明确提出“四不准”要求，以下表述正确的是（ ）。",
                "options": [
                    "A. 不准以任何方式强迫毕业生签订就业协议和劳动合同",
                    "B. 可以将毕业证发放与签约挂钩",
                    "C. 可以由辅导员代签就业证明",
                    "D. 未就业学生可统一填报自由职业",
                ],
                "answer": "A",
                "analysis": "“四不准”严禁强迫签约、严禁将毕业证/学位证发放与签约挂钩、严禁劝导签虚假协议、严禁修改毕业生就业信息。",
            },
        ],
        "fill_blank": [
            {"question": "高校思想政治工作要坚持因事而化、因时而进、______。", "answer": "因势而新", "analysis": "习近平总书记在全国高校思想政治工作会议上的重要论述。"},
            {"question": "高等学校学生管理应当坚持依法治校与______相结合。", "answer": "以德育人", "analysis": "体现法治精神与育人温度的统一。"},
            {"question": "大学生心理健康教育应坚持育心与______相统一。", "answer": "育德", "analysis": "加强人文关怀和心理疏导，坚持育心与育德相统一。"},
            {"question": "家庭经济困难学生认定结果公示期一般不少于______个工作日。", "answer": "5", "analysis": "资助认定公示通常不少于 5 个工作日，且严禁泄露个人敏感隐私。"},
            {"question": "高校党组织“三会一课”中的“三会”指支部党员大会、支部委员会和______。", "answer": "党小组会", "analysis": "“三会一课”即支部党员大会、支部委员会、党小组会和党课。"},
            {"question": "开展资助育人时，应保护困难生尊严，不得以______方式评定困难等级。", "answer": "当众诉苦", "analysis": "倡导隐性资助与暖心核查，保护学生自尊心。"},
            {"question": "面对遭遇电信网络诈骗的学生，辅导员第一时间应提醒其保存证据并立即拨打______报警止付。", "answer": "110", "analysis": "第一时间止付报警与同步情绪安抚，防止次生心理危机。"},
            {"question": "高校共青团工作的重要品牌之一，引导大学生暑期深入基层的是“______”社会实践活动。", "answer": "三下乡", "analysis": "大学生暑期文化科技卫生“三下乡”社会实践活动。"},
            {"question": "对留校察看期满且表现良好的学生，学校可以按规定程序______处分。", "answer": "解除", "analysis": "教育部令第41号规定，除开除学籍以外的处分一般设置 6 至 12 个月期限，到期按程序解除。"},
            {"question": "辅导员职称评聘实行单列计划、单设标准、______。", "answer": "单独评审", "analysis": "教育部令第43号明确专职辅导员职称评聘“三单”政策。"},
        ],
        "case_analysis": {
            "question": "【案例分析】秋季家庭经济困难认定公示期间，有匿名学生在校园表白墙发帖质疑某班级困难生小张“平时穿名牌球鞋、用新款手机，却拿了一等助学金”，帖子迅速引发百余条转发和情绪化评论，小张情绪崩溃要求退学。作为辅导员，你该如何妥善处置？",
            "analysis": (
                "【破题思路与答题要点】\n"
                "1. 危机定性：资助公平质疑叠加校园网络舆情，已触发当事学生严重心理应激。\n"
                "2. 第一时间稳控与核查（双线并进）：\n"
                "   - 线下守护当事学生：立即当面陪伴安抚小张情绪，防止极端行为，暂停其刷手机看恶意评论；\n"
                "   - 事实核查：联合班级评议小组严格复核小张家庭经济证明、日常消费记录及球鞋/手机来源（如系亲戚赠予、二手、勤工助学所得或确实隐瞒情况）。\n"
                "3. 依法依规分类处置：\n"
                "   - 若核查无误、符合条件：经学院资助中心审核后，以保护隐私为前提通过班级/正规渠道澄清程序合法性，并联动网信/学工部门引导平台下架不实网暴帖；\n"
                "   - 若确有弄虚作假或高消费违规：按《资助管理办法》公正取消资格、严肃批评教育，同时仍做好小张心理托底，避免其因羞愧走向极端。\n"
                "4. 长效反思：优化评议民主透明度、加强学生消费观教育与理性网络素养引导。"
            ),
        },
        "talk_simulation": {
            "question": "【谈心谈话】大二班长小陈原本工作积极热情，但近期学院评优未入选、又有两名同学在班群阴阳怪气指责其“偏心”。小陈找到你提出辞去班长职务，并说“干得越多挨骂越多，以后只想独善其身”。请说明你的谈话思路与关键引导。",
            "analysis": (
                "【谈心谈话核心框架】\n"
                "1. 真诚肯定与情绪承接：\n"
                "   - 具体列举小陈一年来为班级做的实事，认可其委屈是完全正常的，不急着扣“缺乏大局观”的帽子。\n"
                "2. 理性复盘与能力赋能：\n"
                "   - 与其一起客观复盘评优规则与班群沟通细节：既指出个别同学情绪发泄不对（辅导员也会私下引导该同学），也帮小陈看到“事务公开透明、提前征求意见”能大幅减少误解。\n"
                "3. 价值重塑与边界建设：\n"
                "   - 引导小陈理解学生骨干的价值在于练就统筹协调与抗压能力，同时学会合理分工、不把所有责任一个人扛在肩上。\n"
                "4. 尊重选择与兜底支持：\n"
                "   - 给小陈一周“冷静缓冲期”再决定是否卸任；如继续留任则协助召开班委分工磨合会，如确需调整岗位也尊重其成长节奏，保护好优秀骨干的积极性。"
            ),
        },
    },
]


def _clean_html(text: str) -> str:
    """去除 RSS 摘要中的 HTML 标签、转义实体与冗余空白。"""
    if not text:
        return ""
    # 去掉 script/style 块
    cleaned = re.sub(r"<(script|style)[^>]*>[\s\S]*?</\1>", "", text, flags=re.I)
    # 去掉所有 HTML 标签
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    # 解码 &nbsp; &ldquo; 等实体
    cleaned = html.unescape(cleaned)
    # 合并空白
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _fetch_rss_headlines(limit: int = 12) -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    seen_titles = set()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CounselorWorkbench/1.0"}
    for source_name, url in PUBLIC_RSS_FEEDS:
        try:
            with httpx.Client(timeout=6.0, follow_redirects=True) as client:
                resp = client.get(url, headers=headers)
            if resp.status_code != 200:
                continue
            parsed = feedparser.parse(resp.content)
            picked = 0
            for entry in parsed.entries:
                title = _clean_html(entry.get("title") or "")
                link = (entry.get("link") or "").strip()
                desc = _clean_html(entry.get("summary") or entry.get("description") or "")
                if not title or title in seen_titles:
                    continue
                seen_titles.add(title)
                items.append(
                    {
                        "source_name": source_name,
                        "title": title,
                        "url": link,
                        "desc": desc[:180],
                    }
                )
                picked += 1
                if picked >= 4:
                    break
        except Exception:
            continue
        if len(items) >= limit:
            break
    return items[:limit]


def _add_auto_reminder(title: str, content: str, category_prefix: str = ""):
    """每日推送完成后自动写入一条提醒记录，并自动归档往日同类推送提醒以免积压。"""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    today_prefix = date.today().strftime("%Y-%m-%d")
    with db_session() as conn:
        if category_prefix:
            conn.execute(
                """
                UPDATE reminders
                SET is_done = 1, updated_at = datetime('now', 'localtime')
                WHERE is_done = 0 AND title LIKE ? AND title != ?
                """,
                (f"{category_prefix}%", title),
            )
        exists = conn.execute(
            "SELECT id FROM reminders WHERE title = ? AND remind_at LIKE ?",
            (title, f"{today_prefix}%"),
        ).fetchone()
        if not exists:
            conn.execute(
                """
                INSERT INTO reminders (title, content, remind_at, repeat_type, priority, sync_uid, updated_at)
                VALUES (?, ?, ?, 'once', 'normal', ?, datetime('now', 'localtime'))
                """,
                (title, content, now_str, uuid.uuid4().hex),
            )


def generate_daily_news(target_date: str = "", force: bool = False) -> Dict:
    push_date = target_date or date.today().strftime("%Y-%m-%d")
    with db_session() as conn:
        existing = conn.execute(
            "SELECT COUNT(*) AS cnt FROM daily_news WHERE push_date = ?", (push_date,)
        ).fetchone()["cnt"]
        if existing > 0 and not force:
            return {"ok": True, "skipped": True, "count": existing, "mode": "cached"}

    rss_items = _fetch_rss_headlines(limit=12)
    generated: List[Dict[str, str]] = []
    mode = "rss"

    if has_ai_key():
        rss_context = "\n".join(
            f"- [{x['source_name']}] {x['title']} ({x['url']})" for x in rss_items
        ) or "（今日暂未抓到外部 RSS，请结合近期国家教育、就业、思政、青年成长公开主旋律热点整理）"

        prompt = f"""你是高校辅导员每日工作情报助手。今天日期是 {push_date}。
参考以下今日公开权威新闻标题：
{rss_context}

请整理出严格 JSON 对象，格式如下：
{{
  "hotspots": [
    {{
      "title": "标题",
      "summary": "100字以内纯文本简明摘要",
      "counselor_angle": "辅导员工作切入点（如主题班会、防诈骗提醒、就业动员、心理疏导等）",
      "source_name": "来源媒体名",
      "source_url": "原始链接或留空"
    }}
  ],
  "ideology": [
    {{
      "title": "思政政策/学习强国风格学习专题标题",
      "summary": "核心精神与政策要点（120字以内纯文本）",
      "counselor_angle": "如何融入日常思想引领、党团活动或理论学习",
      "source_name": "思政学习参考",
      "source_url": "https://www.xuexi.cn/"
    }}
  ]
}}
要求：hotspots 输出 5 条与大学生/高教/就业/校园安全/社会热点密切相关的内容；ideology 输出 3 条适合辅导员每日学习的思政政策与理论要点。只输出合法 JSON，不要额外说明。"""
        try:
            raw = chat_completion(
                [
                    {"role": "system", "content": "你是一名资深高校辅导员专家，严谨客观，只输出合法 JSON。"},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.6,
                max_tokens=2600,
            )
            data = extract_json_block(raw)
            for item in data.get("hotspots", [])[:6]:
                generated.append(
                    {
                        "news_type": "hotspot",
                        "title": _clean_html(str(item.get("title", ""))),
                        "summary": _clean_html(str(item.get("summary", ""))),
                        "counselor_angle": _clean_html(str(item.get("counselor_angle", ""))),
                        "source_name": _clean_html(str(item.get("source_name", "权威媒体"))),
                        "source_url": str(item.get("source_url", "")).strip(),
                    }
                )
            for item in data.get("ideology", [])[:4]:
                generated.append(
                    {
                        "news_type": "ideology",
                        "title": _clean_html(str(item.get("title", ""))),
                        "summary": _clean_html(str(item.get("summary", ""))),
                        "counselor_angle": _clean_html(str(item.get("counselor_angle", ""))),
                        "source_name": _clean_html(str(item.get("source_name", "学习强国参考"))),
                        "source_url": str(item.get("source_url", "https://www.xuexi.cn/")).strip(),
                    }
                )
            mode = "ai"
        except Exception as e:
            mode = f"fallback({str(e)[:40]})"

    if not generated:
        for r in rss_items[:6]:
            generated.append(
                {
                    "news_type": "hotspot",
                    "title": r["title"],
                    "summary": r["desc"] or "点击原文链接查看详细报道（配置 AI Key 后将自动提炼辅导员工作摘要）。",
                    "counselor_angle": "可结合近期班会或年级群通知，关注学生思想动态与实际需求。",
                    "source_name": r["source_name"],
                    "source_url": r["url"],
                }
            )
        if not generated:
            generated.append(
                {
                    "news_type": "hotspot",
                    "title": "高校毕业生就业创业促进行动与重点群体“一人一策”帮扶要点",
                    "summary": "持续关注应届生求职节奏，精准摸排未落实去向毕业生需求，加强简历诊断、岗位推荐与心理疏导。",
                    "counselor_angle": "结合毕业班就业看板，本周重点联系 3-5 名待就业同学开展谈心指导。",
                    "source_name": "高教工作参考",
                    "source_url": "https://www.ncss.cn/",
                }
            )
        generated.extend(
            [
                {
                    "news_type": "ideology",
                    "title": "深入落实“立德树人”根本任务，善用“大思政课”贴近青年学生",
                    "summary": "把思想政治教育融入社会实践、校园文化与日常关怀中，用青年听得懂的语言讲清道理、回应关切。",
                    "counselor_angle": "可策划“行走的思政课”或结合专业特色的主题团日活动。",
                    "source_name": "学习强国·思政专题",
                    "source_url": "https://www.xuexi.cn/",
                },
                {
                    "news_type": "ideology",
                    "title": "扎实推进“一站式”学生社区建设，推动育人力量常态化下沉宿舍一线",
                    "summary": "围绕学生生活场域打通思想引领、学业辅导、心理支持与安全服务“最后一公里”。",
                    "counselor_angle": "每周安排固定宿舍走访时段，及时发现寝室人际或学业苗头性问题。",
                    "source_name": "全国高校思政网",
                    "source_url": "https://www.sizhengwang.cn/",
                },
            ]
        )

    with db_session() as conn:
        if force:
            conn.execute("DELETE FROM daily_news WHERE push_date = ?", (push_date,))
        for g in generated:
            if not g["title"]:
                continue
            conn.execute(
                """
                INSERT INTO daily_news (push_date, news_type, title, summary, counselor_angle, source_name, source_url)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    push_date,
                    g["news_type"],
                    g["title"],
                    g["summary"],
                    g["counselor_angle"],
                    g["source_name"],
                    g["source_url"],
                ),
            )

    if push_date == date.today().strftime("%Y-%m-%d"):
        _add_auto_reminder(
            f"今日时政与思政推送已更新（{push_date}）",
            f"已为你整理 {len(generated)} 条辅导员视角的时政热点与思政学习要点，可前往「每日时政与思政」阅读。",
            category_prefix="今日时政与思政推送已更新（",
        )
    return {"ok": True, "count": len(generated), "mode": mode, "push_date": push_date}


def generate_daily_quiz(target_date: str = "", force: bool = False) -> Dict:
    quiz_date = target_date or date.today().strftime("%Y-%m-%d")
    prev_bank_id = None
    with db_session() as conn:
        existing = conn.execute(
            "SELECT id, payload_json FROM daily_quizzes WHERE quiz_date = ?", (quiz_date,)
        ).fetchone()
        if existing and not force:
            return {"ok": True, "skipped": True, "quiz_date": quiz_date}
        if existing:
            try:
                prev_bank_id = json.loads(existing["payload_json"]).get("bank_id")
            except Exception:
                prev_bank_id = None

    payload = None
    source_mode = "builtin"

    if has_ai_key():
        prompt = f"""你是全国高校辅导员素质能力大赛命题专家。请为 {quiz_date} 生成一套全新的「辅导员素能大赛每日一练」，严格输出 JSON 格式：
{{
  "single_choice": [
    {{
      "question": "题干",
      "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
      "answer": "A",
      "analysis": "简明解析"
    }}
  ],
  "fill_blank": [
    {{
      "question": "题干（用______表示填空处）",
      "answer": "标准答案关键词",
      "analysis": "简明解析"
    }}
  ],
  "case_analysis": {{
    "question": "贴近高校真实场景的案例分析题（学业/心理/危机/网络舆情/党团/资助等）",
    "analysis": "分点给出破题定性、短期处置、中期帮扶、长效机制参考思路"
  }},
  "talk_simulation": {{
    "question": "贴近真实学生沟通的谈心谈话情景模拟题",
    "analysis": "分点给出谈话目标、共情切入、核心引导策略与参考话术"
  }}
}}
硬性要求：
1. single_choice 恰好 10 道；
2. fill_blank 恰好 10 道；
3. case_analysis 1 道；
4. talk_simulation 1 道；
5. 只输出合法 JSON，不要包含 Markdown 以外的多余解释。"""
        try:
            raw = chat_completion(
                [
                    {"role": "system", "content": "你是高校辅导员素质能力大赛资深评委，命题严谨准确，只输出合法 JSON。"},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.75,
                max_tokens=4000,
                timeout=90.0,
            )
            parsed = extract_json_block(raw)
            if (
                isinstance(parsed, dict)
                and len(parsed.get("single_choice", [])) >= 5
                and len(parsed.get("fill_blank", [])) >= 5
                and parsed.get("case_analysis")
                and parsed.get("talk_simulation")
            ):
                payload = parsed
                source_mode = "ai"
        except Exception:
            payload = None

    if payload is None:
        # 优先选择与当前不同的内置题库，便于用户换题体验
        candidates = [b for b in BUILTIN_QUIZ_BANKS if b.get("bank_id") != prev_bank_id]
        base = candidates[0] if candidates else BUILTIN_QUIZ_BANKS[0]
        payload = json.loads(json.dumps(base, ensure_ascii=False))
        source_mode = "builtin"

    title = f"辅导员素能大赛每日练习（{quiz_date}）"
    with db_session() as conn:
        if force:
            conn.execute("DELETE FROM daily_quizzes WHERE quiz_date = ?", (quiz_date,))
        conn.execute(
            """
            INSERT INTO daily_quizzes (quiz_date, title, source_mode, payload_json)
            VALUES (?, ?, ?, ?)
            """,
            (quiz_date, title, source_mode, json.dumps(payload, ensure_ascii=False)),
        )

    if quiz_date == date.today().strftime("%Y-%m-%d"):
        _add_auto_reminder(
            f"素能大赛每日题库已更新（{quiz_date}）",
            "今日 10 道单选、10 道填空、1 道案例分析与 1 道谈心谈话已准备就绪，快去刷题吧！",
            category_prefix="素能大赛每日题库已更新（",
        )
    return {"ok": True, "quiz_date": quiz_date, "source_mode": source_mode}
