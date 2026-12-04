"""HamTale: a phone-sized Streamlit dashboard for hamster watching.

Run from this folder:
    python -m streamlit run app.py
"""

from datetime import date, timedelta
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
LOG_PATH = BASE_DIR / "activity_log.csv"
VIDEO_PATH = BASE_DIR / "hamster.mp4"

TODAY = date(2026, 11, 14)
WEEKDAYS = "月火水木金土日"

# Daily story shown on the home screen. The toggle swaps only the exercise card.
NORMAL_EXERCISE = "42分"
CAUTION_EXERCISE = "15分"
MEAL_SUMMARY = "2時間前"


def seconds_text(seconds):
    return f"{float(seconds):.1f}秒"


def duration_text(seconds):
    seconds = float(seconds)
    if seconds >= 60:
        minutes = int(seconds // 60)
        remain = int(round(seconds - minutes * 60))
        if remain == 60:
            minutes += 1
            remain = 0
        return f"{minutes}分{remain}秒"
    return f"{seconds:.1f}秒"


def keep(text):
    """Keep a count and its unit on the same line."""
    return f'<span class="keep">{text}</span>'


def load_activity():
    """Read tracker results. Missing visits stay blank for the total row."""
    table = pd.read_csv(LOG_PATH)
    found = {}
    for _, row in table.iterrows():
        visits = row["visits"]
        if pd.isna(visits) or visits == "":
            visits = None
        else:
            visits = int(float(visits))
        found[row["zone"]] = {
            "visits": visits,
            "seconds": float(row["dwell_seconds"]),
        }
    return table, found


def zone_value(found, name, key, default=0):
    return found.get(name, {}).get(key, default)


def apply_theme():
    st.markdown(
        """
        <style>
        .stApp {
            background: #F6F0E6;
            color: #4E3423;
        }
        .stApp, .stMarkdown, p, span, label, h1, h2, h3 {
            font-family: "Yu Gothic", "Hiragino Sans", Meiryo, sans-serif;
        }
        header[data-testid="stHeader"] { display: none; }
        #MainMenu, footer { display: none; }
        .block-container {
            max-width: 460px;
            padding: 1.1rem 0.9rem 2.2rem;
            background: #FFFcf8;
            border: 1px solid #F0E2D0;
            border-radius: 28px;
            box-shadow: 0 12px 36px rgba(78, 52, 35, 0.08);
        }
        .brand-name {
            font-size: 28px;
            font-weight: 800;
            letter-spacing: 0.02em;
            color: #E07A2F;
            margin: 0;
        }
        .live-pill {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            background: #E7F6EC;
            color: #1F8A4C;
            border-radius: 999px;
            padding: 4px 10px;
            font-size: 13px;
            font-weight: 700;
        }
        .live-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #1F8A4C;
            display: inline-block;
        }
        .section-label {
            margin: 10px 0 8px;
            color: #7A5A43;
            font-size: 14px;
            font-weight: 700;
        }
        .hero {
            background: linear-gradient(180deg, #FFF4E4 0%, #FFE7CC 100%);
            border-radius: 20px;
            padding: 18px 16px;
            margin: 8px 0 14px;
        }
        .hero p {
            margin: 0;
            font-size: 20px;
            line-height: 1.45;
            font-weight: 800;
            color: #4E3423;
        }
        .status-card {
            background: #FFFFFF;
            border: 1px solid #F0E2D0;
            border-radius: 18px;
            padding: 14px 14px 12px;
            margin-bottom: 12px;
        }
        .card-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
        }
        .card-title {
            font-size: 18px;
            font-weight: 800;
            color: #4E3423;
        }
        .badge {
            border-radius: 999px;
            padding: 4px 10px;
            font-size: 12px;
            font-weight: 800;
            white-space: nowrap;
        }
        .badge-normal { background: #E7F6EC; color: #1F8A4C; }
        .badge-caution { background: #FFF6D8; color: #8A6A00; }
        .badge-change { background: #FFE6D2; color: #C65A12; }
        .big-number {
            font-size: 36px;
            font-weight: 800;
            line-height: 1.2;
            margin: 8px 0 4px;
            color: #4E3423;
        }
        .detail, .explain {
            margin: 0;
            color: #7A5A43;
            font-size: 14px;
            line-height: 1.55;
        }
        .explain {
            margin-top: 6px;
            color: #4E3423;
            font-weight: 700;
        }
        .keep { white-space: nowrap; }
        .note-box {
            background: #FFF8EE;
            border-radius: 16px;
            padding: 12px 14px;
            margin-top: 8px;
        }
        .note-box p {
            margin: 0 0 8px;
            color: #7A5A43;
            font-size: 12px;
            line-height: 1.6;
        }
        .note-box p:last-child { margin-bottom: 0; }
        .info-row {
            display: flex;
            justify-content: space-between;
            gap: 12px;
            padding: 8px 0;
            border-bottom: 1px solid #F0E2D0;
            color: #4E3423;
            font-size: 15px;
        }
        .info-row span:first-child { color: #7A5A43; }
        .stTabs [data-baseweb="tab-list"] {
            gap: 2px;
            background: #FFF8EE;
            border-radius: 14px;
            padding: 4px;
        }
        .stTabs [data-baseweb="tab"] {
            height: auto;
            padding: 8px 6px;
            border-radius: 10px;
            color: #7A5A43;
            font-size: 13px;
        }
        .stTabs [aria-selected="true"] {
            background: #FFFFFF;
            color: #E07A2F;
        }
        div[data-testid="stSegmentedControl"] {
            width: 100%;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def badge(level):
    styles = {
        "normal": ("badge-normal", "いつも通り"),
        "caution": ("badge-caution", "いつもより少なめ"),
        "change": ("badge-change", "いつもと違う様子"),
    }
    css, label = styles[level]
    return f'<span class="badge {css}">{label}</span>'


def status_card(title, level, number, detail, explain=""):
    explain_html = f'<p class="explain">{explain}</p>' if explain else ""
    st.markdown(
        f"""
        <div class="status-card">
            <div class="card-top">
                <div class="card-title">{title}</div>
                {badge(level)}
            </div>
            <div class="big-number">{number}</div>
            <p class="detail">{detail}</p>
            {explain_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def week_frame(exercise_today):
    labels = []
    exercise = [40, 44, 38, 46, 41, 43, exercise_today]
    sleep = [10.2, 9.6, 10.4, 9.8, 10.1, 9.9, 10.0]
    for offset in range(6, -1, -1):
        day = TODAY - timedelta(days=offset)
        labels.append(f"{day.month}/{day.day}({WEEKDAYS[day.weekday()]})")
    return pd.DataFrame(
        {"日": labels, "運動（分）": exercise, "睡眠（時間）": sleep}
    )


def line_chart(frame, column, color):
    chart = (
        alt.Chart(frame)
        .mark_line(point=True, strokeWidth=3, color=color)
        .encode(
            x=alt.X("日:N", sort=None, title=None),
            y=alt.Y(f"{column}:Q", title=column),
            tooltip=["日", column],
        )
        .properties(height=210, title=column)
        .configure_view(strokeWidth=0)
        .configure_axis(labelColor="#4E3423", titleColor="#7A5A43", gridColor="#F3E6D6")
        .configure_title(color="#4E3423", fontSize=16, anchor="start", font="Yu Gothic")
    )
    st.altair_chart(chart, width="stretch")


def render_home(found, mode):
    st.markdown(
        """
        <p class="brand-name">HamTale</p>
        <div class="live-pill"><span class="live-dot"></span>LIVE 見守り稼働中</div>
        <div class="section-label">今日のハムスターの様子</div>
        """,
        unsafe_allow_html=True,
    )
    mode = st.segmented_control(
        "デモ確認用の切り替え",
        options=["normal", "caution"],
        default="normal",
        required=True,
        format_func=lambda value: (
            "通常（いつも通り）" if value == "normal" else "注意（運動が少なめ：15分）"
        ),
        label_visibility="collapsed",
        key="demo_mode",
        width="stretch",
    )
    cautious = mode == "caution"
    if cautious:
        hero = "運動が少なめです。<br>今日は静かに過ごしています。"
        exercise_level = "caution"
        exercise_number = CAUTION_EXERCISE
        exercise_explain = "今日の運動はいつもより短めです。"
    else:
        hero = "今日も元気です！<br>いつも通りの生活リズムで<br>過ごしています"
        exercise_level = "normal"
        exercise_number = NORMAL_EXERCISE
        exercise_explain = "元気に動いています！"

    activity = seconds_text(zone_value(found, "Total activity", "seconds", 0.0))
    wheel_visits = zone_value(found, "Wheel", "visits", 0)
    wheel_seconds = seconds_text(zone_value(found, "Wheel", "seconds", 0.0))
    food_visits = zone_value(found, "Food", "visits", 0)
    food_seconds = seconds_text(zone_value(found, "Food", "seconds", 0.0))
    water_visits = zone_value(found, "Water", "visits", 0)
    water_seconds = seconds_text(zone_value(found, "Water", "seconds", 0.0))
    sleep_visits = zone_value(found, "Sleep", "visits", 0) or 0
    sleep_seconds = float(zone_value(found, "Sleep", "seconds", 0.0) or 0.0)
    sleep_explain = (
        "ハウス内で10分以上動きがない状態を睡眠として計測しています"
        if sleep_seconds > 0
        else "ハウス内で10分以上動きがなかった睡眠はありませんでした"
    )

    st.markdown(f'<div class="hero"><p>{hero}</p></div>', unsafe_allow_html=True)
    status_card(
        "🐾 運動（活動状況）",
        exercise_level,
        exercise_number,
        f"今回の動画での検知：{keep('総活動 ' + activity)}<br>{keep(f'回し車 {wheel_visits}回（{wheel_seconds}）')}",
        exercise_explain,
    )
    status_card(
        "💤 睡眠（休息状況）",
        "normal",
        duration_text(sleep_seconds),
        f"今回の動画での検知：{keep(f'ハウス {sleep_visits}回（{duration_text(sleep_seconds)}）')}",
        sleep_explain,
    )
    status_card(
        "🥕 食事（食生活）",
        "normal",
        MEAL_SUMMARY,
        f"今回の動画での検知：{keep(f'エサ {food_visits}回（{food_seconds}）')}<br>{keep(f'水 {water_visits}回（{water_seconds}）')}",
        "食事をする様子を確認しました",
    )
    st.markdown(
        '<p class="section-label">5つの場所の回数と時間</p>',
        unsafe_allow_html=True,
    )
    render_zone_counts(found)


def render_zone_counts(found):
    rows = (
        ("トイレ Toilet", "Toilet"),
        ("睡眠 Sleep", "Sleep"),
        ("回し車 Wheel", "Wheel"),
        ("食事 Food", "Food"),
        ("水 Water", "Water"),
    )
    for title, key in rows:
        visits = zone_value(found, key, "visits", 0) or 0
        seconds = duration_text(zone_value(found, key, "seconds", 0.0) or 0.0)
        if key == "Sleep":
            detail = f"ハウス内で10分以上動きがない状態を睡眠として計測しています。合計 {seconds} です。"
        else:
            detail = f"滞在時間は {seconds} です。"
        status_card(title, "normal", f"{visits}回", detail)


def render_camera(found):
    st.markdown('<p class="brand-name">カメラ</p>', unsafe_allow_html=True)
    st.markdown(
        '<p class="detail">トイレ、睡眠、回し車、食事、水の5つの場所を数えています。</p>',
        unsafe_allow_html=True,
    )
    if VIDEO_PATH.is_file():
        st.video(str(VIDEO_PATH))
    else:
        st.info("hamster.mp4 が同じフォルダにありません。")

    render_zone_counts(found)
    total = seconds_text(zone_value(found, "Total activity", "seconds", 0.0))
    st.markdown(
        f'<p class="explain">この動画で動いていた時間の合計は {total} です。</p>',
        unsafe_allow_html=True,
    )


def render_records(table, mode):
    exercise_today = 15 if mode == "caution" else 42
    frame = week_frame(exercise_today)
    st.markdown('<p class="brand-name">記録</p>', unsafe_allow_html=True)
    st.markdown(
        '<p class="section-label">1週間の運動時間と睡眠時間</p>',
        unsafe_allow_html=True,
    )
    line_chart(frame, "運動（分）", "#E07A2F")
    line_chart(frame, "睡眠（時間）", "#8C6A4F")
    if mode == "caution":
        summary = (
            "今日の運動は15分で、ふだんの40分前後より短めです。"
            "睡眠は約10時間で、休息はいつも通りです。"
        )
    else:
        summary = (
            "この1週間も、運動は40分前後、睡眠は約10時間で安定しています。"
            "今日も同じくらい動けています。"
        )
    st.markdown(f'<p class="explain">{summary}</p>', unsafe_allow_html=True)
    st.markdown(
        '<p class="detail">月〜土はいつものリズムの見本です。今日の運動時間は、ホームの切り替えに合わせています。</p>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<p class="section-label">今回の動画の解析結果</p>',
        unsafe_allow_html=True,
    )
    show = table.copy()
    names = {
        "Total activity": "総活動",
        "Food": "食事（Food）",
        "Water": "水（Water）",
        "Wheel": "回し車（Wheel）",
        "Toilet": "トイレ（Toilet）",
        "Sleep": "睡眠（ハウス）",
    }
    show["項目"] = show["zone"].map(lambda name: names.get(name, name))
    show["訪問回数"] = show["visits"].apply(
        lambda value: "—" if pd.isna(value) or value == "" else str(int(float(value)))
    )
    show["滞在秒数"] = show["dwell_seconds"].map(lambda value: f"{float(value):.2f}")
    st.dataframe(
        show[["項目", "訪問回数", "滞在秒数"]],
        hide_index=True,
        width="stretch",
    )


def render_notices(found, mode):
    food_visits = zone_value(found, "Food", "visits", 0)
    water_visits = zone_value(found, "Water", "visits", 0)
    notices = []
    if mode == "caution":
        notices.append(
            (
                "caution",
                "今日",
                "運動が少なめです",
                "今日の運動は15分で、いつもより短めです。様子を見てあげてください。",
            )
        )
    notices.extend(
        [
            (
                "normal",
                "今日",
                "食事の様子を確認しました",
                f"エサ皿の近くで {food_visits}回、動きを検知しました。",
            ),
            (
                "normal",
                "今日",
                "水を飲みに来ました",
                f"給水器のところで {water_visits}回、検知しました。",
            ),
            (
                "change",
                "3日前",
                "回し車の使い方",
                "回し車に乗っている時間が、その子のいつもの様子と少し違いました。",
            ),
            (
                "normal",
                "昨日",
                "1日のまとめ",
                "運動も睡眠も、いつも通りのリズムでした。",
            ),
        ]
    )

    st.markdown('<p class="brand-name">お知らせ</p>', unsafe_allow_html=True)
    st.markdown('<p class="section-label">これまでのお知らせ</p>', unsafe_allow_html=True)
    for level, when, title, body in notices:
        st.markdown(
            f"""
            <div class="status-card">
                <div class="card-top">
                    <div class="card-title">{title}</div>
                    {badge(level)}
                </div>
                <p class="detail">{when}</p>
                <p class="explain">{body}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown('<p class="section-label">この子の基本情報</p>', unsafe_allow_html=True)
    profile = [
        ("名前", "ファースト"),
        ("年齢", "7ヶ月"),
        ("体重", "148g"),
        ("性別", "オス"),
        ("種類", "ゴールデンハムスター"),
    ]
    rows = "".join(
        f'<div class="info-row"><span>{label}</span><span>{value}</span></div>'
        for label, value in profile
    )
    st.markdown(
        f'<div class="status-card">{rows}<p class="detail">アプリに登録してある情報です。</p></div>',
        unsafe_allow_html=True,
    )


def render_footer():
    st.markdown(
        """
        <div class="note-box">
            <p>プライバシー保護モード稼働中：ケージ外の映像はすべて端末内で黒塗り処理され、外部には送信されません</p>
            <p>※普段のその子自身の行動と比較するための表示であり、病気の診断を意味するものではありません</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main():
    st.set_page_config(page_title="HamTale", page_icon="🐹", layout="centered")
    apply_theme()
    if not LOG_PATH.is_file():
        st.error("activity_log.csv が同じフォルダにありません。先に tracker.py を実行してください。")
        return

    table, found = load_activity()
    home, camera, records, notices = st.tabs(
        ["🏠 ホーム", "📷 カメラ", "📊 記録", "🔔 お知らせ"]
    )
    with home:
        render_home(found, st.session_state.get("demo_mode", "normal"))
    with camera:
        render_camera(found)
    with records:
        render_records(table, st.session_state.get("demo_mode", "normal"))
    with notices:
        render_notices(found, st.session_state.get("demo_mode", "normal"))
    render_footer()


if __name__ == "__main__":
    main()
