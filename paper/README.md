# 書面研究報告（前瞻金融研究競賽）

研究主題：生成式 AI 與行為財務研究（永豐銀行）。**上傳截止：2026/12/21（一）23:59，PDF。**
匯出的報告在儲存庫根目錄：[`../report.pdf`](../report.pdf)。

## 要繳交的東西

| 項目 | 規定（簡章） | 在哪裡 |
|---|---|---|
| 書面研究報告 | PDF，正文 8–12 頁（不含附錄、參考文獻），依官方格式範本 | `make` → `../report.pdf` |
| AI 使用聲明書 | 工具名稱、使用環節與用途 | `submission/AI工具使用聲明書_final.docx` / `.pdf` |
| 重現資料包 | 非必要，但列入「創意 20%」輔助審查 | 本 GitHub 儲存庫（報告第 6 節已附連結） |

第一階段評分：研究問題與資料取得 25%、**識別策略與假設辯護 30%**、結果詮釋與政策連結 25%、
問題或研究方法的創意 20%。每個 `sections/*.tex` 開頭都註明對應的評分項目與建議頁數。

## 資料夾

```
paper/
  main.tex            主檔：章節順序依官方範本（封面、摘要、1–6、附錄）
  preamble.tex        版面：Letter 紙、邊界 2.54/3.17 cm、標楷體、標題 16 pt、節標題 14 pt、內文 12 pt
  sections/           每節一個檔案 ← 平常只改這裡
  refs.bib            參考文獻（APA）；每筆繳交前要對照原文
  build_assets.py     從 results/final/ 產生下面 generated/ 的內容
  generated/          自動產生，不要手改：numbers.tex（數字巨集）、tables/、figures/
  submission/         實際上傳的最終檔案（AI 聲明書等）
  slides/             決賽簡報（1/19 前，15 頁）
  notes/              文獻筆記、評審回饋
```

## 分工與時程（Notion 12/13 會議）

| 檔案 | 章節 | 負責 |
|---|---|---|
| `sections/00_cover.tex`、`00_abstract.tex` | 封面、摘要 | Justin |
| `sections/01_problem.tex` | 1. 問題定義（緒論、商業應用、文獻回顧） | Justin |
| `sections/02_method_data.tex` | 2. 執行方法與資料說明 | Victor |
| `sections/03_results.tex` | 3. 實證結果（RQ1–RQ3） | Jim |
| `sections/03_results.tex`（3.2 實務應用） | 實務應用 | Justin |
| `sections/04_conclusion.tex` | 4. 結論與具體建議、研究限制 | Justin |
| `refs.bib` | 5. 參考文獻（APA） | Justin（各人補自己引用的） |
| `sections/appendix.tex` | 附錄：迴歸表、13 種穩健性 | Jim |
| `sections/appendix.tex`（B 提示詞設計指南） | 附錄 B：Prompt Design Guide | Justin |
| `submission/` | AI 使用聲明書 | Justin 彙整 |

12/16 資料凍結、開寫 → 12/17 Jim 發三個 RQ 主要數字 → 12/18 各節初稿合併 → 12/19–20 交叉審閱 →
12/20 上傳 → **12/21 23:59 截止**。

## 怎麼寫

1. **只改自己負責的檔案**（上表），衝突最少；完成後 commit 並 push。
2. **數字不要手打**，用下面的巨集與表格；需要新的，改 `build_assets.py` 再 `make assets`。
3. 還沒寫完的地方用 `\todo{...}`（PDF 中顯示為紅字）；`make check` 會列出剩下幾個。
4. 引用：`\textcite{odean1998}` →「Odean (1998)」、`\parencite{odean1998}` →「(Odean, 1998)」。
5. 寫作原則（教授 12/8）：正文放 PGR／PLR／DE、迴歸摘要與經濟意涵，完整迴歸與穩健性放附錄；
   「LLM 忠實依設定重現行為」與「LLM 有與人類相同的心理機制」分開講，不宣稱後者。

## 數字與表格（`make assets` 自動產生）

數字巨集（`generated/numbers.tex`，Odean 算法）：`\DEnoPersona` `\DEnoPersonaCI`（N0）、
`\DEbalanced` `\DEbalancedCI` `\RatioBalanced`（64 均衡人設）、`\RatioBarber`、
`\ManipEffect` `\ManipEffectCI`（N1 − N0，20 條路徑）、`\ICCrep` `\ICCrepCI`、
`\ABpearson` `\ABccc` `\ABsignAgree`、`\OOSslope` `\OOSslopeCI` `\OOSrsq` `\OOSpersonas`、`\SolSpearman`。

表格（`\input{generated/tables/<名稱>}`）：`rq1_cells`、`factor_effects`、`manipulation_check`、`stability`；附錄 B 用 `guide_sentences`、`guide_wording`、`guide_beliefs`。
圖片（`\includegraphics{<名稱>}`）：`generated/figures/` 內 12 張（英文標籤，由 `analyze-final` 產生）。

## 編譯

需要 TeX Live（含 XeLaTeX、xeCJK、biber、latexmk）。在 `paper/` 中：

```bash
make            # 編譯並匯出 ../report.pdf，並檢查頁數與 TODO
make assets     # 結果更新後重新產生表格、圖片、數字
make watch      # 存檔自動重新編譯
```

**字型：** 範本使用標楷體。編譯時依序找 DFKai-SB（Windows）→ BiauKai TC → Kaiti TC → AR PL UKai TW
（Overleaf）→ 其他明體／黑體，`make check` 會顯示實際用了哪個。Mac 上要用正式的標楷體：
打開「字體簿」，搜尋 **BiauKai TC**（標楷體-繁），按「下載」即可。

**Overleaf：** 不要把整個儲存庫連到 Overleaf（`cache/` 有十多萬個檔案）。只上傳 `paper/` 資料夾
（壓縮成 zip 後 New Project → Upload），編譯器選 XeLaTeX。改完再把檔案拷回儲存庫 commit。

## 提交前檢查

- [ ] 封面：研究題目、團隊名稱、學校、成員、指導教授
- [ ] 摘要 300–500 字
- [ ] `make check`：正文 8–12 頁、TODO 為 0
- [ ] `refs.bib` 每筆文獻都對照過原文
- [ ] 圖表標籤為中文（目前 `generated/figures/` 為 `analyze-final` 產生之英文版）
- [ ] AI 使用聲明書與實際使用情形一致（含論文撰寫階段；見根目錄 `AI_USE_LOG.md`）
- [ ] GitHub 儲存庫為公開、可下載
