# 書面研究報告

前瞻金融研究競賽書面研究報告的 LaTeX 原始檔，章節依主辦單位提供的格式範本。編譯後的 PDF 為根目錄的 `report.pdf`。

編譯需要 TeX Live（XeLaTeX、xeCJK、biber、latexmk）：

```bash
cd paper
make          # 編譯並輸出 ../report.pdf
make assets   # results/final/ 更新後重新產生表格與數字
make check    # 正文頁數與未完成的段落
```

各章節在 `sections/`，參考文獻在 `refs.bib`。`generated/` 內的表格、圖片與數字（`numbers.tex`）由 `build_assets.py` 從 `results/final/` 產生，請勿直接修改。
