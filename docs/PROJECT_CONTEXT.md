# Current project facts / 当前项目事实

Release: **`jw10014-20261213-v1`**. Machine-readable identity and paths are in [`release.json`](../release.json). This document describes the code and completed results on current `main`.

## 1. 项目目标与边界

CS-GY 6513-C Big Data，Fall 2026。成员：Bojun Zhang / bz3046、Jixian Wu / jw10014、Difu Chen / dc5902。项目分析 Dominick's 历史零售数据中的 soft drinks（sdr）和 cookies（coo）。

四个问题：哪些具体商品累计销售额最高；两个品类如何比较；每周销售如何变化；同门店、同商品的价格与促销记录和销量如何关联。

这是描述性分析，没有训练预测模型，没有估计因果促销效果、价格弹性、利润或全国市场份额。总销售额是多年历史观察中的名义 USD，不是年度收入，也不是全品类超市收入。

## 2. 当前代码和存储位置

| 项目 | 当前值 |
| --- | --- |
| Repository | https://github.com/JazzZ-oTTo/dominicks-retail-sales |
| 当前代码 | `src/retail.py`、`src/demo.py`、`src/acquire.py` 等 |
| 数据所有者 / 主讲 demo 用户 | `jw10014_nyu_edu` |
| 集群 | `nyu-dataproc-m` |
| 已实跑的 master 工作目录 | `/home/jw10014_nyu_edu/retail_sales_20261213` |
| master 原始数据 | `/tmp/jw10014_retail_20261213/raw` |
| HDFS 根目录 | `/user/jw10014_nyu_edu/dominicks_rebuild/20261213_v1` |
| HDFS 原始 CSV | 根目录下的 `/raw` |
| 完整 curated 数据 | `hdfs:///user/jw10014_nyu_edu/dominicks_rebuild/20261213_v1/full/curated` |
| 隔离数据 | 根目录下的 `/full/quarantine` |
| 门店周窗口输出 | 根目录下的 `/full/store_week_rolling` |
| 原始 Spark event logs | 根目录下的 `/events` |

HDFS 是共享存储，YARN 是资源管理，Spark 是计算引擎，PySpark 是 Python 接口。数据存放在 HDFS 不代表数据已经完成分析。

`bz3046_nyu_edu` 和 `dc5902_nyu_edu` 已被配置为这个 HDFS 项目的可读取/可遍历用户；没有赋予修改全量数据的权限。ACL 配置与代表性文件权限已经检查，不代表已使用两位同学本人账号完成登录排练。`run_demo.sh` 会把其他执行者的新 event logs 写到执行者自己的 HDFS 用户目录。

## 3. 原始数据：究竟有多少，如何计量

