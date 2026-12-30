# -*- coding: utf-8 -*-
"""
交互式文本分析 Web 应用（Streamlit）
====================================
整体流程：输入文章 URL → 抓取 body 正文 → 正则清洗 + jieba 分词 → 词频统计
          → 侧边栏选图形 / 过滤低频词 → pyecharts 8 种图表 + 前 20 词表

代码分四层，便于快速定位：
  1. 全局配置  —— 页面布局、默认/兜底 URL、请求头、停用词、可选图形清单
  2. 数据处理  —— fetch_and_count()：请求、正文提取、清洗分词、Counter 统计
  3. 图表渲染  —— build_chart() 分发 8 种图；get_js_bundle()/render_chart_html() 内联脚本
  4. 页面交互  —— sidebar 控件、URL 输入、容错抓取、指标卡、图表与词表展示

本地运行：python -m streamlit run app.py
"""

import re
from collections import Counter

import requests
from bs4 import BeautifulSoup
import jieba
import streamlit as st
import streamlit.components.v1 as components
from pyecharts.charts import WordCloud, Bar, Line, Pie, Scatter, Funnel, Radar
from pyecharts import options as opts

# ==================== 1. 全局配置 ====================

# 页面标题与宽屏布局（wide 让侧边栏 + 主区并排显示）
st.set_page_config(page_title="交互式文本分析", layout="wide")

# 默认文章：中新网正文页；兜底文章：海外服务器访问国内站点超时时使用的公开英文文本
DEFAULT_URL = "https://www.chinanews.com.cn/cj/2026/12-24/10753853.shtml"
FALLBACK_URL = "https://www.gutenberg.org/files/11/11-0.txt"

# 伪装成普通浏览器，避免部分站点拒绝无 User-Agent 的脚本请求
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

# 停用词表：过滤虚词、代词、新闻套话，避免「的、了、记者、表示」挤占高频榜
STOPWORDS = set("""
的 了 在 是 和 与 及 也 都 就 而 并 但 却 把 被 让 给 从 向 对 为 以 于 之 其 这 那 有 无
不 没 没有 会 能 可 要 将 已 已经 正在 一个 一种 一些 这样 那样 这个 那个 我们 他们 它们 自己
中 上 下 里 外 前 后 时 年 月 日 今天 近日 目前 如今 同时 此外 因此 所以 但是 然而 如果 虽然
表示 指出 认为 说 称 介绍 记者 本报 编辑 更加 非常 比较 主要 进行 通过 相关 方面
""".split())

# 侧边栏下拉框的 8 种可选图形
CHART_TYPES = [
    "词云图", "柱状图", "折线图", "饼图", "玫瑰图", "散点图", "漏斗图", "雷达图"
]


# ==================== 2. 数据处理层 ====================

@st.cache_data(show_spinner=False)  # 同一 URL 只抓一次；切换图形或滑块时不重复请求
def fetch_and_count(url):
    """
    抓取指定 URL 的正文并统计词频。

    参数: url —— 文章链接
    返回: (text 正文字符串, Counter 词频对象)
    步骤:
      1) requests 请求，按 apparent_encoding 自动识别中文编码
      2) BeautifulSoup 解析 body，先删除 script/style/noscript
      3) 优先取正文容器 .left_zw / article / .content，找不到则退回整个 body
      4) 正则去残留 HTML 标签、非中英数字符（等价于去标点）
      5) jieba 分词，去掉单字与停用词，用 Counter 计数
    """
    resp = requests.get(url, headers=HEADERS, timeout=15)
    resp.raise_for_status()                          # 4xx / 5xx 直接抛异常，交给页面容错处理
    resp.encoding = resp.apparent_encoding or "utf-8"

    soup = BeautifulSoup(resp.text, "html.parser")
    body = soup.body or soup                         # 题目要求以 body 为采集范围
    for tag in body(["script", "style", "noscript"]):
        tag.decompose()                              # 剔除脚本与样式，防止污染正文

    # 优先定位新闻正文容器，找不到时退化为整个 body
    content = (
        body.select_one(".left_zw")                  # 中新网正文 div
        or body.select_one("article")                # 通用语义化正文标签
        or body.select_one(".content")               # 常见 CMS 正文 class
        or body
    )
    text = content.get_text("\n", strip=True)
    text = re.sub(r"<[^>]+>", "", text)              # 兜底清理残留 HTML 标签
    text = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]+", " ", text)  # 只保留中英文与数字，去掉标点

    # 分词过滤：长度 > 1 且不在停用词表中
    words = [
        w for w in jieba.lcut(text)
        if len(w) > 1 and not w.isspace() and w not in STOPWORDS
    ]
    return text, Counter(words)


# ==================== 3. 图表渲染层 ====================

@st.cache_data(show_spinner=False)
def get_js_bundle():
    """
    下载并缓存 ECharts 主库与词云扩展脚本。

    为什么要内联：pyecharts 默认从外网 CDN 引用脚本，在 Streamlit iframe 中
    可能因证书校验失败导致图表空白；把脚本下载后内联进 HTML 可稳定渲染。
    """
    urls = {
        "echarts.min.js": "https://cdn.jsdelivr.net/npm/echarts@6.0.0/dist/echarts.min.js",
        "echarts-wordcloud.min.js": "https://cdn.jsdelivr.net/npm/echarts-wordcloud@2.1.0/dist/echarts-wordcloud.min.js",
    }
    return {name: requests.get(url, timeout=20).text for name, url in urls.items()}


