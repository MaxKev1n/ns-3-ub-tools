**中文** | [English](README_en.md) | [返回 tools 首页](../README.md)

# 集合通信流量生成

集合通信流量统一通过 tools 根目录的 `ub_tools.py traffic` 生成。命令写入 `traffic.csv`，不会启动
ns-3，也不会自动选择拓扑。

## 快速开始

在 tools 根目录执行：

```bash
python3 ub_tools.py traffic allreduce \
  --host-count 8 \
  --group-size 8 \
  --data-size 1GB \
  --algorithm ring \
  --group-layout contiguous \
  --output-dir ./case
```

可用命令：

```bash
python3 ub_tools.py traffic allreduce --help
python3 ub_tools.py traffic reduce-scatter --help
python3 ub_tools.py traffic allgather --help
python3 ub_tools.py traffic alltoall --help
python3 ub_tools.py traffic alltoallv --help
python3 ub_tools.py traffic convert-simai --help
```

## 通用参数

| 参数 | 含义 |
| --- | --- |
| `--host-count` | 参与的物理节点总数；使用 placement 文件时可以省略 |
| `--group-size` | 每个通信组的 rank 数，默认等于 host count |
| `--data-size` | 每个 rank 参与一次完整集合通信时处理的数据总量 |
| `--algorithm` | 当前集合通信采用的调度算法 |
| `--phase-delay` | 有依赖关系的 phase 之间增加的延迟，默认 `0ns` |
| `--output-dir` | 写入 `traffic.csv` 的 case 目录 |

数据单位支持 `B`、`KB`、`MB` 和 `GB`，使用二进制倍率。已有 `traffic.csv` 默认不会被覆盖。

## 算法

| 集合通信 | `--algorithm` |
| --- | --- |
| AllReduce | `ring`、`nhr`、`recursive-halving-doubling` |
| ReduceScatter | `ring`、`nhr`、`recursive-halving` |
| AllGather | `ring`、`nhr`、`recursive-doubling` |
| AllToAll | `pairwise`、`scatter` |
| AllToAllV | `pairwise` |

AllToAll `scatter` 可以用 `--peers-per-phase K` 把现有 pairwise 传输分组到更少的 phase；
它不改变目的节点和总字节数，要求 `1 <= K < group-size`。

## Rank 放置

自动放置：

```bash
--group-layout contiguous
--group-layout interleaved
```

显式放置使用 CSV：

```csv
groupId,rankId,nodeId
0,0,17
0,1,9
1,0,3
1,1,12
```

```bash
python3 ub_tools.py traffic allreduce \
  --data-size 1MB \
  --algorithm nhr \
  --placement-file placement.csv \
  --output-dir ./case
```

`--group-layout` 和 `--placement-file` 不能同时使用。

## AllToAllV

AllToAllV 支持三种字节分布：

```text
matrix   用户提供 N x N 字节矩阵，不使用 --data-size
uniform  将 --data-size 稳定分配给各目的 rank
random   使用固定 --seed 随机分配 --data-size
```

矩阵示例：

```csv
0,1024,2048,4096
1024,0,512,2048
2048,512,0,1024
4096,2048,1024,0
```

```bash
python3 ub_tools.py traffic alltoallv \
  --host-count 4 \
  --algorithm pairwise \
  --distribution matrix \
  --traffic-matrix matrix.csv \
  --output-dir ./case
```

默认忽略对角线上的本地复制；需要保留时添加 `--include-local`。单 rank AllToAllV 必须使用
该选项。

## SimAI 转换

已有 SimAI MockNCCL flow 可以直接转换，不需要重新选择集合通信算法：

```bash
python3 ub_tools.py traffic convert-simai flows.jsonl \
  --output ./case/traffic.csv \
  --rank-map rank_map.csv \
  --host-count 8
```

## 已有流量迁移

已有 `traffic.csv` 可以原样用于结构化 case 或 CSV case，无需转换。使用
`build_traffic.py` 的命令可按以下关系迁移：

| 已有配置 | 统一入口中的参数 |
| --- | --- |
| 集合通信类型 | `traffic allreduce`、`reduce-scatter`、`allgather`、`alltoall` 或 `alltoallv` |
| 算法名称 | `--algorithm` |
| rank 数或节点数 | `--host-count` 和 `--group-size` |
| 数据量 | `--data-size`，表示每个 rank 的完整算子数据量 |
| rank 排列 | `--group-layout` 或 `--placement-file` |
| 输出位置 | `--output-dir` |

已有 runlog 不受流量生成入口影响，可直接使用 `ub_tools.py trace parse` 解析。

## 后续步骤

生成流量后回到统一流程：

```bash
python3 ub_tools.py case check ./case
```

仿真结束后解析结果：

```bash
python3 ub_tools.py trace parse ./case --output-dir ./analysis
```

完整流程见 [tools 首页](../README.md) 。`build_traffic.py`、`all2allv_maker.py` 和
`simai_flow_to_traffic.py` 仍可直接运行；需要它们特有的参数或输出布局时，可继续使用原命令。
