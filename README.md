# DrizzleMachine

DrizzleMachine is a MIDI-controlled musical instrument that uses an ESP32 to control 12–16 solenoids, releasing water onto musical keys. A Python MIDI player processes MIDI files and communicates with the ESP32 over USB serial.

## Features

- MIDI file playback
- Independent, non-blocking solenoid control
- Polyphonic playback
- Configurable MIDI note-to-solenoid mapping
- Adjustable playback speed and transposition
- Adjustable solenoid pulse duration and rest time
- Optional velocity-based water release
- Individual solenoid timing compensation
- Dry-run mode for testing without hardware

## Project Structure

```text
drizzlemachine/
├── src/
│   └── main.cpp
├── songs/
│   └── song.mid
├── midi_player.py
├── config.json
├── requirements.txt
├── platformio.ini
└── README.md
```

## Installation

### Installing Python Dependencies

Consider making a virtual environment from the repo root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```


Make sure to activate the virtual environment before running the MIDI player.

### Building and Uploading Firmware

Make sure PlatformIO is installed and the ESP32 is connected over USB.

To build the firmware:

```bash
pio run
```

To upload the firmware:

```bash
pio run -t upload
```

To find the serial port of the ESP32:

```bash
pio device list
```

To monitor the ESP32:

```bash
pio device monitor -b 115200
```

Make sure to close the serial monitor before running the MIDI player.

## Playing MIDI Files

Place the desired MIDI file in the `songs/` directory and run:

```bash
python midi_player.py songs/song.mid --port /dev/ttyUSB0
```

Replace `/dev/ttyUSB0` with the serial port of your ESP32. On Windows, this will typically be something like `COM3`.

Press `Ctrl+C` to stop playback.

### Playback Arguments

| Argument | Description |
|---|---|
| `--port` | ESP32 serial port |
| `--config` | Path to configuration file |
| `--speed` | Playback speed multiplier |
| `--transpose` | Transposition in semitones |
| `--pulse` | Solenoid open duration in milliseconds |
| `--channel` | MIDI channel to play (0–15) |
| `--water-delay` | Water travel time in milliseconds |
| `--velocity` | Enable velocity-based pulse duration |
| `--dry-run` | Process MIDI without connecting to the ESP32 |

### Examples

Play at half speed:

```bash
python midi_player.py songs/song.mid --port /dev/ttyUSB0 --speed 0.5
```

