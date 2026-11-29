# Waveware

基于 Flask + pymodbus 的 RS485 / Modbus 通道控制 Web 服务，提供 AO（模拟量输出）写入、AI / DI 读取、DO 开关控制以及 PID 参数管理。

## 目录结构

```
waveware/
├── app.py                  # Flask 入口，注册蓝图并渲染首页
├── config.json             # 串口、通道映射、PID 参数配置
├── state.py                # 全局 PID 控制器实例
├── README.md
├── .gitignore
├── routes/
│   ├── ao_routes.py        # AO 列表、写入、配置接口
│   ├── ai_routes.py        # AI 读取接口
│   ├── do_routes.py        # DO 开关接口
│   ├── di_routes.py        # DI 读取接口
│   ├── pid_routes.py       # PID 参数读写接口
│   └── auto_routes.py      # 自动控制路由（预留）
├── services/
│   └── auto_control.py     # 后台自动控制线程（预留）
├── modules/
│   ├── modbus_common.py    # 串口客户端与端口锁
│   ├── modbus_ao.py        # AO 通道写入
│   ├── modbus_ai.py        # AI 通道读取
│   ├── modbus_do.py        # DO 通道写入
│   ├── modbus_di.py        # DI 通道读取
│   ├── channel_manager.py  # 配置文件读写
│   └── pid.py              # PID 控制器实现
└── templates/
    └── index.html          # Web 控制面板页面
```

## 环境要求

- Python 3.9+
- Flask
- pymodbus

## 安装与运行

```bash
cd waveware
python3 -m venv wavewareenv
source wavewareenv/bin/activate
pip install flask pymodbus
python app.py
```

服务默认监听 `0.0.0.0:5000`，浏览器访问 http://127.0.0.1:5000 。

## 配置说明

`config.json` 主要字段：

- `ports`：串口别名到实际设备路径的映射，例如 `"A": "/dev/rs485_portA"`。
- `baudrate`：串口波特率，默认 9600，8N1，超时 1 秒。
- `devices`：按 `ao` / `ai` / `do` / `di` 分组的通道配置：
  - `enabled`：是否启用
  - `port`：串口别名（对应 `ports` 中的 key）
  - `slave_id`：Modbus 从站地址
  - `register`：寄存器地址，十六进制字符串，如 `"0x0000"`
  - `unit`：单位（AO 使用，如 `V`）
  - `min` / `max`：量程范围
  - `scale`：AI 换算系数（可选，默认 1.0）
- `pid`：PID 参数（`kp`、`ki`、`kd`、`setpoint`、`output_min`、`output_max`）以及反馈 AI、输出 AO 通道编号。

所有通道走同一串口时通过 `modbus_common.get_port_lock()` 加锁，避免并发访问冲突。

## HTTP 接口

| 方法         | 路径                        | 说明                             |
| ---------- | ------------------------- | ------------------------------ |
| GET        | `/`                       | 控制面板页面                         |
| GET        | `/api/ao_list`            | 已启用的 AO 通道列表                   |
| POST       | `/api/output/ao/<dev_id>` | 写入 AO 值，body: `{"value": 5.0}` |
| GET        | `/api/ao_config`          | 全部 AO 通道配置                     |
| POST       | `/api/ao_config/<dev_id>` | 更新指定 AO 通道配置                   |
| GET        | `/api/input/ai/<dev_id>`  | 读取 AI 值                        |
| POST       | `/api/do/<dev_id>`        | DO 开关，body: `{"on": true}`     |
| GET        | `/api/di/<dev_id>`        | 读取 DI 状态                       |
| GET / POST | `/api/pid`                | 读取 / 更新 PID 参数                 |

## 页面功能

- **AO 输出区**：列出所有启用的 AO 通道，输入数值后点击写入，数值按 `value * 1000` 写入保持寄存器。
- **AO 配置区**：编辑每个 AO 通道的启用状态、描述、单位、量程、串口、从站地址与寄存器地址，保存后写入 `config.json`。

## 注意事项

- 串口设备路径需要与实际硬件一致，且运行用户需要有串口访问权限。
- `pymodbus` 版本差异可能导致 `slave` 参数名称变化（旧版本使用 `unit`），如报错请按实际版本调整。
- PID 参数在运行时保存在内存中，同时会持久化到 `config.json`；进程重启后从文件加载。
