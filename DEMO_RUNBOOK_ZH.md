# 现场演示操作说明

这是实际操作顺序，不规定发言分工或各部分时长。不要在展示前重跑整套采集、清洗和九次性能实验。

## 展示前检查

1. 使用 NYU 账户登录 Zoom，确认共享的是正确窗口，所有成员摄像头保持开启。
2. 打开最终 PowerPoint 或备用幻灯片 PDF。
3. 打开已有的 Google Cloud SSH 终端，确认账户是 `jw10014_nyu_edu`，机器是 `nyu-dataproc-m`。
4. 在终端运行下面的轻量检查；这些命令不重新计算数据。

```bash
whoami
cd ~/retail_sales_20261213
hdfs dfs -ls /user/jw10014_nyu_edu/dominicks_rebuild/20261213_v1/full/curated
```

## 运行现场查询

```bash
cd ~/retail_sales_20261213
bash run_demo.sh
```

这会创建一个新的 YARN application，读取全量已清洗 Parquet，不覆盖输入或既有结果。新的日志保存在 `evidence/live_demo_时间戳.log`。

看到 `LIVE APPLICATION application_... SOURCE hdfs:///user/jw10014...` 时，说明正在读取我们的完整 HDFS 输出。依次解释：

1. **品类总量**：`rows`、`units`、`nominal_usd` 的单位不同；金额按 `PRICE × MOVE / QTY` 算。Cookies 的 124 条缺描述记录已经匹配商品键。
2. **前三名商品**：按累计名义销售额排序，保留 UPC 和包装大小；不要把不同包装的件数当体积。
3. **缺失周窗口**：WEEK 219 缺失，220—222 的 `observed_weeks` 小于 4。`rangeBetween(-3,0)` 与最近四条观察不同。
4. **执行计划**：指出 Parquet scan、aggregation、exchange；解释 Spark 如何把任务分到 executors。

看到 `DEMO_SUCCEEDED` 后，查询输出已经产生，但 Spark 进程仍会退出。排练和性能实验中观察到约两分钟退出开销。可以继续讲结果或切回幻灯片，让终端正常结束；不要为了让提示符立即回来而强行中断。

## 排队或连接异常时

共享集群排队与程序错误要区分。保留现场任务，让它等待资源；检查新的 application ID，必要时用 `yarn application -status application_...` 查看实际状态。

若现场暂时无法运行，可以明确说明正在展示历史排练结果，再运行：

```bash
python3 src/show_results.py
python3 src/show_results.py --demo
```

这两个命令显示已保存的验证摘要和原始排练表格，**不是新的 Spark 执行**。不要把它们称为 live run。原始完整排练日志是 `evidence/demo_rehearsal.log`。

## 报告提交

这里只负责项目准备、检查和排练。最终报告的上传与 Submit 由用户本人完成。
