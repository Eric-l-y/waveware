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

在页面里改会写入 `config.json`，直接改文件也会在下一次扫描生效。建议先在「通信」页确认串口，再添加通道，然后绑定信号，最后写规则。通道编号由程序分配，规则里不要写通道号。

未接线的通道先取消启用。扫描只读已启用、并且被输入信号绑定的 AI/DI。运行或故障时，只写已绑定的输出信号。

### config.json

```json
{
  "ports": { "A": "/dev/rs485_portA", "B": "/dev/rs485_portB" },
  "baudrate": 9600,
  "scan_interval": 0.5,
  "io_timeout": 0.5,
  "channels": { "ai": {}, "di": {}, "ao": {}, "do": {} },
  "signals": {},
  "electrolyzer": {
    "enabled": false,
    "port": "B",
    "slave_id": 1,
    "setpoint_register": "0x0000",
    "scale": 1,
    "unit": "A",
    "min": 0,
    "max": 100
  },
  "logic": [],
  "safety": { "stale_timeout_s": 3, "on_input_fault": [] }
}
```

| 字段 | 怎么填 |
| --- | --- |
| `ports` | 别名到设备路径。通道里的「串口」填别名，例如 `A`，不填路径。别名被通道或电解电源占用时不能删。 |
| `baudrate` | 全部串口共用的波特率，8N1。范围 1200–256000。不同波特率的模块目前不能同时接。 |
| `scan_interval` | 扫描周期，秒，0.1–5。默认 0.5。 |
| `io_timeout` | 一次读写的超时，秒，0.1–3。默认 0.5。 |
| `channels` | 四类通道。键是通道编号字符串，如 `"1"`。 |
| `signals` | 信号名到通道或电解电源的绑定。名字 1–32 个字符。 |
| `electrolyzer` | 电解电源设定寄存器，不占 AO 通道。`enabled` 为 false 时，绑定它的信号写不出去。 |
| `logic` | 规则。`level` 为 `normal` 或 `safety`。 |
| `safety.stale_timeout_s` | 输入数据有效时间，秒，0.5–30。超时视为该输入失效。 |
| `safety.on_input_fault` | 故障时覆盖到这些输出。未列出的输出回到关断或量程下限。 |
| `pid` | 旧的 PID 参数，扫描循环不使用。 |

同一串口通过端口锁串行访问，连接会复用。从站地址为 1–247。寄存器必须写成 `0x` 开头、最多 4 位十六进制，例如 `0x0010`。

### 四种通道的公共项

| 项 | 说明 |
| --- | --- |
| 启用 | 取消启用后，扫描不读、不写这路。绑定了它的输入信号会变成「通道未启用」，运行时进入故障。 |
| 描述 | 给人看的名字，例如「槽温探头」。逻辑不使用描述。 |
| 串口 | `ports` 里的别名。 |
| 从站 | 模块的 Modbus 地址。 |
| 寄存器 | 这路在模块里的地址，按模块手册填写。 |
| 功能码 | 见下面各类说明。页面上的中文对应 `holding` 保持寄存器、`input` 输入寄存器、`discrete` 离散输入、`coil` 线圈。 |
| 单位、最小、最大 | 工程量程。AO 写入和电源设定会限制在最小和最大之间。 |

### AI 模拟量输入

温度、压力等连续量。工程值 = 原始寄存器 × 倍率 + 偏移。

功能码：

- `holding`：功能码 03，读保持寄存器。多数 RS485 模拟量模块用这个。
- `input`：功能码 04，读输入寄存器。

示例：原始值 253，倍率 `0.1`，偏移 `0`，工程值是 25.3℃。

```json
"1": {
  "enabled": true,
  "desc": "槽温探头",
  "port": "A",
  "slave_id": 2,
  "register": "0x0000",
  "function": "holding",
  "scale": 0.1,
  "offset": 0,
  "unit": "℃",
  "min": 0,
  "max": 100
}
```

新增时默认倍率 1、偏移 0、功能码 `holding`。AI 没有测试写入。

### DI 数字量输入

开关、报警触点。读到的值是开或关。

功能码：

- `discrete`：功能码 02，读离散输入。新增时的默认值。
- `coil`：功能码 01，读线圈。
- `holding`：功能码 03，寄存器非 0 视为开。

倍率、偏移、量程不参与判断。

```json
"1": {
  "enabled": true,
  "desc": "急停",
  "port": "A",
  "slave_id": 3,
  "register": "0x0000",
  "function": "discrete",
  "unit": ""
}
```

规则里和 DI 比较时，条件值用「通 / 断」。

### AO 模拟量输出

连续输出，例如 0–10V。写入寄存器的整数 = 工程值 × 倍率，并限制在 0–65535。功能码只有 `holding`，对应功能码 06 写单个保持寄存器。

现有 4 路的倍率是 1000：页面写 `5.0` V，寄存器写入 `5000`。这是为了保留原来模块的换算，新模块要按手册改倍率。

```json
"1": {
  "enabled": true,
  "desc": "比例阀",
  "port": "A",
  "slave_id": 1,
  "register": "0x0000",
  "function": "holding",
  "scale": 1000,
  "offset": 0,
  "unit": "V",
  "min": 0,
  "max": 10
}
```

待机时可以在该行填工程值并点「测试」。运行或故障中测试会被拒绝。

### DO 数字量输出

阀门、水泵、加热器等开关。

功能码：

- `holding`：功能码 06，开写 `1`，关写 `0`。新增时的默认值。
- `coil`：功能码 05，写线圈。

待机时测试值填 `1` 为开、`0` 为关。倍率不参与开关判断。

```json
"1": {
  "enabled": true,
  "desc": "加热器",
  "port": "A",
  "slave_id": 4,
  "register": "0x0000",
  "function": "holding",
  "unit": ""
}
```

### 信号、规则和安全输出

通道配好后，在「信号」页绑定。方向由通道类型决定：AI、DI 是输入，AO、DO 和电解电源是输出。

```json
"槽温": { "direction": "input", "source": "channel", "channel_type": "ai", "channel_id": "1" },
"加热器": { "direction": "output", "source": "channel", "channel_type": "do", "channel_id": "1" },
"电解电源设定": { "direction": "output", "source": "electrolyzer", "channel_type": "", "channel_id": "" }
```

一条规则只判断一个输入、写一个输出。`>` `>=` `<` `<=` `==` `!=` 可用。安全规则后执行，会盖过普通规则和运行页的电源设定。输入无效时，这条规则不动作。

```json
{
  "name": "超温停加热",
  "level": "safety",
  "enabled": true,
  "when": { "signal": "槽温", "op": ">", "value": 60 },
  "actions": [{ "signal": "加热器", "value": false }]
}
```

开关量动作用 `true` / `false`。模拟量和电源设定用数字。

故障时先把所有输出信号回到安全底值：DO 为关，AO 为该通道最小值，电解电源为它的最小值。`on_input_fault` 里的值再覆盖上去，用来强制打开必须动作的通路。下面的值只是格式示例，阈值和开闭要以设备的安全要求为准。

```json
"on_input_fault": [{ "signal": "加热器", "value": false }]
```

仍被信号绑定的通道不能删。仍被规则或安全输出使用的信号不能删。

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
