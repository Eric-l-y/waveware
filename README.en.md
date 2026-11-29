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

Edits on the pages are written to `config.json`. Editing the file directly takes effect on the next scan. Set the serial ports on the Link page first, then add channels, bind signals, and write rules. Channel numbers are assigned by the program. Rules must not contain channel numbers.

Leave a channel disabled until it is wired. The scan reads only enabled AI/DI channels that an input signal binds. While running or faulted, it writes only bound output signals.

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

| Field | How to set it |
| --- | --- |
| `ports` | Alias to device path. A channel's port field is the alias, such as `A`, not the path. An alias used by a channel or the electrolyzer supply cannot be removed. |
| `baudrate` | Baud rate shared by every port, 8N1, from 1200 to 256000. Modules that use a different baud rate cannot be connected at the same time. |
| `scan_interval` | Scan period in seconds, 0.1–5. Default 0.5. |
| `io_timeout` | Timeout of one transaction in seconds, 0.1–3. Default 0.5. |
| `channels` | The four channel groups. Keys are channel ids such as `"1"`. |
| `signals` | Signal name bound to a channel or the electrolyzer supply. The name is 1–32 characters. |
| `electrolyzer` | Setpoint register of the power supply. It does not use an AO channel. While `enabled` is false, a signal bound to it cannot be written. |
| `logic` | Rules. `level` is `normal` or `safety`. |
| `safety.stale_timeout_s` | How long an input reading stays valid, in seconds, 0.5–30. An older reading is treated as failed. |
| `safety.on_input_fault` | Outputs overridden during a fault. Outputs not listed return to off or the low end of their range. |
| `pid` | Legacy PID parameters. The scan loop does not use them. |

Access to one port is serialized by a lock, and the serial client is reused. Slave ids are 1–247. A register must be a `0x` hex value of at most four digits, for example `0x0010`.

### Fields shared by all four channel types

| Field | Meaning |
| --- | --- |
| Enabled | A disabled channel is neither read nor written. An input signal bound to it reports "channel disabled" and starting a run enters fault. |
| Description | Label for people, such as "cell temperature probe". Rules do not use it. |
| Port | An alias from `ports`. |
| Slave | Modbus address of the module. |
| Register | Address of this point in the module manual. |
| Function | See each type below. The page labels map to `holding`, `input`, `discrete`, and `coil`. |
| Unit, min, max | Engineering range. AO writes and the power setpoint are clamped to min and max. |

### AI, analog input

Continuous values such as temperature and pressure. Engineering value = raw register × scale + offset.

Function:

- `holding`: function 03, read holding registers. This is the usual choice for RS485 analog modules.
- `input`: function 04, read input registers.

Example: raw value 253, scale `0.1`, offset `0` produces 25.3°C.

```json
"1": {
  "enabled": true,
  "desc": "cell temperature",
  "port": "A",
  "slave_id": 2,
  "register": "0x0000",
  "function": "holding",
  "scale": 0.1,
  "offset": 0,
  "unit": "C",
  "min": 0,
  "max": 100
}
```

A new AI channel defaults to scale 1, offset 0, and function `holding`. AI has no test write.

### DI, digital input

Switches and alarm contacts. The value is on or off.

Function:

- `discrete`: function 02, read discrete inputs. This is the default for a new DI channel.
- `coil`: function 01, read coils.
- `holding`: function 03. A non-zero register is on.

Scale, offset, and range are not used.

```json
"1": {
  "enabled": true,
  "desc": "emergency stop",
  "port": "A",
  "slave_id": 3,
  "register": "0x0000",
  "function": "discrete",
  "unit": ""
}
```

A rule that compares a DI signal uses on/off as the condition value.

### AO, analog output

Continuous output, such as 0–10 V. The integer written to the register is engineering value × scale, clamped to 0–65535. The only function is `holding`, which is Modbus function 06, write one holding register.

The existing four channels use scale 1000: writing `5.0` V stores `5000` in the register. That preserves the previous module scaling. A new module needs the scale from its manual.

```json
"1": {
  "enabled": true,
  "desc": "proportional valve",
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

While idle, enter an engineering value on the row and press Test. Test writes are rejected while running or faulted.

### DO, digital output

On/off devices such as valves, pumps, and heaters.

Function:

- `holding`: function 06. On writes `1`, off writes `0`. This is the default for a new DO channel.
- `coil`: function 05, write a coil.

While idle, a test value of `1` turns the output on and `0` turns it off. Scale is not used for the on/off value.

```json
"1": {
  "enabled": true,
  "desc": "heater",
  "port": "A",
  "slave_id": 4,
  "register": "0x0000",
  "function": "holding",
  "unit": ""
}
```

### Signals, rules, and safe outputs

After the channels exist, bind them on the Signals page. Direction follows the channel type: AI and DI are inputs; AO, DO, and the electrolyzer supply are outputs.

```json
"cell temperature": { "direction": "input", "source": "channel", "channel_type": "ai", "channel_id": "1" },
"heater": { "direction": "output", "source": "channel", "channel_type": "do", "channel_id": "1" },
"electrolyzer setpoint": { "direction": "output", "source": "electrolyzer", "channel_type": "", "channel_id": "" }
```

One rule tests one input and writes one output. Operators are `>` `>=` `<` `<=` `==` `!=`. Safety rules run later and override normal rules and the power setpoint from the Run page. A rule does not act when its input is invalid.

```json
{
  "name": "stop heater on high temperature",
  "level": "safety",
  "enabled": true,
  "when": { "signal": "cell temperature", "op": ">", "value": 60 },
  "actions": [{ "signal": "heater", "value": false }]
}
```

Digital actions use `true` / `false`. Analog outputs and the power setpoint use numbers.

On a fault, every output signal first returns to a safe base value: DO off, AO at that channel's minimum, and the electrolyzer supply at its minimum. Values in `on_input_fault` are applied after that, for a path that must be driven to a specific state. The numbers below only show the format. Thresholds and on/off states have to follow the equipment's safety requirements.

```json
"on_input_fault": [{ "signal": "heater", "value": false }]
```

A channel still bound to a signal cannot be deleted. A signal still used by a rule or a safe output cannot be deleted.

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
