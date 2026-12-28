# -*- coding: utf-8 -*-
"""交互式文本分析 Web 应用：URL 抓取 -> 分词词频 -> pyecharts 可视化 -> Streamlit 交互。"""

import re
from collections import Counter

import requests
from bs4 import BeautifulSoup
import jieba
import streamlit as st
import streamlit.components.v1 as components
from pyecharts.charts import WordCloud, Bar, Line, Pie, Scatter, Funnel, Radar
from pyecharts import options as opts

st.set_page_config(page_title="交互式文本分析", layout="wide")

DEFAULT_URL = "https://www.chinanews.com.cn/cj/2026/12-24/10753853.shtml"
FALLBACK_URL = "https://www.gutenberg.org/files/11/11-0.txt"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}
STOPWORDS = set("""
的 了 在 是 和 与 及 也 都 就 而 并 但 却 把 被 让 给 从 向 对 为 以 于 之 其 这 那 有 无
不 没 没有 会 能 可 要 将 已 已经 正在 一个 一种 一些 这样 那样 这个 那个 我们 他们 它们 自己
中 上 下 里 外 前 后 时 年 月 日 今天 近日 目前 如今 同时 此外 因此 所以 但是 然而 如果 虽然
表示 指出 认为 说 称 介绍 记者 本报 编辑 更加 非常 比较 主要 进行 通过 相关 方面
""".split())

CHART_TYPES = [
    "词云图", "柱状图", "折线图", "饼图", "玫瑰图", "散点图", "漏斗图", "雷达图"
]


@st.cache_data(show_spinner=False)
def fetch_and_count(url):
    """请求 URL 抓取正文，清洗后分词并统计词频。"""
    resp = requests.get(url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding or "utf-8"

    soup = BeautifulSoup(resp.text, "html.parser")
    body = soup.body or soup
    for tag in body(["script", "style", "noscript"]):
        tag.decompose()

    # 优先定位正文容器，找不到时取整个 body
    content = (
        body.select_one(".left_zw")
        or body.select_one("article")
        or body.select_one(".content")
        or body
    )
    text = content.get_text("\n", strip=True)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]+", " ", text)
    words = [
        w for w in jieba.lcut(text)
        if len(w) > 1 and not w.isspace() and w not in STOPWORDS
    ]
    return text, Counter(words)


@st.cache_data(show_spinner=False)
def get_js_bundle():
    """下载 ECharts 及词云扩展脚本并缓存，内联渲染以避免浏览器外链证书或离线问题。"""
    urls = {
        "echarts.min.js": "https://cdn.jsdelivr.net/npm/echarts@6.0.0/dist/echarts.min.js",
        "echarts-wordcloud.min.js": "https://cdn.jsdelivr.net/npm/echarts-wordcloud@2.1.0/dist/echarts-wordcloud.min.js",
    }
    return {name: requests.get(url, timeout=20).text for name, url in urls.items()}


def render_chart_html(chart):
    """把 pyecharts 生成的外部脚本引用替换为内联脚本。"""
    html = chart.render_embed()
    for name, code in get_js_bundle().items():
        html = re.sub(
            r'<script[^>]*src="[^"]*' + re.escape(name) + r'"[^>]*></script>',
            lambda _: "<script>" + code + "</script>",
            html,
        )
    return html


