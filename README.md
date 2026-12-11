# CH224A 三轨配电板 · Rev B

在嘉立创 EDA 专业版打开 [PDU.eprj3](hardware/PDU.eprj3)，保持同目录下 `pcb` 和 `sch` 文件夹完整。[原理图](design/schematic.svg) · [上电与温升验收](design/qualification.md) · [Rev A / Rev B 仿真对比](simulation/rev-b/README.md)

| 接口 | 功能 |
|---|---|
| J1 | USB-C PD，通过 CC1/CC2 协商。 |
| SW1 | 两位拨码，断电调整。两位朝图纸上端为 9 V，上/下为 9 V，下/上为 12 V，下/下为 15 V。 |
| J2 | 1 GND、2 SCL、3 SDA。3.3 V 开漏 I²C 代理地址 0x32，允许 9/12/15 V 请求。[协议和烧录](firmware/README.md) |
| J3 | 1 VPD（受 eFuse 保护的母线）、2 GND、3 稳压 5 V、4 稳压 3.3 V。 |

CH224A 撤销 PG 时，Rev B 的 470 Ω 支路泄放 VPD，并通过 Q5 拉低 eFuse EN。U8 在 PG 撤销后保持约 18 ms。PG 恢复且保持期结束后，U4 的 PG 先启动 5 V，5 V 就绪再启动 3.3 V。J3.1 在失去合同时跟随 VPD 放电。

两路仍使用 TPS62130ARGTR、2.2 µH 屏蔽电感与 2.5 MHz 典型 PWM。每路配置四只 47 µF/16 V X7R 输出电容，软启动为 6.8 nF。输入陶瓷仍为 35 V 或 50 V。高温下的负载应按热条件核验，第三轨负载和两路稳压负载共享 PD 合同电流。

| PDO | 双路同时加载目标，每路 | 50 °C 保守模型，每路 |
|---|---:|---:|
| 9 V | 2.35 A | 1.80 A |
| 12 V | 3.00 A | 1.90 A |
| 15 V | 3.00 A | 1.90 A |

电流表采用第三轨空载和可提供 3 A 的 PDO。两路各 3 A 在 9 V 档超出输入预算。温度表和纹波是模型结果，首板验收需记录 PD 源、线缆、气流以及示波器测量条件。

## 布局与生产核验

![Rev B 顶层生产铜形和丝印](design/pcb-top.png)

![Rev B 已贴件斜视预览](assembly/assembly-oblique.png)

[装配顶视](assembly/assembly-top.png) · [商城选型表](assembly/parts.tsv) · [SMT 下单文件与备料状态](assembly/order/README.md)

四层板，70 × 46 mm，标称厚度 1.62 mm，外层 1 oz、内层 0.5 oz。两电感轴向相差 90°。U1、U2、U3 的 4×4 阵列均为 0.20 mm 孔、0.36 mm 盘、0.40 mm 节距，分别绑定局部规则。U2/U3 周边各加 10 个常规接地缝合孔。下单时将盘中热孔明确为树脂填孔、磨平和盖铜。

原理图和 PCB 已回填 78 个确认的商城编号，另为 SW1 写入制造商订货号。冷启动后电气 ERC 和 PCB DRC 均为 0，原理图有 3 组料号属性匹配告警。原理图与 PCB 的 80 个位号、242 个引脚一致。Gerber、Excellon 和 IPC 的交叉核验通过。 [料号回填报告](assembly/order/backfill.json) · [布局核验](verification/buck-layout.json) · [DFM 报告](assembly/order/production-dfm.json)

试样已采用确认的输出电容、定时电容和 EN 下拉替代料。5 V 电容组以工作偏压和温度下实测 **≥120 µF、≤6 mΩ** 验收。 [试样验证](simulation/rev-b/smt-trial/README.md)

## 复验

~~~sh
skill_dir="${CODEX_HOME:-$HOME/.codex}/skills/jlc-pcb-cli"
eda_cli='/Applications/嘉立创EDA(专业版).app/Contents/MacOS/LCEDA-Pro'
python3 tests/readback.py --skill "$skill_dir" --cli "$eda_cli" \
  --probe-thermal-rules --out rerun-layout
python3 "$skill_dir/regressions/dual-buck/rev-b.py" --cli "$eda_cli" \
  --project hardware/PDU.eprj3 --material-trial simulation/rev-b/smt-trial/config.json \
  --out rerun-rev-b
~~~

仿真需要 skill 声明的 Python 依赖。原生采集、模型与各档数据见[对比报告](simulation/rev-b/README.md)。
