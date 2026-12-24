"""스레드 밤 글. 글만, 이미지 없음.

2026-12-11부터: 위로 글·블로그 요약은 반응이 거의 없어서(조회 수십, 좋아요 0에서 2)
띠가 나오는 글로 바꿈. 우선순위:
1. night/YYYYMMDD.txt  대화에서 미리 써 둔 '띠별 ○○' 공감 리스트 (AI 비용 없음)
2. cards/YYYYMMDD_night_blog.txt  블로그 요약 (요청 때만 생김)
3. 내일 띠별 미리 보기 (아침 카드와 같은 계산, AI 안 씀)
write_night(위로 글)은 예전 방식으로 남겨 둠.

- 아침 자동 게시 때 미리 만들어 cards/YYYYMMDD_night.txt 로 저장 (알림 메일로 미리보기)
- 밤 워크플로가 그 글을 스레드에 게시, 게시 기록 cards/YYYYMMDD_posted_night.txt

사용법: python night.py generate|publish [--date 2026-10-14] [--dry-run]
"""
import json
import os
import sys
from datetime import datetime

from lunar_python import Solar
from saju import GAN, ZHI, _ko_pillar

from card import _api, _wait, TH_API, KST, DEFAULT_MODEL, log

WEEK = "월화수목금토일"

# 요일별 밤 글 주제 (매일 글이 비슷해지지 않게)
THEMES = [
    ("월", "한 주를 시작하느라 무거웠던 마음 내려놓기. 월요일의 부담을 알아주고 첫날을 버틴 것을 인정해 주기."),
    ("화", "사람 사이. 동료·친구·가족과 주고받은 말과 마음, 삼킨 말이나 서운함을 다정하게 다독이기."),
    ("수", "나에게 너그러워지기. 스스로에게 엄격했던 마음, 작은 실수로 자신을 몰아세운 마음을 내려놓기."),
    ("목", "지친 몸과 마음의 쉼. 한 주의 피로가 쌓인 때, 쉬어도 된다고 허락해 주기."),
    ("금", "한 주를 버텨낸 나 칭찬하기. 크든 작든 이번 주에 해낸 것들을 알아봐 주기."),
    ("토", "소소한 여유와 행복. 늦잠, 맛있는 한 끼처럼 작은 즐거움을 마음껏 누려도 된다고 말해 주기."),
    ("일", "다음 주를 가볍게 맞이하기. 주말 끝의 아쉬움과 걱정을 덜어 주고 내일을 응원하기."),
]


def theme_angle(today):
    day, theme = THEMES[today.weekday()]
    return (f"이번 글의 주제({day}요일): {theme}\n"
            "비유는 오늘 일진의 상징에서 고르되, 주제와 자연스럽게 이어지는 것으로.")


def night_path(today):
    return os.path.join("cards", f"{today:%Y%m%d}_night.txt")


def night_marker(today):
    return os.path.join("cards", f"{today:%Y%m%d}_posted_night.txt")


