# J2 电压代理

ATtiny402 的 TWI0 对外提供 7 位地址 **0x32**。它通过另一对开漏 GPIO 与 CH224A 通讯，外部时钟、数据与内部总线各自独立。拨码选择上电请求。外部控制器在同一接电周期可以请求新的电压。更改机械拨码请先拔下 USB。

| 操作 | 帧 | 效果 |
|---|---|---|
| 改档 | 向 0x32 写入单字节十进制 9、12 或 15，并发 STOP | 后台只写 CH224A 的寄存器 0x0A，分别发送编码 1、2、3。 |
| 查询 | 从 0x32 连续读 5 字节 | 依次为协议版本 1、已发现的 CH224A 地址 0x22/0x23（0 表示未发现）、状态寄存器 0x09、最大电流寄存器 0x50（50 mA/LSB，仅 PD 有效）、最近一次被芯片 ACK 的代理档位。 |

每约 100 ms 刷新一次缓存，多条有效写请求到达时保留最近一条。写事务要用 STOP 结束，外部写后重复 START 读会丢弃未提交的写。异常、空帧和多字节帧不产生新的改档请求。接口没有原生寄存器透传命令。芯片接受 I²C 命令与电源实际提供所请求的 PDO 须分开确认。J2 主机使用 3.3 V 开漏接口并共地。

例如 Linux 主机可执行 `i2ctransfer -y 1 w1@0x32 0x0c` 请求 12 V，用 `i2ctransfer -y 1 r5@0x32` 读取快照。验证禁止档时向**外部代理**送出 0x14、0x04 或多字节原生写帧，同时在内部总线及 USB PD 分析仪上确认没有 20 V 请求。

## 构建与烧录

使用含 ATtiny402 设备文件的 AVR GCC（本版用 7.3.0-atmel3.6.1-azduino8），从此目录执行。

~~~sh
avr-gcc -mmcu=attiny402 -Os -std=gnu11 -Wall -Wextra -Werror status.c -o status.elf
avr-objcopy -O ihex -R .eeprom status.elf status.hex
~~~

通过 UPDI 与板上 GND、同域 3.3 V 参考连接编程器，将 status.hex 写入 U5 并回读校验，保留出厂时钟配置。板上电时编程器仅检测目标电压。空白 MCU 不驱动内部总线，上电档位由硬件电阻选择。主机策略回归从工程根目录执行。

~~~sh
cc -std=c11 -Wall -Werror tests/proxy_policy.c -o /tmp/pdu-proxy-policy
/tmp/pdu-proxy-policy
~~~

主机测试枚举全部单、双字节输入及超长帧；I²C 总线时序、STOP/重复 START、意外掉电及真实 PDO 协商需在样板上测量。
