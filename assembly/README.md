# Rev B 装配预览与选型

- [装配顶视图](assembly-top.png)用于核对位号、首脚和元件方向。
- [装配斜视图](assembly-oblique.png)显示 USB-C 开口、两位拨码、排针、四位端子及元件高度。
- [选型表](parts.tsv)按位号列出设计值、板上封装、制造商、订货号、C 编号及证据来源。逐项商城记录见 [catalog.json](catalog.json)。

## 选型与工序

嘉立创 EDA 内置 CLI 通过原生系统库逐词查询及精确 C 编号读取，确认了 77 个位号的商城记录。U6 的原生查询为空，已用商城商品页确认 MCP1799T-3302H/TT 对应 C5127748。SW1 使用原设计的 Grayhill 76SC02T，两位 SPDT 通孔件，按制造商料号采购。TP1 是裸铜编程焊盘。 [U6 商城商品页](https://www.lcsc.com/product-detail/C5127748.html) · [SW1 原厂尺寸图](https://grayhill.com/wp-content/uploads/media/76-78-datasheet.pdf)

原生 BOM 与 CPL 均覆盖 80 个位号，装配核验无差异。分类为 **75 个 SMT、1 个混合安装、3 个通孔、1 个裸铜焊盘**。J1 有 6 个贴片信号触点和 4 个通孔壳脚槽，需在 SMT 工单中确认壳脚的工序。J2、J3 和 SW1 属于通孔装配。J3 保留 4 位、5.08 mm 的凤凰端子规格。选型表供装配审核，下单前按嘉立创 SMT 选型和实际库存、钢网及代贴工序核实。 [J3 原厂规格](https://www.phoenixcontact.com/en-us/products/printed-circuit-board-terminal-mkds-15-4-508-1715747)

写入商城编号的 Rev B 原生文件、上传格式 BOM/CPL 和本次库存核验见 [SMT 下单文件](order/README.md)。本页的 `native/` 保留装配预览生成时的输入快照。

本次试样替代覆盖 10 个位号，三个订货号均从 EDA 原生商城库读取。上一版装配图使用的通用 2220、1206 和 SOT-23 模型可继续用于几何配准；器件规格和回填后的 BOM 以本次订单文件为准。 [替代料输入](trial-replacements.json) · [试样验证](../simulation/rev-b/smt-trial/README.md)

## 配准与模型

预览按同一次原生导出的 BOM、CPL、Gerber、钻孔、IPC-D-356A 和 1.62 mm 叠层生成。独立生产 DFM 复查通过。79 个实体件均有模型。U1、U2、U3、U4、L1 和 L2 使用按所选 C 编号关联的 EasyEDA 模型，核对模型首脚与板上方向以及 58 个端子和散热盘编号对应的阻焊开窗。其余封装采用 KiCad 封装模型，SW1 依据原厂机械图按尺寸近似。图中颜色和丝印字符供辨认，实际物料应以供应商交付为准。 [配准记录](registration.json) · [同版导出记录](native/assembly.json) · [生产 DFM](native/production-dfm.json)

## 复现

已验证 macOS 上的 KiCad 10.0.7。Python 需要 Gerbonara、Shapely 和 Pillow，KiCad 需要随包提供的 `pcbnew`、`kicad-cli` 和 3D 模型资源。脚本从 SKU 关联库下载几何并缓存于新建输出目录。

从配电板仓库根目录执行：

~~~sh
skill_dir="${CODEX_HOME:-$HOME/.codex}/skills/jlc-pcb-cli"
python3 -m pip install -r "$skill_dir/scripts/dfm-requirements.txt" Pillow
python3 assembly/render.py --inputs assembly/native --skill "$skill_dir" --out rebuilt-preview
~~~

板子改版后，在隔离副本激活目标 PCB 并运行 `assembly-preflight.py --with-cam` 生成同版数据，更新选型和装配位置后重新渲染。原生 CAD 文件见 [hardware](../hardware/)。