def write_night(today, angle=""):
    from anthropic import Anthropic
    gz = Solar.fromYmd(today.year, today.month, today.day).getLunar().getDayInGanZhi()
    g, z = GAN[gz[0]], ZHI[gz[1]]
    ko_day = f"{g[0]}{z[0]}일"                 # 예: 경신일 (한글만, 한자 없이)
    prompt = f"""오늘({today.month}월 {today.day}일 {WEEK[today.weekday()]}요일)은 {_ko_pillar(gz)}일입니다.
천간 {gz[0]}({g[0]}, {g[1]}·{g[2]}), 지지 {gz[1]}({z[0]}, {z[1]}, {z[2]}띠).
사주(명리학)에서 오늘 글자가 상징하는 이미지를 바탕으로, 하루를 마친 사람에게 건네는
스레드(Threads) 밤 글을 써 주세요.

가장 중요한 것: 처음 보는 사람이 한 번 읽고 '아, 이런 말이구나' 하고 바로 이해해야 합니다.
수수께끼 같거나, 문장이 뚝뚝 끊기거나, 무슨 뜻인지 생각해야 하는 글은 실패입니다.

글의 흐름 (이 순서대로, 문장끼리 '그래서/그러니까/그런데'로 자연스럽게 이어지게):
1. 주제: 첫 문장은 반드시 '오늘은 {ko_day}이에요.'로 시작하고, 이어서 사주로 보면 어떤 날인지 +
   그게 무슨 뜻인지 한두 문장으로 분명하게.
   (예: '오늘은 {ko_day}이에요. 사주로 보면 큰 바위 같은 날이래요. 쉽게 흔들리지 않는 단단한 기운이 강한 날이라는 뜻이에요.')
2. 공감: 그 기운이 오늘 하루에 어떻게 느껴졌을지, 누구나 겪는 평범한 장면 하나로.
3. 의미: 그래서 오늘의 나에게 어떤 의미인지, 위로나 응원 한두 문장.
4. 마무리: 첫 문장의 이미지로 돌아와 따뜻하게 맺기.

쓰는 법:
- 초등학생도 아는 쉬운 단어. 한자와 명리 용어(오행, 일간, 십신, 경금, 경신일 등) 쓰지 말 것.
- 비유는 처음부터 끝까지 딱 하나. 다른 비유를 덧붙이지 말 것.
- 비유는 누구나 바로 떠올리는 좋은 이미지로 (바위, 보석, 나무, 햇살, 강물처럼).
  칼·불·폭풍처럼 무섭거나 오해할 수 있는 이미지는 피할 것.
- 다정한 존댓말. 공백 포함 250~320자. 3~4문단, 문단 사이 빈 줄 하나.

금지: '나'의 경험담, 지어낸 사례나 일화, '여러분', '~해보는 건 어떨까요', '오늘도 화이팅',
이모지, 해시태그, 질문으로 끝내기, 판매·링크·프로필 언급.
{angle}
글만 출력하세요."""
    client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    def ask(content):
        resp = client.messages.create(
            model=DEFAULT_MODEL, max_tokens=4096, output_config={"effort": "medium"},
            messages=[{"role": "user", "content": content}],
            extra_headers={"anthropic-beta": "server-side-fallback-2026-07-01"},
            extra_body={"fallbacks": "default"},
        )
        if resp.stop_reason == "refusal":
            raise RuntimeError(f"AI가 생성을 거절함: {resp.stop_details}")
        return "".join(b.text for b in resp.content if b.type == "text").strip()

    draft = ask(prompt)
    # 편집자 단계: 사주를 모르는 사람 눈으로 다시 읽고, 이해 안 되거나 끊기는 곳을 고친다
    final = ask(f"""아래는 스레드에 올릴 밤 글 초안입니다. 사주를 전혀 모르는 30대 직장인이 처음 읽는다고 생각하고 검토하세요.
- 무슨 말인지 바로 이해되나요? 비유가 왜 나왔는지 설명돼 있나요?
- 문장끼리 자연스럽게 이어지나요? 갑자기 다른 이야기로 튀는 곳은 없나요?
- 비유가 처음부터 끝까지 딱 하나인가요? (금속·바위·원석처럼 섞이면 하나로 통일)
- 첫 문장 '오늘은 {ko_day}이에요.'는 그대로 둘 것. 그 외의 한자(庚, 辛 등)나 명리 용어는 빼고 쉬운 말로만.
- 마지막 줄이 앞 내용과 연결되나요?
문제가 있으면 고쳐서, 없으면 그대로 최종 글만 출력하세요. 설명이나 머리말 없이 글만.
원래 규칙(쉬운 말, 다정한 존댓말, 공백 포함 250~320자, 이모지·해시태그·질문·판매 문구 금지)은 지키세요.
길면 반복되는 문장과 군더더기를 빼서 줄이세요.

[초안]
{draft}""")
    if len(final) > 400:                       # 그래도 길면 한 번 더 줄이기
        final = ask("아래 글을 뜻과 흐름은 그대로 두고 공백 포함 300자 안팎으로 줄여 주세요. "
                    "글만 출력하세요.\n\n" + final)
    if len(final) > 500:                       # 스레드 한도: 문장 끝에서 자르기
        cut = final[:500]
        final = cut[:max(cut.rfind("요."), cut.rfind("다."), cut.rfind("."))+2].strip()
    if ko_day not in final:                    # 일진 이름이 빠졌으면 첫머리에 붙이기
        final = f"오늘은 {ko_day}이에요. " + final
    return final


def blog_night_path(today):
    """PC의 블로그 자동 작성(daily_blog.py)이 아침에 올려 두는 블로그 요약 글."""
    return os.path.join("cards", f"{today:%Y%m%d}_night_blog.txt")


def prepared_path(today):
    """미리 써 둔 밤 글 (띠별 공감 리스트). 2026-12-11부터 기본 형식."""
    return os.path.join("night", f"{today:%Y%m%d}.txt")