def build_chart(kind, data):
    """根据所选图形类型构建 pyecharts 图表。"""
    words = [w for w, _ in data]
    freqs = [c for _, c in data]
    title = opts.TitleOpts(title=f"词频分析 - {kind}（Top 20）")

    if kind == "词云图":
        return (
            WordCloud(init_opts=opts.InitOpts(width="100%", height="520px"))
            .add("", data, word_size_range=[20, 90], shape="circle")
            .set_global_opts(title_opts=title)
        )
    if kind == "柱状图":
        return (
            Bar()
            .add_xaxis(words)
            .add_yaxis("词频", freqs)
            .set_global_opts(
                title_opts=title,
                xaxis_opts=opts.AxisOpts(axislabel_opts=opts.LabelOpts(rotate=30)),
            )
        )
    if kind == "折线图":
        return (
            Line()
            .add_xaxis(words)
            .add_yaxis("词频", freqs, is_smooth=True)
            .set_global_opts(
                title_opts=title,
                xaxis_opts=opts.AxisOpts(axislabel_opts=opts.LabelOpts(rotate=30)),
            )
        )
    if kind == "饼图":
        return (
            Pie()
            .add("", data, radius=["30%", "70%"])
            .set_global_opts(title_opts=title)
            .set_series_opts(label_opts=opts.LabelOpts(formatter="{b}: {c}"))
        )
    if kind == "玫瑰图":
        return (
            Pie()
            .add("", data, radius=["20%", "75%"], rosetype="radius")
            .set_global_opts(title_opts=title)
        )
    if kind == "散点图":
        return (
            Scatter()
            .add_xaxis(words)
            .add_yaxis("词频", freqs)
            .set_global_opts(
                title_opts=title,
                xaxis_opts=opts.AxisOpts(axislabel_opts=opts.LabelOpts(rotate=30)),
            )
        )
    if kind == "漏斗图":
        return (
            Funnel()
            .add("词频", data)
            .set_global_opts(title_opts=title)
        )
    return (
        Radar()
        .add_schema(
            schema=[{"name": w, "max": max(freqs)} for w in words],
            shape="polygon",
        )
        .add("词频", [data])
        .set_global_opts(title_opts=title)
    )


# ---------------- 页面布局 ----------------
st.title("交互式文本分析 Web 应用")
st.caption("输入文章 URL → 抓取正文 → 分词统计 → 交互式可视化")

with st.sidebar:
    st.header("参数与图形筛选")
    st.selectbox("选择图表类型", CHART_TYPES, key="chart_type")
    min_freq = st.slider("低频词过滤（最低词频）", min_value=1, max_value=20, value=2)
    st.markdown("---")
    st.markdown("支持词云、柱状、折线、饼图、玫瑰、散点、漏斗、雷达共 8 种图形。")

url = st.text_input("请输入文章 URL", value=DEFAULT_URL)
start = st.button("抓取并分析", type="primary")

if start or "counter" not in st.session_state:
    try:
        with st.spinner("正在抓取并分析文本..."):
            raw_text, counter = fetch_and_count(url)
        st.session_state["counter"] = counter
        st.session_state["raw_text"] = raw_text
        st.session_state["url"] = url
    except Exception as e:
        if url == DEFAULT_URL:
            # 云端服务器可能无法访问国内站点，自动切换到公开示例文本
            try:
                with st.spinner("默认链接不可用，正在切换公开示例文本..."):
                    raw_text, counter = fetch_and_count(FALLBACK_URL)
                st.session_state["counter"] = counter
                st.session_state["raw_text"] = raw_text
                st.session_state["url"] = FALLBACK_URL
                st.info(f"默认链接抓取失败（{e}），已自动切换示例文本；也可输入其他文章 URL 重试。")
            except Exception as e2:
                st.error(f"抓取失败：{e}；备用链接也失败：{e2}")
        else:
            st.error(f"抓取或分析失败：{e}")

if "counter" in st.session_state:
    counter = st.session_state["counter"]
    total_words = sum(counter.values())
    top20 = [(w, c) for w, c in counter.most_common() if c >= min_freq][:20]

    col1, col2, col3 = st.columns(3)
    col1.metric("有效分词总数", total_words)
    col2.metric("不同词汇数", len(counter))
    col3.metric("过滤后入选词数", len(top20))

    if top20:
        chart = build_chart(st.session_state.get("chart_type", CHART_TYPES[0]), top20)
        components.html(render_chart_html(chart), height=560, scrolling=True)

        st.subheader("词频排名前 20 的词汇")
        st.table(
            [
                {"排名": i, "词汇": w, "词频": c}
                for i, (w, c) in enumerate(top20, 1)
            ]
        )
    else:
        st.warning("当前最低词频阈值过高，没有符合条件的词汇，请调低滑块。")