来源：[Kilts Center, University of Chicago Booth](https://www.chicagobooth.edu/research/kilts/research-data/dominicks)。精确下载 URL、CRC、SHA256、行数和字节数见 [`source_manifest.json`](../source_manifest.json)。

| CSV | 行数 | 未压缩字节 |
| --- | --- | --- |
| `wsdr.csv` | 17,730,501 | 1,213,219,657 |
| `wcoo.csv` | 13,447,807 | 917,078,788 |
| 两份 movement 合计 | **31,178,308** | **2,130,298,445** |
| `upcsdr.csv` | 1,746 | 86,003 |
| `upccoo.csv` | 1,126 | 59,679 |

2.130 GB 只计算两份原始解压 movement CSV，不再把 ZIP 大小相加。正式分析使用全量数据；20,000 行样本只用于正确性检查。

一条 fact 的键是 `(category, STORE, UPC, WEEK)`，表示一个门店、一个 UPC 包装、一个周的观察。不是一笔顾客交易或一张购物小票。

| 字段 | 含义 |
| --- | --- |
| `STORE` | 门店编号 |
| `UPC` | 源数据的商品/包装标识；短编号如 420 也保留，不合并同名不同 UPC |
| `WEEK` | 源数据的数值周索引，未换算日历日期 |
| `MOVE` | 售出的 UPC selling units；一个 selling unit 自身可能是 multipack |
| `QTY` | 定价 bundle 包含多少个 selling units |
| `PRICE` | 这组 QTY 个 selling units 的价格 |
| `SALE` | 促销记录代码；不是销售额 |
| `OK` | 数据质量标记，正式分析保留 OK=1 |

公式：`unit_price = PRICE / QTY`；`dollar_sales = PRICE * MOVE / QTY`。三件售价 2 美元、卖出六件，销售额是 4 美元。UPC 包装的物理大小和定价 bundle 中的 QTY 是两回事。

## 4. Pipeline：输入、变换与输出

1. **采集**：`src/acquire.py` 从官方 HTTPS 下载、校验 ZIP CRC、归档与 CSV 的已知 SHA256、字段表头和行数。修改过的缓存 CSV 会触发校验失败。
2. **HDFS ingest**：四份 CSV 写入当前 HDFS `/raw`。不复制放大数据、不制造数据满足规模要求。
3. **解析与质量规则**：movement 首先按字符串读取，然后显式解析整数、UPC 和 Decimal PRICE。坏记录按原因隔离。
4. **去重与冲突**：规范化后的完全相同副本去重；同一键上存在不同有效记录时，把整个冲突键隔离。
5. **计算金额**：PRICE 使用 Decimal(18,6)，unit_price 使用 Decimal(28,10)，逐行金额使用 Decimal(38,10)。展示时才把总金额格式化到分。
6. **商品关联**：维表 `(category, UPC)` 必须唯一，使用 broadcast left join。连接前后行数、MOVE 和 Decimal 金额必须完全一致。
7. **保存 curated**：按 category 写 Parquet；当前实测 4 个文件，共 336,890,905 bytes。原始、隔离和 curated 是不同用途的数据。
8. **分析**：商品/品类汇总、共同门店周范围、数值四周窗口、同门店 UPC 价格分组、促销配对比较。
9. **验证与导出**：反例、独立样本、原始全量 CSV 独立复算、不同应用结果校验值、YARN 状态及 event metrics。仅小型汇总表导出到 CSV/Pandas。

清洗条件：缺键、坏数值、malformed CSV、OK≠1、QTY≤0、MOVE<0、PRICE<0，以及 PRICE=0 且 MOVE>0 都进入隔离。原因可能重叠，删除总数使用 `rejected_union`，不能直接把各原因相加。观察到的零销量保留；未观察到的周不补零。

`metadata_matched` 是关联成功标记。`DESCRIP` 为空不能证明商品键没匹配。当前 unmatched fact rows 为 0；cookies 的 124 条记录匹配成功但描述为空，合计销售额 268.55 美元。见 [`results/metadata_quality.csv`](../results/metadata_quality.csv) 与 `metadata_exceptions.csv`。

## 5. 分析口径

- **商品排名**：同 category、UPC、description、size 汇总全部观察期的 nominal sales。覆盖期长短不同，因此不能当作控制了供货期的品牌优劣比较。
- **共同观察范围**：两个品类共同存在的 `(STORE, WEEK)`，共 31,680 对。只对齐门店周观察机会，没有统一商品组合或包装大小。
- **四周窗口**：`rangeBetween(-3, 0)`，即数值周 W-3 到 W；`observed_weeks` 记录实际观察数。WEEK 219 缺失，因此 220、221、222 的窗口只有 3 周。图上只绘制完整四周均值。
- **价格**：正价格记录在 category-store-UPC 内用 percentile_approx（accuracy=10,000）计算三分位阈值。相等阈值列为 tied；低价/高价配对要求两组都存在，每个 store-UPC 等权。
- **促销**：B=Bonus Buy，C=Coupon，S=Price reduction。每个代码与相同 store-UPC 的 BLANK 周配对，各代码的配对群体可能不同。BLANK 是未知促销报告状态；G 是未解释的原始代码，保留在覆盖表中但不加入 B/C/S 配对图。

所有价格/促销结果都是关联，未控制季节性、需求或促销选择，不能表述为 causal uplift 或 ROI。

## 6. 当前结果和性能：禁止混淆的三个时间

精确数值、前五名商品与配对结果见 [`RESULTS.md`](RESULTS.md)。原始完整精度的汇总表在 [`results/`](../results/)。

| 时间 | 代表的工作 |
| --- | --- |
| 584.047762 秒 | 全量 pipeline，在 Spark 初始化之后开始，包含实际清洗、写出、分析等阶段 |
| 543.6 / 267.7 / 153.6 秒（展示为一位小数） | 1/2/4 executors 的当前 raw-CSV benchmark 中位数；精确值以 JSON 为准 |
| 约 41.38 秒，另一次现场查询约 49.63 秒 | live demo 读取完整 curated Parquet 后执行几组展示查询；不是上述 benchmark |

当前 benchmark 每个 trial 使用一个新的 Spark application，共 9 个应用，每个 1/2/4 executor 配置各 3 次；每轮配置顺序由 seed 6513 产生。每 executor 为 2 cores、4 GB，driver 为 3 GB。工作量包含原始 CSV 解析、质量规则、去重/冲突、维表关联、门店周聚合和数值窗口，最终强制计算校验值。

benchmark 不包括采集、应用启动、隔离/报告等文件写出、价格和促销分析；也不是整个 pipeline。未控制 OS/HDFS cache 或共享集群负载。不同应用的行数、销量、金额、匹配数和窗口校验值完全一致。

## 7. 验证范围与当前状态

- 反例检查涵盖 bundle 金额、零销量、坏记录、重叠原因、重复/冲突、缺失周、关联标记与金额守恒。
- 真实样本为每个源文件前 10,000 行，共 20,000 行。源文件有排序，样本不是代表性统计抽样。
- 独立 `csv` + Python Decimal 重新扫描全部 31,178,308 个原始记录；在确认有效记录没有去重/冲突删除的前提下，核对全部保留行、销量、金额、metadata 和数值窗口。
- 商品和每周汇总回加到品类总量，促销覆盖表的行数/销量/金额回加一致。
- 11 个审计应用（full pipeline + demo rehearsal + 9 benchmarks）原始 YARN 状态均为 SUCCEEDED；event logs 中实际 executor 数量符合配置。
- 发布包仅保留数值结果、必要资源配置和日志 hash；原始完整 event logs 留在集群。发布处理没有改变任何数值结果。

代码和数据已经实跑；不等于已经完成正式 Zoom 展示、已经提交报告、已经获得评分。最终报告由用户本人上传和提交。演示命令与输出解释见 [`DEMO_RUNBOOK_ZH.md`](../DEMO_RUNBOOK_ZH.md)。