def preview_night(today):
    """써 둔 글이 없는 날: 아침 카드와 같은 계산으로 '내일 띠별 미리 보기' (AI 안 씀)."""
    from datetime import timedelta
    from card import build_rows
    tm = today + timedelta(days=1)
    _, rows = build_rows(tm)
    top = max(r["star"] for r in rows)
    low = min(r["star"] for r in rows)
    best = [r for r in rows if r["star"] == top]
    worst = [r for r in rows if r["star"] == low]
    lines = [f"내일 {tm.month}월 {tm.day}일 {WEEK[tm.weekday()]}요일, 띠별 미리 보기", "",
             "운 좋은 띠: " + ", ".join(r["tti"] + "띠" for r in best),
             best[0]["meaning"]]
    if low <= 2:
        lines += ["", "조심할 띠: " + ", ".join(r["tti"] + "띠" for r in worst), worst[0]["meaning"]]
    lines += ["", "전체 띠 별점은 내일 아침에 올라와요.", "내 띠 있어요?"]
    return "\n".join(lines)


EMOJI = dict(zip("子丑寅卯辰巳午未申酉戌亥", "🐭🐮🐯🐰🐲🐍🐴🐑🐵🐔🐶🐷"))
LUCKY_HEAD = ["내일 그냥 운 좋은 세 띠", "내일 웃을 일 생기는 띠", "내일 일이 술술 풀리는 띠",
              "내일 도와주는 사람 생기는 띠", "주말 시작부터 운 좋은 띠",
              "내일 일요일, 기분 좋은 일 생기는 띠", "내일 월요일, 출근길부터 잘 풀리는 띠"]
LUCKY_END = ["해당되면 태어난 해 남기고 가요 🍀", "내 띠 있으면 받아 가요 🍀",
             "가족·친구 띠 있으면 알려 주세요 🍀"]
# 요일별 설명 (삼합 = 같은 편이 생겨 일이 풀림, 육합 = 짝처럼 손발 맞는 사람의 도움). 뜻은 같고 표현만 바꿈
REASONS = [
    ("같은 편이 생겨 일이 술술 풀리고", "손발 맞는 사람에게 도움 받는 날이에요."),
    ("내 편이 늘어 웃을 일이 많아지고", "마음 맞는 사람과 즐거운 일이 생기는 날이에요."),
    ("막혔던 일이 한 번에 풀리기 쉽고", "부탁하면 흔쾌히 들어주는 사람이 있는 날이에요."),
    ("내 편이 되어 주는 사람이 여럿 생기고", "짝꿍 같은 사람이 손을 보태 주는 날이에요."),
    ("어디를 가도 분위기가 내 편이고", "같이 있는 사람과 손발이 척척 맞는 날이에요."),
    ("모임이나 약속이 즐겁게 흘러가고", "가까운 사람과 마음이 잘 통하는 날이에요."),
    ("한 주 시작부터 일이 술술 풀리고", "함께 일하는 사람과 손발이 잘 맞는 날이에요."),
]


def birth_years(zhi):
    """그 띠의 태어난 해 (지금 20대 초반부터 70대 초반까지)."""
    k = "子丑寅卯辰巳午未申酉戌亥".index(zhi)
    return [y for y in range(1955, 2006) if (y - 4) % 12 == k]


# 기념일 (2026-12-25 사장님: "크리스마스 같은 기념일엔 기념일 관련 글로").
# 큰 기념일은 night/에 띠별 리스트를 미리 써 두고, 못 쓴 날도 자동 글 제목에 기념일이 들어가게.
# 현충일처럼 추모하는 날은 '운 좋은 띠'와 어울리지 않아 뺌.
SOLAR_DAYS = {"0101": "새해 첫날", "0214": "발렌타인데이", "0301": "삼일절", "0314": "화이트데이",
              "0505": "어린이날", "0508": "어버이날", "0515": "스승의 날", "0815": "광복절",
              "1003": "개천절", "1009": "한글날", "1111": "빼빼로데이", "1224": "크리스마스이브",
              "1225": "크리스마스", "1231": "올해 마지막 날"}
LUNAR_DAYS = {(1, 1): "설날", (1, 15): "정월대보름", (4, 8): "부처님오신날", (8, 15): "추석"}
JIEQI_DAYS = {"立春": "입춘", "冬至": "동지"}


def holiday(d):
    """그날 기념일 이름 (없으면 None)."""
    if f"{d:%m%d}" in SOLAR_DAYS:
        return SOLAR_DAYS[f"{d:%m%d}"]
    lunar = Solar.fromYmd(d.year, d.month, d.day).getLunar()
    if lunar.getMonth() > 0 and (lunar.getMonth(), lunar.getDay()) in LUNAR_DAYS:   # 윤달(음수) 제외
        return LUNAR_DAYS[(lunar.getMonth(), lunar.getDay())]
    return JIEQI_DAYS.get(lunar.getJieQi())


def _iyeyo(word):
    """받침 있으면 '이에요', 없으면 '예요'."""
    c = ord(word[-1]) - 0xAC00
    return "이에요" if 0 <= c < 11172 and c % 28 else "예요"


