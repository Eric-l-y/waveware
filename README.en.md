# Waveware

Raspberry Pi controller for a hydrogen generation unit. Channel wiring, signal names, and control rules are stored separately, so adding or removing modules only changes configuration.

## Layout

```
waveware/
├── app.py                      # Flask entry; starts the scan thread
├── config.json                 # Ports, channels, signals, rules, safe outputs, electrolyzer supply
├── state.py                    # PID instance (parameter API is still available)
├── templates/index.html        # Run page and configuration pages
├── routes/
│   ├── channel_routes.py       # Create, update, and delete AI / DI / AO / DO; idle output test
│   ├── signal_routes.py        # Signal name bindings
│   ├── logic_routes.py         # Rules, safe outputs, communication settings
│   ├── auto_routes.py          # Runtime status, idle/run, power setpoint
│   ├── ai_routes.py            # Compatibility: read one AI channel
│   ├── di_routes.py            # Compatibility: read one DI channel
│   ├── ao_routes.py            # Compatibility: AO list, write, and config
│   ├── do_routes.py            # Compatibility: write one DO channel
│   └── pid_routes.py           # PID parameter read and write
├── services/auto_control.py    # Scan loop: read inputs, apply rules, write outputs
└── modules/
    ├── channel_manager.py      # Configuration load and save
    ├── logic_engine.py         # Rule evaluation
    ├── modbus_common.py        # Serial client and port lock
    ├── modbus_ai.py            # AI read
    ├── modbus_di.py            # DI read
    ├── modbus_ao.py            # AO write
    ├── modbus_do.py            # DO write
    ├── electrolyzer.py         # Electrolyzer supply setpoint
    └── pid.py                  # PID controller
```

## Three layers

- **Channels**: port, slave, register, function code, scale, and range. AI, DI, AO, and DO each have a configuration page and can be added or removed.
- **Signals**: `cell temperature → AI-3`, `inlet valve → DO-2`, `electrolyzer setpoint → electrolyzer supply`. Rules use signal names only.
- **Logic**: one rule is one input condition and one output action. Within the same level, a later rule overrides an earlier one. Safety rules run after normal rules, so they override normal actions and the power setpoint from the touchscreen.

The run page only switches between idle and run, and sends the electrolyzer setpoint. AO and DO cannot be written directly from the configuration pages while the controller is running or faulted.

If any input read fails or exceeds its valid time, the mode latches to fault. Outputs first return to off or the low end of their range, then the "safe outputs on input failure" list overrides those values. Run can start again only after returning to idle.

## Pages

Open http://127.0.0.1:5000 .

| Page | Purpose |
| --- | --- |
| Run | Idle/run, power setpoint, live signal values |
| AI / DI / AO / DO | Add, edit, and delete channels; AO and DO can be test-written while idle |
| Signals | Bind a name to a channel or to the electrolyzer setpoint |
| Logic | Edit rules and the outputs forced when an input fails |
| Link | Ports, baud rate, scan period, timeout, electrolyzer register |

## Configuration

Main fields in `config.json`:

- `ports`: alias to device path, for example `"A": "/dev/rs485_portA"`.
- `baudrate`: default 9600, 8N1.
- `scan_interval`: scan period in seconds, 0.1–5.
- `io_timeout`: per-transaction serial timeout in seconds, 0.1–3.
- `channels`: grouped as `ai`, `di`, `ao`, and `do`.
  - `enabled`, `desc`, `port`, `slave_id`, `register` (prefixed with `0x`)
  - `function`: AI is `holding` or `input`; DI is `discrete`, `holding`, or `coil`; AO is `holding`; DO is `holding` or `coil`
  - `scale`, `offset`: AI engineering value = raw × scale + offset. AO register value = engineering value × scale
  - `unit`, `min`, `max`
- `signals`: signal name bound to a channel or the electrolyzer supply.
- `electrolyzer`: port, slave, setpoint register, scale, and range of the power supply.
- `logic`: rule list. `level` is `normal` or `safety`.
- `safety.stale_timeout_s`: how long an input reading stays valid.
- `safety.on_input_fault`: outputs overridden while faulted.
- `pid`: retained PID parameters. The scan loop does not use them.

The existing four AO channels use a scale of 1000 and write holding registers. Access to one port is serialized by a lock, and the serial client is reused.

## Run

```bash
cd waveware
python3 -m venv wavewareenv
source wavewareenv/bin/activate
pip install flask pymodbus
python app.py
```

The service listens on `0.0.0.0:5000`. The user running it needs permission to open the serial ports, and the paths in `ports` must match the devices on the Raspberry Pi.

## HTTP API

| Method | Path | Description |
| --- | --- | --- |
| GET | `/` | Control panel |
| GET | `/api/bootstrap` | Channels, signals, rules, link settings, and runtime status |
| GET | `/api/runtime` | Mode, fault reason, power setpoint, signal values |
| POST | `/api/runtime/mode` | `{"mode":"run"}`; rejected while a fault is latched |
| POST | `/api/runtime/reset` | Return to idle |
| POST | `/api/runtime/power` | `{"value":25}`, clamped to the electrolyzer range |
| GET / POST | `/api/channels/<kind>` | List or add a channel; `kind` is `ai`, `di`, `ao`, or `do` |
| PUT / DELETE | `/api/channels/<kind>/<id>` | Update or delete a channel |
| POST | `/api/channels/<kind>/<id>/test` | Test-write AO or DO while idle |
| GET / POST | `/api/signals` | List or save a signal |
| DELETE | `/api/signals/<name>` | Delete a signal |
| GET / POST | `/api/logic` | List or add a rule |
| PUT / DELETE | `/api/logic/<id>` | Update or delete a rule |
| GET / PUT | `/api/safety` | Read or save safe outputs |
| GET / PUT | `/api/settings` | Read or save ports and the electrolyzer supply |
| GET | `/api/input/ai/<id>` | Read one AI channel directly |
| GET | `/api/di/<id>` | Read one DI channel directly |
| GET | `/api/ao_list` | Enabled AO channels |
| POST | `/api/output/ao/<id>` | Write AO while idle, `{"value":5.0}` |
| GET / POST | `/api/ao_config`, `/api/ao_config/<id>` | Read or update AO configuration |
| POST | `/api/do/<id>` | Write DO while idle, `{"on":true}` |
| GET / POST | `/api/pid` | Read or update PID parameters |
