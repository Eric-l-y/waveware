# Waveware

树莓派上的制氢设备主控。通道接线、信号名字和控制规则分开存放，模块数量变化时只改配置。

## 目录

```
waveware/
├── app.py                      # Flask 入口，启动扫描线程
├── config.json                 # 串口、通道、信号、规则、安全输出、电解电源
├── state.py                    # PID 实例（参数接口仍保留）
├── templates/index.html        # 运行页与配置页
├── routes/
│   ├── channel_routes.py       # AI / DI / AO / DO 增删改，待机时测试输出
│   ├── signal_routes.py        # 信号名绑定
│   ├── logic_routes.py         # 规则、安全输出、通信参数
│   ├── auto_routes.py          # 运行状态、待机/运行、电源设定
│   ├── ai_routes.py            # 兼容：按通道读 AI
│   ├── di_routes.py            # 兼容：按通道读 DI
│   ├── ao_routes.py            # 兼容：AO 列表、写入、配置
│   ├── do_routes.py            # 兼容：按通道写 DO
│   └── pid_routes.py           # PID 参数读写
├── services/auto_control.py    # 扫描循环：读输入、执行规则、写输出
└── modules/
    ├── channel_manager.py      # 配置读写
    ├── logic_engine.py         # 规则判断
    ├── modbus_common.py        # 串口客户端与端口锁
    ├── modbus_ai.py            # AI 读取
    ├── modbus_di.py            # DI 读取
    ├── modbus_ao.py            # AO 写入
    ├── modbus_do.py            # DO 写入
    ├── electrolyzer.py         # 电解电源设定值
    └── pid.py                  # PID 控制器
```

## 三层

- **通道**：端口、从站、寄存器、功能码、倍率、量程。AI、DI、AO、DO 各有配置页，可以增删。
- **信号**：`槽温 → AI-3`，`进水阀 → DO-2`，`电解电源设定 → 电解电源`。规则只写信号名。
- **逻辑**：一条规则是一个输入条件和一个输出动作。同级规则里，靠后的覆盖靠前的。安全规则在普通规则之后执行，因此盖过普通动作和触摸屏下发的电源设定。

运行页只切换待机/运行，并下发电解电源设定。运行和故障期间，配置页不能直接写 AO/DO。

任一输入信号读失败或超过有效时间，状态锁为故障。输出先回到关断或量程下限，再用「输入失效时的安全输出」覆盖。回到待机后才能再次运行。

## 页面

浏览器打开 http://127.0.0.1:5000 。

| 页 | 作用 |
| --- | --- |
| 运行 | 待机/运行、电源设定、信号实时值 |
| AI / DI / AO / DO | 通道增删改；AO、DO 可在待机时测试写入 |
| 信号 | 把名字绑定到通道或电解电源设定 |
| 逻辑 | 编辑规则，以及输入失效时的安全输出 |
| 通信 | 串口、波特率、扫描周期、通信超时、电解电源寄存器 |

## 配置

`config.json` 主要字段：

- `ports`：串口别名到设备路径，例如 `"A": "/dev/rs485_portA"`。
- `baudrate`：波特率，默认 9600，8N1。
- `scan_interval`：扫描周期，秒，范围 0.1–5。
- `io_timeout`：单次串口超时，秒，范围 0.1–3。
- `channels`：按 `ai` / `di` / `ao` / `do` 分组。
  - `enabled`、`desc`、`port`、`slave_id`、`register`（`0x` 开头）
  - `function`：AI 为 `holding` 或 `input`；DI 为 `discrete`、`holding` 或 `coil`；AO 为 `holding`；DO 为 `holding` 或 `coil`
  - `scale`、`offset`：AI 工程值 = 原始值 × 倍率 + 偏移。AO 写入值 = 工程值 × 倍率
  - `unit`、`min`、`max`
- `signals`：信号名到通道或电解电源的绑定。
- `electrolyzer`：电解电源的串口、从站、设定寄存器、倍率与量程。
- `logic`：规则列表。`level` 为 `normal` 或 `safety`。
- `safety.stale_timeout_s`：输入数据有效时间。
- `safety.on_input_fault`：故障时要覆盖的输出。
- `pid`：保留的 PID 参数，当前扫描循环不使用它。

现有 4 路 AO 的倍率为 1000，写入保持寄存器。同一串口通过端口锁串行访问，连接会复用。

## 运行

```bash
cd waveware
python3 -m venv wavewareenv
source wavewareenv/bin/activate
pip install flask pymodbus
python app.py
```

服务监听 `0.0.0.0:5000`。运行用户需要有串口访问权限，`ports` 里的路径要和树莓派上的设备一致。

## HTTP 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/` | 控制面板 |
| GET | `/api/bootstrap` | 通道、信号、规则、通信参数和运行状态 |
| GET | `/api/runtime` | 模式、故障原因、电源设定、信号值 |
| POST | `/api/runtime/mode` | `{"mode":"run"}`，故障锁定时拒绝 |
| POST | `/api/runtime/reset` | 回到待机 |
| POST | `/api/runtime/power` | `{"value":25}`，按电解电源量程限制 |
| GET / POST | `/api/channels/<kind>` | 列出或新增通道，`kind` 为 `ai` `di` `ao` `do` |
| PUT / DELETE | `/api/channels/<kind>/<id>` | 修改或删除通道 |
| POST | `/api/channels/<kind>/<id>/test` | 待机时测试 AO 或 DO |
| GET / POST | `/api/signals` | 列出或保存信号 |
| DELETE | `/api/signals/<name>` | 删除信号 |
| GET / POST | `/api/logic` | 列出或新增规则 |
| PUT / DELETE | `/api/logic/<id>` | 修改或删除规则 |
| GET / PUT | `/api/safety` | 读取或保存安全输出 |
| GET / PUT | `/api/settings` | 读取或保存串口与电解电源 |
| GET | `/api/input/ai/<id>` | 直接读一路 AI |
| GET | `/api/di/<id>` | 直接读一路 DI |
| GET | `/api/ao_list` | 已启用的 AO |
| POST | `/api/output/ao/<id>` | 待机时写 AO，`{"value":5.0}` |
| GET / POST | `/api/ao_config`、`/api/ao_config/<id>` | 读取或修改 AO 配置 |
| POST | `/api/do/<id>` | 待机时写 DO，`{"on":true}` |
| GET / POST | `/api/pid` | 读取或更新 PID 参数 |
