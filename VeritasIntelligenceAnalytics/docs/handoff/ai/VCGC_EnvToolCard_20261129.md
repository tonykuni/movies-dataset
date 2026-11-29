# VCGC 環境工具全景卡

```
[計] vcgc env audit · 環境 1 · requirements 冊 3(25 套件)· 外部工具 java=True tesseract=False gs=False git=True gh=True · PDF 隔離環境 無(待 pdftools --apply) · 1.0s · YELLOW
  [YEL] current(local)(VCGC)· py 3.13.18 · 裝 156 · pandas=3.0.5 duckdb=2.0.1 pdfplumber=0.11.10 camelot-py=- tabula-py=- pymupdf=- · 缺(冊列)5 · 缺(只 import)30
      缺冊列:dateparser, jieba, pymupdf, streamlit, yfinance
      只 import 未列冊(不自動裝,黃):akshare, camelot-py, chardet, dash, dask, flow-hub, flow-macro, flow-pillar-a, flow-selftest, flow-sim, flow-ui, flow-validate, google, googleapiclient, ipython, keyring, nlp-driver, numba, odf, opencv-python-headless
NEXT: 冊列的缺 → fill --apply 已補(看上面);只 import 未列冊的 → 貼給 AI 裁要不要進 VIA_Env_Requirements 新版;PDF 工具走 envs\via_pdf_tools(VRN v0131 橋)
```