def lucky_night(today):
    """기본 밤 글: 내일 별 다섯 개 띠(삼합 둘 + 육합 하나) + 태어난 해. AI 안 씀.
    스레드 인기 사주 글 조사(2026-12-11): 12띠 전부보다 '고른 두세 띠 + 출생 연도 + 해당되면 남겨 달라'가
    좋아요 200에서 800, 댓글 수십에서 수백으로 가장 반응이 큼."""
    from datetime import timedelta
    from card import build_rows
    tm = today + timedelta(days=1)
    _, rows = build_rows(tm)
    best = [r for r in rows if r["star"] == 5]
    head = LUCKY_HEAD[today.weekday()]
    h_tm, h_today = holiday(tm), holiday(today)
    if h_tm:                                     # 기념일 전날: 내일 기념일에 운 좋은 띠
        head = f"내일 {h_tm}, 운 좋은 세 띠"
    elif h_today:                                # 기념일 당일
        head = f"오늘은 {h_today}{_iyeyo(h_today)}.\n내일 운 좋은 세 띠"
    lines = [head, ""]
    for r in best:
        lines.append(f"{EMOJI[r['zhi']]} {r['tti']}띠 " + " • ".join(map(str, birth_years(r["zhi"]))))
    sam = [r["tti"] + "띠" for r in best if r["rel"] == "삼합"]
    yuk = [r["tti"] + "띠" for r in best if r["rel"] == "육합"]
    s_txt, y_txt = REASONS[today.weekday()]
    lines.append("")
    if sam:
        lines.append(f"{'·'.join(sam)}는 {s_txt}" + ("," if yuk else "요."))
    if yuk:
        lines.append(f"{'·'.join(yuk)}는 {y_txt}")
    lines += ["", LUCKY_END[today.toordinal() % len(LUCKY_END)]]
    return "\n".join(lines)


def make_night(today):
    """밤 글: 써 둔 띠별 글(주말) → 블로그 요약 → 내일 운 좋은 띠 순
    (이미 있으면 그대로 둠 → 미리보기한 글이 그대로 게시됨)."""
    for path in (prepared_path(today), blog_night_path(today)):
        if os.path.exists(path):
            return open(path, encoding="utf-8").read().strip()
    p = night_path(today)
    if os.path.exists(p):
        return open(p, encoding="utf-8").read()
    text = lucky_night(today)
    os.makedirs("cards", exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    log(f"밤 글 생성: {p}")
    return text


def posted_tonight(token, today):
    """스레드에 오늘 18시(한국) 이후 올라간 글이 이미 있는지 (12/3 두 번 게시 재발 방지)."""
    posts = _api(TH_API, "GET", "me/threads", fields="timestamp", limit=5, access_token=token).get("data", [])
    for p in posts:
        t = datetime.strptime(p["timestamp"], "%Y-%m-%dT%H:%M:%S%z").astimezone(KST)
        if t.date() == today and t.hour >= 18:
            return True
    return False


def publish_night(today, dry_run=False):
    if os.path.exists(night_marker(today)):
        log("오늘 밤 글은 이미 게시됨")
        return
    hour = datetime.now(KST).hour
    if not dry_run and not (18 <= hour <= 23):     # 예약이 밀려 새벽·낮에 돌면 올리지 않음
        log(f"지금은 {hour}시라 밤 글을 올리지 않음 (18~23시에만 게시)")
        return
    token = os.environ["THREADS_TOKEN"]
    if posted_tonight(token, today):              # 기록 파일이 늦게 올라와도 두 번 올리지 않게
        log("오늘 18시 이후 이미 올라간 글이 있어 건너뜀")
        return
    text = make_night(today)
    cid = _api(TH_API, "POST", "me/threads", media_type="TEXT", text=text, access_token=token)["id"]
    _wait(TH_API, cid, token, "status", ("FINISHED",), 20)
    if dry_run:
        log("[테스트] 밤 글 게시 직전까지 확인 (게시 안 함)")
        return
    mid = _api(TH_API, "POST", "me/threads_publish", creation_id=cid, access_token=token)["id"]
    link = _api(TH_API, "GET", mid, fields="permalink", access_token=token).get("permalink")
    with open(night_marker(today), "w", encoding="utf-8") as f:
        f.write(f"{datetime.now(KST).isoformat()} {link}\n")
    log(f"밤 글 게시: {link}")


if __name__ == "__main__":
    args = sys.argv[1:]
    today = datetime.now(KST).date()
    if "--date" in args:
        today = datetime.strptime(args[args.index("--date") + 1], "%Y-%m-%d").date()
    cmd = args[0] if args else "generate"
    if cmd == "generate":
        print(make_night(today))
    elif cmd == "publish":
        publish_night(today, dry_run="--dry-run" in args)
    else:
        sys.exit(__doc__)