def render_chart_html(chart):
    """把 pyecharts 生成的 <script src="..."> 外链替换为内联脚本，供 components.html 嵌入。"""
    html = chart.render_embed()
    for name, code in get_js_bundle().items():
        html = re.sub(
            r'<script[^>]*src="[^"]*' + re.escape(name) + r'"[^>]*></script>',
            lambda _: "<script>" + code + "</script>",
            html,
        )
    return html


def build_chart(kind, data):
    """
    根据下拉框所选的 kind，构建对应的 pyecharts 图表对象。
    data: [(词汇, 词频), ...]，已经过低频词阈值过滤，最多 20 项。
    """
    words = [w for w, _ in data]
    freqs = [c for _, c in data]
    title = opts.TitleOpts(title=f"词频分析 - {kind}（Top 20）")

    if kind == "词云图":
        # 字号随词频在 20~90 之间缩放，圆形布局
        return (
            WordCloud(init_opts=opts.InitOpts(width="100%", height="520px"))
            .add("", data, word_size_range=[20, 90], shape="circle")
            .set_global_opts(title_opts=title)
        )
    if kind == "柱状图":
        # X 轴标签旋转 30°，避免 20 个词挤在一起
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
        # 平滑曲线，展示词频递减的长尾趋势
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
        # 环形饼图，标签显示「词汇: 词频」
        return (
            Pie()
            .add("", data, radius=["30%", "70%"])
            .set_global_opts(title_opts=title)
            .set_series_opts(label_opts=opts.LabelOpts(formatter="{b}: {c}"))
        )
    if kind == "玫瑰图":
        # 南丁格尔玫瑰图：半径按词频缩放，强化头部词差异
        return (
            Pie()
            .add("", data, radius=["20%", "75%"], rosetype="radius")
            .set_global_opts(title_opts=title)
        )
    if kind == "散点图":
        # 词汇—词频二维散点分布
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
        # 按词频从高到低形成梯队
        return (
            Funnel()
            .add("词频", data)
            .set_global_opts(title_opts=title)
        )
    # 雷达图：20 个词作为 20 个维度，最大值取当前最高词频
    return (
        Radar()
        .add_schema(
            schema=[{"name": w, "max": max(freqs)} for w in words],
            shape="polygon",
        )
        .add("词频", [data])
        .set_global_opts(title_opts=title)
    )


# ==================== 4. 页面交互层 ====================

# 4.1 标题与流程说明
st.title("交互式文本分析 Web 应用")
st.caption("输入文章 URL → 抓取正文 → 分词统计 → 交互式可视化")

# 4.2 侧边栏：图形下拉筛选 + 低频词滑块过滤
with st.sidebar:
    st.header("参数与图形筛选")
    st.selectbox("选择图表类型", CHART_TYPES, key="chart_type")  # 选择结果存入 session_state
    min_freq = st.slider("低频词过滤（最低词频）", min_value=1, max_value=20, value=2)
    st.markdown("---")
    st.markdown("支持词云、柱状、折线、饼图、玫瑰、散点、漏斗、雷达共 8 种图形。")

# 4.3 主区：文章 URL 输入框与「抓取并分析」按钮
url = st.text_input("请输入文章 URL", value=DEFAULT_URL)
start = st.button("抓取并分析", type="primary")

# 4.4 抓取与容错：首次打开自动抓默认文章；点击按钮则按输入框的新 URL 重抓
#     结果缓存到 session_state，因此切换图形/滑块不会重新联网
if start or "counter" not in st.session_state:
    try:
        with st.spinner("正在抓取并分析文本..."):
            raw_text, counter = fetch_and_count(url)
        st.session_state["counter"] = counter
        st.session_state["raw_text"] = raw_text
        st.session_state["url"] = url
    except Exception as e:
        if url == DEFAULT_URL:
            # Streamlit Cloud 在海外，可能连不上国内站点 → 自动切到公开示例文本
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

# 4.5 指标卡：过滤掉词频低于 min_freq 的词，只保留前 20 名
if "counter" in st.session_state:
    counter = st.session_state["counter"]
    total_words = sum(counter.values())
    top20 = [(w, c) for w, c in counter.most_common() if c >= min_freq][:20]

    col1, col2, col3 = st.columns(3)
    col1.metric("有效分词总数", total_words)
    col2.metric("不同词汇数", len(counter))
    col3.metric("过滤后入选词数", len(top20))

    # 4.6 可视化图表：按 sidebar 选择生成图表并内联渲染到 iframe
    if top20:
        chart = build_chart(st.session_state.get("chart_type", CHART_TYPES[0]), top20)
        components.html(render_chart_html(chart), height=560, scrolling=True)

        # 4.7 前 20 词汇表：与图形、阈值联动
        st.subheader("词频排名前 20 的词汇")
        st.table(
            [
                {"排名": i, "词汇": w, "词频": c}
                for i, (w, c) in enumerate(top20, 1)
            ]
        )
    else:
        st.warning("当前最低词频阈值过高，没有符合条件的词汇，请调低滑块。")
