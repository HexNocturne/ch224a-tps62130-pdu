# CH224A 三轨配电板 · Rev A

通过嘉立创 EDA 专业版打开 [PDU.eprj3](hardware/PDU.eprj3)，保持同目录下 pcb 和 sch 文件夹完整。[原理图](design/schematic.svg) · [上电检查、功率预算与布局依据](design/qualification.md)

| 接口 | 功能 |
|---|---|
| J1 | USB-C 取电。CH224A 使用 CC1/CC2 协商，1 µF/50 V 就地旁路。6 触点连接器用于 USB PD。 |
| SW1 | 两位 Grayhill 76SC02T。断电调整，两位均朝图纸上端为 9 V，上/下为 9 V，下/上为 12 V，下/下为 15 V。原理图标有各触点编号，装配时按封装 1 脚定位。 |
| J2 | 1 GND、2 SCL、3 SDA。3.3 V 开漏 I²C 电压代理，地址 0x32；可请求 9/12/15 V 并读取状态。[代理协议、固件与烧录](firmware/README.md) |
| J3 | 1 VPD（协商后、经 eFuse 的母线）、2 GND、3 稳压 5 V、4 稳压 3.3 V。 |

**时序。** CH224A 的低有效 PG 经 Q1 反相后使能 TPS259474A。受保护母线 VPD 达到门限后，U4 的 PG 释放 U2（5 V）的 EN，5 V 就绪再由 U2 的 PG 释放 U3（3.3 V）的 EN。独立辅助 LDO 为代理及两侧信号接口供电，切换合同时代理不依赖两路主输出。CFG1 至地永久串接 6.8 kΩ、17.2 kΩ、32 kΩ；两位拨码分别将抽头接地，等效选档阻值为 6.8、24、56 kΩ。触点切换时 CFG1 也有到地的确定路径，外部排针只能访问代理。出厂需通过 UPDI 烧写随附 HEX 才能使用排针改档。

**功率级。** 两路均用 TPS62130ARGTR，FSW 接地，典型 PWM 频率 2.5 MHz，各配 2.2 µH 屏蔽电感和 2 × 22 µF 输出陶瓷电容。每路额定目标为 3 A，能否同时满载取决于合同和热条件。9 V/3 A 输入、90% 转换效率时，两路满载需要 3.074 A，已经超过接口额定值。12 V、15 V 工作仍须核实电源提供的电流和第三轨负载。

## 布局与验收

![配电板顶层铜形与散热孔](design/pcb-top.png)

四层板，70 × 46 mm，标称厚度 1.62 mm。两个屏蔽电感的端子轴夹角为 90°。U1、U2、U3 各有 16 个接地镀孔，阵列为 0.20 mm 孔、0.36 mm 盘、0.40 mm 节距，48 个孔均接入同一片底层地铜。三个局部区域各自绑定盘中热孔规则，区外沿用默认孔径与间距。

铜形校验覆盖各输入陶瓷与 PVIN/PGND 的同层路径，以及 SW 到电感的连接。两路高频回路的检查结果如下。长度从焊盘内可导通的接触点起算，凸包面积用于两路几何比较。

| 输出 | PVIN 最长臂 | PGND 最长臂 | SW 最长路径 | 换流路径凸包 |
|---|---:|---:|---:|---:|
| 5 V | 1.02 mm | 3.96 mm | 1.81 mm | 5.06 mm² |
| 3.3 V | 1.02 mm | 3.96 mm | 1.81 mm | 5.05 mm² |

[原生网表与逐脚比对](verification/pin-compare.json) · [热孔与功率回路](verification/buck-layout.json) · [Gerber、钻孔和 IPC 交叉验证](verification/production-dfm.json)

网表与铜形验证使用嘉立创 EDA 专业版 4.1.128。首板仍需实测 PD 协商、负载阶跃、温升和磁耦合。盘中热孔提交制造前应在订单中明确树脂填孔、磨平和盖铜。随库 CAM 文件用于复核此版铜与钻孔。

## 双路降压仿真

已从同一次 EDA 原生采集核验冷启动、六向 PD 切档、两路纹波与负载阶跃，并按实际铜阻计算持续负载和温升。12 V、15 V 在 25 °C 标称模型中可带两路各 3 A。9 V 档的持续等流上限约 2.67 A/路。PG 撤销和 VPD 保持电荷会延迟降档重启。实物验收指标见完整结果。[波形、模型和复算入口](simulation/README.md)

## 复验

从工程根目录执行。readback 在工程临时副本上启动 EDA，保存原理图和 PCB 的实际网表、逐脚比对、原生 ERC/DRC 以及电源拓扑核验。DRC 有未解决项目时它返回非零。主机策略回归的构建命令见固件说明。

~~~sh
skill_dir="${CODEX_HOME:-$HOME/.codex}/skills/jlc-pcb-cli"
eda_cli='/Applications/嘉立创EDA(专业版).app/Contents/MacOS/LCEDA-Pro'
python3 tests/readback.py --skill "$skill_dir" --cli "$eda_cli" \
  --probe-thermal-rules --out rerun-001
~~~

布局由 [jlc-pcb-cli 9138749](https://github.com/HexNocturne/jlc-pcb-cli/commit/91387493ab35662406fdb8fbbf78491cccfefb01) 复验。临时副本中的区外对照孔触发了孔径与孔距检查，原板的 ERC、DRC 均为 0。

双路降压仿真使用 [jlc-pcb-cli 4a2995a](https://github.com/HexNocturne/jlc-pcb-cli/commit/4a2995a244d985790062b8bf1d6a78df65f461fa)。
