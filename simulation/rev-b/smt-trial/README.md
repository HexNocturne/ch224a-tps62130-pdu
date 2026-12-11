# Rev B 试样替代料验证

回填 C342293、C405303 和 C20917 共 10 个位号，四层铜形、钻孔、IPC 和装配坐标与替换前一致。装配备料、BOM/CPL、原生 ERC/DRC 和制造 DFM 证据在 [SMT 交付文件](../../../assembly/order/README.md)。

## 选型与模型输入

- 5 V 路 C14/C15/C17/C18 和 3.3 V 路 C24/C25/C27/C28 采用 TDK C342293。2220、47 µF、16 V、X7R、±20%，焊盘 1 接各自的电源输出，焊盘 2 接地。两路各 188 µF 标称，工作偏压的典型值约为 173/188 µF。模型用 5.25/3.465 V 上限偏压、−20% 初始容差、−5% 温度和 −3% 老化将每路电容取为 126/137 µF。再用 X7R 全温区和 −5% 老化做保守压力点，取 109/120 µF。并联组 ESR 以 6 mΩ 建模。 [TDK 偏压曲线](https://product.tdk.com/en/system/files/dam/doc/product/capacitor/ceramic/mlcc/charasheet/cga9n3x7r1c476m230kb.pdf)
- C53 使用 1206、100 nF、C0G、±5%、100 V 的 C405303，焊盘 1/2 分别连接单稳态的 `TIME_RC` / `TIME_C`。R54 为 178 kΩ ±1%，结合电容容差模型扫描约 17.1–19.3 ms 保持时间。 [器件规格](https://jlcpcb.com/partdetail/C405303)
- Q5 使用与 Q4 相同的 AOS C20917，SOT-23 1=G、2=S、3=D。现有 51 kΩ/10 kΩ 分压下，15.75 V 输入时 Q5 关断的漏极约为 2.6 V，导通时负载约 0.31 mA。AO3400A 的 VDS 额定值 30 V，在 2.5 V 栅压下 RDS(on) 上限为 48 mΩ。PG/EN 仿真以行为开关表征 Q5，栅极过渡、关断漏电及热端释放留作首板验证。 [AOS 原厂规格](https://www.aosmd.com/sites/default/files/res/datasheets/AO3400A.pdf)

## 三档回归结果

原有 10 项判据和试样新增的两项判据均通过。试样新增 36 个双路阶跃工况和 6 个 15→9 V 时序工况。阶跃边沿为 5 µs，每档覆盖两个 PWM 相位与 ±1.8% 输出设定偏差。下表为 109/120 µF 保守容量工况在 J3 端子的电压范围。

| PDO | 50 °C 每路负载阶跃 | 5 V / 3.3 V 范围（V） | 5 V / 3.3 V 纹波上界（mVpp，20 MHz） |
|---|---:|---:|---:|
| 9 V | 0.5 ↔ 1.80 A | 4.810–5.153 / 3.167–3.419 | 2.35 / 2.56 |
| 12 V | 0.5 ↔ 1.90 A | 4.804–5.158 / 3.162–3.424 | 3.59 / 3.09 |
| 15 V | 0.5 ↔ 1.90 A | 4.805–5.158 / 3.162–3.424 | 4.34 / 3.45 |

表中温度与容量为模型工况。三档均在 ±5% 内，未触发模型的输入欠压或限流。15→9 V 在 C53 容差与两组有效容量范围内的最长模型中断为 **43.69 ms**。 [判据与来源哈希](comparison.json) · [试样阶跃与时序明细](material-trial.json) · [三档时序](sequence.json) · [热预算](thermal.json) · [原生采集](native/acquisition.json)

## 首板放行

5 V 电容组按工作偏压和温度下实测 **有效容量 ≥120 µF，等效 ESR ≤6 mΩ** 放行。109 µF 用例用于检验阶跃敏感度。同批电容完成回流后，在 25 °C、50 °C 分别记录直流偏压、量测频率、有效容量和 ESR，量测连接见[首板试验](../../../design/qualification.md)。PG 丢失时在板上确认 Q5 将 `EF_EN` 拉到 0.45 V 以下，并在 9 V 档释放后确认高于 1.223 V。

用配套 skill 的 `regressions/dual-buck/rev-b.py --project hardware/PDU.eprj3 --material-trial simulation/rev-b/smt-trial/config.json --cli "$eda_cli" --out rerun-rev-b` 复验。 [工程模型配置](config.json) · [替代料输入](../../../assembly/trial-replacements.json)
