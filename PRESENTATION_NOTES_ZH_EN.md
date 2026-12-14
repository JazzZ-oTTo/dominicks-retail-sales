# 展示讲述参考

这是内容参考，不固定每人的分工或各环节时长。数字来自本次重建结果；性能部分以最终实测表为准。先理解，再改成自己自然的表达。

## 1. 开场：项目做什么

**English:** Our project analyzes historical weekly retail sales from Dominick's grocery stores. We study soft drinks and cookies using the complete source files, rather than a small analysis sample. We use Spark to build a reproducible workflow from original downloads to checked results.

**中文理解：** 一开始先说数据、问题和方法，不要一上来背一串工具名。这里的 sample 指分析样本；我们另外用了小样本验证代码，但正式分析仍是全量。

## 2. 数据的含义与范围

**English:** The two movement files contain about 31.18 million records and 2.130 GB of uncompressed data. Each row is a weekly observation for one UPC in one store. It is not a receipt or a customer basket. The data describe a historical Chicago-area chain, so we do not generalize the totals to the national market.

**中文理解：** 一行的粒度是最重要的基础。UPC 是具体商品及其包装；MOVE 不是顾客数。2.130 GB 只计算原始解压文件，不把压缩包再加一遍。

## 3. 处理流程与金额计算

**English:** HDFS stores the shared files, YARN allocates resources, and Spark performs the distributed computation. We validate the raw records, check duplicates and conflicting keys, join the product metadata, and write curated Parquet. Dollar sales equal PRICE times MOVE divided by QTY. For example, a two-dollar bundle of three selling units, with six units sold, produces four dollars of sales.

**中文理解：** HDFS 是存储，YARN 是资源管理，Spark 是计算。PRICE 不是天然的单件价格，所以必须除以 QTY。商品本身是一包还是一瓶，是另一个维度。

## 4. 清洗与正确性

**English:** We keep observed zero movement and distinguish it from a missing observation. Rejection flags can overlap, so we report their union instead of adding the flag counts. The product join must preserve rows, units and decimal sales exactly. We also distinguish an unmatched UPC from a matched product with a missing description. In our result, all product keys match, but 124 cookie observations have no product description.

**中文理解：** 这里可以用那 124 条记录说明我们为什么专门设计 metadata_matched 标记。不能用 DESCRIP 为空直接判断 join 失败。通过反例、小样本和全量独立核对分别验证不同层次。

## 5. 品类与商品结果

**English:** Soft drinks account for approximately 483.05 million dollars in observed sales, compared with 123.83 million dollars for cookies. Their ratio is about 3.90. Restricting both categories to the same 31,680 store-week pairs changes the ratio very little. This aligns observed periods, but it does not make the assortments or package sizes identical.

**中文理解：** 不要称为“年收入”或“整个超市收入”。这是多年、两个品类的历史累计观察。共同范围对齐门店周，没有消除所有差异。

**English — product leaders:** The highest-sales UPC packages are Pepsi Cola Cans, size 24/12O, at about 24.38 million dollars, and Nabisco Chips Ahoy, size 18 OZ, at about 7.25 million dollars over the observed history.

**中文理解：** 这里排名的是具体 UPC 包装，不是把整个品牌下所有商品相加。原始 UPC 分别为 420 和 4400000551；包装标签沿用源数据。

## 6. 时间趋势

**English:** We use a numerical four-week range, covering the current WEEK index and the previous three indices. We also count how many weeks are actually observed. WEEK 219 is missing in both categories, so nearby windows are incomplete. We do not fill those gaps with invented zero sales or infer calendar holidays from the numeric index.

**中文理解：** 如果老师问 rangeBetween 和 rowsBetween 的区别，用缺失周例子解释。四条记录可能跨很长时间；我们要的是四个数值周。

## 7. 价格与促销

**English:** We compare price bands within the same store and UPC, and give each eligible group equal weight. Lower-price weeks have higher observed movement in these matched groups. Recorded promotion weeks also have higher movement than their paired blank-code weeks. These are associations. Blank promotion codes can still hide promotions, and time-varying demand remains a possible confounder.

**中文理解：** 不要说促销“导致”多卖了多少，也不要说优惠券一定最好。不同代码的配对群体不同，blank 也不是严格的无促销对照组。

## 8. 分布式执行与性能

**English:** The full workflow runs on our own HDFS and YARN account. For performance, we measure a fixed full-source workload using one, two and four executors, with the same resources per executor. Each allocation is repeated in fresh applications and the order is shuffled across rounds. We check that every run returns identical results before comparing elapsed times.

**中文理解：** 对照最终性能表讲实际时间。完整项目流水线与 benchmark 的工作范围不同，不能直接把两者相除。应用启动、退出、OS/HDFS 缓存和共享集群负载也要分开解释。

**English — measured result:** Across three fresh applications per allocation, median query times were 543.6 seconds with one executor, 267.7 seconds with two, and 153.6 seconds with four. Every query returned identical checksums. These measurements describe this shared-cluster experiment; they do not isolate a causal speedup from executor count alone.

**中文理解：** 共九次，1/2/4 executors 各三次。每个 executor 都是 2 cores、4 GB。只比较固定查询的耗时，不把下载、启动、退出和报告生成算进查询时间。

## 9. 切换到 live demo

**English:** We will now run a new application against the complete curated HDFS dataset. The output shows category totals, product metadata checks, the leading products, and the rolling-window example. We will also inspect the execution plan to show the distributed scan and aggregation.

**中文理解：** 屏幕共享切到自己的 SSH 终端，运行 `bash run_demo.sh`。先确认路径和 application ID。程序已有的历史输出只能叫 saved evidence；不要把它说成刚刚运行的结果。

## 10. 收尾与问题

**English:** The project provides traceable full-data results and explicit checks of measurement, missingness and distributed execution. Its main limits are changing coverage, incomplete promotion reporting and the absence of a causal design. Useful next steps are a fixed store-UPC panel, verified calendar mapping and performance measurements under more controlled conditions.

**中文理解：** 用“证据能支持什么”和“下一步需要什么”收尾。遇到非自己负责模块的问题，先解释高层思路，再请队友补充细节；不要直接说自己完全不知道。
