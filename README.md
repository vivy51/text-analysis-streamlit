# 交互式文本分析 Web 应用（Streamlit 部署作业）

输入文章 URL → 抓取页面正文 → 正则清洗 + jieba 分词 → 词频统计 → pyecharts 可视化与交互过滤。

**公开访问链接**：https://text-analysis-app-skhrwxp5dcw9wmwk69jvzd.streamlit.app/
**GitHub 公开仓库**：https://github.com/vivy51/text-analysis-streamlit

## 功能

- URL 文本采集：Requests 请求目标页面，BeautifulSoup 解析 `body` 正文，优先定位 `.left_zw` / `article` / `.content` 容器，找不到时退化为整个 `body`。
- 文本预处理：正则去除 HTML 标签与非中英文数字字符，过滤停用词与单字。
- 分词与统计：jieba 精确模式分词，Counter 统计词频，展示有效分词总数、不同词汇数、过滤后入选词数。
- 可视化（pyecharts，侧边栏 `st.sidebar.selectbox` 筛选，共 8 种）：词云图、柱状图、折线图、饼图、玫瑰图、散点图、漏斗图、雷达图。
- 交互：侧边栏 `st.sidebar.slider` 按最低词频过滤低频词；展示词频排名前 20 的词汇表格；`@st.cache_data` 缓存抓取与图表脚本。
- 云端兼容：ECharts 与词云扩展脚本下载后内联渲染，避免浏览器外链证书或离线问题；默认国内链接超时时自动切换公开示例文本，保证首屏可用。

## 文件结构

```
text-analysis-streamlit/
├── app.py             # Streamlit 主程序（采集、分词、统计、8 种图表与交互）
└── requirements.txt   # 固定版本依赖
```

## 依赖（requirements.txt）

```
streamlit==1.69.0
pyecharts==2.1.0
requests==2.34.2
beautifulsoup4==4.15.0
jieba==0.42.1
```

## 本地运行

```bash
pip install -r requirements.txt
python -m streamlit run app.py
```

## Streamlit Cloud 部署

1. 将本仓库设为 Public，确保根目录包含 `app.py` 与 `requirements.txt`。
2. 打开 https://share.streamlit.io/ ，使用 GitHub 账号登录并授权。
3. New app → Repository 选择 `vivy51/text-analysis-streamlit` → Branch `main` → Main file `app.py` → Deploy。
4. 部署完成后复制生成的 `https://<app>.streamlit.app` 公开链接。
