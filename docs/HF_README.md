---
license: gpl-3.0
task_categories:
  - text-retrieval
  - text-classification
language:
  - zh
  - en
tags:
  - papers
  - academic
  - bibliography
  - nlp
  - computer-vision
  - machine-learning
pretty_name: PaperVault
size_categories:
  - 100K<n<1M
configs:
  - config_name: papers
    data_files: "cache/cache.jsonl.gz"
    default: true
  - config_name: abstract_backfill_progress
    data_files: "cache/abstract_backfill_progress.jsonl.gz"
---
<!-- dataset-card:hf-metadata-end -->

# PaperVault Dataset · 论文元数据库

## 🔎 项目简介 · Overview

PaperVault 是一份**持续自动更新**的统一论文元数据库，覆盖自然语言处理、计算机视觉、机器学习、数据挖掘、数据库、语音、系统、网络、安全、理论计算机科学、人机交互、计算机图形学与多媒体等方向的顶级会议与期刊。PaperVault is a **continuously-updated, unified metadata database** of papers from top-tier conferences and journals across NLP, Computer Vision, Machine Learning, Data Mining, Databases, Speech, Systems, Networking, Security, Theory, HCI, Graphics, and Multimedia.

> 🌐 源仓库 / Source: **[github.com/youngfish42/PaperVault](https://github.com/youngfish42/PaperVault)** — Web UI、REST API、采集流水线、Issues / PRs 全部在那里 · Web UI, REST API, crawling pipelines and issues/PRs all live there.
>
> 🌐 在线搜索 / Live search: **[papervault.top](https://papervault.top)** — 直接使用 Web 检索界面，无需下载数据 · Use the web search UI directly without downloading the dataset.
>
> 🪞 镜像 / Mirror: **[modelscope.cn/datasets/youngfish42/PaperVault](https://www.modelscope.cn/datasets/youngfish42/PaperVault)** — 每日从 Hugging Face 同步 README、主缓存、仓库配置与统计图 · Daily mirror of the README, main cache, repository configuration and charts from Hugging Face.

---

## 🆕 最近更新 · Recent Update

<!-- hf-recent-update-start -->
- 📅 **最近更新 · Last updated**: _等待首次同步 · pending first sync_
- 📊 **数据库规模 · Database size**: _等待首次同步 · pending first sync_
<!-- hf-recent-update-end -->

---

## 📈 数据看板 · Statistics at a Glance

下列 4 张统计图与 `cache.jsonl.gz` 同源同步，反映本数据集的最新状态。The four charts below are generated from the same `cache.jsonl.gz` and always reflect the latest state of this dataset.

<p align="center">
  <img src="pics/stats/stats_overview.svg" alt="Statistics Overview" width="850" />
</p>

<p align="center">
  <img src="pics/stats/papers_by_category.svg" alt="Papers by Research Field" width="850" />
</p>

<p align="center">
  <img src="pics/stats/papers_by_year.svg" alt="Annual Paper Collection Trend" width="850" />
</p>

<p align="center">
  <img src="pics/stats/wordcloud.svg" alt="Publication Series Word Cloud" width="900" />
</p>

---

## 📦 数据集内容 · What's in this dataset

| 路径 Path | 子集 Subset | 格式 Format | 说明 Description |
|---|---|---|---|
| `cache/cache.jsonl.gz` | `papers`（默认 / default） | gzip-compressed JSON Lines (UTF-8) | 每行一篇论文 · One paper per line; one JSON object per line |
<!-- dataset-card:hf-viewer-start -->
| `cache/abstract_backfill_progress.jsonl.gz` | `abstract_backfill_progress` | gzip-compressed JSON Lines (UTF-8) | 摘要回填流水线的进度/断点记录，**不是论文元数据**；仅供工作流恢复使用 · Append-only progress log of the abstract-backfill pipeline (**not paper records**); used by the workflow to resume between runs |

Hugging Face 会自动为 `cache.jsonl.gz` 生成 Parquet 视图，也可直接用 `datasets.load_dataset(...)` 读取，无需手动解压。Hugging Face also exposes an auto-generated Parquet view, so `datasets.load_dataset(...)` works out of the box.

> 💡 Dataset Viewer 与 `datasets.load_dataset("youngfish42/PaperVault")` 默认展示/加载的都是 `papers` 子集（即 `cache/cache.jsonl.gz`）。如需查看回填进度，请在 Viewer 顶部下拉框切换到 `abstract_backfill_progress`，或调用 `load_dataset("youngfish42/PaperVault", name="abstract_backfill_progress")`。The Dataset Viewer and `datasets.load_dataset("youngfish42/PaperVault")` both default to the `papers` subset (`cache/cache.jsonl.gz`). To inspect backfill progress, switch the Viewer's subset dropdown to `abstract_backfill_progress` or call `load_dataset("youngfish42/PaperVault", name="abstract_backfill_progress")`.
<!-- dataset-card:hf-viewer-end -->

### 📐 字段 Schema

| Field 字段 | Type 类型 | Notes 说明 |
|---|---|---|
| `paper_name` | string | 论文标题（已归一化）· Normalised paper title |
| `paper_authors` | list[string] | 作者列表，按原始顺序 · Author names in order |
| `paper_url` | string | 论文在原始平台的链接（PDF 或落地页）· Canonical URL on the venue's site (PDF or landing page) |
| `paper_abstract` | string | 摘要；未回填时为空字符串 · Abstract; may be empty when not yet backfilled |
| `paper_code` | string | 从摘要中抽取出的 GitHub 仓库 URL；`"#"` 是「未发现代码链接」的占位符 · GitHub repository URL extracted from the abstract; `"#"` is the sentinel for "no code link discovered" |
| `conf` | string | 会议+年份标识，如 `ACL2024`、`NIPS2023`、`CVPR2025`；去掉末尾四位数字即可得到会议系列。注意 NeurIPS Proceedings 沿用历史命名 `NIPS{year}`。Venue + year identifier (e.g. `ACL2024`, `NIPS2023`, `CVPR2025`). Strip the trailing 4-digit year to recover the venue series. Note that NeurIPS Proceedings entries use the historical name `NIPS{year}`. |

> 缺失字段请按空字符串处理。Treat missing fields as empty strings.

---

## 📚 收录刊物清单 · Publication Catalog

以下清单按实际缓存中的刊物系列生成，包含官方全称、缩写、研究领域、论文与开源代码数量，以及收录年份。The catalog below is generated from the publication series present in the cache, with official names, acronyms, research areas, paper and code counts, and indexed years.

🔎 [交互式刊物目录 · Interactive catalog](https://papervault.top/publications) · [JSON API](https://papervault.top/api/v1/publications)

<!-- hf-publication-catalog-start -->

<details>
<summary><b>计算机体系结构/高性能计算/存储系统 · Computer Architecture / HPC / Storage</b> (17 个系列 / series)</summary>

| 刊物全称 · Publication | 缩写 · Acronym | 论文数 · Papers | 含代码 · With code | 收录年份 · Years |
|---|---|---:|---:|---|
| [International Conference on Architectural Support for Programming Languages and Operating Systems](https://www.asplos-conference.org/) | [`ASPLOS`](https://papervault.top/#/advanced?q=SO%3DASPLOS&run=1) | 1,765 | 98 | 2000–2026 |
| [USENIX Annual Technical Conference](https://www.usenix.org/conferences) | [`ATC`](https://papervault.top/#/advanced?q=SO%3DATC&run=1) | 1,074 | 25 | 2007–2025 |
| [Design Automation Conference](https://www.dac.com/) | [`DAC`](https://papervault.top/#/advanced?q=SO%3DDAC&run=1) | 6,300 | 130 | 2000–2026 |
| [European Conference on Computer Systems](https://www.eurosys.org/) | [`EUROSYS`](https://papervault.top/#/advanced?q=SO%3DEUROSYS&run=1) | 1,469 | 49 | 2006–2026 |
| [USENIX Conference on File and Storage Technologies](https://www.usenix.org/conferences) | [`FAST`](https://papervault.top/#/advanced?q=SO%3DFAST&run=1) | 677 | 3 | 2002–2026 |
| [IEEE International Symposium on High-Performance Computer Architecture](https://hpca-conf.org/) | [`HPCA`](https://papervault.top/#/advanced?q=SO%3DHPCA&run=1) | 1,525 | 60 | 2000–2026 |
| [International Symposium on High-Performance Parallel and Distributed Computing](https://hpdc.sci.utah.edu/) | [`HPDC`](https://papervault.top/#/advanced?q=SO%3DHPDC&run=1) | 1,366 | 15 | 2000–2026 |
| [International Symposium on Computer Architecture](https://iscaconf.org/) | [`ISCA`](https://papervault.top/#/advanced?q=SO%3DISCA&run=1) | 1,859 | 55 | 2000–2026 |
| [IEEE/ACM International Symposium on Microarchitecture](https://www.microarch.org/) | [`MICRO`](https://papervault.top/#/advanced?q=SO%3DMICRO&run=1) | 1,701 | 43 | 2000–2025 |
| [ACM SIGPLAN Symposium on Principles and Practice of Parallel Programming](https://www.sigplan.org/Conferences/PPoPP/) | [`PPOPP`](https://papervault.top/#/advanced?q=SO%3DPPOPP&run=1) | 1,215 | 40 | 2001–2026 |
| [International Conference for High Performance Computing, Networking, Storage, and Analysis](https://sc-conference.org/) | [`SC`](https://papervault.top/#/advanced?q=SO%3DSC&run=1) | 3,154 | 76 | 2000–2025 |
| [ACM Transactions on Architecture and Code Optimization](https://taco.acm.org/) | [`TACO`](https://papervault.top/#/advanced?q=SO%3DTACO&run=1) | 1,119 | 24 | 2004–2026 |
| [IEEE Transactions on Computers](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=12) | [`TC`](https://papervault.top/#/advanced?q=SO%3DTC&run=1) | 4,831 | 55 | 2000–2026 |
| [IEEE Transactions on Computer-Aided Design of Integrated Circuits and Systems](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=43) | [`TCAD`](https://papervault.top/#/advanced?q=SO%3DTCAD&run=1) | 6,022 | 79 | 2000–2026 |
| [ACM Transactions on Computer Systems](https://tocs.acm.org/) | [`TOCS`](https://papervault.top/#/advanced?q=SO%3DTOCS&run=1) | 282 | 1 | 2000–2026 |
| [ACM Transactions on Storage](https://tos.acm.org/) | [`TOS`](https://papervault.top/#/advanced?q=SO%3DTOS&run=1) | 559 | 6 | 2005–2026 |
| [IEEE Transactions on Parallel and Distributed Systems](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=71) | [`TPDS`](https://papervault.top/#/advanced?q=SO%3DTPDS&run=1) | 4,974 | 61 | 2000–2026 |

</details>


<details>
<summary><b>计算机网络 · Computer Networks</b> (7 个系列 / series)</summary>

| 刊物全称 · Publication | 缩写 · Acronym | 论文数 · Papers | 含代码 · With code | 收录年份 · Years |
|---|---|---:|---:|---|
| [IEEE Conference on Computer Communications](https://infocom2026.ieee-infocom.org/) | [`INFOCOM`](https://papervault.top/#/advanced?q=SO%3DINFOCOM&run=1) | 7,923 | 55 | 2002–2026 |
| [IEEE Journal on Selected Areas in Communications](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=49) | [`JSAC`](https://papervault.top/#/advanced?q=SO%3DJSAC&run=1) | 5,874 | 72 | 2000–2026 |
| [International Conference on Mobile Computing and Networking](https://www.sigmobile.org/mobicom/) | [`MOBICOM`](https://papervault.top/#/advanced?q=SO%3DMOBICOM&run=1) | 2,285 | 29 | 2000–2025 |
| [USENIX Symposium on Networked Systems Design and Implementation](https://www.usenix.org/conferences) | [`NSDI`](https://papervault.top/#/advanced?q=SO%3DNSDI&run=1) | 1,326 | 37 | 2004–2026 |
| [ACM SIGCOMM Conference](https://www.sigcomm.org/) | [`SIGCOMM`](https://papervault.top/#/advanced?q=SO%3DSIGCOMM&run=1) | 2,627 | 23 | 2000–2026 |
| [IEEE Transactions on Mobile Computing](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=7755) | [`TMC`](https://papervault.top/#/advanced?q=SO%3DTMC&run=1) | 6,243 | 78 | 2002–2026 |
| [IEEE/ACM Transactions on Networking](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=90) | [`TON`](https://papervault.top/#/advanced?q=SO%3DTON&run=1) | 4,577 | 43 | 2000–2026 |

</details>


<details>
<summary><b>网络与信息安全 · Network & Information Security</b> (9 个系列 / series)</summary>

| 刊物全称 · Publication | 缩写 · Acronym | 论文数 · Papers | 含代码 · With code | 收录年份 · Years |
|---|---|---:|---:|---|
| [ACM SIGSAC Conference on Computer and Communications Security](https://www.sigsac.org/ccs.html) | [`CCS`](https://papervault.top/#/advanced?q=SO%3DCCS&run=1) | 5,175 | 211 | 2000–2025 |
| [Annual International Cryptology Conference](https://iacr.org/conferences/) | [`CRYPTO`](https://papervault.top/#/advanced?q=SO%3DCRYPTO&run=1) | 1,886 | 4 | 2000–2026 |
| [Annual International Conference on the Theory and Applications of Cryptographic Techniques](https://iacr.org/conferences/) | [`EUROCRYPT`](https://papervault.top/#/advanced?q=SO%3DEUROCRYPT&run=1) | 1,602 | 1 | 2000–2026 |
| [Journal of Cryptology](https://link.springer.com/journal/145) | [`JOC`](https://papervault.top/#/advanced?q=SO%3DJOC&run=1) | 704 | 1 | 2000–2026 |
| [Network and Distributed System Security Symposium](https://www.ndss-symposium.org/) | [`NDSS`](https://papervault.top/#/advanced?q=SO%3DNDSS&run=1) | 1,718 | 91 | 2000–2026 |
| [IEEE Symposium on Security and Privacy](https://www.ieee-security.org/TC/SP-Index.html) | [`SP`](https://papervault.top/#/advanced?q=SO%3DSP&run=1) | 2,353 | 164 | 2000–2026 |
| [IEEE Transactions on Dependable and Secure Computing](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=8858) | [`TDSC`](https://papervault.top/#/advanced?q=SO%3DTDSC&run=1) | 3,079 | 85 | 2004–2026 |
| [IEEE Transactions on Information Forensics and Security](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=10206) | [`TIFS`](https://papervault.top/#/advanced?q=SO%3DTIFS&run=1) | 5,489 | 326 | 2006–2026 |
| [USENIX Security Symposium](https://www.usenix.org/conferences) | [`USS`](https://papervault.top/#/advanced?q=SO%3DUSS&run=1) | 4,109 | 221 | 2000–2026 |

</details>


<details>
<summary><b>软件工程/系统软件/程序设计语言 · Software Engineering / Systems / PL</b> (14 个系列 / series)</summary>

| 刊物全称 · Publication | 缩写 · Acronym | 论文数 · Papers | 含代码 · With code | 收录年份 · Years |
|---|---|---:|---:|---|
| [International Conference on Automated Software Engineering](https://conf.researchr.org/home/ase-2026) | [`ASE`](https://papervault.top/#/advanced?q=SO%3DASE&run=1) | 3,305 | 237 | 2000–2025 |
| [International Symposium on Formal Methods](https://www.fmeurope.org/) | [`FM`](https://papervault.top/#/advanced?q=SO%3DFM&run=1) | 846 | 15 | 2001–2026 |
| [ACM International Conference on the Foundations of Software Engineering](https://www2.sigsoft.org/event/) | [`FSE`](https://papervault.top/#/advanced?q=SO%3DFSE&run=1) | 2,798 | 120 | 2000–2023 |
| [International Conference on Software Engineering](https://www.icse-conferences.org/) | [`ICSE`](https://papervault.top/#/advanced?q=SO%3DICSE&run=1) | 7,738 | 276 | 2000–2026 |
| [International Symposium on Software Testing and Analysis](https://www.issta.org/) | [`ISSTA`](https://papervault.top/#/advanced?q=SO%3DISSTA&run=1) | 1,342 | 80 | 2000–2024 |
| [ACM SIGPLAN International Conference on Object-Oriented Programming, Systems, Languages, and Applications](https://www.sigplan.org/Conferences/OOPSLA/) | [`OOPSLA`](https://papervault.top/#/advanced?q=SO%3DOOPSLA&run=1) | 870 | 0 | 2000–2016 |
| [USENIX Symposium on Operating Systems Design and Implementation](https://www.usenix.org/conferences) | [`OSDI`](https://papervault.top/#/advanced?q=SO%3DOSDI&run=1) | 957 | 48 | 2000–2026 |
| [ACM SIGPLAN Conference on Programming Language Design and Implementation](https://www.sigplan.org/Conferences/PLDI/) | [`PLDI`](https://papervault.top/#/advanced?q=SO%3DPLDI&run=1) | 1,214 | 30 | 2000–2022 |
| [ACM SIGPLAN Symposium on Principles of Programming Languages](https://www.sigplan.org/Conferences/POPL/) | [`POPL`](https://papervault.top/#/advanced?q=SO%3DPOPL&run=1) | 802 | 2 | 2000–2017 |
| [ACM Symposium on Operating Systems Principles](https://www.sigops.org/) | [`SOSP`](https://papervault.top/#/advanced?q=SO%3DSOSP&run=1) | 766 | 23 | 2001–2026 |
| [ACM Transactions on Programming Languages and Systems](https://toplas.acm.org/) | [`TOPLAS`](https://papervault.top/#/advanced?q=SO%3DTOPLAS&run=1) | 576 | 10 | 2000–2026 |
| [ACM Transactions on Software Engineering and Methodology](https://tosem.acm.org/) | [`TOSEM`](https://papervault.top/#/advanced?q=SO%3DTOSEM&run=1) | 1,306 | 124 | 2000–2026 |
| [IEEE Transactions on Services Computing](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=4624) | [`TSC`](https://papervault.top/#/advanced?q=SO%3DTSC&run=1) | 2,253 | 24 | 2008–2026 |
| [IEEE Transactions on Software Engineering](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=32) | [`TSE`](https://papervault.top/#/advanced?q=SO%3DTSE&run=1) | 2,679 | 150 | 2000–2026 |

</details>


<details>
<summary><b>数据库/数据挖掘/内容检索 · Database / Data Mining / IR</b> (15 个系列 / series)</summary>

| 刊物全称 · Publication | 缩写 · Acronym | 论文数 · Papers | 含代码 · With code | 收录年份 · Years |
|---|---|---:|---:|---|
| [ACM International Conference on Information and Knowledge Management](https://www.cikm.org/) | [`CIKM`](https://papervault.top/#/advanced?q=SO%3DCIKM&run=1) | 9,843 | 948 | 2000–2025 |
| [European Conference on Information Retrieval](https://www.bcs.org/membership-and-registrations/member-communities/information-retrieval-specialist-group/conferences-and-events/european-conference-on-information-retrieval/) | [`ECIR`](https://papervault.top/#/advanced?q=SO%3DECIR&run=1) | 2,707 | 262 | 2002–2026 |
| [IEEE International Conference on Data Engineering](https://www.icde.org/) | [`ICDE`](https://papervault.top/#/advanced?q=SO%3DICDE&run=1) | 5,895 | 316 | 2000–2026 |
| [IEEE International Conference on Data Mining](https://www.computer.org/csdl/conference/icdm) | [`ICDM`](https://papervault.top/#/advanced?q=SO%3DICDM&run=1) | 5,043 | 324 | 2001–2025 |
| [ACM SIGKDD Conference on Knowledge Discovery and Data Mining](https://www.kdd.org/) | [`KDD`](https://papervault.top/#/advanced?q=SO%3DKDD&run=1) | 8,503 | 1,595 | 2000–2026 |
| [ACM Conference on Recommender Systems](https://recsys.acm.org/) | [`RECSYS`](https://papervault.top/#/advanced?q=SO%3DRECSYS&run=1) | 2,639 | 203 | 2007–2025 |
| [International ACM SIGIR Conference on Research and Development in Information Retrieval](https://sigir.org/) | [`SIGIR`](https://papervault.top/#/advanced?q=SO%3DSIGIR&run=1) | 7,299 | 968 | 2000–2026 |
| [ACM SIGMOD International Conference on Management of Data](https://sigmod.org/) | [`SIGMOD`](https://papervault.top/#/advanced?q=SO%3DSIGMOD&run=1) | 3,877 | 67 | 2000–2022 |
| [IEEE Transactions on Knowledge and Data Engineering](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=69) | [`TKDE`](https://papervault.top/#/advanced?q=SO%3DTKDE&run=1) | 5,326 | 257 | 2000–2025 |
| [ACM Transactions on Database Systems](https://tods.acm.org/) | [`TODS`](https://papervault.top/#/advanced?q=SO%3DTODS&run=1) | 610 | 3 | 2000–2026 |
| [ACM Transactions on Information Systems](https://tois.acm.org/) | [`TOIS`](https://papervault.top/#/advanced?q=SO%3DTOIS&run=1) | 1,079 | 164 | 2000–2025 |
| [International Conference on Very Large Data Bases](https://www.vldb.org/) | [`VLDB`](https://papervault.top/#/advanced?q=SO%3DVLDB&run=1) | 4,733 | 307 | 2008–2026 |
| [The VLDB Journal](https://link.springer.com/journal/780) | [`VLDBJ`](https://papervault.top/#/advanced?q=SO%3DVLDBJ&run=1) | 1,117 | 24 | 2000–2026 |
| [ACM International Conference on Web Search and Data Mining](https://www.wsdm-conference.org/) | [`WSDM`](https://papervault.top/#/advanced?q=SO%3DWSDM&run=1) | 2,181 | 319 | 2008–2026 |
| [The Web Conference](https://thewebconf.org/) | [`WWW`](https://papervault.top/#/advanced?q=SO%3DWWW&run=1) | 6,616 | 946 | 2001–2026 |

</details>


<details>
<summary><b>计算机科学理论 · Theoretical Computer Science</b> (10 个系列 / series)</summary>

| 刊物全称 · Publication | 缩写 · Acronym | 论文数 · Papers | 含代码 · With code | 收录年份 · Years |
|---|---|---:|---:|---|
| [International Conference on Algorithmic Learning Theory](https://www.learningtheory.org/) | [`ALT`](https://papervault.top/#/advanced?q=SO%3DALT&run=1) | 903 | 10 | 2000–2025 |
| [International Conference on Computer Aided Verification](https://d30vxygbb7t252.cloudfront.net/) | [`CAV`](https://papervault.top/#/advanced?q=SO%3DCAV&run=1) | 1,706 | 77 | 2000–2026 |
| [Conference on Learning Theory](https://www.learningtheory.org/) | [`COLT`](https://papervault.top/#/advanced?q=SO%3DCOLT&run=1) | 2,172 | 32 | 2001–2026 |
| [IEEE Annual Symposium on Foundations of Computer Science](https://www.computer.org/csdl/conference/focs) | [`FOCS`](https://papervault.top/#/advanced?q=SO%3DFOCS&run=1) | 2,333 | 6 | 2000–2025 |
| [Information and Computation](https://www.sciencedirect.com/journal/information-and-computation) | [`IANDC`](https://papervault.top/#/advanced?q=SO%3DIANDC&run=1) | 2,173 | 13 | 2000–2026 |
| [ACM/IEEE Symposium on Logic in Computer Science](https://lics.info/) | [`LICS`](https://papervault.top/#/advanced?q=SO%3DLICS&run=1) | 1,712 | 10 | 2000–2026 |
| [SIAM Journal on Computing](https://epubs.siam.org/journal/sjcatx) | [`SICOMP`](https://papervault.top/#/advanced?q=SO%3DSICOMP&run=1) | 1,908 | 1 | 2000–2026 |
| [ACM-SIAM Symposium on Discrete Algorithms](https://www.siam.org/conferences-events/siam-conferences/soda/) | [`SODA`](https://papervault.top/#/advanced?q=SO%3DSODA&run=1) | 4,169 | 10 | 2000–2026 |
| [ACM Symposium on Theory of Computing](https://www.sigact.org/) | [`STOC`](https://papervault.top/#/advanced?q=SO%3DSTOC&run=1) | 2,966 | 4 | 2000–2026 |
| [IEEE Transactions on Information Theory](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=18) | [`TIT`](https://papervault.top/#/advanced?q=SO%3DTIT&run=1) | 11,919 | 85 | 2000–2026 |

</details>


<details>
<summary><b>计算机图形学与多媒体 · Computer Graphics & Multimedia</b> (11 个系列 / series)</summary>

| 刊物全称 · Publication | 缩写 · Acronym | 论文数 · Papers | 含代码 · With code | 收录年份 · Years |
|---|---|---:|---:|---|
| [British Machine Vision Conference](https://www.bmva.org/bmvc) | [`BMVC`](https://papervault.top/#/advanced?q=SO%3DBMVC&run=1) | 4,490 | 601 | 2000–2025 |
| [IEEE International Conference on Multimedia and Expo](https://ieeeicme.org/) | [`ICME`](https://papervault.top/#/advanced?q=SO%3DICME&run=1) | 9,809 | 548 | 2000–2025 |
| [IEEE Visualization Conference](https://ieeevis.org/) | [`IEEEVIS`](https://papervault.top/#/advanced?q=SO%3DIEEEVIS&run=1) | 1,165 | 41 | 2000–2024 |
| [International Conference on Medical Image Computing and Computer-Assisted Intervention](https://www.miccai.org/) | [`MICCAI`](https://papervault.top/#/advanced?q=SO%3DMICCAI&run=1) | 12,956 | 3,441 | 2000–2026 |
| [ACM International Conference on Multimedia](https://www.acmmm.org/) | [`MM`](https://papervault.top/#/advanced?q=SO%3DMM&run=1) | 12,124 | 1,945 | 2000–2025 |
| [ACM SIGGRAPH Conference and Exhibition on Computer Graphics and Interactive Techniques](https://www.siggraph.org/) | [`SIGGRAPH`](https://papervault.top/#/advanced?q=SO%3DSIGGRAPH&run=1) | 1,098 | 134 | 2000–2026 |
| [IEEE Transactions on Image Processing](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=83) | [`TIP`](https://papervault.top/#/advanced?q=SO%3DTIP&run=1) | 9,926 | 1,194 | 2000–2026 |
| [IEEE Transactions on Multimedia](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=6046) | [`TMM`](https://papervault.top/#/advanced?q=SO%3DTMM&run=1) | 6,318 | 584 | 2000–2026 |
| [ACM Transactions on Graphics](https://tog.acm.org/) | [`TOG`](https://papervault.top/#/advanced?q=SO%3DTOG&run=1) | 5,027 | 300 | 2000–2026 |
| [IEEE Transactions on Visualization and Computer Graphics](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=2945) | [`TVCG`](https://papervault.top/#/advanced?q=SO%3DTVCG&run=1) | 6,787 | 304 | 2000–2026 |
| [IEEE Conference on Virtual Reality and 3D User Interfaces](https://ieeevr.org/) | [`VR`](https://papervault.top/#/advanced?q=SO%3DVR&run=1) | 2,837 | 21 | 2000–2026 |

</details>


<details>
<summary><b>人工智能 · Artificial Intelligence</b> (23 个系列 / series)</summary>

| 刊物全称 · Publication | 缩写 · Acronym | 论文数 · Papers | 含代码 · With code | 收录年份 · Years |
|---|---|---:|---:|---|
| [AAAI Conference on Artificial Intelligence](https://aaai.org/conference/aaai/) | [`AAAI`](https://papervault.top/#/advanced?q=SO%3DAAAI&run=1) | 27,838 | 5,635 | 2000–2026 |
| [Annual Meeting of the Association for Computational Linguistics](https://aclanthology.org/venues/acl/) | [`ACL`](https://papervault.top/#/advanced?q=SO%3DACL&run=1) | 20,060 | 6,339 | 2000–2026 |
| [Artificial Intelligence](https://www.sciencedirect.com/journal/artificial-intelligence) | [`AI`](https://papervault.top/#/advanced?q=SO%3DAI&run=1) | 1,977 | 41 | 2000–2026 |
| [International Conference on Artificial Intelligence and Statistics](https://www.aistats.org/) | [`AISTATS`](https://papervault.top/#/advanced?q=SO%3DAISTATS&run=1) | 4,378 | 949 | 2001–2025 |
| [International Conference on Computational Linguistics](https://aclanthology.org/venues/coling/) | [`COLING`](https://papervault.top/#/advanced?q=SO%3DCOLING&run=1) | 4,999 | 1,087 | 2000–2025 |
| [IEEE/CVF Conference on Computer Vision and Pattern Recognition](https://cvpr.thecvf.com/) | [`CVPR`](https://papervault.top/#/advanced?q=SO%3DCVPR&run=1) | 22,548 | 8,306 | 2013–2026 |
| [Conference of the European Chapter of the Association for Computational Linguistics](https://aclanthology.org/venues/eacl/) | [`EACL`](https://papervault.top/#/advanced?q=SO%3DEACL&run=1) | 3,254 | 753 | 2003–2026 |
| [European Conference on Computer Vision](https://eccv.ecva.net/) | [`ECCV`](https://papervault.top/#/advanced?q=SO%3DECCV&run=1) | 3,009 | 1,262 | 2018–2024 |
| [Conference on Empirical Methods in Natural Language Processing](https://aclanthology.org/venues/emnlp/) | [`EMNLP`](https://papervault.top/#/advanced?q=SO%3DEMNLP&run=1) | 21,389 | 6,685 | 2000–2026 |
| [IEEE/CVF International Conference on Computer Vision](https://iccv.thecvf.com/) | [`ICCV`](https://papervault.top/#/advanced?q=SO%3DICCV&run=1) | 9,172 | 3,625 | 2013–2025 |
| [International Conference on Learning Representations](https://iclr.cc/) | [`ICLR`](https://papervault.top/#/advanced?q=SO%3DICLR&run=1) | 22,262 | 10,021 | 2019–2026 |
| [International Conference on Machine Learning](https://icml.cc/) | [`ICML`](https://papervault.top/#/advanced?q=SO%3DICML&run=1) | 15,843 | 7,809 | 2003–2025 |
| [International Joint Conference on Artificial Intelligence](https://www.ijcai.org/) | [`IJCAI`](https://papervault.top/#/advanced?q=SO%3DIJCAI&run=1) | 16,928 | 2,083 | 1969–2026 |
| [International Journal of Computer Vision](https://link.springer.com/journal/11263) | [`IJCV`](https://papervault.top/#/advanced?q=SO%3DIJCV&run=1) | 3,355 | 613 | 2000–2026 |
| [Journal of Machine Learning Research](https://www.jmlr.org/) | [`JMLR`](https://papervault.top/#/advanced?q=SO%3DJMLR&run=1) | 4,115 | 609 | 2000–2026 |
| [Machine Learning](https://link.springer.com/journal/10994) | [`MLJ`](https://papervault.top/#/advanced?q=SO%3DMLJ&run=1) | 1,869 | 119 | 2000–2026 |
| [Conference on Machine Learning and Systems](https://mlsys.org/) | [`MLSYS`](https://papervault.top/#/advanced?q=SO%3DMLSYS&run=1) | 448 | 133 | 2019–2026 |
| [Annual Conference of the North American Chapter of the Association for Computational Linguistics](https://aclanthology.org/venues/naacl/) | [`NAACL`](https://papervault.top/#/advanced?q=SO%3DNAACL&run=1) | 6,297 | 2,138 | 2000–2025 |
| [Conference on Neural Information Processing Systems (NeurIPS)](https://neurips.cc/) | [`NIPS`](https://papervault.top/#/advanced?q=SO%3DNIPS&run=1) | 28,687 | 14,346 | 2000–2025 |
| [IEEE Transactions on Neural Networks and Learning Systems](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=5962385) | [`TNNLS`](https://papervault.top/#/advanced?q=SO%3DTNNLS&run=1) | 8,852 | 744 | 2000–2025 |
| [IEEE Transactions on Pattern Analysis and Machine Intelligence](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=34) | [`TPAMI`](https://papervault.top/#/advanced?q=SO%3DTPAMI&run=1) | 7,729 | 1,251 | 2000–2026 |
| [Conference on Uncertainty in Artificial Intelligence](https://www.auai.org/) | [`UAI`](https://papervault.top/#/advanced?q=SO%3DUAI&run=1) | 3,010 | 390 | 2000–2025 |
| [IEEE/CVF Winter Conference on Applications of Computer Vision](https://wacv.thecvf.com/) | [`WACV`](https://papervault.top/#/advanced?q=SO%3DWACV&run=1) | 4,435 | 1,434 | 2020–2026 |

</details>


<details>
<summary><b>人机交互与普适计算 · Human-Computer Interaction & Ubicomp</b> (5 个系列 / series)</summary>

| 刊物全称 · Publication | 缩写 · Acronym | 论文数 · Papers | 含代码 · With code | 收录年份 · Years |
|---|---|---:|---:|---|
| [ACM CHI Conference on Human Factors in Computing Systems](https://chi.acm.org/) | [`CHI`](https://papervault.top/#/advanced?q=SO%3DCHI&run=1) | 13,498 | 153 | 2000–2026 |
| [ACM Conference on Computer-Supported Cooperative Work and Social Computing](https://cscw.acm.org/) | [`CSCW`](https://papervault.top/#/advanced?q=SO%3DCSCW&run=1) | 1,362 | 0 | 2000–2017 |
| [ACM Transactions on Computer-Human Interaction](https://tochi.acm.org/) | [`TOCHI`](https://papervault.top/#/advanced?q=SO%3DTOCHI&run=1) | 927 | 6 | 2000–2026 |
| [ACM International Joint Conference on Pervasive and Ubiquitous Computing](https://www.ubicomp.org/) | [`UBICOMP`](https://papervault.top/#/advanced?q=SO%3DUBICOMP&run=1) | 1,368 | 1 | 2000–2019 |
| [ACM Symposium on User Interface Software and Technology](https://uist.acm.org/) | [`UIST`](https://papervault.top/#/advanced?q=SO%3DUIST&run=1) | 2,076 | 36 | 2000–2026 |

</details>


<details>
<summary><b>语音 · Speech</b> (3 个系列 / series)</summary>

| 刊物全称 · Publication | 缩写 · Acronym | 论文数 · Papers | 含代码 · With code | 收录年份 · Years |
|---|---|---:|---:|---|
| [IEEE International Conference on Acoustics, Speech, and Signal Processing](https://ieeeicassp.org/) | [`ICASSP`](https://papervault.top/#/advanced?q=SO%3DICASSP&run=1) | 41,441 | 2,009 | 2000–2025 |
| [Annual Conference of the International Speech Communication Association (Interspeech)](https://www.isca-archive.org/) | [`INTERSPEECH`](https://papervault.top/#/advanced?q=SO%3DINTERSPEECH&run=1) | 23,989 | 983 | 2000–2026 |
| [IEEE/ACM Transactions on Audio, Speech, and Language Processing](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=6570655) | [`TASLP`](https://papervault.top/#/advanced?q=SO%3DTASLP&run=1) | 4,612 | 195 | 2000–2024 |

</details>


<details>
<summary><b>交叉/综合/新兴 · Interdisciplinary / Comprehensive / Emerging</b> (6 个系列 / series)</summary>

| 刊物全称 · Publication | 缩写 · Acronym | 论文数 · Papers | 含代码 · With code | 收录年份 · Years |
|---|---|---:|---:|---|
| [Bioinformatics](https://academic.oup.com/bioinformatics) | [`BIOINFORMATICS`](https://papervault.top/#/advanced?q=SO%3DBIOINFORMATICS&run=1) | 18,398 | 5,553 | 2000–2026 |
| [International Semantic Web Conference](https://iswc2026.semanticweb.org/) | [`ISWC`](https://papervault.top/#/advanced?q=SO%3DISWC&run=1) | 585 | 21 | 2003–2022 |
| [Journal of the ACM](https://jacm.acm.org/) | [`JACM`](https://papervault.top/#/advanced?q=SO%3DJACM&run=1) | 1,042 | 11 | 2000–2026 |
| [Proceedings of the IEEE](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=5) | [`PROCIEEE`](https://papervault.top/#/advanced?q=SO%3DPROCIEEE&run=1) | 3,628 | 14 | 2000–2026 |
| [IEEE Real-Time Systems Symposium](https://rtss.org/) | [`RTSS`](https://papervault.top/#/advanced?q=SO%3DRTSS&run=1) | 1,147 | 8 | 2000–2025 |
| [SCIENCE CHINA Information Sciences](https://www.sciengine.com/SCIS/home) | [`SCIS`](https://papervault.top/#/advanced?q=SO%3DSCIS&run=1) | 5,663 | 59 | 2001–2026 |

</details>


<details>
<summary><b>其他 · Others</b> (9 个系列 / series)</summary>

| 刊物全称 · Publication | 缩写 · Acronym | 论文数 · Papers | 含代码 · With code | 收录年份 · Years |
|---|---|---:|---:|---|
| [Computers, Environment and Urban Systems](https://www.sciencedirect.com/journal/computers-environment-and-urban-systems) | [`CEUS`](https://papervault.top/#/advanced?q=SO%3DCEUS&run=1) | 1,737 | 7 | 2003–2026 |
| [GeoInformatica](https://link.springer.com/journal/10707) | [`GEOINFORMATICA`](https://papervault.top/#/advanced?q=SO%3DGEOINFORMATICA&run=1) | 751 | 1 | 1997–2026 |
| [IEEE International Geoscience and Remote Sensing Symposium](https://www.grss-ieee.org/) | [`IGARSS`](https://papervault.top/#/advanced?q=SO%3DIGARSS&run=1) | 36,023 | 109 | 2002–2024 |
| [International Journal of Applied Earth Observation and Geoinformation](https://www.sciencedirect.com/journal/international-journal-of-applied-earth-observation-and-geoinformation) | [`IJAEO`](https://papervault.top/#/advanced?q=SO%3DIJAEO&run=1) | 4,655 | 118 | 2007–2026 |
| [International Journal of Geographical Information Science](https://www.tandfonline.com/journals/tgis20) | [`IJGIS`](https://papervault.top/#/advanced?q=SO%3DIJGIS&run=1) | 2,981 | 1 | 1987–2026 |
| [Journal of Spatial Information Science](https://josis.org/index.php/josis) | [`JOSIS`](https://papervault.top/#/advanced?q=SO%3DJOSIS&run=1) | 139 | 0 | 2010–2020 |
| [IEEE Journal of Selected Topics in Applied Earth Observations and Remote Sensing](https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=4609443) | [`JSTARS`](https://papervault.top/#/advanced?q=SO%3DJSTARS&run=1) | 7,934 | 74 | 2008–2026 |
| [ACM SIGSPATIAL International Conference on Advances in Geographic Information Systems](https://sigspatial.org/) | [`SIGSPATIAL`](https://papervault.top/#/advanced?q=SO%3DSIGSPATIAL&run=1) | 2,875 | 60 | 2000–2025 |
| [Transactions in GIS](https://onlinelibrary.wiley.com/journal/14679671) | [`TGIS`](https://papervault.top/#/advanced?q=SO%3DTGIS&run=1) | 1,911 | 5 | 1996–2026 |

</details>

<!-- hf-publication-catalog-end -->

---

<!-- dataset-card:hf-download-start -->
## ⬇️ 获取方式 · How to download

下面四种方式任选其一即可，**无需克隆 GitHub 仓库**。Pick any one of the four options below — **no GitHub clone is required**.

#### 方式 A · Option A — `huggingface_hub`（推荐 / recommended）

```python
from huggingface_hub import hf_hub_download
import gzip, json

path = hf_hub_download(
    repo_id="youngfish42/PaperVault",
    filename="cache/cache.jsonl.gz",
    repo_type="dataset",
)

with gzip.open(path, "rt", encoding="utf-8") as f:
    for line in f:
        record = json.loads(line)
        # 在这里处理一条记录 · do something with the record
```

#### 方式 B · Option B — `datasets`

```python
from datasets import load_dataset

ds = load_dataset("youngfish42/PaperVault")
print(ds[next(iter(ds))][0])
```

> 数据集只有一个默认 split（非 ML 训练集），不要传 `split="train"`。Single default split — do **not** pass `split="train"`.

#### 方式 C · Option C — `huggingface-cli` / 直接 HTTPS · Plain HTTPS

```bash
huggingface-cli download youngfish42/PaperVault \
    cache/cache.jsonl.gz --repo-type dataset --local-dir ./data
```

#### 方式 D · Option D — ModelScope 镜像 · `ms-hub`

```bash
pip install modelscope-hub

ms-hub download youngfish42/PaperVault cache/cache.jsonl.gz \
    --repo-type dataset --local-dir ./data
```

> 💡 文件压缩后约 120 MB（会随数据持续增长），解压后是 GB 级 JSONL 流，请按行流式读取，不要整体载入内存。The file is ~120 MB compressed (and growing) and decompresses to a multi-GB JSONL stream. Stream it line-by-line rather than loading the whole thing into memory.
<!-- dataset-card:hf-download-end -->

---

<!-- dataset-card:hf-cadence-start -->
## 🔁 更新节奏 · Update cadence

三个 GitHub Actions 工作流负责重建并推送到本 Hub 仓库，另一个工作流每日将发布内容镜像到 ModelScope / Three GitHub Actions workflows rebuild and push this Hub repo, while a fourth mirrors the published content to ModelScope every day：

| 工作流 Workflow | 触发节奏 Schedule | 推送的内容 What it pushes |
|---|---|---|
| `collect_papers` | 每月 15 号 16:00 UTC + 手动触发 · 15th of every month at 16:00 UTC + `workflow_dispatch` | 增量抓取新发现的会议/年份组合 · Incremental crawl of newly-discovered conference/year combinations |
| `backfill_abstracts` | 每月 1 号 00:00 UTC + 手动触发 · 1st of every month at 00:00 UTC + `workflow_dispatch` | 为已有论文回填 `paper_abstract` · Adds `paper_abstract` for papers that were collected without one |
| `update_readme` | 每天 00:20 UTC + 手动触发 · Daily at 00:20 UTC + `workflow_dispatch` | 每日从最新 HF 缓存刷新 GitHub 中英文 README 与统计，并同步 HF README；当输入参数 `mode=force` 时执行全量重建 · Refreshes both GitHub READMEs and statistics from the latest HF cache every day, then syncs the HF README; performs a full rebuild only when invoked with `mode=force` |
| `sync_modelscope` | 每天 + 手动触发 · Daily + `workflow_dispatch` | 将 README、主缓存、可选仓库配置与四张统计图镜像到 ModelScope；支持 dry-run · Mirrors the README, main cache, optional repository configuration and four charts to ModelScope, with dry-run support |

每次推送到 Hugging Face 时都使用 `parent_commit` 乐观锁机制，避免并发覆盖；ModelScope 镜像从固定 HF 提交下载，并通过大小与 SHA-256 跳过未变化文件及验证上传结果。Each Hugging Face push uses the `parent_commit` optimistic-lock mechanism to avoid silently overwriting concurrent updates. The ModelScope mirror downloads a pinned HF revision and uses file size and SHA-256 to skip unchanged files and verify uploads.
<!-- dataset-card:hf-cadence-end -->

---

## 🌐 线上服务 · Live Service

无需下载数据集即可直接体验 Web 检索：
No need to download the dataset — try the web search directly:

👉 **[papervault.top](https://papervault.top)**

---

## 🔗 关联仓库 · Related repository

如果你需要完整的搜索 Web UI（智能搜索 + Web of Science 风格的高级查询 DSL）、REST API（`/api/v1/*`）、抓取 / 合并 / 摘要回填流水线源码、收录会议范围、统计仪表盘、项目截图或贡献指南，请前往 GitHub 项目仓库。If you are looking for the full search Web UI (smart search + Web-of-Science-style advanced query DSL), the REST API (`/api/v1/*`), the crawling / merging / abstract-backfill pipelines source code, conference coverage, statistics dashboards, screenshots or contribution guidelines, please visit the GitHub repository.

👉 **[github.com/youngfish42/PaperVault](https://github.com/youngfish42/PaperVault)**

每日镜像 · Daily mirror: **[modelscope.cn/datasets/youngfish42/PaperVault](https://www.modelscope.cn/datasets/youngfish42/PaperVault)**

---

## 📜 许可证 · License

代码以 [GPL-3.0](https://github.com/youngfish42/PaperVault/blob/main/LICENSE) 发布；每条论文记录的著作权仍属于原作者 / 出版方，本数据集仅重新分发公开可获取的元数据与链接。Code is released under [GPL-3.0](https://github.com/youngfish42/PaperVault/blob/main/LICENSE); individual paper records remain the IP of their authors/publishers — this dataset only redistributes publicly available bibliographic metadata and links.
