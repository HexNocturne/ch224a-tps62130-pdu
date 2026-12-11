# Rev B SMT 下单文件

[BOM.csv](BOM.csv) 与 [CPL.csv](CPL.csv) 覆盖同一组 75 个 SMT 位号、43 种料号。Q4 与 Q5 合并为一行，每板 2 件。BOM 按单板数量分组，CPL 使用嘉立创 EDA 原生角度、面别和毫米坐标。[分工清单](separate-process.csv) 单列混合安装、通孔件与裸铜特征。 [嘉立创 BOM 与坐标规范](https://www.jlc.com/portal/server_guide_48022.html)

## 库存与代贴资格

2026 年 12 月 11 日 10:23（北京时间）在 JLCPCB **国际公开贴装库**逐一核对，43 种 SMT 料号中 12 种基础库、31 种扩展库。各料号的库存覆盖单板裸用量，公开采购标记均开启。本轮已按确认方案替换如下。

| 旧编号 | 试样编号与完整型号 | 位号 | 国际公开库 |
|---|---|---|---:|
| C2181925 | C342293 · CGA9N3X7R1C476MT0Y0N | C14、C15、C17、C18、C24、C25、C27、C28 | 471，扩展库 |
| C426117 | C405303 · GRM31C5C2A104JA01L | C53 | 12,268，扩展库 |
| C114458 | C20917 · AO3400A | Q5，与 Q4 同料 | 813,431，基础库 |

三个替代料的国际公开寄料标记均开启。国内公开页显示 C20917 库存为 0，C342293 和 C405303 的国内库存未核实。本工单的代贴资格、最小贴装量和损耗待确认。逐料号的记录见 [stock.json](stock.json)。 [国际公开贴装库](https://jlcpcb.com/Parts) · [C20917 国内公开页](https://www.jlc-smt.com/lcsc/detail/C20917.html)

| 位号 | 安装方式 | 国际公开库 | 装配处理 |
|---|---|---|---|
| J1 | USB-C 混合安装，6 个 SMT 脚和 4 个金属化壳脚槽 | C3151650，扩展库，494 件 | 分别确认 SMT 焊端与通孔壳脚工序。 |
| J2 | 通孔 I²C 排针 | C3335811，扩展库，3,443 件 | 确认插件焊接资格或手焊。 |
| J3 | 通孔四位端子 | C5443561，扩展库，2,976 件 | 确认插件焊接资格或手焊。 |
| SW1 | 通孔两位拨码 | Grayhill 76SC02T | 按制造商订货号采购，商城编号及代贴资格待确认。 |
| TP1 | 裸铜编程测试点 | 无独立物料 | 保留 PCB 焊盘与阻焊开窗。 |

## 验证证据

- [原生回填与冷启动校验](backfill.json)覆盖本次替换的 10 个位号，含 C53 和 Q5 的显示值同步。80 个位号、242 个引脚逐脚一致，PCB DRC 为 0。原理图保留 3 组 `ATTRMATCHCODE` 采购属性告警，电气检查为 0。
- [原生装配预检](native/assembly.json)覆盖 80 个位号和 4 个机械锚点，0 项差异。[订单表校验](checks.json)记录导出前后文件哈希及 BOM/CPL 位号和用量一致性。
- [四层生产 DFM](production-dfm.json)通过，覆盖 44 个网络和 197 个过孔。[CAM 对比](cam-compare.json)显示四层铜、板框、丝印、阻焊及顶层钢网的图形差异面积为 0，钻孔程序、IPC 连通数据以及 75 个 SMT 位号的装配坐标和角度一致。复验输入见 [Gerber](native/gerber.zip) 和 [IPC-D-356A](native/board.356)。

在已回填工程中激活 PCB，用 [技能中的 SMT 流程](https://github.com/HexNocturne/jlc-pcb-cli/blob/main/references/layout-assembly.md)重跑装配预检。输入使用 [装配分类与坐标锚点](../assembly-spec.json)和[已确认选型](../catalog.json)。
